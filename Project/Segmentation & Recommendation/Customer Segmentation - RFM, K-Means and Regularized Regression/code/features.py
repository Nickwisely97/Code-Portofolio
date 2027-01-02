"""
features.py
One row per customer on a snapshot date: what the shop knew about them that
morning, and what they spent in the three months after it.

Why a snapshot date: segments and forecasts are only useful if they are
built from the past and checked against the future. Every feature here uses
invoices before the snapshot; the outcome (`next_spend`) uses only the three
months after it. Nothing from the future leaks into the features.

Features, all over the 12 months before the snapshot unless noted:
  recency        days since the last purchase                          (R)
  frequency      number of separate invoices                           (F)
  monetary       spend in GBP, net of returns                          (M)
  n_products     number of different products bought
  tenure         days since the first purchase in the whole history
  active_months  months (of 12) with at least one purchase
  spend_m1..m12  spend in each of the 12 months before the snapshot
                 (m1 = the month just before), log scale
  return_rate    share of the gross spend that was sent back
  avg_price      average unit price paid
  uk             1 if the customer is in the United Kingdom

Recency, frequency and monetary value are the classic RFM description of a
customer [README S3][S4]. The monthly spend columns are deliberately
overlapping with them: spend_m1..m12 add up to roughly the monetary value.
That overlap is what the regularized regressions in spend_model.py have to
sort out.

Who is included: every customer with at least one purchase in the 12 months
before the snapshot. Customers who last bought earlier are not in the table,
since the shop would no longer count them as active.
"""

import numpy as np
import pandas as pd

LOOKBACK_MONTHS = 12
HORIZON_MONTHS = 3


def customer_features(tx, snapshot, lookback=LOOKBACK_MONTHS, horizon=HORIZON_MONTHS):
    snap = pd.Timestamp(snapshot)
    start = snap - pd.DateOffset(months=lookback)
    past = tx[tx["InvoiceDate"] < snap]
    window = past[past["InvoiceDate"] >= start]
    sales, returns = window[~window["is_return"]], window[window["is_return"]]

    g = sales.groupby("CustomerID")
    f = pd.DataFrame({
        "recency": (snap - g["InvoiceDate"].max()).dt.days,
        "frequency": g["Invoice"].nunique(),
        "gross": g["value"].sum(),
        "n_products": g["StockCode"].nunique(),
        "avg_price": g["Price"].mean(),
        "uk": (g["Country"].first() == "United Kingdom").astype(int),
    })
    f["returned"] = (-returns.groupby("CustomerID")["value"].sum()).reindex(f.index).fillna(0.0)
    f["monetary"] = (f["gross"] - f["returned"]).clip(lower=0)
    f["return_rate"] = (f["returned"] / f["gross"]).clip(0, 1)
    f["tenure"] = (snap - past[~past["is_return"]].groupby("CustomerID")["InvoiceDate"].min()).dt.days.reindex(f.index)

    month = ((snap.year - sales["InvoiceDate"].dt.year) * 12 + snap.month - sales["InvoiceDate"].dt.month).clip(1, lookback)
    monthly = (sales.assign(month=month).pivot_table(index="CustomerID", columns="month", values="value", aggfunc="sum")
               .reindex(index=f.index, columns=range(1, lookback + 1)).fillna(0.0).clip(lower=0))
    for m in range(1, lookback + 1):
        f[f"spend_m{m}"] = np.log1p(monthly[m])
    f["active_months"] = (monthly > 0).sum(axis=1)
    f["last_quarter"] = monthly[[1, 2, 3]].sum(axis=1)

    end = snap + pd.DateOffset(months=horizon)
    future = tx[(tx["InvoiceDate"] >= snap) & (tx["InvoiceDate"] < end)]
    f["next_spend"] = future.groupby("CustomerID")["value"].sum().reindex(f.index).fillna(0.0).clip(lower=0)
    f["bought_again"] = f["next_spend"] > 0
    f["snapshot"] = snap
    return f


def quarterly_snapshots(tx, first="2010-12-01", lookback=LOOKBACK_MONTHS, horizon=HORIZON_MONTHS):
    """Snapshots every 3 months from `first`, as long as a full lookback and a full horizon fit in the data."""
    lo, hi = tx["InvoiceDate"].min(), tx["InvoiceDate"].max()
    out, s = [], pd.Timestamp(first)
    while s + pd.DateOffset(months=horizon) <= hi:
        if s - pd.DateOffset(months=lookback) >= lo.normalize().replace(day=1):
            out.append(s)
        s += pd.DateOffset(months=3)
    return out
