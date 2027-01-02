"""
segmentation.py
Customer segments from five numbers per customer, a two-axis customer map,
and a check of the segments against what customers did next.

Why these five numbers: recency, frequency and monetary value are the RFM
description that direct marketing has used for decades [README S3][S4], and
the one a previous study of this very retailer used [S2]. The number of
different products and the tenure (how long someone has been a customer) are
added because they separate a new customer from a lapsed one with the same
RFM. All five are on a log scale (spend and counts are heavily skewed: the
median customer spent GBP 620, the largest GBP 265,000) and standardized, so
no single number dominates the distances.

Why PCA: five correlated numbers are hard to picture. PCA [S5] turns them
into uncorrelated axes, ordered by how much of the spread they carry. Here
the first two carry about 80%, and they read plainly: axis 1 is how much and
how often a customer buys, axis 2 is how long they have been a customer.
That gives a map on which every customer and every segment can be shown.
K-Means runs on all five standardized numbers, not on the two axes, so the
map is a picture of the segments, not their cause.

Why K-Means, and why 4 segments: K-Means [S6] groups customers around 4
centres so that customers are as close as possible to their own centre. The
silhouette score [S7] is low for every k (at most about 0.37): customers form
a continuum, not separate islands. So k is chosen for use, within what the
data supports:
  - k = 2 or 3 scores best, but merges new customers with regular ones,
    who need different treatment;
  - k = 4 keeps them apart, every segment holds more than 5% of customers,
    and it is stable: different random starts give the same segments
    (adjusted Rand index [S11]);
  - larger k splits segments into near-copies.
`choose_k` puts these numbers side by side so the choice can be checked.

Why segments are named from their centres: K-Means numbers its segments in
arbitrary order. `name_segments` names them from their profile (highest
spend: best customers; shortest tenure: newcomers; longest since the last
purchase: lapsed; the rest: regulars), so the names stay right when the
data or the random start change.

Why the check against the next quarter: a segmentation is only useful if
the segments behave differently afterwards. `profile` reports, per segment,
who bought again in the three months after the snapshot and how much of the
revenue they brought. None of that was used to build the segments.
"""

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

SEG_FEATURES = ["recency", "frequency", "monetary", "n_products", "tenure"]
SEG_LABELS = {"recency": "Days since last purchase", "frequency": "Orders", "monetary": "Spend (GBP)",
              "n_products": "Different products", "tenure": "Days as a customer"}
SEGMENT_ORDER = ["Best customers", "Regulars", "Newcomers", "Lapsed"]


def _matrix(feats):
    return np.log1p(feats[SEG_FEATURES].astype(float))


def choose_k(feats, ks=range(2, 9), seed=0, n_starts=10):
    """Silhouette, spread explained, smallest segment and stability across random starts, per k."""
    z = StandardScaler().fit_transform(_matrix(feats))
    rows = []
    total = ((z - z.mean(0)) ** 2).sum()
    for k in ks:
        ref = KMeans(k, n_init=20, random_state=seed).fit(z)
        other = [KMeans(k, n_init=1, random_state=seed + 1 + i).fit(z).labels_ for i in range(n_starts)]
        rows.append({"k": k, "silhouette": silhouette_score(z, ref.labels_, sample_size=3000, random_state=seed),
                     "spread_explained": 1 - ref.inertia_ / total,
                     "smallest_segment": np.bincount(ref.labels_).min() / len(z),
                     "stability": np.mean([adjusted_rand_score(ref.labels_, o) for o in other])})
    return pd.DataFrame(rows)


def fit(feats, k=4, seed=0):
    """Returns (segments, model) where segments has one row per customer with its segment and map position."""
    x = _matrix(feats)
    scaler = StandardScaler().fit(x)
    z = scaler.transform(x)
    pca = PCA().fit(z)
    km = KMeans(k, n_init=20, random_state=seed).fit(z)
    coords = pca.transform(z)[:, :2]
    signs = np.array([np.sign(np.corrcoef(coords[:, 0], x["monetary"])[0, 1]),   # axis 1 points to higher spend
                      np.sign(np.corrcoef(coords[:, 1], x["tenure"])[0, 1])])    # axis 2 points to longer tenure
    coords = coords * signs
    seg = feats.copy()
    seg["cluster"] = km.labels_
    seg["map_x"], seg["map_y"] = coords[:, 0], coords[:, 1]
    names = name_segments(seg)
    seg["segment"] = seg["cluster"].map(names)
    loadings = pd.DataFrame(pca.components_[:2].T * signs, index=SEG_FEATURES, columns=["axis 1", "axis 2"])
    model = {"scaler": scaler, "pca": pca, "kmeans": km, "names": names, "loadings": loadings, "signs": signs,
             "explained": pca.explained_variance_ratio_}
    return seg, model


def assign(feats, model):
    """Place customers from another snapshot into the segments of a fitted model (same centres, same names)."""
    z = model["scaler"].transform(_matrix(feats))
    seg = feats.copy()
    seg["cluster"] = model["kmeans"].predict(z)
    seg["segment"] = seg["cluster"].map(model["names"])
    coords = model["pca"].transform(z)[:, :2] * model["signs"]
    seg["map_x"], seg["map_y"] = coords[:, 0], coords[:, 1]
    return seg


def name_segments(seg):
    """Map cluster number -> name from the median profile of each cluster (for k = 4; otherwise 'Segment n')."""
    med = seg.groupby("cluster")[SEG_FEATURES].median()
    if len(med) != 4:
        return {c: f"Segment {i + 1}" for i, c in enumerate(med.sort_values("monetary", ascending=False).index)}
    names = {}
    best = med["monetary"].idxmax()
    names[best] = "Best customers"
    rest = med.drop(best)
    new = rest["tenure"].idxmin()
    names[new] = "Newcomers"
    rest = rest.drop(new)
    lapsed = rest["recency"].idxmax()
    names[lapsed] = "Lapsed"
    names[rest.drop(lapsed).index[0]] = "Regulars"
    return names


def profile(seg):
    """Per segment: size, typical customer (medians) and what happened in the next three months."""
    g = seg.groupby("segment")
    out = pd.DataFrame({
        "customers": g.size(),
        "share_of_customers": g.size() / len(seg),
        "recency_days": g["recency"].median(),
        "orders": g["frequency"].median(),
        "spend_gbp": g["monetary"].median(),
        "products": g["n_products"].median(),
        "tenure_days": g["tenure"].median(),
        "share_of_past_revenue": g["monetary"].sum() / seg["monetary"].sum(),
        "bought_again": g["bought_again"].mean(),
        "next_spend_mean": g["next_spend"].mean(),
        "share_of_next_revenue": g["next_spend"].sum() / seg["next_spend"].sum(),
    })
    return out.reindex([s for s in SEGMENT_ORDER if s in out.index] + [s for s in out.index if s not in SEGMENT_ORDER])


def segment_moves(seg_then, seg_now):
    """Share of each earlier segment found in each later segment (or no longer active)."""
    m = seg_then[["segment"]].join(seg_now[["segment"]], rsuffix="_now", how="left")
    m["segment_now"] = m["segment_now"].fillna("Not active")
    t = pd.crosstab(m["segment"], m["segment_now"], normalize="index")
    cols = [c for c in SEGMENT_ORDER + ["Not active"] if c in t.columns]
    return t.reindex(index=[s for s in SEGMENT_ORDER if s in t.index], columns=cols)
