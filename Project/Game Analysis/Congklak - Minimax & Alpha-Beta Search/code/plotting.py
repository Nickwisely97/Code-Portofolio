"""
plotting.py
Every figure of the Congklak analysis, in the portfolio's shared chart style
(Project/Executive_Report_Template/chart_style.py).

Why the two rule sets keep the same look in every chart: the project's main
question is whether the rules change which strategy is best. Relay sowing
is always the accent color with a filled circle, one lap always ink with an
open square, so the two can be followed from chart to chart, in
greyscale too.

Why there is no second y-axis: the opening study compares two rule sets
whose values sit on very different scales, and the move-quality chart shows
two measures (agreement and seeds lost). Each gets its own panel instead of
two axes on one panel, which would invite reading one scale off the other.

Why the benchmark is drawn apart: Minimax-6 is a yardstick, not one of the
strategies a player chooses between. In the head-to-head matrix it sits in
the first row and column, labelled as the benchmark.
"""

import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "Executive_Report_Template"))
import chart_style as cs  # noqa: E402

from engine import ONE_LAP, RELAY, RULES  # noqa: E402

cs.use()
LOOK = {RELAY: dict(color=cs.ACCENT, marker="o", mfc=cs.ACCENT), ONE_LAP: dict(color=cs.INK, marker="s", mfc="white")}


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
    for k, (rules, dy) in enumerate([(RELAY, 0.17), (ONE_LAP, -0.17)]):
        g = strength[strength["rules"] == rules].set_index("strategy").loc[order]
        ax.errorbar(g["score_share"], y + dy, xerr=[g["score_share"] - g["ci_low"], g["ci_high"] - g["score_share"]],
                    ls="none", capsize=3, lw=1.4, ms=7, label=RULES[rules], **LOOK[rules])
    ax.set_yticks(y, order)
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_xlabel("Share of points against the other simple rules (win = 1, draw = ½), 95% interval")
    ax.legend(loc="lower right", frameon=False)
    ax.grid(axis="y", visible=False)
    return _save(fig, path)


def plot_win_matrix(matrices, order, path, labels=None):
    """Score share of the row strategy against the column strategy, one panel per rule set."""
    labels = labels or order
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.8))
    for ax, (rules, m) in zip(axes, matrices.items()):
        m = m.reindex(index=order, columns=order)
        im = ax.imshow(m.values, cmap=cs.CMAP_DIV, vmin=0, vmax=1)
        for i in range(len(order)):
            for j in range(len(order)):
                v = m.values[i, j]
                if not np.isnan(v):
                    ax.text(j, i, f"{v:.0%}", ha="center", va="center", fontsize=9,
                            color="white" if abs(v - 0.5) > 0.35 else cs.INK)
        ax.set_xticks(range(len(order)), labels, rotation=40, ha="right")
        ax.set_yticks(range(len(order)), labels if ax is axes[0] else [""] * len(order))
        ax.set_title(RULES[rules], loc="left")
        ax.grid(False)
    axes[0].set_ylabel("Strategy")
    fig.colorbar(im, ax=axes, shrink=0.8, label="Row strategy's share of points vs column", format="{x:.0%}")
    return _save(fig, path)


def plot_move_quality(bench, order, path):
    """Left: share of positions where the rule picks a best-valued move. Right: average seeds lost per move."""
    y = np.arange(len(order))
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), sharey=True)
    for rules, dy in [(RELAY, 0.17), (ONE_LAP, -0.17)]:
        g = bench[bench["rules"] == rules].set_index("strategy").loc[order]
        axes[0].errorbar(g["agreement"], y + dy, xerr=[g["agreement"] - g["agree_ci_low"],
                                                     g["agree_ci_high"] - g["agreement"]],
                         ls="none", capsize=3, lw=1.4, ms=7, label=RULES[rules], **LOOK[rules])
        axes[1].plot(g["avg_loss"], y + dy, ls="none", ms=7, label=RULES[rules], **LOOK[rules])
        for xi, yi in zip(g["avg_loss"], y + dy):
            axes[1].text(xi + 0.25, yi, f"{xi:.1f}", va="center", fontsize=9, color=cs.INK)
    axes[0].set_yticks(y, order)
    axes[0].set_xlim(0, 1)
    axes[0].xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    axes[0].set_xlabel("Picks the move Minimax-6 rates best (95% interval)")
    axes[0].set_title("How often the rule finds the best move", loc="left")
    axes[1].set_xlim(0, None)
    axes[1].margins(x=0.12)
    axes[1].set_xlabel("Seeds given away per move vs the best move (average)")
    axes[1].set_title("How much a move costs", loc="left")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=2, frameon=False, bbox_to_anchor=(0.5, -0.07))
    for ax in axes:
        ax.grid(axis="y", visible=False)
    return _save(fig, path)


def plot_first_move(first, path):
    """First player's share of decisive games, with 95% intervals."""
    settings = list(dict.fromkeys(first["setting"]))
    x = np.arange(len(settings))
    fig, ax = plt.subplots(figsize=(7, 4.4))
    ax.axhline(0.5, color=cs.INK, lw=0.8, ls="--")
    ax.text(0.5, 0.48, "no advantage", fontsize=9, color=cs.INK, ha="center", va="top")
    for rules, dx in [(RELAY, -0.15), (ONE_LAP, 0.15)]:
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
    for ax, rules in zip(axes, (RELAY, ONE_LAP)):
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
