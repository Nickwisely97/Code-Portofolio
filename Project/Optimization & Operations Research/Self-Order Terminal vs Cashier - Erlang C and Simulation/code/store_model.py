"""
store_model.py
The business logic of one restaurant: who goes to which ordering channel,
how long each stage takes on average, how many crew each hour needs
(sized with Erlang C), and what that costs and earns.

Why this is separate from erlang.py and simulation.py: both the Erlang C
plan and the simulation must describe the SAME store. Keeping the channel
split, the service-time means and the money in one module guarantees that
the two methods differ only in how they treat queues, not in their inputs.

How customers are routed (identical in the simulation):
  - cash payers always use a cashier (kiosks are cashless)
  - of the rest, a share `kiosk_adoption` uses a kiosk if the store has any
  - everyone else uses a cashier
Because a random split of a Poisson stream is again Poisson, each channel
is its own M/M/c queue, which is what lets Erlang C size them separately.

Customer segments: a share `undecided_share` arrives without knowing what
to order. They take longer everywhere, but much longer at a kiosk, where
nobody can recommend anything. The segment mix is the same in both
channels (no self-selection), which is a simplification noted in the README.

Walk-aways: a customer who would wait longer than `balk_wait_seconds` to
order leaves without buying. Erlang C gives that share directly as
P(W > balk). This is what turns a slow kiosk into lost money: the crew plan
keeps the targets, but a stage running close to its limit still sheds
sales in its tail.

Basket: a kiosk order gets one extra item with probability
uplift x mean_items, so the mean basket grows by exactly `kiosk_item_uplift`.
Extra items mean extra revenue AND extra kitchen time.
"""

import numpy as np
import pandas as pd

import erlang


# =============================================================================
# 1. CHANNEL LOADS
# =============================================================================

def mean_items(order_sizes):
    return float((order_sizes["items"] * order_sizes["probability"]).sum())


def kiosk_share(p, kiosks):
    """Share of all customers who order at a kiosk."""
    return (1 - p["cash_share"]) * p["kiosk_adoption"] if kiosks > 0 else 0.0


def channel_loads(lam, p, kiosks, order_sizes):
    """
    Arrival rate and mean service time of each stage at `lam` customers/hour.

    Returns {"cashier": (lam, mean_s), "kiosk": (lam, mean_s), "kitchen": (lam, mean_s),
             "items_per_order": blended mean items}.
    """
    u = p["undecided_share"]
    m0 = mean_items(order_sizes)
    ks = kiosk_share(p, kiosks)
    cash_t = (1 - u) * p["cashier_time_decided"] + u * p["cashier_time_undecided"]
    kiosk_t = (1 - u) * p["kiosk_time_decided"] + u * p["kiosk_time_undecided"]
    items = (1 - ks) * m0 + ks * m0 * (1 + p["kiosk_item_uplift"])
    kitchen_t = p["kitchen_base_seconds"] + p["kitchen_per_item_seconds"] * items
    return {
        "cashier": (lam * (1 - ks), cash_t),
        "kiosk": (lam * ks, kiosk_t),
        "kitchen": (lam, kitchen_t),
        "items_per_order": items,
    }


# =============================================================================
# 2. ERLANG C: FIXED CREW AND HOUR-BY-HOUR PLAN
# =============================================================================

def evaluate_fixed_crew(lam, p, cfg, order_sizes, cv_order=1.0, cv_kitchen=1.0):
    """Erlang C metrics for one configuration with a fixed crew (cashiers, kiosks, kitchen)."""
    loads = channel_loads(lam, p, cfg["kiosks"], order_sizes)
    servers = {"cashier": int(cfg["fixed_cashiers"]), "kiosk": int(cfg["kiosks"]),
               "kitchen": int(cfg["fixed_kitchen"])}
    out = {"config": cfg["config"], "arrivals_per_hour": lam}
    sl_order, weight = 0.0, 0.0
    for stage in ("cashier", "kiosk", "kitchen"):
        lam_s, mean_s = loads[stage]
        c = servers[stage]
        if lam_s <= 0:
            continue
        t = p["sla_kitchen_wait_seconds"] if stage == "kitchen" else p["sla_order_wait_seconds"]
        cv = cv_kitchen if stage == "kitchen" else cv_order
        m = erlang.stage_metrics(lam_s, mean_s, c, t, cv)
        for k, v in m.items():
            if k != "arrivals_per_hour":
                out[f"{stage}_{k}"] = v
        if stage != "kitchen":
            sl_order += lam_s * m["service_level"]
            weight += lam_s
    out["order_service_level"] = sl_order / weight if weight else 1.0
    out["kitchen_service_level"] = out.get("kitchen_service_level", 1.0)
    out["meets_sla"] = (out["order_service_level"] >= p["sla_order_level"]
                        and out["kitchen_service_level"] >= p["sla_kitchen_level"])
    return out


def hourly_plan(p, cfg, demand, order_sizes, corrected=False):
    """
    Erlang C staffing plan: for every open hour, the fewest cashiers and
    kitchen stations that meet both stage targets, given the fixed kiosks.

    corrected=False is classic Erlang C (exponential service, CV = 1).
    corrected=True scales waits by (1 + CV^2) / 2 using the CVs in the
    assumptions, i.e. plans for the variability the simulation actually has.

    An hour is flagged infeasible if a stage cannot meet its target within
    its physical limit (counter lanes, kitchen stations, or the kiosks).
    """
    rows = []
    for _, d in demand.iterrows():
        lam = float(d["customers_per_hour"])
        loads = channel_loads(lam, p, cfg["kiosks"], order_sizes)
        t_o, t_k = p["sla_order_wait_seconds"], p["sla_kitchen_wait_seconds"]
        cv_o = p["order_time_cv"] if corrected else 1.0
        cv_k = p["kitchen_time_cv"] if corrected else 1.0
        lam_c, mean_c = loads["cashier"]
        cashiers = erlang.min_servers(lam_c, mean_c, t_o, p["sla_order_level"],
                                      c_min=1, c_max=int(cfg["max_cashier_lanes"]), cv=cv_o)
        kitchen = erlang.min_servers(lam, loads["kitchen"][1], t_k, p["sla_kitchen_level"],
                                     c_min=int(p["min_kitchen_stations"]), c_max=int(p["max_kitchen_stations"]), cv=cv_k)
        lam_k, mean_k = loads["kiosk"]
        kiosk_sl = erlang.service_level(lam_k, mean_k, int(cfg["kiosks"]), t_o, cv_o) if lam_k > 0 else 1.0
        feasible = cashiers is not None and kitchen is not None and kiosk_sl >= p["sla_order_level"]
        balk = p["balk_wait_seconds"]
        m0 = mean_items(order_sizes)
        # Staff to the target first; then open another lane only while the sales it saves
        # (gross profit of customers who would otherwise walk away) beat one crew-hour.
        c_used = cashiers if cashiers is not None else int(cfg["max_cashier_lanes"])
        while c_used < int(cfg["max_cashier_lanes"]):
            saved = lam_c * (erlang.prob_wait_longer(lam_c, mean_c, c_used, balk, cv_o)
                             - erlang.prob_wait_longer(lam_c, mean_c, c_used + 1, balk, cv_o))
            if saved * m0 * p["price_per_item"] * p["gross_margin"] <= labor_cost_per_hour(p):
                break
            c_used += 1
        cashiers = c_used if cashiers is not None else None
        lost_c = erlang.prob_wait_longer(lam_c, mean_c, c_used, balk, cv_o)
        lost_k = erlang.prob_wait_longer(lam_k, mean_k, int(cfg["kiosks"]), balk, cv_o) if lam_k > 0 else 0.0
        served_items = (lam_c * (1 - lost_c) * m0
                        + lam_k * (1 - lost_k) * m0 * (1 + p["kiosk_item_uplift"]))
        rows.append({
            "config": cfg["config"], "hour": int(d["hour"]), "customers": lam,
            "cashiers": c_used,
            "kitchen": kitchen if kitchen is not None else int(p["max_kitchen_stations"]),
            "kiosks": int(cfg["kiosks"]),
            "cashier_utilization": erlang.utilization(lam_c, mean_c, c_used),
            "kiosk_utilization": erlang.utilization(lam_k, mean_k, cfg["kiosks"]) if cfg["kiosks"] else np.nan,
            "kitchen_utilization": erlang.utilization(lam, loads["kitchen"][1], kitchen or p["max_kitchen_stations"]),
            "items_per_order": loads["items_per_order"],
            "lost_customers": lam_c * lost_c + lam_k * lost_k,
            "served_items": served_items,
            "feasible": feasible,
        })
    return pd.DataFrame(rows)


# =============================================================================
# 3. MONEY
# =============================================================================

def labor_cost_per_hour(p):
    return p["monthly_wage"] * p["wage_loading"] / p["hours_per_month"]


def kiosk_cost_per_month(p):
    """Depreciation + software for ONE kiosk, in IDR per month."""
    return (p["kiosk_hardware_usd"] / p["kiosk_life_months"] + p["kiosk_software_usd_month"]) * p["usd_idr"]


def daily_pnl(plan, p):
    """One day's revenue, costs and contribution from an hour-by-hour plan (one configuration)."""
    open_hours = len(plan)
    kiosks = int(plan["kiosks"].iloc[0])
    revenue = float(plan["served_items"].sum() * p["price_per_item"])
    lost = float(plan["lost_customers"].sum())
    lost_revenue = float((plan["customers"] * plan["items_per_order"]).sum() * p["price_per_item"]) - revenue
    crew_hours = float(plan["cashiers"].sum() + plan["kitchen"].sum()
                       + (p["kiosk_host_staff"] * open_hours if kiosks else 0))
    labor = crew_hours * labor_cost_per_hour(p)
    kiosk = kiosks * kiosk_cost_per_month(p) / p["open_days_per_month"]
    gross = revenue * p["gross_margin"]
    orders = float(plan["customers"].sum()) - lost
    return {
        "config": plan["config"].iloc[0],
        "orders": orders,
        "lost_customers": lost,
        "lost_revenue": lost_revenue,
        "revenue": revenue,
        "gross_profit": gross,
        "crew_hours": crew_hours,
        "labor_cost": labor,
        "kiosk_cost": kiosk,
        "contribution": gross - labor - kiosk,
        "cost_per_order": (labor + kiosk) / orders,
        "avg_check": revenue / orders,
        "infeasible_hours": int((~plan["feasible"]).sum()),
        "peak_kitchen": int(plan["kitchen"].max()),
    }


def compare_configs(p, configs, demand, order_sizes, corrected=False):
    """Daily P&L of every configuration plus the hour-by-hour plans behind it."""
    plans = pd.concat([hourly_plan(p, cfg, demand, order_sizes, corrected) for _, cfg in configs.iterrows()],
                      ignore_index=True)
    pnl = pd.DataFrame([daily_pnl(g, p) for _, g in plans.groupby("config", sort=True)])
    return plans, pnl
