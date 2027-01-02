"""
pipeline.py
Runs the whole analysis in order and saves every result table to result/,
so the notebook, the charts and the deck all read the same numbers.

  1. load and clean the transactions                        (data_loader)
  2. customer tables on quarterly snapshots                 (features)
  3. segments on 1 Sep 2011, checked on Sep-Nov 2011        (segmentation)
  4. where each segment stood three months later
  5. next-quarter spend: rules vs regressions, small shop,
     Lasso scorecard                                        (spend_model)

Why 1 Sep 2011 for the segments: it is the last snapshot with three full
months of data after it (the data end on 9 Dec 2011), so the segments can be
checked against what their customers actually did.
"""

import os

import pandas as pd

import data_loader
import features
import segmentation
import spend_model

SEGMENT_SNAPSHOT = "2011-09-01"
RESULT_FILES = {
    "cleaning": "cleaning_log.csv", "choose_k": "choose_k.csv", "segments": "customer_segments.csv",
    "profile": "segment_profile.csv", "loadings": "map_axes.csv", "moves": "segment_moves.csv",
    "scores": "spend_forecast_scores.csv", "coefs": "lasso_coefficients.csv", "small_sample": "small_shop_study.csv",
    "lasso_path": "lasso_scorecard_path.csv",
}


def run_all(data_dir, result_dir, k=4, reps=20):
    tx, cleaning = data_loader.load_transactions(data_dir)
    snaps = features.quarterly_snapshots(tx)
    tables = {s: spend_model.prepare(features.customer_features(tx, s)) for s in snaps}

    seg_snap = pd.Timestamp(SEGMENT_SNAPSHOT)
    seg, model = segmentation.fit(tables[seg_snap], k=k)
    later = features.customer_features(tx, seg_snap + pd.DateOffset(months=3))
    moves = segmentation.segment_moves(seg, segmentation.assign(later, model))

    scores, coefs = spend_model.walk_forward(tables)
    out = {
        "cleaning": cleaning,
        "choose_k": segmentation.choose_k(tables[seg_snap]),
        "segments": seg.reset_index()[["CustomerID", "segment", "map_x", "map_y"] + segmentation.SEG_FEATURES
                                      + ["next_spend", "bought_again"]],
        "profile": segmentation.profile(seg).reset_index(),
        "loadings": model["loadings"].assign(explained=list(model["explained"][:2]) + [None] * 3).reset_index(
            names="feature"),
        "moves": moves.reset_index(),
        "scores": scores,
        "coefs": coefs.reset_index(names="feature"),
        "small_sample": spend_model.small_sample(tables, reps=reps),
        "lasso_path": spend_model.lasso_path(tables),
    }
    out["loadings"].loc[2:, "explained"] = None
    os.makedirs(result_dir, exist_ok=True)
    for key, f in RESULT_FILES.items():
        out[key].to_csv(os.path.join(result_dir, f), index=False)
    return out


def load_all(result_dir):
    return {key: pd.read_csv(os.path.join(result_dir, f)) for key, f in RESULT_FILES.items()}
