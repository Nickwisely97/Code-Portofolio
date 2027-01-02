"""
plotting.py
Every figure of the product recommendation study, in the portfolio's shared
chart style (Project/Executive_Report_Template/chart_style.py).

Why each method keeps one color and one marker everywhere: the same five
methods appear in every chart. The colors are the portfolio palette in its
fixed order; the first four were checked in OKLab (closest pair 15 apart for
normal vision, at least 8.9 under simulated color blindness), the fifth is a
neutral grey for the mix. Markers and direct labels carry the method too, so
no chart relies on color alone.

Why bar charts show one goal per panel: "any item" and "new items" are
different questions with different ceilings; sharing an axis would invite
comparing them.
"""

import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "Executive_Report_Template"))
import chart_style as cs  # noqa: E402

from recommender import METHODS  # noqa: E402

cs.use()
ORDER = ["Item-item CF", "Buy again", "Popular", "Trending", "Buy again + CF"]
METHOD_COLOR = dict(zip(ORDER, cs.CYCLE[:5]))
METHOD_MARKER = dict(zip(ORDER, ["o", "s", "^", "v", "D"]))
PCT = matplotlib.ticker.PercentFormatter(1.0, decimals=0)


def _save(fig, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return path


def plot_method_scores(scores, snapshot, path):
    """Hit rate at 10 per method on one snapshot: any item (left) and new items (right)."""
    s = scores[scores["snapshot"].astype(str) == snapshot]
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))
    for ax, goal, title in [(axes[0], "Any item", "Bought at least one of the ten"),
                            (axes[1], "New items", "Bought at least one of the ten they had never bought")]:
        g = s[s["goal"] == goal].set_index("method").reindex([m for m in METHODS if m in set(s[s["goal"] == goal]["method"])])
        g = g.iloc[::-1]
        best = g["hit_rate"].idxmax()
        colors = cs.highlight(g.index, best)
        ax.barh(g.index, g["hit_rate"], color=colors, height=0.6)
        for i, v in enumerate(g["hit_rate"]):
            ax.text(v + 0.01, i, f"{v:.0%}", va="center", fontsize=9, color=cs.INK,
                    fontweight="bold" if g.index[i] == best else "normal")
        ax.set_xlim(0, 1)
        ax.xaxis.set_major_formatter(PCT)
        ax.set_title(title, loc="left", fontsize=11)
        ax.grid(axis="y", visible=False)
    return _save(fig, path)


def plot_quarters(scores, path):
    """Hit rate at 10 per method on each test quarter, both goals."""
    snaps = sorted(scores["snapshot"].astype(str).unique())
    x = np.arange(len(snaps))
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8), sharey=True)
    for ax, goal in zip(axes, ["Any item", "New items"]):
        g = scores[scores["goal"] == goal]
        for m in ORDER:
            r = g[g["method"] == m].set_index(g[g["method"] == m]["snapshot"].astype(str)).reindex(snaps)
            if r["hit_rate"].isna().all():
                continue
            ax.plot(x, r["hit_rate"], marker=METHOD_MARKER[m], color=METHOD_COLOR[m], lw=2, ms=7, label=m)
            if goal == "Any item":
                ax.text(x[-1] + 0.08, r["hit_rate"].iloc[-1], m, va="center", fontsize=8, color=cs.INK)
        ax.set_xticks(x, [f"From {s[:7]}" for s in snaps])
        ax.set_xlim(-0.2, len(snaps) - 1 + 0.9)
        ax.yaxis.set_major_formatter(PCT)
        ax.set_title(goal, loc="left", fontsize=11)
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Hit rate, list of ten")
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=5, frameon=False, fontsize=9, bbox_to_anchor=(0.5, -0.05))
    fig.subplots_adjust(bottom=0.2)
    return _save(fig, path)


def plot_by_history(by_history, path):
    """New-item hit rate by how many orders the customer placed in the training year."""
    g = by_history[by_history["goal"] == "New items"]
    hist = list(dict.fromkeys(g["history"]))
    x = np.arange(len(hist))
    fig, ax = plt.subplots(figsize=(8, 3.8))
    for m in ["Item-item CF", "Popular", "Trending"]:
        r = g[g["method"] == m].set_index("history").reindex(hist)
        ax.plot(x, r["hit_rate"], marker=METHOD_MARKER[m], color=METHOD_COLOR[m], lw=2, ms=7, label=m)
    n = g[g["method"] == "Item-item CF"].set_index("history").reindex(hist)["customers"]
    ax.set_xticks(x, [f"{h}\n({int(c):,} customers)" for h, c in zip(hist, n)])
    ax.set_xlim(-0.3, len(hist) - 0.7)
    ax.set_ylim(0, None)
    ax.yaxis.set_major_formatter(PCT)
    ax.set_ylabel("Hit rate, new items")
    ax.set_xlabel("Orders in the 12 months before 1 Sep 2011")
    ax.grid(axis="x", visible=False)
    ax.legend(frameon=False, loc="lower left")
    return _save(fig, path)


def plot_by_k(by_k, path):
    """Any-item hit rate as the list grows."""
    fig, ax = plt.subplots(figsize=(8, 3.8))
    for m in ["Buy again", "Item-item CF", "Popular"]:
        r = by_k[by_k["method"] == m]
        ax.plot(r["k"], r["hit_rate"], marker=METHOD_MARKER[m], color=METHOD_COLOR[m], lw=2, ms=7, label=m)
        ax.text(r["k"].iloc[-1] + 0.5, r["hit_rate"].iloc[-1], m, va="center", fontsize=9, color=cs.INK)
    ks = sorted(by_k["k"].unique())
    ax.set_xticks(ks)
    ax.set_xlim(0, max(ks) + 5)
    ax.set_ylim(0, 1)
    ax.yaxis.set_major_formatter(PCT)
    ax.set_xlabel("Products in the list")
    ax.set_ylabel("Hit rate, any item")
    ax.grid(axis="x", visible=False)
    return _save(fig, path)
