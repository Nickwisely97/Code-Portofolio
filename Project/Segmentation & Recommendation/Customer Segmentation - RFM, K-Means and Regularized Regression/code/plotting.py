"""
plotting.py
Every figure of the customer segmentation study, in the portfolio's shared
chart style (Project/Executive_Report_Template/chart_style.py).

Why each segment keeps one color and one marker everywhere: the four segments
are followed from the map to the value chart to the movement table. The
colors are the first four of the portfolio palette; checked in OKLab, the
closest pair stays 15 apart for normal vision and at least 8.9 apart under
simulated protanopia, deuteranopia and tritanopia. Markers and direct labels
carry the segment as well, so no chart relies on color alone.

Why there is no second y-axis: measures on different scales (error and
revenue capture, say) get their own panel.
"""

import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "Executive_Report_Template"))
import chart_style as cs  # noqa: E402

from segmentation import SEGMENT_ORDER  # noqa: E402
from spend_model import FEATURE_LABELS  # noqa: E402

cs.use()
SEG_COLOR = dict(zip(SEGMENT_ORDER, cs.CYCLE[:4]))
SEG_MARKER = dict(zip(SEGMENT_ORDER, ["o", "s", "^", "D"]))
METHOD_COLOR = {"OLS": cs.MUTED, "Ridge": cs.ACCENT, "Lasso": cs.INK}


def _save(fig, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return path


def plot_customer_map(segments, loadings, path, sample=2500, seed=0):
    """Every customer on the two PCA axes, colored by segment, with the segment name at its centre."""
    d = segments.sample(min(sample, len(segments)), random_state=seed)
    fig, ax = plt.subplots(figsize=(9, 5.6))
    for name in SEGMENT_ORDER:
        g = d[d["segment"] == name]
        ax.scatter(g["map_x"], g["map_y"], s=10, alpha=0.45, color=SEG_COLOR[name], marker=SEG_MARKER[name],
                   linewidths=0, label=name)
    for name in SEGMENT_ORDER:
        g = segments[segments["segment"] == name]
        ax.annotate(name, (g["map_x"].median(), g["map_y"].median()), ha="center", va="center", fontsize=11,
                    fontweight="bold", color=cs.INK,
                    bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=SEG_COLOR[name], lw=1.2))
    e1, e2 = loadings["explained"].iloc[0], loadings["explained"].iloc[1]
    ax.set_xlabel(f"Axis 1: buys more, more often, more products, more recently  →   ({e1:.0%} of the spread)")
    ax.set_ylabel(f"Axis 2: customer for longer  →   ({e2:.0%})")
    ax.set_xlim(*np.quantile(segments["map_x"], [0.002, 0.998]) + np.array([-0.3, 0.3]))
    ax.set_ylim(*np.quantile(segments["map_y"], [0.005, 0.998]) + np.array([-0.3, 0.3]))
    ax.set_xticks([])
    ax.set_yticks([])
    ax.grid(False)
    ax.legend(loc="lower left", frameon=False, markerscale=2, ncol=4, bbox_to_anchor=(0, -0.2))
    return _save(fig, path)


def plot_segment_value(profile, path):
    """Left: share of customers vs share of next-quarter revenue. Right: share who bought again."""
    p = profile.set_index("segment").reindex(SEGMENT_ORDER)
    y = np.arange(len(p))[::-1]
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8), gridspec_kw={"width_ratios": [1.6, 1]})
    ax = axes[0]
    ax.barh(y + 0.19, p["share_of_customers"], height=0.36, color=cs.MUTED, label="Share of customers")
    ax.barh(y - 0.19, p["share_of_next_revenue"], height=0.36, color=[SEG_COLOR[s] for s in p.index],
            label="Share of revenue, next 3 months")
    for yi, a, b in zip(y, p["share_of_customers"], p["share_of_next_revenue"]):
        ax.text(a + 0.01, yi + 0.19, f"{a:.0%}", va="center", fontsize=9, color=cs.INK)
        ax.text(b + 0.01, yi - 0.19, f"{b:.0%}", va="center", fontsize=9, color=cs.INK, fontweight="bold")
    ax.set_yticks(y, p.index)
    ax.set_xlim(0, 0.8)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_title("Grey: share of customers.  Colour: share of revenue, next 3 months", loc="left", fontsize=11)
    ax.grid(axis="y", visible=False)
    ax = axes[1]
    ax.barh(y, p["bought_again"], height=0.5, color=[SEG_COLOR[s] for s in p.index])
    for yi, v in zip(y, p["bought_again"]):
        ax.text(v + 0.01, yi, f"{v:.0%}", va="center", fontsize=9, color=cs.INK)
    ax.set_yticks(y, [""] * len(y))
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_title("Bought again within 3 months", loc="left")
    ax.grid(axis="y", visible=False)
    return _save(fig, path)


def plot_segment_moves(moves, path):
    """Where the customers of each segment stood three months later."""
    m = moves.set_index("segment")
    fig, ax = plt.subplots(figsize=(8.5, 3.6))
    im = ax.imshow(m.values, cmap="Greens", vmin=0, vmax=1, aspect="auto")
    for i in range(m.shape[0]):
        for j in range(m.shape[1]):
            v = m.values[i, j]
            ax.text(j, i, f"{v:.0%}", ha="center", va="center", fontsize=10, color="white" if v > 0.55 else cs.INK)
    ax.set_xticks(range(m.shape[1]), m.columns)
    ax.set_yticks(range(m.shape[0]), m.index)
    ax.set_xlabel("Segment three months later (1 Dec 2011)")
    ax.set_ylabel("Segment on 1 Sep 2011")
    ax.xaxis.set_label_position("top")
    ax.xaxis.tick_top()
    ax.grid(False)
    return _save(fig, path)


def plot_choose_k(choose, chosen, path):
    """Silhouette and stability per number of segments; the chosen k highlighted."""
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.3))
    for ax, col, title in zip(axes, ["silhouette", "stability", "smallest_segment"],
                              ["Silhouette (higher = better separated)", "Same segments on a new random start",
                               "Smallest segment, share of customers"]):
        colors = [cs.ACCENT if k == chosen else cs.MUTED for k in choose["k"]]
        ax.bar(choose["k"], choose[col], color=colors, width=0.6)
        ax.set_title(title, loc="left", fontsize=11)
        ax.set_xticks(choose["k"])
        ax.set_xlabel("Number of segments")
        ax.grid(axis="x", visible=False)
    axes[1].set_ylim(0, 1.05)
    axes[2].yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    return _save(fig, path)


def plot_forecast_scores(scores, path):
    """Top-20% revenue capture and rank correlation per method, both test quarters."""
    order = ["Last quarter", "Last 12 months", "OLS", "Ridge", "Lasso", "Elastic Net"]
    tests = sorted(scores["test_snapshot"].astype(str).unique())
    y = np.arange(len(order))[::-1]
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8), sharey=True)
    looks = [dict(marker="o", color=cs.ACCENT, mfc=cs.ACCENT), dict(marker="s", color=cs.INK, mfc="white")]
    for col, ax, title in [("top20_capture", axes[0], "Revenue brought by the top 20% ranked"),
                           ("spearman", axes[1], "Rank correlation with actual spend")]:
        for t, dy, look in zip(tests, (0.13, -0.13), looks):
            g = scores[scores["test_snapshot"].astype(str) == t].set_index("method").reindex(order)
            ax.plot(g[col], y + dy, ls="none", ms=7, label=f"Test from {t}", **look)
        ax.set_title(title, loc="left", fontsize=11)
        ax.grid(axis="y", visible=False)
        ax.axhspan(3.5, 5.5, color=cs.GRID, alpha=0.45, zorder=0)
    axes[0].xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    axes[0].set_yticks(y, order)
    axes[0].text(0.01, 0.98, "simple rules", transform=axes[0].transAxes, va="top", fontsize=9, color=cs.INK)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=2, frameon=False, fontsize=9, bbox_to_anchor=(0.5, -0.04))
    fig.subplots_adjust(bottom=0.2)
    return _save(fig, path)


def plot_small_shop(small, path):
    """Error by number of training customers: OLS vs Ridge vs Lasso (mean of the random samples, with 10-90% band)."""
    g = small.groupby(["train_customers", "method"])["rmse_log"]
    mean, lo, hi = g.mean().unstack(), g.quantile(0.1).unstack(), g.quantile(0.9).unstack()
    x = mean.index.values
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for name, marker in (("OLS", "o"), ("Ridge", "s"), ("Lasso", "^")):
        color = cs.BAD if name == "OLS" else METHOD_COLOR[name]
        ax.fill_between(x, lo[name], hi[name], color=color, alpha=0.12, lw=0)
        ax.plot(x, mean[name], marker=marker, color=color, lw=2, ms=6, label=name)
    ax.set_xscale("log")
    ax.set_xticks(x, [f"{int(v):,}" for v in x])
    ax.minorticks_off()
    ax.set_xlabel("Customers the model learns from")
    ax.set_ylabel("Forecast error (RMSE of log spend)")
    ax.legend(frameon=False)
    ax.grid(axis="x", visible=False)
    return _save(fig, path)


def plot_scorecard(path_table, coefs, path):
    """Left: accuracy as Lasso keeps fewer features. Right: Lasso weight on each month's spend."""
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    p = path_table.sort_values("n_features")
    ax = axes[0]
    ax.plot(p["n_features"], p["top20_capture"], marker="o", color=cs.ACCENT, lw=2)
    keep = {p["n_features"].iloc[0], p["n_features"].iloc[1], p["n_features"].iloc[-1]}
    for n, v in zip(p["n_features"], p["top20_capture"]):
        if n not in keep:
            continue
        ax.text(n, v + 0.002, f"{v:.1%}", ha="center", va="bottom", fontsize=8, color=cs.INK)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=1))
    ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    ax.set_xlabel("Features the Lasso keeps")
    ax.set_title("Revenue brought by the top 20% ranked", loc="left", fontsize=11)
    ax.margins(y=0.3)
    ax.grid(axis="x", visible=False)
    ax = axes[1]
    c = coefs.set_index("feature").iloc[:, -1]
    months = [f"spend_m{m}" for m in range(1, 13)]
    ax.bar(range(1, 13), c.reindex(months).values, color=[cs.ACCENT if m <= 3 else cs.MUTED for m in range(1, 13)],
           width=0.65)
    ax.set_xticks(range(1, 13))
    ax.set_xlabel("Months before the snapshot")
    ax.set_title("Lasso weight on each month's spend", loc="left", fontsize=11)
    ax.axhline(0, color=cs.INK, lw=0.8)
    ax.grid(axis="x", visible=False)
    return _save(fig, path)


def labels(features):
    return [FEATURE_LABELS.get(f, f) for f in features]
