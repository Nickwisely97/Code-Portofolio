"""
spend_model.py
How much will each customer spend in the next three months? Simple rules
against linear regression, with and without regularization.

Why a walk-forward test: a forecast is only worth something on customers
and months it has not seen. Customer tables are built every three months
(1 Dec 2010, 1 Mar, 1 Jun, 1 Sep 2011). The model for the June test is
fitted on the December and March tables; the one for the September test on
December, March and June. Each test table's outcome lies entirely after
every training outcome.

Why the target is on a log scale: next-quarter spend runs from GBP 0 (half
the customers do not come back) to over GBP 100,000. A straight regression on
pounds would be dominated by a handful of wholesalers. The models predict
log(1 + spend); results are also reported in pounds.

What "better" means here, in business terms:
  - top-20% capture : give the marketing budget to the 20% of customers
                      ranked highest; what share of next quarter's revenue
                      do they bring? (the key number)
  - rank correlation: does the ranking of all customers match reality
                      (Spearman)?
  - error           : root mean squared error on the log scale
The simple rules need no model at all:
  - last quarter    : next quarter looks like the last three months
  - last 12 months  : rank by the past year's spend (a quarter of it is the
                      forecast)

Why regularization [README S8][S9][S10]: the 21 features overlap heavily.
The 12 monthly spends add up to the yearly spend, and orders, products and
active months all measure how engaged a customer is. Plain least squares
(OLS) spreads weight over such overlapping columns unstably, which costs
accuracy when there are few customers to learn from. Ridge shrinks all
weights towards zero; Lasso also sets some to exactly zero, which keeps a
short list of features; Elastic Net mixes the two. The strength of each is
chosen by 5-fold cross-validation on the training customers only.

Two questions follow from that:
  - small shop     : with thousands of customers all four fit alike. The
                     small-sample study refits each model on random samples
                     of 50 to 1,000 training customers and scores it on the
                     full September test, 20 times per size.
  - short scorecard: as the Lasso penalty grows, features drop out. The
                     path shows how few numbers are needed before accuracy
                     suffers.
"""

import warnings

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import ElasticNetCV, Lasso, LassoCV, LinearRegression, RidgeCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore", category=ConvergenceWarning)

MONTHS = [f"spend_m{m}" for m in range(1, 13)]
FEATURES = (MONTHS + ["active_months", "return_rate", "uk"]
            + [f"log_{c}" for c in ("recency", "frequency", "monetary", "n_products", "tenure", "avg_price")])
FEATURE_LABELS = {**{f"spend_m{m}": f"Spend {m} month{'s' if m > 1 else ''} ago" for m in range(1, 13)},
                  "spend_m1": "Spend last month", "active_months": "Months with a purchase",
                  "return_rate": "Share returned", "uk": "UK customer", "log_recency": "Days since last purchase",
                  "log_frequency": "Orders", "log_monetary": "Spend over 12 months", "log_n_products": "Different products",
                  "log_tenure": "Days as a customer", "log_avg_price": "Average unit price"}
ALPHAS = np.logspace(-3, 3, 40)


def prepare(feats):
    f = feats.copy()
    for c in ("recency", "frequency", "monetary", "n_products", "tenure", "avg_price"):
        f[f"log_{c}"] = np.log1p(f[c])
    f["y"] = np.log1p(f["next_spend"])
    return f


def _models():
    return {
        "OLS": LinearRegression(),
        "Ridge": RidgeCV(alphas=ALPHAS),
        "Lasso": LassoCV(cv=5, alphas=40, random_state=0),
        "Elastic Net": ElasticNetCV(cv=5, l1_ratio=[0.2, 0.5, 0.8], alphas=40, random_state=0),
    }


def top_share(spend, score, share=0.2):
    """Share of total `spend` earned by the top `share` of customers ranked by `score`."""
    order = np.argsort(-np.asarray(score), kind="stable")
    k = int(round(len(order) * share))
    return np.asarray(spend)[order[:k]].sum() / np.asarray(spend).sum()


def _score(name, test, pred_log, rules):
    y, gbp = test["y"].values, test["next_spend"].values
    return {"test_snapshot": test["snapshot"].iloc[0].date(), "method": name, "kind": rules,
            "top20_capture": top_share(gbp, pred_log), "spearman": spearmanr(y, pred_log)[0],
            "rmse_log": float(np.sqrt(np.mean((y - pred_log) ** 2))),
            "mae_gbp": float(np.mean(np.abs(gbp - np.expm1(pred_log))))}


def walk_forward(tables, n_test=2):
    """Score simple rules and the four regressions on the last `n_test` snapshots. Returns (scores, lasso coefs)."""
    snaps = sorted(tables)
    rows, coefs = [], []
    for test_snap in snaps[-n_test:]:
        train = pd.concat([tables[s] for s in snaps if s < test_snap])
        test = tables[test_snap]
        rows.append(_score("Last quarter", test, np.log1p(test["last_quarter"]).values, "rule"))
        rows.append(_score("Last 12 months", test, np.log1p(test["monetary"] / 4).values, "rule"))
        for name, m in _models().items():
            pipe = make_pipeline(StandardScaler(), m).fit(train[FEATURES], train["y"])
            rows.append(_score(name, test, pipe.predict(test[FEATURES]), "model"))
            if name == "Lasso":
                coefs.append(pd.Series(pipe[-1].coef_, index=FEATURES, name=str(test_snap.date())))
    return pd.DataFrame(rows), pd.concat(coefs, axis=1)


def small_sample(tables, sizes=(50, 100, 200, 500, 1000), reps=20, seed=0):
    """Error of OLS, Ridge and Lasso fitted on random samples of training customers, scored on the last snapshot."""
    snaps = sorted(tables)
    train = pd.concat([tables[s] for s in snaps[:-1]])
    test = tables[snaps[-1]]
    rng = np.random.default_rng(seed)
    rows = []
    for n in list(sizes) + [len(train)]:
        for rep in range(reps if n < len(train) else 1):
            sample = train.iloc[rng.choice(len(train), n, replace=False)] if n < len(train) else train
            for name in ("OLS", "Ridge", "Lasso"):
                m = {"OLS": LinearRegression(), "Ridge": RidgeCV(alphas=ALPHAS),
                     "Lasso": LassoCV(cv=5, alphas=30, random_state=0)}[name]
                pred = make_pipeline(StandardScaler(), m).fit(sample[FEATURES], sample["y"]).predict(test[FEATURES])
                rows.append({"train_customers": n, "rep": rep, "method": name,
                             "rmse_log": float(np.sqrt(np.mean((test["y"].values - pred) ** 2))),
                             "top20_capture": top_share(test["next_spend"].values, pred)})
    return pd.DataFrame(rows)


def lasso_path(tables, alphas=(0.8, 0.5, 0.3, 0.2, 0.1, 0.05, 0.02, 0.01, 0.005)):
    """Features kept and accuracy on the last snapshot as the Lasso penalty shrinks."""
    snaps = sorted(tables)
    train = pd.concat([tables[s] for s in snaps[:-1]])
    test = tables[snaps[-1]]
    sc = StandardScaler().fit(train[FEATURES])
    rows = []
    for a in alphas:
        m = Lasso(alpha=a).fit(sc.transform(train[FEATURES]), train["y"])
        pred = m.predict(sc.transform(test[FEATURES]))
        kept = [FEATURES[i] for i in np.flatnonzero(m.coef_)]
        rows.append({"alpha": a, "n_features": len(kept), "rmse_log": float(np.sqrt(np.mean((test["y"].values - pred) ** 2))),
                     "top20_capture": top_share(test["next_spend"].values, pred),
                     "spearman": spearmanr(test["y"].values, pred)[0], "features": ", ".join(kept)})
    return pd.DataFrame(rows)
