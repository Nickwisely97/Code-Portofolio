"""
roster.py
Turns a solved model into the roster people read, the KPIs a manager reads,
and an independent compliance check.

Why breaks are handed out here: the solver decides how many crew on shift A
break at 11, 12 and 13 each day (m), and who works shift A (y). This module
gives each of those people one break slot, so the final roster has one
x[e, d, A12]-style code per person per work day. The slots are rotated
between people, so nobody always gets the earliest or the latest break.

Why the compliance check does not use the model: it re-reads the finished
roster as a plain table of start and end times and tests every rule again
(rest hours from real clock times, 7-day windows, weekends, night runs).
A bug in the model's constraints would show up here as a violation instead
of hiding inside the solution.
"""

from datetime import datetime, timedelta

import numpy as np
import pandas as pd

import model as M


def _val(var):
    return 0.0 if var is None or var.varValue is None else var.varValue


# =============================================================================
# 1. PERSON-LEVEL ROSTER
# =============================================================================

def assign_breaks(hd):
    """(crew, day) -> shift code (shift letter + break hour) for every work day."""
    codes = hd["codes"]
    S = list(hd["shifts"].index)
    people = hd["FT"] + hd["PT"]
    out = {}
    for d in range(len(hd["days"])):
        for s in S:
            crew = [e for e in people if _val(hd["y"][e, d, s]) > 0.5]
            slots = []
            for c in codes.loc[codes["shift"] == s, "code"]:
                slots += [c] * int(round(_val(hd["m"][d, c])))
            # rotate who gets which slot from day to day
            k = d % max(1, len(crew))
            crew = crew[k:] + crew[:k]
            for e, c in zip(crew, slots):
                out[e, d] = c
    return out


def roster_long(hd):
    """One row per shift worked: who, when, which code, overtime, hours, pay."""
    p, days, shifts = hd["params"], hd["days"], hd["shifts"]
    hourly = p["monthly_wage"] / p["hourly_divisor"]
    pt_day = p["monthly_wage"] / p["pt_daily_divisor"] * p["pt_loading"]
    codes = hd["codes"].set_index("code")
    rows = []
    for (e, d), code in sorted(assign_breaks(hd).items()):
        s = codes.loc[code, "shift"]
        r = shifts.loc[s]
        before = int(sum(_val(hd["u"].get((e, d, s, f"B{k}"))) > 0.5 for k in (1, 2)))
        after = int(sum(_val(hd["u"].get((e, d, s, f"A{k}"))) > 0.5 for k in (1, 2)))
        start = datetime.combine(days[d], datetime.min.time()) + timedelta(hours=int(r["start_hour"]) - before)
        end = (datetime.combine(days[d], datetime.min.time())
               + timedelta(hours=int(r["start_hour"]) + int(r["length_hours"]) + after))
        ot = before + after
        ot_pay = 0.0 if ot == 0 else hourly * (p["ot_first_hour_multiplier"] + p["ot_next_hour_multiplier"] * (ot - 1))
        label = (f"{before}+" if before else "") + code + (f"+{after}" if after else "")
        rows.append(dict(crew=e, contract="full-time" if e.startswith("FT") else "daily worker", date=days[d],
                         weekday=days[d].strftime("%a"), shift=s, code=code, label=label,
                         break_hour=int(codes.loc[code, "break_clock"]), start=start, end=end,
                         ot_before=before, ot_after=after, overtime_hours=ot,
                         hours_on_floor=int(r["length_hours"]) - 1 + ot, night=s == "C",
                         variable=f"x_{e}_{days[d]:%Y%m%d}_{code}", overtime_pay=ot_pay,
                         night_allowance=p["night_allowance"] if s == "C" else 0.0,
                         daily_wage=pt_day if e.startswith("PT") else 0.0))
    return pd.DataFrame(rows)


def roster_pivot(long, days):
    """Crew x date grid. Cells: A12 = shift A with the break at 12:00, A12+2 = two overtime hours
    after it, 2+B20 = two overtime hours before shift B, '-' = day off."""
    grid = long.pivot(index="crew", columns="date", values="label").reindex(columns=days)
    grid.columns = [f"{d:%d %a}" for d in days]
    return grid.fillna("-")


def coverage(hd, long):
    """Crew on the floor in every hour of the month, recounted from the roster itself."""
    req = hd["req"].copy()
    t0 = datetime.combine(hd["days"][0], datetime.min.time())
    on = np.zeros(len(req))
    for _, r in long.iterrows():
        brk = r["start"].replace(hour=r["break_hour"], minute=0)
        if brk < r["start"]:
            brk += timedelta(days=1)
        t = r["start"]
        while t < r["end"]:
            k = int((t - t0).total_seconds() // 3600)
            if t != brk and 0 <= k < len(on):
                on[k] += 1
            t += timedelta(hours=1)
    req["on_floor"] = on
    req["under"] = (req["required"] - req["on_floor"]).clip(lower=0)
    req["over"] = (req["on_floor"] - req["required"]).clip(lower=0)
    return req


# =============================================================================
# 2. KPIs
# =============================================================================

def kpis(hd, long, cov):
    """The numbers a manager reads, in one row."""
    p = hd["params"]
    ft = long.loc[long["contract"] == "full-time", "crew"].nunique()
    pt = long.loc[long["contract"] == "daily worker", "crew"].nunique()
    ft_cost = ft * p["monthly_wage"] * p["ft_loading"]
    labor = ft_cost + long["daily_wage"].sum() + long["overtime_pay"].sum() + long["night_allowance"].sum()
    sales = cov["customers"].sum() * p["average_check"]
    crew_hours = long["hours_on_floor"].sum()
    per_person = long[long["contract"] == "full-time"].groupby("crew")
    return dict(
        scenario=hd["scenario"].name, full_time=ft, daily_workers=pt,
        required_crew_hours=cov["required"].sum(), scheduled_crew_hours=crew_hours,
        coverage=1 - cov["under"].sum() / cov["required"].sum(),
        under_crew_hours=cov["under"].sum(), over_crew_hours=cov["over"].sum(),
        hours_short=int((cov["under"] > 0).sum()), overtime_hours=long["overtime_hours"].sum(),
        cost_full_time=ft_cost, cost_daily_workers=long["daily_wage"].sum(),
        cost_overtime=long["overtime_pay"].sum(), cost_night=long["night_allowance"].sum(), labor_cost=labor,
        sales=sales, labor_cost_share=labor / sales, customers_per_crew_hour=cov["customers"].sum() / crew_hours,
        objective=hd.get("objective"), lower_bound=hd.get("lower_bound"), gap=hd.get("gap"),
        work_days_min=per_person.size().min(), work_days_max=per_person.size().max(),
        nights_min=per_person["night"].sum().min(), nights_max=per_person["night"].sum().max(),
        overtime_max=per_person["overtime_hours"].sum().max(), solve_seconds=hd.get("seconds"),
    )


# =============================================================================
# 3. INDEPENDENT COMPLIANCE CHECK
# =============================================================================

def check_compliance(hd, long):
    """Re-test every hard rule and active policy on the finished roster. Returns one row per rule
    with the number of violations (0 = compliant)."""
    p, days, sc = hd["params"], hd["days"], hd["scenario"]
    shifts = hd["shifts"]
    pol = sc.policies
    idx = {d: i for i, d in enumerate(days)}
    out = []

    def add(rule_id, rule, n, applies=True):
        out.append(dict(id=rule_id, rule=rule, violations=int(n) if applies else None,
                        status=("not applied" if not applies else ("ok" if n == 0 else "VIOLATED"))))

    start_of = shifts["start_hour"].to_dict()
    bad_break = 0
    for s, b in zip(long["shift"], long["break_hour"]):
        b = b if b >= start_of[s] else b + 24
        bad_break += not (start_of[s] + 3 <= b <= start_of[s] + 5)
    add("H0", "Break in the middle hour of the shift, +/- 1 h", bad_break)
    add("H1", "At most one shift per person per day", long.duplicated(["crew", "date"]).sum())

    work = {e: np.zeros(len(days), dtype=int) for e in long["crew"].unique()}
    night = {e: np.zeros(len(days), dtype=int) for e in work}
    ot = {e: np.zeros(len(days), dtype=int) for e in work}
    for e, day, n, o in zip(long["crew"], long["date"], long["night"], long["overtime_hours"]):
        work[e][idx[day]] = 1
        night[e][idx[day]] = int(n)
        ot[e][idx[day]] = o
    windows = lambda a, k: [a[i:i + k].sum() for i in range(len(a) - k + 1)]
    add("H3", "At most 5 work days in any 7 days", sum(v > p["max_work_days_per_7"] for a in work.values()
                                                        for v in windows(a, 7)))
    caps = long.apply(lambda r: r["ot_before"] > shifts.loc[r["shift"], "ot_before_max"]
                      or r["ot_after"] > shifts.loc[r["shift"], "ot_after_max"]
                      or r["overtime_hours"] > p["max_ot_hours_per_shift"], axis=1)
    add("H4/H5", "Overtime only where allowed, at most 2 h per shift", caps.sum())
    add("H6", "At most 18 overtime hours in any 7 days", sum(v > p["max_ot_hours_per_7"] for a in ot.values()
                                                            for v in windows(a, 7)))
    rest_bad = 0
    for e, g in long.sort_values("start").groupby("crew"):
        gaps = (g["start"].shift(-1) - g["end"]).dropna().dt.total_seconds() / 3600
        rest_bad += (gaps < p["min_rest_hours"]).sum()
    add("H7", f"At least {p['min_rest_hours']:.0f} h rest between shifts (overtime included)", rest_bad)
    pt_days = long[long["contract"] == "daily worker"].groupby("crew").size()
    add("H8", "Daily workers work fewer than 21 days", (pt_days > p["pt_max_days"]).sum())

    ft = [e for e in work if e.startswith("FT")]
    sat = [i for i, d in enumerate(days) if d.weekday() == 5 and i + 1 < len(days)]
    add("P1", "Full-timers off on Saturday or Sunday every weekend",
        sum(work[e][i] and work[e][i + 1] for e in ft for i in sat), pol["P1_weekend_off"])
    k = int(p["max_consecutive_days_off"])
    add("P2", f"Full-timers have at most {k} days off in a row",
        sum(v == 0 for e in ft for v in windows(work[e], k + 1)), pol["P2_max_consecutive_off"])
    add("P3", "No isolated work day (off - work - off)",
        sum(work[e][i] and not work[e][i - 1] and not work[e][i + 1] for e in ft for i in range(1, len(days) - 1)),
        pol["P3_no_isolated_workday"])
    k = int(p["max_consecutive_nights"])
    add("P4", f"At most {k} night shifts in a row", sum(v > k for a in night.values() for v in windows(a, k + 1)),
        pol["P4_max_consecutive_nights"] and "C" in shifts.index)
    add("P5", "No overtime on two consecutive days",
        sum(ot[e][i] > 0 and ot[e][i + 1] > 0 for e in ft for i in range(len(days) - 1)),
        pol["P5_no_consecutive_overtime"])
    return pd.DataFrame(out)


def solution_variables(long, hd):
    """Every decision variable equal to 1, as the model names them: x (shift + break) per person and
    day, u (overtime hour), hire. This is the solution set of the full formulation."""
    rows = [dict(variable=v, value=1) for v in long["variable"]]
    for (e, d, s, k), var in hd["u"].items():
        if _val(var) > 0.5:
            rows.append(dict(variable=var.name, value=1))
    rows += [dict(variable=hd["hire"][e].name, value=1) for e in hd["FT"] + hd["PT"] if _val(hd["hire"][e]) > 0.5]
    return pd.DataFrame(rows)


def summarize(hd):
    """Everything the notebook and the experiments need from one solved scenario."""
    long = roster_long(hd)
    cov = coverage(hd, long)
    return dict(long=long, coverage=cov, kpis=kpis(hd, long, cov), compliance=check_compliance(hd, long),
                pivot=roster_pivot(long, hd["days"]))
