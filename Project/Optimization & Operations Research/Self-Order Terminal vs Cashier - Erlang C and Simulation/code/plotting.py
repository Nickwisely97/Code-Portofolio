"""
plotting.py
Every chart in the project. Each function takes the DataFrames produced by
experiments.py, saves one PNG into the matching result/<NN_stage>/ folder
and returns its path, so the notebook and the executive deck use the very
same files.

Style: the portfolio-wide chart_style (Project/Executive_Report_Template),
so figures match the executive deck. Colors carry meaning and stay fixed
across every chart: A cashier-only is warm grey (the status quo baseline),
B hybrid is the teal accent, C kiosk-first is olive.
"""

import os
import sys

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "Executive_Report_Template"))
import chart_style as cs  # noqa: E402

import config  # noqa: E402

cs.use()

CONFIG_COLORS = {"A": "#8E8A83", "B": cs.ACCENT, "C": "#7D8C4A"}
CONFIG_LABELS = {"A": "A: cashier only", "B": "B: 2 kiosks + cashiers", "C": "C: 4 kiosks + cashiers"}

PARAM_LABELS = {
    "kiosk_item_uplift": "Kiosk basket uplift",
    "kiosk_adoption": "Kiosk adoption (non-cash customers)",
    "price_per_item": "Price per item",
    "cash_share": "Customers paying cash",
    "kiosk_host_staff": "Extra crew helping at kiosks",
    "gross_margin": "Gross margin",
    "kiosk_time_undecided": "Kiosk time, undecided customer",
    "kiosk_time_decided": "Kiosk time, decided customer",
    "kiosk_software_usd_month": "Kiosk software fee (USD/month)",
    "undecided_share": "Share of undecided customers",
    "cashier_time_undecided": "Cashier time, undecided customer",
    "cashier_time_decided": "Cashier time, decided customer",
    "kiosk_hardware_usd": "Kiosk hardware (USD)",
    "kitchen_per_item_seconds": "Kitchen time per item",
    "kitchen_base_seconds": "Kitchen time per order",
    "balk_wait_seconds": "Walk-away wait threshold",
    "wage_loading": "Wage on-cost multiplier",
    "monthly_wage": "Monthly wage",
    "kiosk_life_months": "Kiosk life (months)",
    "usd_idr": "USD/IDR rate",
}


def _fmt(v):
    if abs(v) < 1 and v != 0:
        return f"{v:.0%}"
    return f"{v:,.0f}"


def _save(fig, stage, name):
    path = os.path.join(config.stage_dir(stage), name)
    fig.savefig(path)
    plt.close(fig)
    return path


def _rp_millions(x, _pos=None):
    sign = "-" if x < -1e-9 else ""
    return f"{sign}Rp{abs(x) / 1e6:,.1f}M"


# =============================================================================
# STAGE 1
# =============================================================================

def plot_capacity_service_level(sweep, p):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), sharey=True)
    for ax, col, target, title in (
        (axes[0], "order_service_level", p["sla_order_level"],
         f"Ordering: share served within {p['sla_order_wait_seconds']:.0f} s"),
        (axes[1], "kitchen_service_level", p["sla_kitchen_level"],
         f"Kitchen: share started within {p['sla_kitchen_wait_seconds']:.0f} s"),
    ):
        for cfg, g in sweep.groupby("config"):
            ax.plot(g["arrivals_per_hour"], g[col], color=CONFIG_COLORS[cfg], label=CONFIG_LABELS[cfg])
        ax.axhline(target, color=cs.BAD, ls="--", lw=1)
        ax.text(sweep["arrivals_per_hour"].min(), target + 0.015, f"target {target:.0%}", color=cs.BAD, fontsize=10)
        ax.set_title(title)
        ax.set_xlabel("Customers per hour")
        ax.yaxis.set_major_formatter(mtick.PercentFormatter(1.0))
        ax.set_ylim(0, 1.03)
    axes[0].legend(loc="lower left")
    fig.suptitle("Today's crew (2 counter lanes or 1 lane + kiosks, 3 kitchen stations), Erlang C",
                 x=0.01, ha="left", fontsize=11, color=cs.MUTED)
    return _save(fig, "capacity", "service_level_vs_demand.png")


def plot_capacity_ceilings(ceilings):
    fig, ax = plt.subplots(figsize=(9, 4.2))
    stages = [("cashier_ceiling", "Counter lanes"), ("kiosk_ceiling", "Kiosks"), ("kitchen_ceiling", "Kitchen")]
    x = np.arange(len(ceilings))
    w = 0.26
    for i, (col, label) in enumerate(stages):
        vals = ceilings[col].replace(np.inf, np.nan)
        colors = [cs.BAD if r["bottleneck"] == col.split("_")[0] else cs.MUTED for _, r in ceilings.iterrows()]
        bars = ax.bar(x + (i - 1) * w, vals, w, color=colors)
        for b, v in zip(bars, vals):
            if np.isfinite(v):
                ax.text(b.get_x() + b.get_width() / 2, v + 3, f"{v:.0f}", ha="center", fontsize=10)
                ax.text(b.get_x() + b.get_width() / 2, 4, label, ha="center", va="bottom", rotation=90,
                        fontsize=9, color="white")
    ax.set_xticks(x, [CONFIG_LABELS[c] for c in ceilings["config"]])
    ax.set_ylim(0, 340)
    ax.set_ylabel("Customers per hour")
    ax.set_title("Maximum throughput of each stage (red = the bottleneck)")
    return _save(fig, "capacity", "capacity_ceilings.png")


# =============================================================================
# STAGE 2
# =============================================================================

def plot_erlang_vs_simulation(v, p):
    fig, axes = plt.subplots(2, 3, figsize=(13, 7), sharex=True, sharey=True)
    for j, cfg in enumerate(sorted(v["config"].unique())):
        g = v[v["config"] == cfg]
        for i, (stage, label) in enumerate((("order", "Ordering"), ("kitchen", "Kitchen"))):
            ax = axes[i, j]
            x = g["arrivals_per_hour"]
            m = g[f"sim_{stage}_service_level"]
            h = g[f"sim_{stage}_service_level_ci"]
            ax.fill_between(x, m - h, m + h, color=CONFIG_COLORS[cfg], alpha=0.25, lw=0)
            ax.plot(x, m, color=CONFIG_COLORS[cfg], label="Simulation (95% CI)")
            ax.plot(x, g[f"erlang_{stage}_sl"], color=cs.INK, ls="--", lw=1.4, label="Erlang C")
            ax.plot(x, g[f"corrected_{stage}_sl"], color=cs.INK, ls=":", lw=1.6, label="Erlang C, variability-corrected")
            ax.set_title(f"{CONFIG_LABELS[cfg]}: {label}", fontsize=12)
            ax.yaxis.set_major_formatter(mtick.PercentFormatter(1.0))
            if i == 1:
                ax.set_xlabel("Customers per hour")
    axes[0, 0].legend(loc="lower left", fontsize=9)
    fig.suptitle("Classic Erlang C is pessimistic; correcting for real service-time variability closes most of the gap",
                 x=0.01, ha="left", fontsize=12)
    fig.tight_layout()
    return _save(fig, "validation", "erlang_vs_simulation.png")


# =============================================================================
# STAGE 3
# =============================================================================

def plot_staffing_plan(plans):
    plan = plans[plans["plan"] == "classic"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), sharey=True)
    for ax, col, title in ((axes[0], "cashiers", "Counter lanes open"), (axes[1], "kitchen", "Kitchen stations staffed")):
        for k, (cfg, g) in enumerate(plan.groupby("config")):
            ax.step(g["hour"] + k * 0.06, g[col], where="post", color=CONFIG_COLORS[cfg], label=CONFIG_LABELS[cfg])
        ax.set_title(title)
        ax.set_xlabel("Hour of day")
        ax.set_xticks(range(7, 23, 2))
        ax.yaxis.set_major_locator(mtick.MaxNLocator(integer=True))
    axes[0].legend(loc="upper left", fontsize=9)
    return _save(fig, "day", "staffing_plan_by_hour.png")


def plot_daily_pnl(pnl):
    d = pnl[pnl["plan"] == "classic"].set_index("config").sort_index()
    base = d.loc["A"]
    items = [("gross_profit", "Gross profit", 1), ("labor_cost", "Crew cost", -1), ("kiosk_cost", "Kiosk cost", -1)]
    fig, ax = plt.subplots(figsize=(10, 4.4))
    x = np.arange(len(items) + 1)
    w = 0.36
    for k, cfg in enumerate(["B", "C"]):
        vals = [sign * (d.loc[cfg, col] - base[col]) for col, _, sign in items]
        vals.append(d.loc[cfg, "contribution"] - base["contribution"])
        bars = ax.bar(x + (k - 0.5) * w, vals, w, color=CONFIG_COLORS[cfg], label=CONFIG_LABELS[cfg])
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + (60_000 if v >= 0 else -60_000),
                    _rp_millions(v), ha="center", va="bottom" if v >= 0 else "top", fontsize=9)
    ax.axhline(0, color=cs.INK, lw=0.8)
    ax.set_xticks(x, [lab for _, lab, _ in items] + ["Contribution"])
    ax.yaxis.set_major_formatter(mtick.FuncFormatter(_rp_millions))
    ax.set_title("Daily profit impact versus cashier-only (A), base case")
    ax.set_ylim(top=ax.get_ylim()[1] * 1.25)
    ax.legend(loc="upper center", ncol=2)
    return _save(fig, "day", "daily_pnl_vs_cashier_only.png")


def plot_promise_by_hour(sim_hours, p):
    s = sim_hours[sim_hours["plan"] == "classic"]
    fig, ax = plt.subplots(figsize=(10, 4.2))
    for cfg, g in s.groupby("config"):
        ax.plot(g["hour"], g["within_promise"], marker="o", ms=4, color=CONFIG_COLORS[cfg], label=CONFIG_LABELS[cfg])
    ax.axhline(p["sla_end_to_end_level"], color=cs.BAD, ls="--", lw=1)
    ax.text(7, p["sla_end_to_end_level"] - 0.012, f"promise: {p['sla_end_to_end_level']:.0%} get food within "
            f"{p['sla_end_to_end_seconds'] / 60:.0f} min", color=cs.BAD, va="top", fontsize=10)
    ax.set_ylim(0.85, 1.005)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(1.0))
    ax.set_xticks(range(7, 23))
    ax.set_xlabel("Hour of day")
    ax.set_title("Simulation check of the Erlang C plan: share of customers fed within 10 minutes")
    ax.legend(loc="lower left", fontsize=9)
    return _save(fig, "day", "promise_kept_by_hour.png")


# =============================================================================
# STAGE 4
# =============================================================================

def plot_tornado(tb, kiosk_config, top=10):
    t = tb.head(top).iloc[::-1]
    base = float(tb["base_advantage"].iloc[0])
    fig, ax = plt.subplots(figsize=(10, 5.2))
    y = np.arange(len(t))
    lo, hi = t["advantage_at_low"].to_numpy(), t["advantage_at_high"].to_numpy()
    ax.barh(y, lo - base, left=base, color=cs.MUTED, label="Assumption at its LOW value")
    ax.barh(y, hi - base, left=base, color=cs.ACCENT, label="Assumption at its HIGH value")
    ax.axvline(base, color=cs.INK, lw=1)
    ax.axvline(0, color=cs.BAD, lw=1, ls="--")
    labels = [f"{PARAM_LABELS.get(r.parameter, r.parameter)}  ({_fmt(r.low_value)} to {_fmt(r.high_value)})"
              for r in t.itertuples()]
    ax.set_yticks(y, labels, fontsize=10)
    ax.xaxis.set_major_formatter(mtick.FuncFormatter(_rp_millions))
    ax.set_xlabel(f"Daily contribution of {kiosk_config} minus cashier-only (A)")
    ax.set_title(f"What decides the case for {CONFIG_LABELS[kiosk_config]} (red line = break-even)")
    ax.grid(axis="x", color=cs.GRID)
    ax.legend(loc="lower right", fontsize=9)
    return _save(fig, "sensitivity", f"tornado_{kiosk_config}_vs_A.png")


def plot_break_even(grid, x_param, y_param, kiosk_config, x_label, y_label, markers=()):
    piv = grid.pivot(index=y_param, columns=x_param, values="advantage")
    fig, ax = plt.subplots(figsize=(9, 5))
    lim = np.nanmax(np.abs(piv.to_numpy()))
    im = ax.pcolormesh(piv.columns, piv.index, piv.to_numpy(), cmap=cs.CMAP_DIV, vmin=-lim, vmax=lim, shading="nearest")
    cs_ = ax.contour(piv.columns, piv.index, piv.to_numpy(), levels=[0], colors=[cs.INK], linewidths=2)
    ax.clabel(cs_, fmt={0: "break-even"}, fontsize=10)
    cb = fig.colorbar(im, ax=ax, format=mtick.FuncFormatter(_rp_millions))
    cb.set_label(f"Daily contribution, {kiosk_config} minus A")
    for x, y, label in markers:
        ax.plot(x, y, marker="o", color="white", mec=cs.INK, ms=7)
        ax.annotate(label, (x, y), xytext=(6, 4), textcoords="offset points", fontsize=9, color=cs.INK)
    ax.set_xlabel(x_label)
    ax.set_ylabel(y_label)
    if "uplift" in y_param:
        ax.yaxis.set_major_formatter(mtick.PercentFormatter(1.0))
    ax.grid(False)
    ax.set_title(f"Where {CONFIG_LABELS[kiosk_config]} beats cashier-only (green) and loses (brown)")
    return _save(fig, "sensitivity", f"break_even_{kiosk_config}_{x_param}_x_{y_param}.png")


def plot_demand_growth(dg):
    fig, ax = plt.subplots(figsize=(9, 4.2))
    a = dg[dg["config"] == "A"].set_index("demand_multiplier")["contribution"]
    for cfg in ("B", "C"):
        g = dg[dg["config"] == cfg].set_index("demand_multiplier")["contribution"]
        ax.plot(g.index, g - a, marker="o", color=CONFIG_COLORS[cfg], label=CONFIG_LABELS[cfg])
    ax.axhline(0, color=cs.BAD, ls="--", lw=1)
    ax.xaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"{v:.0%}"))
    ax.yaxis.set_major_formatter(mtick.FuncFormatter(_rp_millions))
    ax.set_xlabel("Daily demand versus today")
    ax.set_ylabel("Daily contribution minus A")
    ax.set_title("Kiosk advantage as the store gets busier")
    ax.legend(loc="upper left")
    return _save(fig, "sensitivity", "advantage_vs_demand.png")


# =============================================================================
# STAGE 5
# =============================================================================

def plot_payback(pb):
    fig, ax = plt.subplots(figsize=(9, 4.2))
    for cfg, g in pb.groupby("config"):
        ax.plot(g["kiosk_item_uplift"], g["payback_months"], marker="o", color=CONFIG_COLORS[cfg], label=CONFIG_LABELS[cfg])
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"{v:g}"))
    ax.xaxis.set_major_formatter(mtick.PercentFormatter(1.0))
    ax.set_xlabel("Kiosk basket uplift (extra items per kiosk order)")
    ax.set_ylabel("Months to pay back the kiosks (log scale)")
    ax.set_title("Payback depends almost entirely on whether kiosks lift the basket")
    ax.legend(loc="upper right")
    ax.grid(axis="y", which="both", color=cs.GRID)
    return _save(fig, "financial", "payback_by_uplift.png")
