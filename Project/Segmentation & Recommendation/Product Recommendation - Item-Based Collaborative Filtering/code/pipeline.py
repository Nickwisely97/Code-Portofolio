"""
pipeline.py
Runs the whole test in order and saves every result table to result/, so the
notebook, the charts and the deck all read the same numbers.

  1. load and clean the transactions                  (data_loader)
  2. for each snapshot (1 Mar, 1 Jun, 1 Sep 2011): learn from the 12 months
     before, recommend ten products per customer, score on the 3 months after
                                                      (recommender)
  3. on the last snapshot: hit rate by customer history, by list length,
     and the products most often bought together

Why the breakdowns use 1 Sep 2011 only: it is the last snapshot with three
full months after it, and the one the deck reports. The three-snapshot table
shows that the ranking of methods is the same in every quarter.
"""

import os

import pandas as pd

import data_loader
import recommender as rec

MAIN_SNAPSHOT = "2011-09-01"
RESULT_FILES = {
    "cleaning": "cleaning_log.csv", "data_info": "data_info.csv", "scores": "recommendation_scores.csv",
    "by_history": "hit_rate_by_history.csv", "by_k": "hit_rate_by_list_length.csv",
    "together": "bought_together.csv",
}


def run_all(data_dir, result_dir):
    tx, cleaning = data_loader.load_transactions(data_dir)
    scores, infos = [], []
    for snap in rec.SNAPSHOTS:
        res, per_cust, info, model = rec.evaluate(tx, snap)
        scores.append(res)
        infos.append(info)
        if snap == MAIN_SNAPSHOT:
            by_history = rec.hit_by_history(per_cust)
            by_k = rec.hit_by_k(model, tx, snap)
            together = rec.bought_together(model)
    out = {"cleaning": cleaning, "data_info": pd.DataFrame(infos), "scores": pd.concat(scores, ignore_index=True),
           "by_history": by_history, "by_k": by_k, "together": together}
    os.makedirs(result_dir, exist_ok=True)
    for key, f in RESULT_FILES.items():
        out[key].to_csv(os.path.join(result_dir, f), index=False)
    return out


def load_all(result_dir):
    return {key: pd.read_csv(os.path.join(result_dir, f)) for key, f in RESULT_FILES.items()}
