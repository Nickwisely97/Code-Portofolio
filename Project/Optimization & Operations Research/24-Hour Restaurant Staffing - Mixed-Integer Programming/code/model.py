"""
model.py
The monthly roster as one mixed-integer linear program, written so the code
reads like the formulation in data/model_formulation.md.

Why the decision carries the shift AND the break: crew on the morning shift
A (08:00-17:00) are not on the floor during their break, so "works shift A
on 4 January" is not enough to know how many people serve at 12:00. The
decision x[e, d, A12] = 1 says crew e works shift A on day d with the break
at 12:00. Coverage per hour, rest, night counts and pay are linear in it.

Why the solver sees an aggregated form: the break hour is tied to no rule
about the person, only to coverage. So the model is solved with
  y[e, d, s]  = 1 if crew e works shift s on day d (any break), and
  m[d, s, b]  = number of crew on shift s on day d who break at hour b,
linked by  sum_b m[d, s, b] = sum_e y[e, d, s].
Every solution of the full x-model gives such a (y, m), and every (y, m)
gives back an x by handing the m[d, s, b] break slots to the y-crew of that
shift (roster.py does this, rotating break times between people). The two
forms have the same optimum, but the aggregated one has about 10x fewer
binaries: a month for 40 crew solves in minutes instead of not at all.

Why overtime has its own variables: hour 1 and hour 2 after shift A (or
before shift B), with hour 2 only on top of hour 1. That keeps the 1.5x /
2x overtime pay of PP 35/2021 linear: the first overtime hour of a day is
paid 1.5x, the next one 2x.

Why every constraint has an ID (H1, P1, S1, ...): the same IDs appear in
data/constraints.csv and data/model_formulation.md, so each line here can
be traced to its rule and source. Company policies P1-P5 can be switched
off one at a time, which is how experiment 2 prices each policy.

Time convention: hour t = 24 * day_index + clock hour, from 1 January
00:00. A shift belongs to the date it starts; the night shift C starts at
00:00, so C on 4 January runs 00:00-09:00 on 4 January.
"""

import calendar
import math
import time
from dataclasses import dataclass, field
from datetime import date, timedelta

import pandas as pd
import pulp

import config as C

POLICIES = ("P1_weekend_off", "P2_max_consecutive_off", "P3_no_isolated_workday",
            "P4_max_consecutive_nights", "P5_no_consecutive_overtime")
SCALE = 1000          # the objective is in thousands of rupiah, which keeps HiGHS well scaled


@dataclass
class Scenario:
    """One run of the model. Everything not set here comes from data/assumptions.csv."""
    name: str = "baseline"
    shift_scenario: str = "open_24h"
    closed_hours: tuple = ()                     # clock hours with no customers and no crew needed
    policies: dict = field(default_factory=lambda: {p: True for p in POLICIES})
    params: dict = field(default_factory=dict)   # overrides of assumptions.csv values
    extra_crew_at_peak: int = 0                   # experiment 5: buffer against absences
    peak_threshold: int = 4                       # hours needing at least this many crew get the buffer


# =============================================================================
# 1. INPUTS: calendar, shifts, hourly requirement
# =============================================================================

def planning_days(p):
    year, month = int(p["year"]), int(p["month"])
    n = calendar.monthrange(year, month)[1]
    return [date(year, month, 1) + timedelta(days=i) for i in range(n)]


def shift_table(sc):
    """One row per shift letter: start, length, break offsets, overtime options."""
    return C.load_shifts(sc.shift_scenario).set_index("shift")


def shift_codes(shifts):
    """Every shift code the model may assign, e.g. A11 / A12 / A13: shift letter + break clock hour."""
    rows = []
    for s, r in shifts.iterrows():
        for off in r["break_offsets"]:
            brk = (r["start_hour"] + off) % 24
            rows.append(dict(shift=s, code=f"{s}{brk:02d}", break_offset=int(off), break_clock=int(brk)))
    return pd.DataFrame(rows)


def overtime_steps(shifts, cap):
    """(shift, step) pairs allowed: B1/B2 = 1st/2nd hour before the shift, A1/A2 = after."""
    steps = []
    for s, r in shifts.iterrows():
        steps += [(s, f"B{k}") for k in range(1, min(int(r["ot_before_max"]), cap) + 1)]
        steps += [(s, f"A{k}") for k in range(1, min(int(r["ot_after_max"]), cap) + 1)]
    return steps


def requirement(p, sc, days):
    """Crew needed in every hour of the month:
    max(min_crew, serving + support), serving = ceil(customers x minutes / 60 / utilization),
    support = 1 only when serving >= support_from_crew; plus the optional peak buffer."""
    demand = C.load_demand().set_index("hour")["weekday_customers"]
    rows = []
    for d, day in enumerate(days):
        weekend = day.weekday() >= 5
        for h in range(24):
            customers = demand[h] * (p["weekend_multiplier"] if weekend else 1.0)
            if h in sc.closed_hours:
                customers, need = 0.0, 0
            else:
                serving = math.ceil(customers * p["minutes_per_customer"] / 60 / p["target_utilization"])
                # one support crew (cleaning, restocking, drive-through runner) only in busy hours;
                # in quiet hours the serving crew does that work between customers
                support = int(p["support_crew"]) if serving >= p["support_from_crew"] else 0
                need = max(int(p["min_crew"]), serving + support)
                if sc.extra_crew_at_peak and need >= sc.peak_threshold:
                    need += sc.extra_crew_at_peak
            rows.append(dict(t=24 * d + h, day_index=d, date=day, weekday=day.strftime("%a"), clock_hour=h,
                             weekend=weekend, customers=customers, required=need))
    return pd.DataFrame(rows)


def code_hours(shift_row, break_offset, d):
    """Absolute hours t on the floor for a shift started on day d (the break hour excluded)."""
    t0 = 24 * d + int(shift_row["start_hour"])
    return [t0 + k for k in range(int(shift_row["length_hours"])) if k != break_offset]


def overtime_hour(shift_row, d, step):
    t0 = 24 * d + int(shift_row["start_hour"])
    k = int(step[1])
    return t0 - k if step[0] == "B" else t0 + int(shift_row["length_hours"]) + k - 1


def rest_conflicts(shifts, min_rest, steps):
    """Minimal pairs ((s1, a), (s2, b)) that break the rest rule: shift s1 on day d with `a` overtime
    hours after it, then shift s2 on day d+1 with `b` overtime hours before it (0 = the plain shift).
    A pair is kept only if a smaller overtime step on either side would be fine, so each conflict
    appears once."""
    after = {s: [0] + [int(k[1]) for (t, k) in steps if t == s and k[0] == "A"] for s in shifts.index}
    before = {s: [0] + [int(k[1]) for (t, k) in steps if t == s and k[0] == "B"] for s in shifts.index}
    pairs = []
    for s1, r1 in shifts.iterrows():
        for s2, r2 in shifts.iterrows():
            gap = 24 + r2["start_hour"] - (r1["start_hour"] + r1["length_hours"])
            bad = lambda a, b: gap - a - b < min_rest
            for a in after[s1]:
                for b in before[s2]:
                    if bad(a, b) and not (a and bad(a - 1, b)) and not (b and bad(a, b - 1)):
                        pairs.append(((s1, a), (s2, b)))
    return pairs


# =============================================================================
# 2. MODEL
# =============================================================================

def build(sc=None):
    """Build the MILP of one scenario. Returns (problem, handles); handles holds variables and inputs."""
    sc = sc or Scenario()
    p = {**C.base_params(), **sc.params}
    pol = sc.policies
    days = planning_days(p)
    D = range(len(days))
    T = 24 * len(days)
    shifts = shift_table(sc)
    S = list(shifts.index)
    codes = shift_codes(shifts)
    steps = overtime_steps(shifts, int(p["max_ot_hours_per_shift"]))
    req = requirement(p, sc, days)
    R = req.set_index("t")["required"].to_dict()
    night = "C" if "C" in S else None

    FT = [f"FT{i:02d}" for i in range(1, int(p["ft_pool"]) + 1)]
    PT = [f"PT{i:02d}" for i in range(1, int(p["pt_pool"]) + 1)]
    E = FT + PT
    stamp = [day.strftime("%Y%m%d") for day in days]
    prob = pulp.LpProblem(f"roster_{sc.name}", pulp.LpMinimize)

    # --- decision variables ------------------------------------------------
    y = {(e, d, s): pulp.LpVariable(f"y_{e}_{stamp[d]}_{s}", cat="Binary") for e in E for d in D for s in S}
    m = {(d, c): pulp.LpVariable(f"m_{stamp[d]}_{c}", lowBound=0, cat="Integer") for d in D for c in codes["code"]}
    u = {(e, d, s, k): pulp.LpVariable(f"u_{e}_{stamp[d]}_{s}_{k}", cat="Binary")
         for e in FT for d in D for (s, k) in steps}
    hire = {e: pulp.LpVariable(f"hire_{e}", cat="Binary") for e in E}
    otday = {(e, d): pulp.LpVariable(f"otday_{e}_{stamp[d]}", cat="Binary") for e in FT for d in D}
    under = {t: pulp.LpVariable(f"under_{t}", lowBound=0) for t in range(T)}
    over = {t: pulp.LpVariable(f"over_{t}", lowBound=0) for t in range(T)}
    nmax, nmin = pulp.LpVariable("night_max", lowBound=0), pulp.LpVariable("night_min", lowBound=0)
    wmax, wmin = pulp.LpVariable("days_max", lowBound=0), pulp.LpVariable("days_min", lowBound=0)
    otmax = pulp.LpVariable("overtime_max", lowBound=0)

    def w(e, d):                       # works at all on day d
        return pulp.lpSum(y[e, d, s] for s in S)

    def ot_hours(e, d):
        return pulp.lpSum(u[e, d, s, k] for (s, k) in steps) if e in FT else 0

    # --- objective (thousand Rp per month) --------------------------------
    k = 1 / SCALE
    ft_cost = p["monthly_wage"] * p["ft_loading"]
    hourly = p["monthly_wage"] / p["hourly_divisor"]
    pt_day = p["monthly_wage"] / p["pt_daily_divisor"] * p["pt_loading"]
    m1, m2 = p["ot_first_hour_multiplier"], p["ot_next_hour_multiplier"]
    costs = dict(
        full_time=pulp.lpSum(k * ft_cost * hire[e] for e in FT),
        daily_workers=pulp.lpSum(k * pt_day * w(e, d) for e in PT for d in D),
        # m2 x hourly for every overtime hour, minus (m2 - m1) x hourly once per overtime day:
        # the first hour of the day costs m1 x hourly, every later hour m2 x hourly
        overtime=pulp.lpSum(k * (m2 * hourly * ot_hours(e, d) - (m2 - m1) * hourly * otday[e, d])
                            for e in FT for d in D),
        night_allowance=(pulp.lpSum(k * p["night_allowance"] * y[e, d, night] for e in E for d in D)
                         if night else pulp.lpSum([])),
        under_cover=pulp.lpSum(k * p["under_cover_penalty"] * under[t] for t in range(T)),
        over_cover=pulp.lpSum(k * p["over_cover_penalty"] * over[t] for t in range(T)),
        fairness=k * (p["night_fairness_weight"] * (nmax - nmin) + p["workday_fairness_weight"] * (wmax - wmin)
                      + p["overtime_fairness_weight"] * otmax),
    )
    prob += pulp.lpSum(costs.values())

    # --- D2 break slots: crew on shift s on day d = crew over its break codes -----------------------
    for d in D:
        for s in S:
            prob += (pulp.lpSum(m[d, c] for c in codes.loc[codes["shift"] == s, "code"])
                     == pulp.lpSum(y[e, d, s] for e in E)), f"D2_{d}_{s}"

    # --- S1 coverage: crew on the floor + shortfall - surplus = requirement, every hour ---------------
    floor = {t: [] for t in range(T)}
    for d in D:
        for _, cr in codes.iterrows():
            for t in code_hours(shifts.loc[cr["shift"]], cr["break_offset"], d):
                if 0 <= t < T:
                    floor[t].append(m[d, cr["code"]])
    for (e, d, s, st), var in u.items():
        t = overtime_hour(shifts.loc[s], d, st)
        if 0 <= t < T:
            floor[t].append(var)
    for t in range(T):
        prob += pulp.lpSum(floor[t]) + under[t] - over[t] == R[t], f"S1_cover_{t}"

    rest = rest_conflicts(shifts, p["min_rest_hours"], steps)
    weekends = [(d, d + 1) for d in D if days[d].weekday() == 5 and d + 1 in D]
    big = len(days)

    for e in E:
        ft = e in FT
        for d in D:
            # H1 at most one shift per day; H2 only hired crew work
            prob += w(e, d) <= hire[e], f"H1_{e}_{d}"
        # H3 at most 5 work days in any 7 consecutive days (40-hour week)
        for d in range(len(days) - 6):
            prob += pulp.lpSum(w(e, d + i) for i in range(7)) <= p["max_work_days_per_7"], f"H3_{e}_{d}"
        # H7 minimum rest between consecutive shifts, overtime included
        for d in range(len(days) - 1):
            for (s1, a), (s2, b) in rest:
                if not ft and (a or b):
                    continue
                left = u[e, d, s1, f"A{a}"] if a else y[e, d, s1]
                right = u[e, d + 1, s2, f"B{b}"] if b else y[e, d + 1, s2]
                prob += left + right <= 1, f"H7_{e}_{d}_{s1}{a}_{s2}{b}"
        # P4 at most 3 night shifts in a row
        if night and pol["P4_max_consecutive_nights"]:
            n = int(p["max_consecutive_nights"])
            for d in range(len(days) - n):
                prob += pulp.lpSum(y[e, d + i, night] for i in range(n + 1)) <= n, f"P4_{e}_{d}"

        if not ft:
            # H8 a daily worker works fewer than 21 days in the month
            prob += pulp.lpSum(w(e, d) for d in D) <= p["pt_max_days"], f"H8_{e}"
            continue

        for d in D:
            for (s, st) in steps:
                # H4 overtime only on a worked shift; the 2nd hour only on top of the 1st
                prev = y[e, d, s] if st[1] == "1" else u[e, d, s, f"{st[0]}{int(st[1]) - 1}"]
                prob += u[e, d, s, st] <= prev, f"H4_{e}_{d}_{s}_{st}"
                # D1a overtime-day indicator is 1 when any overtime hour is worked
                prob += otday[e, d] >= u[e, d, s, st], f"D1a_{e}_{d}_{s}_{st}"
            # D1b ... and 0 when none is (H5, at most 2 h per shift, holds by the step definition)
            prob += otday[e, d] <= ot_hours(e, d), f"D1b_{e}_{d}"
        # H6 at most 18 overtime hours in any 7 consecutive days
        for d in range(len(days) - 6):
            prob += pulp.lpSum(ot_hours(e, d + i) for i in range(7)) <= p["max_ot_hours_per_7"], f"H6_{e}_{d}"
        # P1 every weekend, Saturday or Sunday off
        if pol["P1_weekend_off"]:
            for sat, sun in weekends:
                prob += w(e, sat) + w(e, sun) <= 1, f"P1_{e}_{sat}"
        # P2 at most 2 days off in a row (for hired crew)
        if pol["P2_max_consecutive_off"]:
            n = int(p["max_consecutive_days_off"])
            for d in range(len(days) - n):
                prob += pulp.lpSum(w(e, d + i) for i in range(n + 1)) >= hire[e], f"P2_{e}_{d}"
        # P3 no isolated work day (off - work - off)
        if pol["P3_no_isolated_workday"]:
            for d in range(1, len(days) - 1):
                prob += w(e, d) <= w(e, d - 1) + w(e, d + 1), f"P3_{e}_{d}"
        # P5 no overtime on two consecutive days
        if pol["P5_no_consecutive_overtime"]:
            for d in range(len(days) - 1):
                prob += otday[e, d] + otday[e, d + 1] <= 1, f"P5_{e}_{d}"
        # S2-S4 fairness among hired full-timers: spread of nights and work days, highest overtime
        nights = pulp.lpSum(y[e, d, night] for d in D) if night else 0
        workdays = pulp.lpSum(w(e, d) for d in D)
        prob += nmax >= nights, f"S2a_{e}"
        prob += nmin <= nights + big * (1 - hire[e]), f"S2b_{e}"
        prob += otmax >= pulp.lpSum(ot_hours(e, d) for d in D), f"S3_{e}"
        prob += wmax >= workdays, f"S4a_{e}"
        prob += wmin <= workdays + big * (1 - hire[e]), f"S4b_{e}"

    handles = dict(y=y, m=m, u=u, hire=hire, under=under, over=over, otday=otday, days=days, codes=codes,
                   shifts=shifts, steps=steps, req=req, FT=FT, PT=PT, params=p, scenario=sc, costs=costs)
    return prob, handles


# =============================================================================
# 2b. AGGREGATE MODEL: a relaxation that gives a lower bound and a staffing plan
# =============================================================================

def build_aggregate(sc=None):
    """The same model with people counted instead of named.

    n[d, s]  crew on shift s on day d, m[d, code] crew per break code, o[d, s, k] crew working
    overtime step k, H full-timers hired, q[d, s] daily workers. Every per-person rule becomes a
    valid inequality on counts (e.g. P1: crew on Saturday + crew on Sunday <= H, because nobody
    works both). Any personal roster gives counts that satisfy these, so this model is a
    RELAXATION of the full one: its optimum is a lower bound on the cost of every roster.
    It has a few thousand variables instead of tens of thousands and solves in seconds."""
    sc = sc or Scenario()
    p = {**C.base_params(), **sc.params}
    pol = sc.policies
    days = planning_days(p)
    D, T = range(len(days)), 24 * len(days)
    shifts = shift_table(sc)
    S = list(shifts.index)
    codes = shift_codes(shifts)
    steps = overtime_steps(shifts, int(p["max_ot_hours_per_shift"]))
    req = requirement(p, sc, days)
    R = req.set_index("t")["required"].to_dict()
    night = "C" if "C" in S else None
    n_ft, n_pt = int(p["ft_pool"]), int(p["pt_pool"])
    prob = pulp.LpProblem(f"aggregate_{sc.name}", pulp.LpMinimize)

    n = {(d, s): pulp.LpVariable(f"n_{d}_{s}", 0, n_ft, cat="Integer") for d in D for s in S}
    q = {(d, s): pulp.LpVariable(f"q_{d}_{s}", 0, n_pt, cat="Integer") for d in D for s in S}
    m = {(d, c): pulp.LpVariable(f"m_{d}_{c}", 0, cat="Integer") for d in D for c in codes["code"]}
    o = {(d, s, k): pulp.LpVariable(f"o_{d}_{s}_{k}", 0, n_ft, cat="Integer") for d in D for (s, k) in steps}
    H = pulp.LpVariable("H", 0, n_ft, cat="Integer")
    P = pulp.LpVariable("P", 0, n_pt, cat="Integer")
    under = {t: pulp.LpVariable(f"under_{t}", 0) for t in range(T)}
    over = {t: pulp.LpVariable(f"over_{t}", 0) for t in range(T)}

    k = 1 / SCALE
    hourly = p["monthly_wage"] / p["hourly_divisor"]
    pt_day = p["monthly_wage"] / p["pt_daily_divisor"] * p["pt_loading"]
    first = [(d, s, st) for (d, s, st) in o if st.endswith("1")]
    later = [(d, s, st) for (d, s, st) in o if not st.endswith("1")]
    costs = dict(
        full_time=k * p["monthly_wage"] * p["ft_loading"] * H,
        daily_workers=pulp.lpSum(k * pt_day * q[d, s] for d in D for s in S),
        overtime=pulp.lpSum(k * hourly * p["ot_first_hour_multiplier"] * o[i] for i in first)
        + pulp.lpSum(k * hourly * p["ot_next_hour_multiplier"] * o[i] for i in later),
        night_allowance=(pulp.lpSum(k * p["night_allowance"] * (n[d, night] + q[d, night]) for d in D)
                         if night else pulp.lpSum([])),
        under_cover=pulp.lpSum(k * p["under_cover_penalty"] * under[t] for t in range(T)),
        over_cover=pulp.lpSum(k * p["over_cover_penalty"] * over[t] for t in range(T)),
    )
    prob += pulp.lpSum(costs.values())

    def W(d):
        return pulp.lpSum(n[d, s] for s in S)

    def Q(d):
        return pulp.lpSum(q[d, s] for s in S)

    for d in D:
        for s in S:
            prob += pulp.lpSum(m[d, c] for c in codes.loc[codes["shift"] == s, "code"]) == n[d, s] + q[d, s]
        prob += W(d) <= H                                                    # H1
        prob += Q(d) <= P
    floor = {t: [] for t in range(T)}
    for d in D:
        for _, cr in codes.iterrows():
            for t in code_hours(shifts.loc[cr["shift"]], cr["break_offset"], d):
                if 0 <= t < T:
                    floor[t].append(m[d, cr["code"]])
    for (d, s, st), var in o.items():
        t = overtime_hour(shifts.loc[s], d, st)
        if 0 <= t < T:
            floor[t].append(var)
    for t in range(T):
        prob += pulp.lpSum(floor[t]) + under[t] - over[t] == R[t]          # S1
    for d in range(len(days) - 6):
        prob += pulp.lpSum(W(d + i) for i in range(7)) <= p["max_work_days_per_7"] * H        # H3
        prob += pulp.lpSum(Q(d + i) for i in range(7)) <= p["max_work_days_per_7"] * P
        prob += pulp.lpSum(o[d + i, s, st] for i in range(7) for (s, st) in steps) <= p["max_ot_hours_per_7"] * H
    prob += pulp.lpSum(Q(d) for d in D) <= p["pt_max_days"] * P                                # H8
    for (d, s, st) in o:                                                                       # H4
        prev = n[d, s] if st.endswith("1") else o[d, s, f"{st[0]}{int(st[1]) - 1}"]
        prob += o[d, s, st] <= prev
    # H7 rest: crew on B(d) cannot work A or C on d+1, crew on A(d) cannot work C on d+1, and so on
    rest = [(a, b) for (a, x), (b, y_) in rest_conflicts(shifts, p["min_rest_hours"], steps) if x == 0 and y_ == 0]
    for d in range(len(days) - 1):
        for s1 in S:
            banned = [s2 for (a, s2) in rest if a == s1]
            if banned:
                prob += n[d, s1] + q[d, s1] + pulp.lpSum(n[d + 1, s2] + q[d + 1, s2] for s2 in banned) <= H + P
    if pol["P1_weekend_off"]:
        for d in D:
            if days[d].weekday() == 5 and d + 1 in D:
                prob += W(d) + W(d + 1) <= H
    if pol["P2_max_consecutive_off"]:
        kk = int(p["max_consecutive_days_off"])
        for d in range(len(days) - kk):
            prob += pulp.lpSum(W(d + i) for i in range(kk + 1)) >= H
    if night and pol["P4_max_consecutive_nights"]:
        kk = int(p["max_consecutive_nights"])
        for d in range(len(days) - kk):
            prob += pulp.lpSum(n[d + i, night] + q[d + i, night] for i in range(kk + 1)) <= kk * (H + P)
    if pol["P5_no_consecutive_overtime"]:
        firsts = {d: pulp.lpSum(o[d, s, st] for (s, st) in steps if st.endswith("1")) for d in D}
        for d in range(len(days) - 1):
            prob += firsts[d] + firsts[d + 1] <= H
    return prob, dict(n=n, q=q, m=m, o=o, H=H, P=P, under=under, over=over, costs=costs, req=req,
                      days=days, shifts=shifts, codes=codes, steps=steps, params=p, scenario=sc)


def solve_aggregate(sc=None, time_limit=120, gap=0.0, msg=False):
    """Solve the aggregate relaxation with HiGHS. Returns its handles with the bound and plan."""
    prob, hd = build_aggregate(sc)
    t0 = time.time()
    prob.solve(pulp.HiGHS(msg=msg, timeLimit=time_limit, gapRel=gap))
    hd.update(problem=prob, status=pulp.LpStatus[prob.status], seconds=time.time() - t0,
              objective=pulp.value(prob.objective) * SCALE)
    return hd


# =============================================================================
# 3. STARTING ROSTER (warm start)
# =============================================================================

def starting_roster(hd, n_ft=None):
    """A simple valid roster to hand the solver as a first solution.

    Every full-timer keeps the same two days off every week, and the pair always touches the
    weekend: (Sat, Sun), (Sun, Mon) or (Fri, Sat). That alone satisfies H3, P1, P2 and P3.
    Crew are split into a morning group (A every work day), an afternoon group (B) and a night
    group (C C C B B: three nights, then two afternoons, which keeps P4 and the rest rule).
    The solver only has to improve it; without it HiGHS spends its whole time limit searching
    for any valid month."""
    p, days, shifts = hd["params"], hd["days"], hd["shifts"]
    S = list(shifts.index)
    req = hd["req"]
    if n_ft is None:
        # Lower bounds on head count: each crew member covers ~8 h on at most 5 days a week, and under P1
        # on at most one of Saturday / Sunday, so a weekend needs as many people as its two days' shifts.
        per_day = req.groupby("day_index")["required"].sum() / 8
        week = per_day.rolling(7).sum().max() / 5
        weekend = max(per_day[d] + per_day[d + 1] for d, day in enumerate(days)
                      if day.weekday() == 5 and d + 1 < len(days))
        n_ft = min(len(hd["FT"]), math.ceil(max(week, weekend) * 1.1))
    # Two days off every week; every pair contains exactly one weekend day, so each person works
    # exactly one of Saturday / Sunday. (Sat, Wed) and (Sun, Thu) split the week into blocks of 3 + 2.
    off_pairs = [(6, 0), (4, 5), (5, 2), (6, 3)]           # weekday numbers, Mon = 0
    night_pairs = [(6, 0), (4, 5)]                          # contiguous, so the C C C B B block works
    # split crew by the crew-hours each shift window needs
    load = {}
    for s, r in shifts.iterrows():
        hours = [(r["start_hour"] + k) % 24 for k in range(int(r["length_hours"]))]
        load[s] = req.loc[req["clock_hour"].isin(hours), "required"].sum()
    if "C" in S:          # the night group works C three days, then B two days
        groups = ["A", "B", "N"]
        share = {"A": load["A"], "B": load["B"] - 0.4 * load["C"], "N": load["C"] / 0.6}
    else:
        groups = list(S)
        share = {s: load[s] for s in S}
    total = sum(share.values())
    share = {g: v / total for g, v in share.items()}
    plan = []
    for g in groups:
        plan += [g] * round(share[g] * n_ft)
    plan = (plan + ["A"] * n_ft)[:n_ft]
    vals = {v.name: 0.0 for v in hd["problem"].variables()}
    for i, e in enumerate(hd["FT"][:n_ft]):
        vals[hd["hire"][e].name] = 1.0
        off = night_pairs[i % 2] if plan[i] == "N" else off_pairs[i % 4]
        work_index = 0
        for d, day in enumerate(days):
            wd = day.weekday()
            if wd in off:
                continue
            # position in this week's 5-day work block, counted from the day after the off pair
            pos = (wd - (off[1] + 1)) % 7
            s = plan[i] if plan[i] != "N" else ("C" if pos < 3 else "B")
            vals[hd["y"][e, d, s].name] = 1.0
            work_index += 1
    # break slots: spread each shift's crew evenly over its break codes, middle break first
    codes = hd["codes"]
    for d in range(len(days)):
        for s in S:
            n = int(sum(vals[hd["y"][e, d, s].name] for e in hd["FT"]))
            cs = list(codes.loc[codes["shift"] == s, "code"])
            order = [cs[1], cs[0], cs[2]] if len(cs) == 3 else cs
            for j in range(n):
                vals[hd["m"][d, order[j % len(order)]].name] += 1
    return complete_start(hd, vals)


def complete_start(hd, vals):
    """Fill the variables that follow from y, m, u and hire (overtime days, coverage slack, fairness
    bounds), so any roster becomes a consistent starting point for this scenario's model. Used for
    starting_roster() and for re-using one scenario's roster as the start of another."""
    days, shifts, codes = hd["days"], hd["shifts"], hd["codes"]
    D, S = range(len(days)), list(hd["shifts"].index)
    for e in hd["FT"]:
        for d in D:
            vals[hd["otday"][e, d].name] = float(any(vals.get(hd["u"][e, d, s, k].name, 0) > 0.5
                                                     for (s, k) in hd["steps"]))
    floor = {t: 0.0 for t in range(24 * len(days))}
    for d in D:
        for _, cr in codes.iterrows():
            for t in code_hours(shifts.loc[cr["shift"]], cr["break_offset"], d):
                if t in floor:
                    floor[t] += vals.get(hd["m"][d, cr["code"]].name, 0)
    for (e, d, s, k), var in hd["u"].items():
        t = overtime_hour(shifts.loc[s], d, k)
        if t in floor:
            floor[t] += vals.get(var.name, 0)
    for t, need in hd["req"].set_index("t")["required"].items():
        vals[hd["under"][t].name] = max(0.0, need - floor[t])
        vals[hd["over"][t].name] = max(0.0, floor[t] - need)
    hired = [e for e in hd["FT"] if vals.get(hd["hire"][e].name, 0) > 0.5] or hd["FT"][:1]
    nights = [sum(vals.get(hd["y"][e, d, "C"].name, 0) for d in D) if "C" in S else 0 for e in hired]
    workdays = [sum(vals.get(hd["y"][e, d, s].name, 0) for d in D for s in S) for e in hired]
    ot = [sum(vals.get(hd["u"][e, d, s, k].name, 0) for d in D for (s, k) in hd["steps"]) for e in hired]
    vals.update({"night_max": max(nights), "night_min": min(nights), "days_max": max(workdays),
                 "days_min": min(workdays), "overtime_max": max(ot)})
    return vals


# =============================================================================
# 4. SOLVE: large neighbourhood search with exact sub-problems
# =============================================================================

def solve(sc=None, time_limit=None, msg=False, seed=0, sub_time=None, start=None):
    """Solve one scenario.

    The whole month in one branch-and-bound run is too hard for an open-source solver: HiGHS
    spends minutes at the root node without improving the first roster. So the model is solved
    by large neighbourhood search (LNS), a standard method for big rosters:
      1. start from the valid roster of starting_roster(), or from `start` (the y / m / u / hire values
         of another scenario's roster, e.g. the baseline when one policy is relaxed);
      2. pick a neighbourhood, in turn: a few crew members for the whole month; two hired crew
         plus the daily workers or spare full-timers (so the head count or contract mix can change);
         or every crew member inside a 7-10 day window;
      3. fix every other person-variable at its current value and let HiGHS solve the remaining
         sub-problem of the SAME model (same constraints, same objective) exactly;
      4. keep the result if it is cheaper; repeat until the time budget is used.
    Every accepted roster is feasible for the full model, so the result is always valid.
    The model goes to HiGHS through an MPS file because PuLP cannot pass a starting solution.
    Returns the handles dict with the solution written into the PuLP variables."""
    import os
    import random
    import re
    import tempfile

    import highspy
    import numpy as np

    prob, hd = build(sc)
    hd["problem"] = prob
    p = hd["params"]
    budget = float(time_limit or p["solver_time_limit"])
    sub_time = float(sub_time or p["sub_problem_time"])
    rng = random.Random(seed)
    t0 = time.time()

    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "model.mps")
        prob.writeMPS(path)
        h = highspy.Highs()
        h.setOptionValue("output_flag", False)
        h.setOptionValue("mip_rel_gap", 0.0)
        h.readModel(path)
    lp = h.getLp()
    names = list(lp.col_names_)
    cost = np.array(lp.col_cost_)
    lb0, ub0 = np.array(lp.col_lower_), np.array(lp.col_upper_)
    stamp = {day.strftime("%Y%m%d"): d for d, day in enumerate(hd["days"])}

    # index the person-variables (y, u, otday, hire) by person and by day
    by_person, by_day, person_cols = {}, {}, []
    pat = re.compile(r"^(y|u|otday|hire)_((?:FT|PT)\d+)(?:_(\d{8}))?")
    for i, n in enumerate(names):
        mt = pat.match(n)
        if not mt:
            continue
        person_cols.append(i)
        by_person.setdefault(mt.group(2), []).append(i)
        if mt.group(3):
            by_day.setdefault(stamp[mt.group(3)], []).append(i)
    person_cols = np.array(person_cols)
    hire_col = {e: names.index(hd["hire"][e].name) for e in hd["FT"] + hd["PT"]}

    # the aggregate relaxation: a proven lower bound, and the head count to start from
    agg = solve_aggregate(sc)
    hd["lower_bound"] = agg["objective"]
    hd["aggregate"] = agg
    if start is None:
        start = starting_roster(hd, n_ft=min(len(hd["FT"]), int(round(agg["H"].value())) + 2))
    else:
        keep = re.compile(r"^(y|m|u|hire)_")
        start = complete_start(hd, {n: v for n, v in start.items() if keep.match(n)})
    x = np.array([float(start.get(n, 0.0)) for n in names])
    best = float(cost @ x)
    history = [(0.0, best * SCALE)]
    n_days = len(hd["days"])
    people = hd["FT"] + hd["PT"]
    it = 0
    while time.time() - t0 < budget:
        it += 1
        free = set()
        hired = [e for e in people if x[hire_col[e]] > 0.5]
        spare = [e for e in people if x[hire_col[e]] < 0.5]
        kind = it % 3
        if kind == 1:   # a few people, whole month: mostly hired crew, sometimes an unhired one
            pick = rng.sample(hired, min(len(hired), 4))
            if spare:
                pick += rng.sample(spare, min(len(spare), 2))
            for e in pick:
                free.update(by_person[e])
        elif kind == 2:  # head count / contract swap: 2 hired crew with every daily worker (or 3 spare
            # full-timers when there are none), so one person can be replaced, added or removed
            pt = [e for e in hd["PT"]]
            pick = rng.sample(hired, min(len(hired), 2))
            pick += rng.sample(pt, min(len(pt), 4)) if pt else rng.sample(spare, min(len(spare), 3))
            for e in set(pick):
                free.update(by_person[e])
        else:           # everyone inside a window of days
            span = rng.randint(7, 10)
            d0 = rng.randint(0, n_days - span)
            for d in range(d0, d0 + span):
                free.update(by_day[d])
        fixed = np.array([i for i in person_cols if i not in free], dtype=np.int32)
        h.changeColsBounds(len(fixed), fixed, x[fixed], x[fixed])
        sol = highspy.HighsSolution()
        sol.col_value = list(x)
        h.setSolution(sol)
        h.setOptionValue("time_limit", float(min(sub_time, max(1.0, budget - (time.time() - t0)))))
        h.run()
        if h.getInfo().primal_solution_status == 2:            # a feasible solution exists
            cand = np.array(h.getSolution().col_value)
            val = float(cost @ cand)
            if val < best - 1e-6:
                x, best = cand, val
                history.append((time.time() - t0, best * SCALE))
        h.changeColsBounds(len(fixed), fixed, lb0[fixed], ub0[fixed])
        if msg:
            print(f"iter {it:3d}  {time.time() - t0:6.1f}s  objective Rp{best * SCALE / 1e6:,.2f}M")

    values = dict(zip(names, x))
    hd["values"] = values
    for v in prob.variables():
        v.varValue = values.get(v.name)
    hd.update(status="feasible (LNS)", seconds=time.time() - t0, objective=best * SCALE, iterations=it,
              gap=1 - hd["lower_bound"] / (best * SCALE),
              history=pd.DataFrame(history, columns=["seconds", "objective"]),
              n_variables=len(names), n_constraints=h.getNumRow())
    return hd


def lp_bound(sc=None, time_limit=600):
    """Lower bound on the cost of any roster: the LP relaxation of the full model.
    Used to report how far the LNS roster can be from the true optimum."""
    import os
    import tempfile

    import highspy
    prob, hd = build(sc)
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "model.mps")
        prob.writeMPS(path)
        h = highspy.Highs()
        h.setOptionValue("output_flag", False)
        h.setOptionValue("time_limit", float(time_limit))
        h.setOptionValue("solve_relaxation", True)
        h.readModel(path)
    h.run()
    return h.getInfo().objective_function_value * SCALE
