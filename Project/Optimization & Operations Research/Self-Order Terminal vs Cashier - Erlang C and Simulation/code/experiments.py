"""
experiments.py
The five analysis stages of the project, one function each. Every function
returns DataFrames AND writes them to its own result/<NN_stage>/ folder, so
the notebook stays short and each question's output stays separate.

  Stage 1  capacity_sweep        What can today's crew handle? (Erlang C, fixed crew)
  Stage 2  validation_sweep      Where is Erlang C right, and where not? (vs simulation)
  Stage 3  operating_day         Hour-by-hour Erlang C staffing plan, daily P&L,
                                 and a simulation check that the plan keeps the promise
  Stage 4  tornado / break_even_grid / demand_growth
                                 Which assumption decides the answer, and where
                                 kiosks stop paying off
  Stage 5  financial_summary     Monthly P&L and kiosk payback

Why the money comes from the Erlang C plan and not from the simulation:
in this model every customer is eventually served, so revenue does not
depend on queueing. What queueing changes is HOW MANY CREW each hour needs
to keep the promise, and that is exactly what an Erlang C staffing plan
produces. The simulation's job is to prove that the plan really keeps the
promise once the real-world effects Erlang C ignores are added back.
"""

import numpy as np
import pandas as pd

import config
import erlang
import simulation as sim
import store_model as sm


# =============================================================================
# STAGE 1: CAPACITY OF TODAY'S CREW (ERLANG C)
# =============================================================================

def capacity_sweep(p, configs, order_sizes, lambdas):
    rows = [sm.evaluate_fixed_crew(lam, p, cfg, order_sizes)
            for _, cfg in configs.iterrows() for lam in lambdas]
    sweep = pd.DataFrame(rows)

    ceilings = []
    for _, cfg in configs.iterrows():
        s = sweep[sweep["config"] == cfg["config"]]
        ok = s[s["meets_sla"]]
        loads = sm.channel_loads(100.0, p, cfg["kiosks"], order_sizes)
        stage_caps = {
            "cashier": erlang.capacity(loads["cashier"][1], int(cfg["fixed_cashiers"])) / (loads["cashier"][0] / 100.0),
            "kiosk": (erlang.capacity(loads["kiosk"][1], int(cfg["kiosks"])) / (loads["kiosk"][0] / 100.0)
                      if cfg["kiosks"] else np.inf),
            "kitchen": erlang.capacity(loads["kitchen"][1], int(cfg["fixed_kitchen"])),
        }
        bottleneck = min(stage_caps, key=stage_caps.get)
        ceilings.append({
            "config": cfg["config"], "name": cfg["name"],
            "crew": int(cfg["fixed_cashiers"]) + int(cfg["fixed_kitchen"]),
            "max_customers_meeting_sla": float(ok["arrivals_per_hour"].max()) if len(ok) else 0.0,
            "cashier_ceiling": stage_caps["cashier"], "kiosk_ceiling": stage_caps["kiosk"],
            "kitchen_ceiling": stage_caps["kitchen"],
            "bottleneck": bottleneck, "hard_ceiling": stage_caps[bottleneck],
        })
    ceilings = pd.DataFrame(ceilings)
    config.save_table(sweep, "capacity", "erlang_sweep_fixed_crew.csv")
    config.save_table(ceilings, "capacity", "capacity_ceilings.csv")
    return sweep, ceilings


# =============================================================================
# STAGE 2: ERLANG C VS SIMULATION
# =============================================================================

def validation_sweep(p, configs, order_sizes, lambdas, reps=10, hours=40, warmup_hours=4, seed=7):
    rows = []
    for lam in lambdas:
        customers = [sim.draw_customers(np.random.default_rng([seed, int(lam), r]),
                                        [(0, hours * 3600, lam)], order_sizes, p) for r in range(reps)]
        for _, cfg in configs.iterrows():
            classic = sm.evaluate_fixed_crew(lam, p, cfg, order_sizes)
            corrected = sm.evaluate_fixed_crew(lam, p, cfg, order_sizes,
                                               cv_order=p["order_time_cv"], cv_kitchen=p["kitchen_time_cv"])
            runs = [sim.summarize(sim.run(c, p, cfg["kiosks"], order_sizes,
                                          cfg["fixed_cashiers"], cfg["fixed_kitchen"]), p, warmup_hours * 3600)
                    for c in customers]
            row = {"config": cfg["config"], "arrivals_per_hour": lam,
                   "erlang_order_sl": classic["order_service_level"],
                   "erlang_kitchen_sl": classic["kitchen_service_level"],
                   "corrected_order_sl": corrected["order_service_level"],
                   "corrected_kitchen_sl": corrected["kitchen_service_level"]}
            for metric in ("order_service_level", "kitchen_service_level", "end_to_end_within_promise", "p95_total_s"):
                m, h = sim.ci95([r[metric] for r in runs])
                row[f"sim_{metric}"], row[f"sim_{metric}_ci"] = m, h
            rows.append(row)
    out = pd.DataFrame(rows)
    config.save_table(out, "validation", "erlang_vs_simulation.csv")
    return out


# =============================================================================
# STAGE 3: OPERATING DAY
# =============================================================================

def _day_segments(demand):
    return [(i * 3600, (i + 1) * 3600, float(r["customers_per_hour"])) for i, (_, r) in enumerate(demand.iterrows())]


def operating_day(p, configs, demand, order_sizes, reps=30, seed=11):
    """Erlang C plans (classic and variability-corrected), their P&L, and a simulation check of each."""
    plans, pnls = [], []
    for corrected in (False, True):
        plan, pnl = sm.compare_configs(p, configs, demand, order_sizes, corrected)
        label = "corrected" if corrected else "classic"
        plan["plan"], pnl["plan"] = label, label
        plans.append(plan)
        pnls.append(pnl)
    plans, pnl = pd.concat(plans, ignore_index=True), pd.concat(pnls, ignore_index=True)

    segments = _day_segments(demand)
    customers = [sim.draw_customers(np.random.default_rng([seed, r]), segments, order_sizes, p) for r in range(reps)]
    day_rows, hour_rows = [], []
    for (label, cfg_id), plan in plans.groupby(["plan", "config"]):
        cfg = configs.set_index("config").loc[cfg_id]
        for r, cust in enumerate(customers):
            run = sim.run(cust, p, int(cfg["kiosks"]), order_sizes,
                          plan["cashiers"].tolist(), plan["kitchen"].tolist(), walk_aways=True)
            s = sim.summarize(run, p)
            s.update(plan=label, config=cfg_id, rep=r)
            day_rows.append(s)
            run["hour"] = demand["hour"].iloc[0] + (run["arrival"] // 3600).astype(int)
            h = run.groupby("hour").agg(
                order_sl=("order_wait", lambda x: (x <= p["sla_order_wait_seconds"]).mean()),
                kitchen_sl=("kitchen_wait", lambda x: (x <= p["sla_kitchen_wait_seconds"]).mean()),
                within_promise=("total_time", lambda x: (x <= p["sla_end_to_end_seconds"]).mean()),
                p95_total_s=("total_time", lambda x: x.quantile(0.95)),
            ).reset_index()
            h["plan"], h["config"], h["rep"] = label, cfg_id, r
            hour_rows.append(h)
    sim_days = pd.DataFrame(day_rows)
    sim_hours = pd.concat(hour_rows, ignore_index=True).groupby(["plan", "config", "hour"]).mean(numeric_only=True).reset_index()

    check = sim_days.groupby(["plan", "config"]).agg(
        order_sl=("order_service_level", "mean"), kitchen_sl=("kitchen_service_level", "mean"),
        within_promise=("end_to_end_within_promise", "mean"),
        within_promise_worst_day=("end_to_end_within_promise", "min"),
        p95_total_s=("p95_total_s", "mean"), sim_lost_share=("lost_share", "mean"),
        sim_revenue=("revenue", "mean")).reset_index()
    check["keeps_promise"] = check["within_promise"] >= p["sla_end_to_end_level"]
    pnl = pnl.merge(check, on=["plan", "config"])

    config.save_table(plans, "day", "staffing_plan_by_hour.csv")
    config.save_table(pnl, "day", "daily_pnl_and_simulation_check.csv")
    config.save_table(sim_hours, "day", "simulation_by_hour.csv")
    return plans, pnl, sim_hours


# =============================================================================
# STAGE 4: SENSITIVITY
# =============================================================================

def _advantage(p, configs, demand, order_sizes, kiosk_config):
    """Daily contribution of `kiosk_config` minus cashier-only (A), plus feasibility."""
    _, pnl = sm.compare_configs(p, configs, demand, order_sizes)
    pnl = pnl.set_index("config")
    return (pnl.loc[kiosk_config, "contribution"] - pnl.loc["A", "contribution"],
            int(pnl["infeasible_hours"].sum()))


def tornado(p, assumptions, configs, demand, order_sizes, kiosk_config):
    base, _ = _advantage(p, configs, demand, order_sizes, kiosk_config)
    rows = []
    for _, a in assumptions.iterrows():
        if a["low"] == a["high"]:
            continue
        res = {}
        for side in ("low", "high"):
            q = dict(p)
            q[a["parameter"]] = float(a[side])
            res[side], _ = _advantage(q, configs, demand, order_sizes, kiosk_config)
        rows.append({"parameter": a["parameter"], "description": a["description"], "unit": a["unit"],
                     "low_value": a["low"], "base_value": a["value"], "high_value": a["high"],
                     "advantage_at_low": res["low"], "advantage_at_high": res["high"],
                     "swing": abs(res["high"] - res["low"])})
    out = pd.DataFrame(rows).sort_values("swing", ascending=False).reset_index(drop=True)
    out["base_advantage"] = base
    config.save_table(out, "sensitivity", f"tornado_{kiosk_config}_vs_A.csv")
    return out


def break_even_grid(p, configs, demand, order_sizes, x_param, x_values, y_param, y_values, kiosk_config):
    rows = []
    for x in x_values:
        for y in y_values:
            q = dict(p)
            q[x_param], q[y_param] = float(x), float(y)
            adv, infeasible = _advantage(q, configs, demand, order_sizes, kiosk_config)
            rows.append({x_param: x, y_param: y, "advantage": adv, "infeasible_hours": infeasible})
    out = pd.DataFrame(rows)
    config.save_table(out, "sensitivity", f"break_even_{kiosk_config}_{x_param}_x_{y_param}.csv")
    return out


def demand_growth(p, configs, demand, order_sizes, multipliers):
    rows = []
    for m in multipliers:
        d = demand.copy()
        d["customers_per_hour"] = d["customers_per_hour"] * m
        _, pnl = sm.compare_configs(p, configs, d, order_sizes)
        pnl["demand_multiplier"] = m
        pnl["peak_customers_per_hour"] = float(d["customers_per_hour"].max())
        rows.append(pnl)
    out = pd.concat(rows, ignore_index=True)
    config.save_table(out, "sensitivity", "demand_growth.csv")
    return out


# =============================================================================
# STAGE 5: FINANCIAL
# =============================================================================

def financial_summary(p, pnl_classic, configs):
    """Monthly P&L per configuration and payback of the kiosk investment versus cashier-only."""
    days = p["open_days_per_month"]
    fx = p["usd_idr"]
    base = pnl_classic.set_index("config")
    rows = []
    for _, cfg in configs.iterrows():
        r = base.loc[cfg["config"]]
        k = int(cfg["kiosks"])
        depreciation = k * p["kiosk_hardware_usd"] * fx / p["kiosk_life_months"]
        software = k * p["kiosk_software_usd_month"] * fx
        monthly = {
            "config": cfg["config"], "name": cfg["name"],
            "revenue": r["revenue"] * days, "gross_profit": r["gross_profit"] * days,
            "labor_cost": r["labor_cost"] * days, "kiosk_software": software,
            "kiosk_depreciation": depreciation, "contribution": r["contribution"] * days,
            "capex": k * p["kiosk_hardware_usd"] * fx,
        }
        rows.append(monthly)
    out = pd.DataFrame(rows)
    a = out.set_index("config").loc["A"]
    # Cash view: depreciation is not a cash cost, so add it back before comparing with the upfront spend.
    cash_gain = (out["contribution"] + out["kiosk_depreciation"]) - (a["contribution"] + a["kiosk_depreciation"])
    out["monthly_cash_gain_vs_A"] = cash_gain
    out["payback_months"] = np.where((out["capex"] > 0) & (cash_gain > 0), out["capex"] / cash_gain, np.nan)
    config.save_table(out, "financial", "monthly_pnl_and_payback.csv")
    return out


def payback_by_uplift(p, configs, demand, order_sizes, uplifts):
    """Kiosk payback (months) for each basket-uplift scenario, since uplift is the assumption that decides the case."""
    rows = []
    for u in uplifts:
        q = dict(p)
        q["kiosk_item_uplift"] = float(u)
        _, pnl = sm.compare_configs(q, configs, demand, order_sizes)
        fin = financial_summary(q, pnl, configs)
        for _, r in fin.iterrows():
            if r["capex"] > 0:
                rows.append({"kiosk_item_uplift": u, "config": r["config"],
                             "monthly_cash_gain_vs_A": r["monthly_cash_gain_vs_A"],
                             "payback_months": r["payback_months"]})
    out = pd.DataFrame(rows)
    config.save_table(out, "financial", "payback_by_uplift.csv")
    financial_summary(p, sm.compare_configs(p, configs, demand, order_sizes)[1], configs)  # restore base-case table
    return out


def break_even_uplift(p, configs, demand, order_sizes, kiosk_config, lo=-0.2, hi=0.5, tol=1e-4):
    """Basket uplift at which `kiosk_config` earns exactly as much as cashier-only (bisection)."""
    def adv(u):
        q = dict(p)
        q["kiosk_item_uplift"] = u
        return _advantage(q, configs, demand, order_sizes, kiosk_config)[0]
    if adv(lo) > 0 or adv(hi) < 0:
        return np.nan
    while hi - lo > tol:
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if adv(mid) < 0 else (lo, mid)
    return (lo + hi) / 2
