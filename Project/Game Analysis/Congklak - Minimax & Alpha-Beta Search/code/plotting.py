"""
plotting.py
Every figure of the Congklak analysis, in the portfolio's shared chart style
(Project/Executive_Report_Template/chart_style.py).

Why the two rule sets keep the same look in every chart: the project's main
question is whether the rules change which strategy is best. Traditional
relay sowing is always the accent color with a filled circle, Kalah always
ink with an open square, so the two can be followed from chart to chart, in
greyscale too.

Why there is no second y-axis: the opening study compares two rule sets
whose values sit on very different scales. They get one panel each instead
of two axes on one panel, which would invite reading one scale off the other.
"""

import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "Executive_Report_Template"))
import chart_style as cs  # noqa: E402

from engine import KALAH, RELAY, RULES  # noqa: E402

cs.use()
LOOK = {RELAY: dict(color=cs.ACCENT, marker="o", mfc=cs.ACCENT), KALAH: dict(color=cs.INK, marker="s", mfc="white")}


def _save(fig, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return path


def plot_strength(strength, path):
    """Score share with its 95% interval, per strategy, both rule sets; ordered by the relay result."""
    order = strength[strength["rules"] == RELAY].sort_values("score_share")["strategy"].tolist()
    y = np.arange(len(order))
    fig, ax = plt.subplots(figsize=(9, 4.8))
    ax.axvline(0.5, color=cs.GRID, lw=1.2, zorder=0)
    for k, (rules, dy) in enumerate([(RELAY, 0.17), (KALAH, -0.17)]):
        g = strength[strength["rules"] == rules].set_index("strategy").loc[order]
        ax.errorbar(g["score_share"], y + dy, xerr=[g["score_share"] - g["ci_low"], g["ci_high"] - g["score_share"]],
                    ls="none", capsize=3, lw=1.4, ms=7, label=RULES[rules], **LOOK[rules])
    ax.set_yticks(y, order)
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_xlabel("Share of points against all other strategies (win = 1, draw = ½), 95% interval")
    ax.legend(loc="lower right", frameon=False)
    ax.grid(axis="y", visible=False)
    return _save(fig, path)


def plot_win_matrix(matrices, order, path):
    """Score share of the row strategy against the column strategy, one panel per rule set."""
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.6))
    for ax, (rules, m) in zip(axes, matrices.items()):
        m = m.reindex(index=order, columns=order)
        im = ax.imshow(m.values, cmap=cs.CMAP_DIV, vmin=0, vmax=1)
        for i in range(len(order)):
            for j in range(len(order)):
                v = m.values[i, j]
                if not np.isnan(v):
                    ax.text(j, i, f"{v:.0%}", ha="center", va="center", fontsize=9,
                            color="white" if abs(v - 0.5) > 0.35 else cs.INK)
        ax.set_xticks(range(len(order)), order, rotation=40, ha="right")
        ax.set_yticks(range(len(order)), order)
        ax.set_title(RULES[rules], loc="left")
        ax.grid(False)
    axes[0].set_ylabel("Strategy")
    fig.colorbar(im, ax=axes, shrink=0.8, label="Row strategy's share of points vs column", format="{x:.0%}")
    return _save(fig, path)


def plot_first_move(first, path):
    """First player's share of decisive games, with 95% intervals."""
    settings = list(dict.fromkeys(first["setting"]))
    x = np.arange(len(settings))
    fig, ax = plt.subplots(figsize=(9, 4.4))
    ax.axhline(0.5, color=cs.INK, lw=0.8, ls="--")
    ax.text(0.5, 0.48, "no advantage", fontsize=9, color=cs.INK, ha="center", va="top")
    for rules, dx in [(RELAY, -0.15), (KALAH, 0.15)]:
        g = first[first["rules"] == rules].set_index("setting").loc[settings]
        ax.errorbar(x + dx, g["first_player_wins"], yerr=[g["first_player_wins"] - g["ci_low"],
                                                         g["ci_high"] - g["first_player_wins"]],
                    ls="none", capsize=3, lw=1.4, ms=8, label=RULES[rules], **LOOK[rules])
        for xi, v in zip(x + dx, g["first_player_wins"]):
            ax.text(xi + 0.06, v, f"{v:.0%}", fontsize=9, va="center", color=cs.INK)
    ax.set_xticks(x, [st.replace(" vs ", "\nvs ") for st in settings])
    ax.set_xlim(-0.5, len(settings) - 0.5)
    ax.set_ylim(0, 1.08)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_ylabel("First player's share of decisive games")
    ax.legend(loc="lower left", frameon=False)
    ax.grid(axis="x", visible=False)
    return _save(fig, path)


def plot_openings(openings, path):
    """Search value of each first move for the first player, one panel per rule set (own scales)."""
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2))
    for ax, rules in zip(axes, (RELAY, KALAH)):
        g = openings[openings["rules"] == rules].sort_values("hole")
        best = g["value_for_first_player"].max()
        colors = [cs.ACCENT if v == best else cs.MUTED for v in g["value_for_first_player"]]
        ax.axhline(0, color=cs.INK, lw=0.8)
        ax.bar(g["hole"], g["value_for_first_player"], color=colors, width=0.6)
        for h, v, ex in zip(g["hole"], g["value_for_first_player"], g["extra_turn"]):
            ax.text(h, v + (0.02 if v >= 0 else -0.02) * (abs(g["value_for_first_player"]).max() or 1),
                    f"{v:+.1f}", ha="center", va="bottom" if v >= 0 else "top", fontsize=9, color=cs.INK)
        ax.set_xticks(g["hole"])
        ax.set_xlabel("First move: hole (1 = farthest from the store)")
        ax.set_title(RULES[rules], loc="left")
        ax.grid(axis="x", visible=False)
        ax.margins(y=0.15)
    axes[0].set_ylabel("Search value for the first player\n(store difference, depth 8)")
    return _save(fig, path)
