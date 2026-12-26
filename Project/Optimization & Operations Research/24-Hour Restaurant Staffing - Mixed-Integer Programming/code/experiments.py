"""
experiments.py
The five experiments of the business case. Each one answers one question
and writes its tables to its own result folder.

Why every experiment roster starts from the baseline roster: the solver is
a search with a time limit, so two separate searches can end a few percent
apart by chance. Starting the "policy relaxed" run from the baseline roster
(which is still valid when a rule is removed) means the experiment can only
improve on the baseline, and the difference measures the rule, not the luck
of the search. The aggregate model's lower bound is reported next to every
roster as the second, exact reference.
"""

import numpy as np
import pandas as pd

import config as C
import model as M
import roster as RS


def _run(sc, start=None, time_limit=None, msg=False):
    hd = M.solve(sc, time_limit=time_limit, start=start, msg=msg)
    return hd, RS.summarize(hd)


def _row(hd, summary, **extra):
    k = dict(summary["kpis"])
    k["compliant"] = bool((summary["compliance"]["status"] != "VIOLATED").all())
    k.update(extra)
    return k


# =============================================================================
# 1. BASELINE ROSTER
# =============================================================================

def baseline(time_limit=None, msg=False):
    """The cheapest roster under every law and policy. Saves the roster, the solution set,
    coverage, KPIs, the compliance check and the search history."""
    hd, s = _run(M.Scenario(), time_limit=time_limit, msg=msg)
    C.save_table(s["pivot"].reset_index(), "baseline", "roster_january_2027.csv")
    C.save_table(s["long"], "baseline", "roster_shifts_january_2027.csv")
    C.save_table(RS.solution_variables(s["long"], hd), "baseline", "solution_set_january_2027.csv")
    C.save_table(s["coverage"], "baseline", "hourly_coverage.csv")
    C.save_table(pd.DataFrame([_row(hd, s)]), "baseline", "kpis.csv")
    C.save_table(s["compliance"], "baseline", "compliance_check.csv")
    C.save_table(hd["history"], "baseline", "search_history.csv")
    return hd, s


def service_tradeoff(penalties=(50_000, 100_000, 150_000, 250_000, 400_000, 600_000, 1_000_000, 2_000_000)):
    """What the last points of coverage cost: the aggregate model (exact, about a second per run)
    re-solved for a range of shortfall penalties. The hiring pool is raised to 80 so it never binds."""
    rows = []
    for pen in penalties:
        a = M.solve_aggregate(M.Scenario(name=f"penalty_{pen}", params={"under_cover_penalty": pen, "ft_pool": 80}))
        under = sum(v.value() for v in a["under"].values())
        labor = (M.pulp.value(a["costs"]["full_time"]) + M.pulp.value(a["costs"]["overtime"])
                 + M.pulp.value(a["costs"]["night_allowance"]) + M.pulp.value(a["costs"]["daily_workers"])) * M.SCALE
        rows.append(dict(under_cover_penalty=pen, full_time=a["H"].value(), coverage=1 - under / a["req"]["required"].sum(),
                         under_crew_hours=under, labor_cost=labor))
    out = pd.DataFrame(rows)
    C.save_table(out, "baseline", "service_level_tradeoff.csv")
    return out


# =============================================================================
# 2. COST OF EACH COMPANY POLICY
# =============================================================================

POLICY_LABELS = {
    "P1_weekend_off": "Saturday or Sunday off every weekend",
    "P2_max_consecutive_off": "At most 2 days off in a row",
    "P3_no_isolated_workday": "No isolated work day",
    "P4_max_consecutive_nights": "At most 3 nights in a row",
    "P5_no_consecutive_overtime": "No overtime two days running",
}


def policy_cost(base_hd, base_summary, time_limit=None, msg=False):
    """Drop one company policy at a time (and all of them at once); the saving is what the policy costs."""
    tl = time_limit or base_hd["params"]["experiment_time_limit"]
    rows = [_row(base_hd, base_summary, policy="none (baseline)", label="Every policy applies")]
    variants = [(pol, [pol]) for pol in M.POLICIES] + [("all", list(M.POLICIES))]
    for name, off in variants:
        pols = {q: q not in off for q in M.POLICIES}
        sc = M.Scenario(name=f"without_{name}", policies=pols)
        hd, s = _run(sc, start=base_hd["values"], time_limit=tl, msg=msg)
        rows.append(_row(hd, s, policy=name, label="Every company policy dropped" if name == "all"
                         else f"Without: {POLICY_LABELS[name]}"))
    out = pd.DataFrame(rows)
    base = out.iloc[0]
    out["saving_per_month"] = base["objective"] - out["objective"]
    out["labor_saving_per_month"] = base["labor_cost"] - out["labor_cost"]
    out["crew_saved"] = base["full_time"] - out["full_time"]
    out["bound_saving_per_month"] = base["lower_bound"] - out["lower_bound"]
    C.save_table(out, "policy", "policy_cost.csv")
    return out


# =============================================================================
# 3. CONTRACT MIX: full-timers only, or with daily workers
# =============================================================================

def contract_mix(base_hd, base_summary, pools=(2, 4, 6), time_limit=None, msg=False):
    """Let the model use up to N daily workers (harian lepas, < 21 days a month, paid per day)."""
    tl = time_limit or base_hd["params"]["experiment_time_limit"]
    rows = [_row(base_hd, base_summary, pt_pool=0)]
    for n in pools:
        sc = M.Scenario(name=f"daily_workers_{n}", params={"pt_pool": n})
        hd, s = _run(sc, start=base_hd["values"], time_limit=tl, msg=msg)
        rows.append(_row(hd, s, pt_pool=n))
    out = pd.DataFrame(rows)
    out["saving_per_month"] = out.iloc[0]["objective"] - out["objective"]
    C.save_table(out, "contract", "contract_mix.csv")
    return out


# =============================================================================
# 4. OPENING HOURS: 24 hours, or closed 01:00-07:00
# =============================================================================

def opening_hours(base_hd, base_summary, time_limit=None, msg=False):
    """Close from 01:00 to 07:00 (shifts A 07-16 and B 16-01, no night shift) and compare the labor
    saved with the gross profit of the customers who would have come in those hours."""
    p = base_hd["params"]
    tl = time_limit or 2 * p["experiment_time_limit"]
    sc = M.Scenario(name="closed_01_07", shift_scenario="closed_01_07", closed_hours=(1, 2, 3, 4, 5, 6))
    hd, s = _run(sc, time_limit=tl, msg=msg)
    base_cov = base_summary["coverage"]
    lost_customers = base_cov.loc[base_cov["clock_hour"].between(1, 6), "customers"].sum()
    lost_gp = lost_customers * p["average_check"] * p["gross_margin"]
    rows = [_row(base_hd, base_summary, opening="Open 24 hours", lost_customers=0.0, lost_gross_profit=0.0),
            _row(hd, s, opening="Closed 01:00-07:00", lost_customers=lost_customers, lost_gross_profit=lost_gp)]
    out = pd.DataFrame(rows)
    out["labor_saving"] = out.iloc[0]["labor_cost"] - out["labor_cost"]
    out["net_gain_from_closing"] = out["labor_saving"] - out["lost_gross_profit"]
    # share of daily sales the night hours would need for 24-hour opening to break even
    night_sales_needed = out.iloc[1]["labor_saving"] / p["gross_margin"]
    out["breakeven_night_sales_share"] = night_sales_needed / out.iloc[0]["sales"]
    out["night_sales_share"] = [lost_customers / base_cov["customers"].sum()] * 2
    C.save_table(out, "hours", "opening_hours.csv")
    C.save_table(s["pivot"].reset_index(), "hours", "roster_closed_01_07.csv")
    return out, hd, s


# =============================================================================
# 5. ABSENCES
# =============================================================================

def simulate_absence(hd, summary, rate=None, reps=None, seed=7, need=None):
    """Monte Carlo: every scheduled shift is missed with probability `rate`, independently.
    `need` is the hourly requirement to judge against (default: the roster's own).
    Returns one row per simulated month: coverage and crew-hours short after absences."""
    p = hd["params"]
    rate = p["absence_rate"] if rate is None else rate
    reps = int(p["absence_replications"] if reps is None else reps)
    rng = np.random.default_rng(seed)
    long, cov = summary["long"], summary["coverage"]
    t0 = pd.Timestamp(hd["days"][0])
    # hours each shift puts on the floor
    shift_hours = []
    for r in long.itertuples(index=False):
        brk = pd.Timestamp(r.start).replace(hour=r.break_hour)
        if brk < pd.Timestamp(r.start):
            brk += pd.Timedelta(days=1)
        hrs = pd.date_range(r.start, r.end, freq="h", inclusive="left")
        shift_hours.append([int((h - t0).total_seconds() // 3600) for h in hrs if h != brk])
    need = cov["required"].to_numpy() if need is None else need
    on = cov["on_floor"].to_numpy()
    rows = []
    for k in range(reps):
        missing = np.zeros_like(on)
        for idx in np.flatnonzero(rng.random(len(shift_hours)) < rate):
            for t in shift_hours[idx]:
                if 0 <= t < len(missing):
                    missing[t] += 1
        short = np.clip(need - (on - missing), 0, None)
        rows.append(dict(rep=k, coverage=1 - short.sum() / need.sum(), under_crew_hours=short.sum(),
                         hours_short=int((short > 0).sum())))
    return pd.DataFrame(rows)


def absence(base_hd, base_summary, buffers=(1,), time_limit=None, msg=False):
    """Coverage after random absences for the baseline roster and for rosters planned with a buffer
    of extra crew in peak hours."""
    tl = time_limit or base_hd["params"]["experiment_time_limit"]
    rosters = [("No buffer (baseline)", base_hd, base_summary)]
    for b in buffers:
        sc = M.Scenario(name=f"buffer_{b}", extra_crew_at_peak=b)
        hd, s = _run(sc, start=base_hd["values"], time_limit=tl, msg=msg)
        rosters.append((f"+{b} crew in peak hours", hd, s))
    sims, rows = [], []
    for label, hd, s in rosters:
        sim = simulate_absence(hd, s, need=base_summary["coverage"]["required"].to_numpy())
        sim["plan"] = label
        sims.append(sim)
        # the buffer rosters are judged against the ORIGINAL requirement, like the baseline
        k = s["kpis"]
        rows.append(dict(plan=label, full_time=k["full_time"], labor_cost=k["labor_cost"],
                         planned_coverage=_coverage_vs_base(base_summary, s),
                         coverage_with_absence_mean=sim["coverage"].mean(),
                         coverage_with_absence_p05=sim["coverage"].quantile(0.05),
                         under_crew_hours_mean=sim["under_crew_hours"].mean()))
    out = pd.DataFrame(rows)
    sims = pd.concat(sims, ignore_index=True)
    C.save_table(out, "absence", "absence_summary.csv")
    C.save_table(sims, "absence", "absence_simulation.csv")
    return out, sims


def _coverage_vs_base(base_summary, s):
    need = base_summary["coverage"]["required"].to_numpy()
    on = s["coverage"]["on_floor"].to_numpy()
    return 1 - np.clip(need - on, 0, None).sum() / need.sum()
