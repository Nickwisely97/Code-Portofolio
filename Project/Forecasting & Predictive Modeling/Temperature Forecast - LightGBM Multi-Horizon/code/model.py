"""
model.py
LightGBM anomaly model, walk-forward backtest and live forecast.

Why one model for all 336 hours ("direct multi-horizon"): the hours ahead
(`horizon_h`) is a feature, so one LightGBM learns how today's anomaly fades
from 1 hour to 14 days ahead. A recursive model that feeds its own hour-1
forecast into hour 2 would compound its errors over 336 steps.

Why a walk-forward backtest with refits: the score has to match how the model
would be used. The last 12 months are split into 6 two-month folds. For each
fold the climatology and the model are refitted on data before the fold
starts, and no training label may fall inside the fold (origins end 14 days
before it). The model is then scored on every forecast issued inside the
fold. Each fold is a fresh "deploy the model on this date" test.

Why baselines are scored alongside: an MAE of 0.6 °C means nothing on its own.
The model is only worth running if it beats what a planner gets for free:
"tomorrow looks like today" (persistence) and "a normal day, shifted by this
week's warm or cool spell" (climatology + anomaly). Every result table and
chart carries all of them.

Live forecast: the final model is trained on all data and forecasts 14 days
from the last ERA5-Land hour. Its 80% band comes from the backtest residuals
of the same city and horizon day, so the band is as wide as the model's real
past errors, not a theoretical interval.
"""

import logging

import lightgbm as lgb
import numpy as np
import pandas as pd

from preprocessing import (
    FEATURES, HORIZON_HOURS, TARGET, Climatology, add_baselines, build_frame,
    origin_state, valid_origins,
)

logger = logging.getLogger(__name__)

PARAMS = {
    "objective": "l1",              # trains on absolute error, the metric reported
    "learning_rate": 0.03,
    "num_leaves": 63,
    "min_data_in_leaf": 500,
    "feature_fraction": 0.8,
    "bagging_fraction": 0.8,
    "bagging_freq": 1,
    "verbose": -1,
}
MAX_ROUNDS = 3000
EARLY_STOP = 150
TRAIN_SAMPLE = 0.3
# El Niño 2026: NOAA CPC declared El Niño conditions in its 11 June 2026 ENSO
# discussion; BMKG called it strong on 4 August 2026 (reported by Kompas)
# (README sources S11, S12). Used only to label the error analysis.
EL_NINO_FROM = pd.Period("2026-06", "M")
METHODS = {
    "model": "LightGBM (anomaly)",
    "persistence": "Persistence",
    "clim_anomaly": "Climatology + 7-day anomaly",
    "climatology": "Climatology",
}


def train(frame, seed=0):
    """LightGBM on the anomaly label. The last 10% of origins (in time) are the
    early-stopping set, so the number of trees is chosen on unseen dates."""
    frame = frame.dropna(subset=["anom_target"])
    cut = frame["origin"].quantile(0.9)
    fit, val = frame[frame["origin"] < cut], frame[frame["origin"] >= cut]
    booster = lgb.train(
        {**PARAMS, "seed": seed},
        lgb.Dataset(fit[FEATURES], fit["anom_target"]),
        MAX_ROUNDS,
        valid_sets=[lgb.Dataset(val[FEATURES], val["anom_target"])],
        callbacks=[lgb.early_stopping(EARLY_STOP, verbose=False)],
    )
    return booster


def predict(booster, frame):
    return frame["clim_target"].to_numpy() + booster.predict(frame[FEATURES], num_iteration=booster.best_iteration)


def make_folds(last_obs, n_folds=6, months=12, horizon=HORIZON_HOURS):
    """(start, end) of each test fold. Test origins stop `horizon` hours before
    the last observation, so every scored forecast has all 14 days observed."""
    end = pd.Timestamp(last_obs) - pd.Timedelta(hours=horizon)
    start = end - pd.DateOffset(months=months)
    edges = pd.date_range(start, end, periods=n_folds + 1)
    return list(zip(edges[:-1], edges[1:]))


def walk_forward(hourly, folds, horizon=HORIZON_HOURS):
    """Score the model and the baselines on every fold. Returns one row per
    (origin, hour ahead) with the actual value and every method's forecast."""
    scored = []
    for k, (start, end) in enumerate(folds, 1):
        clim = Climatology(hourly[TARGET], before=start)
        state = origin_state(hourly, clim)
        train_origins = valid_origins(state, end=start - pd.Timedelta(hours=horizon))
        test_origins = valid_origins(state, start=start, end=end)

        train_frame = build_frame(hourly, state, clim, train_origins, horizon, sample_frac=TRAIN_SAMPLE, seed=k)
        booster = train(train_frame, seed=k)

        test = build_frame(hourly, state, clim, test_origins, horizon).dropna(subset=["actual"])
        test = add_baselines(test, hourly)
        test["pred_model"] = predict(booster, test)
        test["fold"] = k
        scored.append(test)
        logger.info(f"  fold {k}: {start:%Y-%m-%d} -> {end:%Y-%m-%d}, {len(test_origins)} origins, "
                    f"{booster.best_iteration} trees")
    return pd.concat(scored, ignore_index=True)


def by_horizon_day(scored):
    """MAE per horizon day (1-14) for every method."""
    day = (scored["horizon_h"] - 1) // 24 + 1
    out = {name: (scored["actual"] - scored[f"pred_{m}"]).abs().groupby(day).mean() for m, name in METHODS.items()}
    return pd.DataFrame(out).rename_axis("horizon_day")


def summary(scored):
    """One row per method: MAE, RMSE, bias over all scored hours."""
    rows = []
    for m, name in METHODS.items():
        err = scored["actual"] - scored[f"pred_{m}"]
        rows.append({"method": name, "MAE": err.abs().mean(), "RMSE": np.sqrt((err ** 2).mean()),
                     "bias (actual - forecast)": err.mean()})
    return pd.DataFrame(rows)


def by_month(scored, hourly, base_end="2025-01-01"):
    """Per calendar month of the test: the model's bias (actual - forecast, so
    positive = forecast too low), how far the month ran above the normal the
    model was given, and rain and cloud against the same month's 2019-2024
    average. This is the context for when the model misses: 2026 is an El Niño
    year, and its dry season shows up here as missing rain and cloud."""
    s = scored.assign(month=scored["timestamp"].dt.to_period("M"),
                      err=scored["actual"] - scored["pred_model"],
                      warm=scored["actual"] - scored["pred_climatology"])
    g = s.groupby("month")
    out = pd.DataFrame({"bias": g["err"].mean(), "share_too_low": (s["err"] > 0).groupby(s["month"]).mean(),
                        "temp_vs_normal": g["warm"].mean()})

    wx = hourly[["precipitation", "cloud_cover"]].resample("MS").agg({"precipitation": "sum", "cloud_cover": "mean"})
    wx.index = wx.index.to_period("M")
    base = wx[wx.index < pd.Period(base_end, "M")]
    normal = base.groupby(base.index.month).mean()
    wx = wx.loc[wx.index.isin(out.index)]
    month_normal = normal.reindex(wx.index.month)
    out["rain_pct_of_normal"] = (wx["precipitation"].to_numpy() / month_normal["precipitation"].to_numpy()) * 100
    out["cloud_vs_normal"] = wx["cloud_cover"].to_numpy() - month_normal["cloud_cover"].to_numpy()
    return out.rename_axis("month")


def extremes_bias(scored):
    """Bias (actual - forecast) of the daily maximum and minimum, over forecast
    days with all 24 hours scored. A model that hedges toward normal under-
    forecasts the afternoon peak."""
    s = scored.assign(date=scored["timestamp"].dt.date)
    d = s.groupby(["origin", "date"]).agg(a_max=("actual", "max"), p_max=("pred_model", "max"),
                                          a_min=("actual", "min"), p_min=("pred_model", "min"), n=("actual", "size"))
    d = d[d["n"] == 24]
    return pd.Series({"Tmax bias": (d["a_max"] - d["p_max"]).mean(), "Tmin bias": (d["a_min"] - d["p_min"]).mean()})


def residual_band(scored, lower=0.1, upper=0.9):
    """10th and 90th percentile of the model's backtest error per horizon day."""
    day = (scored["horizon_h"] - 1) // 24 + 1
    err = scored["actual"] - scored["pred_model"]
    return err.groupby(day).quantile([lower, upper]).unstack().set_axis(["lo", "hi"], axis=1)


def live_forecast(hourly, band, horizon=HORIZON_HOURS):
    """Final model on all data, 14-day forecast from the last observed hour.
    Returns (forecast frame, booster)."""
    last = hourly[TARGET].last_valid_index()
    clim = Climatology(hourly[TARGET])
    state = origin_state(hourly, clim)
    train_origins = valid_origins(state, end=last - pd.Timedelta(hours=24))
    booster = train(build_frame(hourly, state, clim, train_origins, horizon, sample_frac=TRAIN_SAMPLE, seed=99), seed=99)

    fc = build_frame(hourly, state, clim, [last], horizon)
    fc["forecast"] = predict(booster, fc)
    day = (fc["horizon_h"] - 1) // 24 + 1
    fc["lo"] = fc["forecast"] + day.map(band["lo"]).to_numpy()
    fc["hi"] = fc["forecast"] + day.map(band["hi"]).to_numpy()
    return fc[["origin", "horizon_h", "timestamp", "forecast", "lo", "hi", "clim_target"]], booster


def importance(booster, top_n=12):
    """Share of total gain per feature."""
    gain = pd.Series(booster.feature_importance("gain"), index=booster.feature_name())
    return (gain / gain.sum()).sort_values(ascending=False).head(top_n)
