"""
pipeline.py
Run the whole forecast for every city: walk-forward backtest, live forecast,
and the result tables. The notebook calls the same functions step by step;
this module also runs from the command line:

    python code/pipeline.py                     # all 5 cities, cached data
    python code/pipeline.py --cities Jakarta --refresh

Why the results are written to CSV: the deck, the README and the notebook
all read the same files, so a number quoted anywhere can be traced back to
one table in result/.
"""

import argparse
import logging
import os

import pandas as pd

from data_fetcher import STATIONS, load_all
from model import (by_horizon_day, by_month, extremes_bias, importance, live_forecast, make_folds, residual_band,
                   summary, walk_forward)
from preprocessing import TARGET, to_hourly

RESULT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "result")
logger = logging.getLogger(__name__)


def run_city(name, data, n_folds=6, months=12):
    """Backtest and live forecast for one city. Returns a dict of tables."""
    hourly = to_hourly(data["history"])
    last = hourly[TARGET].last_valid_index()
    folds = make_folds(last, n_folds=n_folds, months=months)
    logger.info(f"[{name}] walk-forward over {folds[0][0]:%Y-%m-%d} -> {folds[-1][1]:%Y-%m-%d}")

    scored = walk_forward(hourly, folds)
    band = residual_band(scored)
    forecast, booster = live_forecast(hourly, band)

    return {
        "hourly": hourly, "last_obs": last, "folds": folds, "scored": scored,
        "by_day": by_horizon_day(scored), "summary": summary(scored), "band": band,
        "by_month": by_month(scored, hourly), "extremes": extremes_bias(scored),
        "forecast": forecast, "importance": importance(booster), "bmkg": data["bmkg"],
    }


def save_tables(results, result_dir=RESULT_DIR):
    """Write the tables every other output reads. Returns (summary, by_day) for all cities."""
    os.makedirs(result_dir, exist_ok=True)
    all_summary, all_by_day = [], []
    for name, r in results.items():
        city_dir = os.path.join(result_dir, "city_detail_result", name.lower())
        os.makedirs(city_dir, exist_ok=True)
        r["forecast"].to_csv(os.path.join(city_dir, "forecast_next14d.csv"), index=False)
        cols = ["fold", "origin", "horizon_h", "timestamp", "actual",
                "pred_model", "pred_persistence", "pred_clim_anomaly", "pred_climatology"]
        r["scored"][cols].round(3).to_csv(os.path.join(city_dir, "backtest_predictions.csv.gz"), index=False)
        all_summary.append(r["summary"].assign(city=name))
        all_by_day.append(r["by_day"].reset_index().assign(city=name))
    summary_df = pd.concat(all_summary, ignore_index=True)[["city", "method", "MAE", "RMSE", "bias (actual - forecast)"]]
    by_day_df = pd.concat(all_by_day, ignore_index=True)
    summary_df.round(3).to_csv(os.path.join(result_dir, "summary_metrics.csv"), index=False)
    by_day_df.round(3).to_csv(os.path.join(result_dir, "mae_by_horizon_day.csv"), index=False)
    monthly_table(results).round(3).to_csv(os.path.join(result_dir, "error_by_month.csv"), index=False)
    return summary_df, by_day_df


def monthly_table(results):
    """by_month() of every city in one long table (city, month, ...)."""
    return pd.concat([r["by_month"].reset_index().assign(city=name) for name, r in results.items()], ignore_index=True)


def run(cities=None, refresh=False):
    cities = cities or list(STATIONS)
    data = load_all(cities, force_refresh=refresh)
    results = {name: run_city(name, data[name]) for name in cities}
    return results, save_tables(results)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s", datefmt="%H:%M:%S")
    parser = argparse.ArgumentParser(description="14-day hourly temperature forecast, 5 Indonesian cities")
    parser.add_argument("--cities", nargs="+", default=None, choices=list(STATIONS))
    parser.add_argument("--refresh", action="store_true", help="re-download history from Open-Meteo")
    args = parser.parse_args()
    _, (summary_df, _) = run(args.cities, args.refresh)
    print(summary_df.round(3).to_string(index=False))
