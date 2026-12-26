"""
preprocessing.py
Climatology, anomalies and the direct multi-horizon training frame.

Why the model predicts anomalies, not temperatures: an earlier version fed
LightGBM raw temperatures. Its error on day 1 was as large as on day 14, and
it lost to "tomorrow looks like today" in 4 of 5 cities. Trees cannot
extrapolate, so when a warm spell lifted temperatures above most of the
training data, the model kept predicting the old level. Here the forecast is
split into two parts:

    temperature(t) = climatology(t) + anomaly(t)

  climatology(t): the normal temperature for that hour of the day and day of
                  the year, fitted only on data before the forecast origin.
  anomaly(t)    : how far today runs above or below normal. This is what the
                  model learns. A warm spell is "anomaly +1 °C" whatever the
                  season, so the model has seen it many times.

The model then learns how fast today's anomaly fades over the 14 days, which
is the part of weather that is actually predictable from a single city's
history.

Leak rules (forecast origin T0, target T0 + h):
  - origin features use only hours <= T0;
  - target features (hour, day of year, climatology) are known in advance;
  - climatology is fitted on data before the first test origin of each fold.
"""

import numpy as np
import pandas as pd

TARGET = "temperature"
HORIZON_HOURS = 336            # 14 days
ANOM_LAGS = [1, 3, 6, 12, 24]
ANOM_WINDOWS = {"24h": 24, "72h": 72, "7d": 168, "30d": 720}
N_HARMONICS = 2


# ─── Hourly series ────────────────────────────────────────────────────────────
def to_hourly(history):
    """Regular hourly index; short gaps (<= 3 h) interpolated, longer gaps left NaN."""
    df = history.set_index("timestamp").sort_index()
    df = df[~df.index.duplicated()].asfreq("1h")
    return df.interpolate(method="time", limit=3, limit_area="inside")


# ─── Climatology ──────────────────────────────────────────────────────────────
def _season_basis(ts):
    doy = 2 * np.pi * ts.dayofyear.to_numpy() / 365.25
    cols = [np.ones(len(ts))]
    for k in range(1, N_HARMONICS + 1):
        cols += [np.sin(k * doy), np.cos(k * doy)]
    return np.column_stack(cols)


class Climatology:
    """Normal temperature per hour of day x day of year.

    For each of the 24 hours, a smooth seasonal curve (2 harmonics of the
    day of year) is fitted by least squares. That is 24 x 5 = 120 numbers in
    total: smooth enough that a single odd year does not bend it, flexible
    enough to follow the wet and dry season and the daily cycle."""

    def __init__(self, series, before=None):
        s = series.dropna()
        if before is not None:
            s = s[s.index < pd.Timestamp(before)]
        self.fitted_until = s.index.max()
        self.coef = {}
        for h in range(24):
            sh = s[s.index.hour == h]
            self.coef[h], *_ = np.linalg.lstsq(_season_basis(sh.index), sh.to_numpy(), rcond=None)

    def __call__(self, ts):
        ts = pd.DatetimeIndex(ts)
        basis = _season_basis(ts)
        coef = np.vstack([self.coef[h] for h in ts.hour])
        return (basis * coef).sum(axis=1)


# ─── Origin state ─────────────────────────────────────────────────────────────
def origin_state(hourly, clim):
    """Everything known at each hour T0, computed from hours <= T0 only."""
    anom = hourly[TARGET] - clim(hourly.index)
    st = pd.DataFrame(index=hourly.index)
    st["anom_now"] = anom
    for lag in ANOM_LAGS:
        st[f"anom_lag_{lag}h"] = anom.shift(lag)
    for name, w in ANOM_WINDOWS.items():
        st[f"anom_mean_{name}"] = anom.rolling(w, min_periods=w // 2).mean()
    st["anom_std_7d"] = anom.rolling(168, min_periods=84).std()
    st["temp_now"] = hourly[TARGET]
    st["temp_change_24h"] = hourly[TARGET].diff(24)
    st["humidity_now"] = hourly["humidity"]
    st["humidity_mean_24h"] = hourly["humidity"].rolling(24, min_periods=12).mean()
    st["wind_now"] = hourly["wind_speed"]
    st["rain_sum_24h"] = hourly["precipitation"].rolling(24, min_periods=12).sum()
    st["rain_sum_7d"] = hourly["precipitation"].rolling(168, min_periods=84).sum()
    st["cloud_mean_24h"] = hourly["cloud_cover"].rolling(24, min_periods=12).mean()
    st["origin_hour"] = hourly.index.hour
    return st


def valid_origins(state, start=None, end=None, stride_hours=23):
    """Origins with a complete state, spaced `stride_hours` apart. A 23-hour
    stride walks the origin through every hour of the day, so the backtest
    covers forecasts issued in the morning, afternoon and night."""
    ok = state.dropna().index
    if start is not None:
        ok = ok[ok >= pd.Timestamp(start)]
    if end is not None:
        ok = ok[ok <= pd.Timestamp(end)]
    return ok[::stride_hours]


# ─── Direct multi-horizon frame ───────────────────────────────────────────────
def build_frame(hourly, state, clim, origins, horizon=HORIZON_HOURS, sample_frac=None, seed=0):
    """One row per (origin, hour ahead): origin state, target-side features and
    the label (anomaly at the target; NaN if not observed yet).

    sample_frac keeps a random share of rows, used for training: neighbouring
    hours of one origin carry almost the same information, so a 30% sample
    trains as well as the full frame in a fraction of the time."""
    origins = pd.DatetimeIndex(origins)
    if len(origins) == 0:
        return pd.DataFrame()
    h = np.arange(1, horizon + 1)
    frame = pd.DataFrame({
        "origin": np.repeat(origins.values, len(h)),
        "horizon_h": np.tile(h, len(origins)),
    })
    if sample_frac is not None:
        frame = frame.sample(frac=sample_frac, random_state=seed).sort_values(["origin", "horizon_h"])
    frame["timestamp"] = frame["origin"] + pd.to_timedelta(frame["horizon_h"], unit="h")
    frame = frame.join(state, on="origin")

    ts = pd.DatetimeIndex(frame["timestamp"])
    doy = 2 * np.pi * ts.dayofyear / 365.25
    hr = 2 * np.pi * ts.hour / 24
    frame["target_hour_sin"], frame["target_hour_cos"] = np.sin(hr), np.cos(hr)
    frame["target_doy_sin"], frame["target_doy_cos"] = np.sin(doy), np.cos(doy)
    frame["clim_target"] = clim(ts)
    frame["clim_origin"] = clim(frame["origin"])

    # Same hour of day, on the last observed days: carries today's daily shape
    # (a cloudy afternoon, a warm night) into the forecast. Always <= T0.
    anom = hourly[TARGET] - clim(hourly.index)
    back = np.ceil(frame["horizon_h"].to_numpy() / 24).astype(int) * 24
    same_hour = [anom.reindex(ts - pd.to_timedelta(back + 24 * k, unit="h")).to_numpy() for k in range(3)]
    frame["anom_same_hour_last"] = same_hour[0]
    frame["anom_same_hour_3d"] = np.nanmean(np.vstack(same_hour), axis=0)

    actual = hourly[TARGET].reindex(ts).to_numpy()
    frame["actual"] = actual
    frame["anom_target"] = actual - frame["clim_target"].to_numpy()
    return frame.reset_index(drop=True)


FEATURES = (
    ["horizon_h", "target_hour_sin", "target_hour_cos", "target_doy_sin", "target_doy_cos",
     "clim_target", "clim_origin", "origin_hour"]
    + ["anom_now", "anom_same_hour_last", "anom_same_hour_3d"] + [f"anom_lag_{l}h" for l in ANOM_LAGS]
    + [f"anom_mean_{n}" for n in ANOM_WINDOWS] + ["anom_std_7d"]
    + ["temp_now", "temp_change_24h", "humidity_now", "humidity_mean_24h", "wind_now",
       "rain_sum_24h", "rain_sum_7d", "cloud_mean_24h"]
)


# ─── Baselines ────────────────────────────────────────────────────────────────
def add_baselines(frame, hourly):
    """Three simple forecasts every model has to beat.

    persistence     : the same hour on the last observed day, repeated
                      ("tomorrow looks like today").
    climatology     : the normal temperature for that hour and date.
    clim_anomaly    : climatology plus the last 7 days' average anomaly
                      ("normal, shifted by the current warm or cool spell")."""
    days_back = np.ceil(frame["horizon_h"] / 24).astype(int) * 24
    src = frame["timestamp"] - pd.to_timedelta(days_back, unit="h")
    frame["pred_persistence"] = hourly[TARGET].reindex(pd.DatetimeIndex(src)).to_numpy()
    frame["pred_climatology"] = frame["clim_target"]
    frame["pred_clim_anomaly"] = frame["clim_target"] + frame["anom_mean_7d"]
    return frame
