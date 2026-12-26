"""
plotting.py
Every chart in the project. Each function takes the tables produced by
experiments.py / roster.py, saves one PNG into the matching
result/<NN_stage>/ folder and returns its path, so the notebook and the
executive deck use the very same files.

Style: the portfolio-wide chart_style (Project/Executive_Report_Template).
Shift colors stay fixed in every chart: A morning = teal accent, B afternoon
= olive, C night = ink; a shortfall is always the "bad" red.
"""

import os
import sys

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "Executive_Report_Template"))
import chart_style as cs  # noqa: E402

import config  # noqa: E402

cs.use()

SHIFT_COLORS = {"A": cs.ACCENT, "B": "#7D8C4A", "C": cs.INK}
SHIFT_LABELS = {"A": "A morning", "B": "B afternoon", "C": "C night"}


def _save(fig, stage, name):
    path = os.path.join(config.stage_dir(stage), name)
    fig.savefig(path)
    plt.close(fig)
    return path


def _rp_m(x, _pos=None):
    sign = "-" if x < -1e-9 else ""
    return f"{sign}Rp{abs(x) / 1e6:,.0f}M"


# =============================================================================
# 1. BASELINE
# =============================================================================

def plot_requirement(cov):
    """Crew needed vs crew on the floor, by clock hour, weekdays and weekends."""
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), sharey=True)
    for ax, wk, title in zip(axes, (False, True), ("Weekdays", "Saturdays and Sundays")):
        g = cov[cov["weekend"] == wk].groupby("clock_hour")[["required", "on_floor"]].mean()
        ax.fill_between(g.index, 0, g["required"], step="mid", color=cs.MUTED, alpha=0.6, label="Crew needed")
        ax.step(g.index, g["on_floor"], where="mid", color=cs.ACCENT, lw=2.2, label="Crew on the floor (roster)")
        short = g["on_floor"] < g["required"]
        ax.scatter(g.index[short], g["required"][short], color=cs.BAD, zorder=3, s=22, label="Short on average")
        ax.set_title(title)
        ax.set_xticks(range(0, 24, 3), [f"{h:02d}" for h in range(0, 24, 3)])
        ax.set_xlabel("Hour of day")
    axes[0].set_ylabel("Crew (average over the month)")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.12))
    return _save(fig, "baseline", "crew_needed_vs_scheduled.png")


def plot_coverage_heatmap(cov):
    """Surplus (green) and shortfall (brown) of crew for every hour of the month."""
    gap = cov.pivot(index="date", columns="clock_hour", values="on_floor") - \
        cov.pivot(index="date", columns="clock_hour", values="required")
    fig, ax = plt.subplots(figsize=(12, 6.4))
    lim = max(3, np.abs(gap.values).max())
    im = ax.imshow(gap.values, cmap=cs.CMAP_DIV, vmin=-lim, vmax=lim, aspect="auto")
    ax.set_xticks(range(0, 24, 2), [f"{h:02d}" for h in range(0, 24, 2)])
    ax.set_yticks(range(len(gap)), [f"{d:%d %a}" for d in gap.index], fontsize=7)
    ax.set_xlabel("Hour of day")
    ax.grid(False)
    cb = fig.colorbar(im, ax=ax, fraction=0.03)
    cb.set_label("Crew on the floor minus crew needed")
    ax.set_title("Where the roster is short (brown) and where it carries spare crew (green)")
    return _save(fig, "baseline", "coverage_heatmap.png")


def plot_roster(long, days):
    """The roster itself: one row per crew member, one column per day, colored by shift."""
    crew = sorted(long["crew"].unique())
    grid = np.zeros((len(crew), len(days)))
    code = {"A": 1, "B": 2, "C": 3}
    pos = {d: i for i, d in enumerate(days)}
    for r in long.itertuples(index=False):
        grid[crew.index(r.crew), pos[r.date]] = code[r.shift]
    cmap = ListedColormap(["#F3F1EC", SHIFT_COLORS["A"], SHIFT_COLORS["B"], SHIFT_COLORS["C"]])
    fig, ax = plt.subplots(figsize=(13, 0.26 * len(crew) + 1.6))
    ax.imshow(grid, cmap=cmap, vmin=0, vmax=3, aspect="auto")
    for r in long.itertuples(index=False):
        if r.overtime_hours:
            ax.text(pos[r.date], crew.index(r.crew), f"+{r.overtime_hours}", ha="center", va="center",
                    fontsize=6.5, color="white", fontweight="bold")
    ax.set_xticks(range(len(days)), [f"{d:%d}\n{d:%a}"[:6] for d in days], fontsize=7)
    ax.set_yticks(range(len(crew)), crew, fontsize=7)
    for i, d in enumerate(days):
        if d.weekday() >= 5:
            ax.axvspan(i - 0.5, i + 0.5, color=cs.BAD, alpha=0.06, lw=0)
    ax.grid(False)
    ax.legend(handles=[Patch(color=SHIFT_COLORS[s], label=SHIFT_LABELS[s]) for s in "ABC"]
              + [Patch(color="#F3F1EC", label="Day off")], loc="upper center", bbox_to_anchor=(0.5, -0.06),
              ncol=4, frameon=False)
    ax.set_title("January roster: one row per crew member (+n = overtime hours, weekends tinted)")
    return _save(fig, "baseline", "roster.png")


def plot_fairness(long):
    """Work days, night shifts and overtime per full-timer."""
    ft = long[long["contract"] == "full-time"].groupby("crew")
    df = pd.DataFrame({"Work days": ft.size(), "Night shifts": ft["night"].sum(),
                       "Overtime hours": ft["overtime_hours"].sum()})
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.6), sharex=True)
    for ax, col in zip(axes, df.columns):
        ax.bar(range(len(df)), df[col], color=cs.ACCENT, width=0.75)
        ax.axhline(df[col].mean(), color=cs.INK, lw=1, ls="--")
        ax.set_title(f"{col}: {df[col].min():.0f} to {df[col].max():.0f} per person")
        ax.set_xticks([])
        ax.set_xlabel("Full-time crew")
    return _save(fig, "baseline", "fairness.png")


def plot_service_tradeoff(df, chosen_penalty):
    """Coverage against labor cost as the shortfall penalty rises."""
    fig, ax = plt.subplots(figsize=(9, 4.4))
    ax.plot(df["labor_cost"], df["coverage"], color=cs.ACCENT, marker="o", lw=2)
    last = None
    for r in df.sort_values("labor_cost").itertuples(index=False):
        if last is not None and r.labor_cost - last < 0.06 * (df["labor_cost"].max() - df["labor_cost"].min()):
            continue            # points this close would print on top of each other
        ax.annotate(f"{r.full_time:.0f} crew", (r.labor_cost, r.coverage), textcoords="offset points",
                    xytext=(6, -12), fontsize=9)
        last = r.labor_cost
    base = df[df["under_cover_penalty"] == chosen_penalty].iloc[0]
    ax.scatter([base["labor_cost"]], [base["coverage"]], s=140, facecolor="none", edgecolor=cs.BAD, lw=2, zorder=4)
    ax.annotate("baseline", (base["labor_cost"], base["coverage"]), textcoords="offset points", xytext=(-60, 8),
                color=cs.BAD)
    ax.xaxis.set_major_formatter(mtick.FuncFormatter(_rp_m))
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(1.0))
    ax.set_xlabel("Labor cost per month")
    ax.set_ylabel("Crew-hours covered")
    ax.set_title("What each extra point of coverage costs")
    return _save(fig, "baseline", "service_level_tradeoff.png")


def plot_search(history, lower_bound):
    """The search: roster cost over time, against the proven lower bound."""
    fig, ax = plt.subplots(figsize=(9, 3.8))
    ax.step(history["seconds"], history["objective"], where="post", color=cs.ACCENT, lw=2, label="Best roster found")
    ax.axhline(lower_bound, color=cs.INK, ls="--", lw=1.2, label="Proven lower bound (aggregate model)")
    ax.yaxis.set_major_formatter(mtick.FuncFormatter(_rp_m))
    ax.set_xlabel("Seconds of search")
    ax.set_ylabel("Objective per month")
    ax.set_title("Large neighbourhood search closes in on the lower bound")
    ax.legend()
    return _save(fig, "baseline", "search_history.png")


# =============================================================================
# 2-5. EXPERIMENTS
# =============================================================================

def plot_policy_cost(df):
    """Monthly saving when each company policy is dropped."""
    d = df[df["policy"] != "none (baseline)"].sort_values("saving_per_month")
    fig, ax = plt.subplots(figsize=(10, 4.2))
    colors = [cs.INK if p == "all" else cs.ACCENT for p in d["policy"]]
    ax.barh(d["label"], d["saving_per_month"], color=colors)
    for y, r in enumerate(d.itertuples(index=False)):
        ax.text(r.saving_per_month, y, f"  {_rp_m(r.saving_per_month)}   ({r.full_time:.0f} crew)",
                va="center", fontsize=9)
    ax.xaxis.set_major_formatter(mtick.FuncFormatter(_rp_m))
    ax.set_xlim(0, max(d["saving_per_month"].max(), 1) * 1.45)
    ax.set_xlabel("Saving per month if the policy is dropped (objective: labor + shortfall)")
    ax.set_title("What each company policy costs")
    ax.grid(axis="y", visible=False)
    return _save(fig, "policy", "policy_cost.png")


def plot_contract_mix(df):
    """Monthly cost and coverage with 0-12 daily workers available."""
    fig, ax = plt.subplots(figsize=(9, 4.2))
    x = np.arange(len(df))
    ax.bar(x, df["labor_cost"], color=cs.ACCENT, width=0.55, label="Labor cost")
    ax.set_xticks(x, [f"{n:.0f} daily\nworkers" if n else "Full-timers\nonly" for n in df["pt_pool"]])
    ax.yaxis.set_major_formatter(mtick.FuncFormatter(_rp_m))
    ax2 = ax.twinx()
    ax2.plot(x, df["coverage"], color=cs.BAD, marker="o", lw=2, label="Coverage")
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter(1.0, decimals=0))
    ax2.set_ylim(min(0.85, df["coverage"].min() - 0.02), 1.0)
    ax2.grid(False)
    for i, r in enumerate(df.itertuples(index=False)):
        ax.text(i, r.labor_cost, f"{r.full_time:.0f} FT + {r.daily_workers:.0f} DW", ha="center", va="bottom",
                fontsize=9)
    ax.set_title("Daily workers: labor cost (bars) and coverage (line)")
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2)
    return _save(fig, "contract", "contract_mix.png")


def plot_opening_hours(df):
    """Labor saved by closing at night against the gross profit lost."""
    closed = df.iloc[1]
    vals = [closed["labor_saving"], closed["lost_gross_profit"]]
    fig, ax = plt.subplots(figsize=(8, 4))
    bars = ax.bar(["Labor saved\nby closing", "Gross profit lost\n(night customers)"], vals,
                  color=[cs.GOOD, cs.BAD], width=0.5)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v, _rp_m(v), ha="center", va="bottom")
    ax.set_ylim(0, max(vals) * 1.15)       # room for the value labels under the title
    ax.yaxis.set_major_formatter(mtick.FuncFormatter(_rp_m))
    ax.set_title("Closing 01:00-07:00, per month")
    return _save(fig, "hours", "opening_hours.png")


def plot_absence(sims):
    """Coverage after random absences, one distribution per plan."""
    fig, ax = plt.subplots(figsize=(9, 4))
    plans = list(dict.fromkeys(sims["plan"]))
    data = [sims.loc[sims["plan"] == pl, "coverage"] for pl in plans]
    parts = ax.boxplot(data, vert=False, patch_artist=True, widths=0.5, tick_labels=plans)
    for patch, col in zip(parts["boxes"], [cs.MUTED, cs.ACCENT, "#7D8C4A"]):
        patch.set_facecolor(col)
    ax.xaxis.set_major_formatter(mtick.PercentFormatter(1.0, decimals=1))
    ax.set_xlabel("Crew-hours covered in a simulated month with absences")
    ax.set_title("How much coverage absences take away")
    return _save(fig, "absence", "absence_coverage.png")
