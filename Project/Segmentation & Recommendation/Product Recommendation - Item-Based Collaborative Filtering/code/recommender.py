"""
recommender.py
Five ways to pick ten products for each customer, and a test of each against
what the customer actually bought next.

The question a shop asks: which ten products should a customer see when they
come back (in an e-mail, on the home page, in a sales call)? There are two
different goals, and a method can be good at one and bad at the other:
  - any item   : did the customer buy at least one of the ten? Re-orders count.
                 Many of this shop's customers are wholesalers [README S1] who
                 re-order the same lines, so this rewards remembering.
  - new items  : did the customer buy at least one of the ten that they had
                 never bought before? This is what a recommendation adds: a
                 reminder list cannot do it.

The methods, from simplest to most involved:
  - Popular       : the products bought by the most customers in the last 12
                    months; the same list for everyone. A baseline that
                    personalized methods often fail to beat by much [S4]
  - Trending      : the same, over the last 30 days only
  - Buy again     : the customer's own products, most re-ordered first
  - Item-item CF  : products bought by the same customers as the ones this
                    customer bought ("customers who bought this also bought")
                    [S2][S3]
  - Buy again + CF: five of the customer's own products, then five new ones
                    from CF; one list of ten that serves both goals, so its
                    new-item score counts only the five CF slots

Why item-item collaborative filtering [S2]: it needs nothing but the purchase
history, it explains itself (each recommendation comes from a product the
customer bought), and the item-to-item table can be computed in advance,
which is why it scales to large catalogues [S3]. Two products are similar
when the same customers buy them: cosine similarity between their columns in
the customer x product matrix (1 = bought, 0 = not). A customer's score for
a product is the sum of its similarities to everything they bought.

Why purchase / no purchase and not quantities: quantities are dominated by
wholesalers ordering hundreds of units; whether a customer buys a product at
all is the signal that carries across customers.

Why the test is out of time: every method sees only the 12 months before a
snapshot date and is scored on the 3 months after it, on customers who
bought in both periods. Three snapshots (1 Mar, 1 Jun, 1 Sep 2011) show
whether the ranking of methods holds across seasons.
"""

import numpy as np
import pandas as pd
import scipy.sparse as sp

K = 10
METHODS = ["Popular", "Trending", "Buy again", "Item-item CF", "Buy again + CF"]
SNAPSHOTS = ["2011-03-01", "2011-06-01", "2011-09-01"]


def split(tx, snapshot, lookback=12, horizon=3):
    """Purchases (no returns) in the 12 months before the snapshot and the 3 months after."""
    snap = pd.Timestamp(snapshot)
    buys = tx[~tx["is_return"]]
    train = buys[(buys["InvoiceDate"] >= snap - pd.DateOffset(months=lookback)) & (buys["InvoiceDate"] < snap)]
    test = buys[(buys["InvoiceDate"] >= snap) & (buys["InvoiceDate"] < snap + pd.DateOffset(months=horizon))]
    return train, test


class Model:
    """Everything the five methods need, computed once from the training period."""

    def __init__(self, train, snapshot, trend_days=30):
        snap = pd.Timestamp(snapshot)
        self.items = np.array(sorted(train["StockCode"].unique()))
        self.customers = np.array(sorted(train["CustomerID"].unique()))
        self.item_idx = pd.Series(np.arange(len(self.items)), index=self.items)
        self.cust_idx = pd.Series(np.arange(len(self.customers)), index=self.customers)
        pairs = train[["CustomerID", "StockCode"]].drop_duplicates()
        self.R = sp.csr_matrix((np.ones(len(pairs)), (self.cust_idx[pairs["CustomerID"]].values,
                                                      self.item_idx[pairs["StockCode"]].values)),
                               shape=(len(self.customers), len(self.items)))
        buyers = np.asarray(self.R.sum(axis=0)).ravel()
        norm = self.R @ sp.diags(1 / np.sqrt(np.maximum(buyers, 1)))
        self.S = (norm.T @ norm).tocsr()
        self.S.setdiag(0)
        self.S.eliminate_zeros()
        self.popular = buyers
        recent = train[train["InvoiceDate"] >= snap - pd.Timedelta(days=trend_days)]
        self.trending = (recent.groupby("StockCode")["CustomerID"].nunique()
                         .reindex(self.items).fillna(0).values)
        orders = train.groupby(["CustomerID", "StockCode"])["Invoice"].nunique()
        self.reorders = sp.csr_matrix((orders.values, (self.cust_idx[orders.index.get_level_values(0)].values,
                                                       self.item_idx[orders.index.get_level_values(1)].values)),
                                      shape=self.R.shape)
        desc = train.groupby("StockCode")["Description"].agg(lambda s: s.mode().iloc[0] if len(s.mode()) else "")
        self.description = desc.reindex(self.items).fillna("").str.strip().values

    def scores(self, method, rows, exclude_owned):
        """Score matrix (len(rows) x items); higher = recommend first. Owned items get -inf if excluded."""
        owned = self.R[rows]
        n = len(self.items)
        if method == "Popular":
            s = np.tile(self.popular + 1e-6 * self.trending, (len(rows), 1)).astype(float)
        elif method == "Trending":
            s = np.tile(self.trending + 1e-6 * self.popular, (len(rows), 1)).astype(float)
        elif method == "Buy again":
            # number of orders that included the product; a customer with fewer than k products is topped
            # up with the most popular ones (their score stays below 1, under every owned product)
            s = self.reorders[rows].toarray() + 1e-3 * self.popular / self.popular.max()
        elif method == "Item-item CF":
            s = (owned @ self.S).toarray() + 1e-9 * self.popular
        else:
            raise ValueError(method)
        if exclude_owned:
            s[owned.toarray() > 0] = -np.inf
        return s

    def top_k(self, method, rows, exclude_owned, k=K):
        if method == "Buy again + CF":
            # one list serves both goals: the same ten products are scored on any item and on new items
            again = self.top_k("Buy again", rows, False, k // 2)
            cf = self.top_k("Item-item CF", rows, True, k)
            out = np.empty((len(rows), k), dtype=int)
            owned = self.R[rows]
            for i in range(len(rows)):
                a = [j for j in again[i] if owned[i, j] > 0][: k // 2]
                out[i] = (a + [j for j in cf[i] if j not in a])[:k]
            return out
        s = self.scores(method, rows, exclude_owned)
        top = np.argpartition(-s, k, axis=1)[:, :k]
        order = np.argsort(-np.take_along_axis(s, top, axis=1), axis=1)
        return np.take_along_axis(top, order, axis=1)


def evaluate(tx, snapshot, k=K):
    """
    One row per (method, goal): hit rate, precision and catalogue coverage at k, plus
    the per-customer hits for the breakdown by history size.
    """
    train, test = split(tx, snapshot)
    m = Model(train, snapshot)
    known = set(m.items)
    fut = test[test["StockCode"].isin(known)].groupby("CustomerID")["StockCode"].apply(set)
    cust = np.array(sorted(set(fut.index) & set(m.customers)))
    rows = m.cust_idx[cust].values
    n_orders = train.groupby("CustomerID")["Invoice"].nunique().reindex(cust).values
    owned_sets = [set(m.items[m.R[r].indices]) for r in rows]
    results, per_cust = [], []
    for goal, exclude in (("Any item", False), ("New items", True)):
        truth = [fut[c] - (o if exclude else set()) for c, o in zip(cust, owned_sets)]
        has = np.array([len(t) > 0 for t in truth])
        for method in METHODS:
            if method == "Buy again" and exclude:
                continue
            top = m.top_k(method, rows[has], exclude, k)
            hits = np.array([len(set(m.items[t]) & tr) for t, tr in zip(top, np.array(truth, dtype=object)[has])])
            results.append({"snapshot": snapshot, "goal": goal, "method": method, "customers": int(has.sum()),
                            "hit_rate": float((hits > 0).mean()), "precision": float(hits.mean() / k),
                            "coverage": len(np.unique(top)) / len(m.items)})
            per_cust.append(pd.DataFrame({"snapshot": snapshot, "goal": goal, "method": method,
                                          "CustomerID": cust[has], "orders": n_orders[has], "hits": hits}))
    info = {"snapshot": snapshot, "train_customers": len(m.customers), "items": len(m.items),
            "test_customers": len(cust), "matrix_filled": m.R.nnz / np.prod(m.R.shape),
            "median_products_per_customer": float(np.median(np.diff(m.R.indptr)))}
    return pd.DataFrame(results), pd.concat(per_cust, ignore_index=True), info, m


def hit_by_history(per_cust, bins=(0, 1, 4, 10, np.inf), labels=("1 order", "2-4 orders", "5-10 orders",
                                                                    "More than 10")):
    """Hit rate per method by the number of orders a customer placed in the training year."""
    d = per_cust.assign(history=pd.cut(per_cust["orders"], bins=bins, labels=labels))
    out = d.groupby(["goal", "method", "history"], observed=True).agg(
        customers=("hits", "size"), hit_rate=("hits", lambda h: (h > 0).mean())).reset_index()
    return out


def hit_by_k(m, tx, snapshot, ks=(1, 3, 5, 10, 20), methods=("Popular", "Buy again", "Item-item CF")):
    """Any-item hit rate as the list grows, for the single-source methods (the 5 + 5 mix is defined for ten)."""
    _, test = split(tx, snapshot)
    fut = test[test["StockCode"].isin(set(m.items))].groupby("CustomerID")["StockCode"].apply(set)
    cust = np.array(sorted(set(fut.index) & set(m.customers)))
    rows = m.cust_idx[cust].values
    truth = [fut[c] for c in cust]
    out = []
    for method in methods:
        top = m.top_k(method, rows, False, max(ks))
        for k in ks:
            hits = np.array([len(set(m.items[t[:k]]) & tr) > 0 for t, tr in zip(top, truth)])
            out.append({"method": method, "k": k, "hit_rate": hits.mean()})
    return pd.DataFrame(out)


def bought_together(m, min_buyers=50, n=10, seed_items=None):
    """
    For a few popular products, the product most often bought by the same customers.
    Shows what CF learns, in words a buyer understands.
    """
    buyers = m.popular
    if seed_items is None:
        order = np.argsort(-buyers)
        seed_items = []
        for i in order:
            if len(seed_items) == n:
                break
            seed_items.append(i)
    rows = []
    for i in seed_items:
        col = m.S[i].toarray().ravel()
        col[buyers < min_buyers] = 0
        j = int(np.argmax(col))
        both = int(m.R[:, i].multiply(m.R[:, j]).sum())
        rows.append({"product": m.description[i].title(), "bought_by": int(buyers[i]),
                     "most_bought_with": m.description[j].title(), "similarity": float(col[j]),
                     "share_of_buyers_who_bought_both": both / buyers[i]})
    return pd.DataFrame(rows)
