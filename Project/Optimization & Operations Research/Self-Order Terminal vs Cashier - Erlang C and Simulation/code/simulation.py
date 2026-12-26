"""
simulation.py
Discrete-event simulation of the full customer journey, used to check what
Erlang C cannot: two queues in a row, two customer segments, order size
driving both stages, realistic (less-than-exponential) service-time
variability, and a crew that changes hour by hour.

Why a hand-written simulation instead of SimPy: both stages are first-come
first-served queues without blocking, so the journey can be computed
exactly in two passes. Pass 1 serves every customer at the ordering
channel in arrival order; pass 2 serves the resulting orders at the kitchen
in the order they arrive there. In each pass a customer goes to whichever
on-duty server can start them earliest. This handles a crew size that
changes every hour (which a SimPy Resource cannot do directly) and runs a
whole operating day in milliseconds.

Common random numbers: every random draw that describes a CUSTOMER (when
they arrive, segment, cash or card, kiosk adopter or not, base basket,
upsell acceptance, standardized service-time noise) is made once per
replication and shared by every configuration. Configurations therefore
face the same customers, and differences between them are not sampling
noise.

Service times are Gamma distributed with the configured coefficient of
variation (CV); Erlang C implicitly assumes CV = 1.
"""

import heapq

import numpy as np
import pandas as pd

import store_model


# =============================================================================
# 1. CUSTOMERS
# =============================================================================

def draw_customers(rng, segments, order_sizes, p):
    """
    One replication's customers. `segments` is a list of (start_s, end_s, customers_per_hour):
    arrivals are Poisson with a rate that is constant inside each segment.
    Every column is configuration-independent (common random numbers).
    """
    times = []
    for start, end, lam in segments:
        n = rng.poisson(lam * (end - start) / 3600.0)
        times.append(np.sort(rng.uniform(start, end, n)))
    t = np.concatenate(times) if times else np.array([])
    n = len(t)
    shape_o = 1.0 / p["order_time_cv"] ** 2
    shape_k = 1.0 / p["kitchen_time_cv"] ** 2
    return pd.DataFrame({
        "arrival": t,
        "undecided": rng.random(n) < p["undecided_share"],
        "u_cash": rng.random(n),
        "u_adopt": rng.random(n),
        "u_upsell": rng.random(n),
        "base_items": rng.choice(order_sizes["items"].to_numpy(), size=n,
                                 p=order_sizes["probability"].to_numpy()),
        "z_order": rng.gamma(shape_o, 1.0 / shape_o, n),     # mean 1, CV = order_time_cv
        "z_kitchen": rng.gamma(shape_k, 1.0 / shape_k, n),   # mean 1, CV = kitchen_time_cv
    })


def apply_configuration(cust, p, kiosks, order_sizes):
    """Route customers and set their basket and service times for one configuration."""
    c = cust.copy()
    cash = c["u_cash"] < p["cash_share"]
    to_kiosk = (kiosks > 0) & ~cash & (c["u_adopt"] < p["kiosk_adoption"])
    c["channel"] = np.where(to_kiosk, "kiosk", "cashier")

    m0 = store_model.mean_items(order_sizes)
    uplift = p["kiosk_item_uplift"]
    items = c["base_items"].to_numpy().copy()
    if uplift >= 0:
        items = items + (to_kiosk & (c["u_upsell"] < uplift * m0)).to_numpy()
    else:
        # A negative basket effect: drop one item from multi-item kiosk orders, scaled so
        # the mean basket falls by exactly |uplift|.
        p_multi = float(order_sizes.loc[order_sizes["items"] > 1, "probability"].sum())
        drop = to_kiosk & (c["base_items"] > 1) & (c["u_upsell"] < -uplift * m0 / p_multi)
        items = items - drop.to_numpy()
    c["items"] = items

    u = c["undecided"]
    mean_order = np.where(
        to_kiosk,
        np.where(u, p["kiosk_time_undecided"], p["kiosk_time_decided"]),
        np.where(u, p["cashier_time_undecided"], p["cashier_time_decided"]),
    )
    c["order_time"] = mean_order * c["z_order"]
    c["kitchen_time"] = (p["kitchen_base_seconds"] + p["kitchen_per_item_seconds"] * c["items"]) * c["z_kitchen"]
    return c


# =============================================================================
# 2. FIRST-COME FIRST-SERVED STAGE
# =============================================================================

def _fcfs_constant(arrivals, services, servers, balk=None):
    """
    Start times at a stage with a fixed number of servers (heap of server free times).
    With `balk`, a customer whose wait would exceed it leaves (start = NaN) and uses no server.
    """
    free = [0.0] * servers
    heapq.heapify(free)
    starts = np.empty(len(arrivals))
    for i, (a, s) in enumerate(zip(arrivals, services)):
        f = free[0]
        st = a if a > f else f
        if balk is not None and st - a > balk:
            starts[i] = np.nan
            continue
        heapq.heapreplace(free, st + s)
        starts[i] = st
    return starts


def _fcfs_schedule(arrivals, services, staff, t0, slot=3600.0, balk=None):
    """
    Start times when the number of servers changes every `slot` seconds.
    staff[h] servers are on duty in slot h; server k works the slots where staff[h] > k.
    A server finishes the customer in hand even if their slot ends. After the last slot
    the last slot's crew stays on to clear the queue.
    """
    staff = np.asarray(staff, dtype=int)
    n_slots, n_srv = len(staff), int(staff.max())
    free = np.zeros(n_srv)

    def next_on_duty(k, t):
        h = int((t - t0) // slot)
        if h < 0:
            h, t = 0, t0
        while h < n_slots and staff[h] <= k:
            h += 1
            t = t0 + h * slot
        if h >= n_slots:
            return t if staff[-1] > k else np.inf
        return t

    starts = np.empty(len(arrivals))
    for i, (a, s) in enumerate(zip(arrivals, services)):
        best, best_k = np.inf, 0
        for k in range(n_srv):
            st = next_on_duty(k, max(a, free[k]))
            if st < best:
                best, best_k = st, k
        if balk is not None and best - a > balk:
            starts[i] = np.nan
            continue
        starts[i] = best
        free[best_k] = best + s
    return starts


def _serve(arrivals, services, servers, t0, balk=None):
    if len(arrivals) == 0:
        return np.array([])
    if np.isscalar(servers):
        return _fcfs_constant(arrivals, services, int(servers), balk)
    return _fcfs_schedule(arrivals, services, servers, t0, balk=balk)


# =============================================================================
# 3. ONE RUN
# =============================================================================

def run(cust, p, kiosks, order_sizes, cashiers, kitchen, t0=0.0, walk_aways=False):
    """
    Simulate one configuration on one set of customers.
    cashiers, kitchen: a number (fixed crew) or a list with one value per hour from t0.
    walk_aways: if True, customers facing an order wait above balk_wait_seconds leave.
    Returns one row per customer with waits, total time and revenue (lost = True for walk-aways).
    """
    balk = p["balk_wait_seconds"] if walk_aways else None
    c = apply_configuration(cust, p, kiosks, order_sizes)
    c["order_start"] = np.nan
    for channel, servers in (("cashier", cashiers), ("kiosk", kiosks)):
        idx = c.index[c["channel"] == channel]
        if len(idx):
            c.loc[idx, "order_start"] = _serve(c.loc[idx, "arrival"].to_numpy(),
                                               c.loc[idx, "order_time"].to_numpy(), servers, t0, balk)
    c["lost"] = c["order_start"].isna()
    c["order_end"] = c["order_start"] + c["order_time"]
    k = c[~c["lost"]].sort_values("order_end")
    c.loc[k.index, "kitchen_start"] = _serve(k["order_end"].to_numpy(), k["kitchen_time"].to_numpy(), kitchen, t0)
    c["kitchen_end"] = c["kitchen_start"] + c["kitchen_time"]
    c["order_wait"] = c["order_start"] - c["arrival"]
    c["kitchen_wait"] = c["kitchen_start"] - c["order_end"]
    c["total_time"] = c["kitchen_end"] - c["arrival"]
    c["revenue"] = np.where(c["lost"], 0.0, c["items"] * p["price_per_item"])
    return c[["arrival", "channel", "undecided", "items", "order_time", "kitchen_time",
              "order_wait", "kitchen_wait", "total_time", "revenue", "lost"]]


def summarize(sim, p, warmup_s=0.0):
    """Service-level metrics of one run (served customers), ignoring arrivals during warm-up."""
    allc = sim[sim["arrival"] >= warmup_s]
    s = allc[~allc["lost"]]
    return {
        "customers": len(allc),
        "lost_share": float(allc["lost"].mean()) if len(allc) else 0.0,
        "order_service_level": float((s["order_wait"] <= p["sla_order_wait_seconds"]).mean()),
        "kitchen_service_level": float((s["kitchen_wait"] <= p["sla_kitchen_wait_seconds"]).mean()),
        "end_to_end_within_promise": float((s["total_time"] <= p["sla_end_to_end_seconds"]).mean()),
        "p95_total_s": float(s["total_time"].quantile(0.95)),
        "mean_total_s": float(s["total_time"].mean()),
        "mean_order_wait_s": float(s["order_wait"].mean()),
        "mean_kitchen_wait_s": float(s["kitchen_wait"].mean()),
        "revenue": float(s["revenue"].sum()),
    }


def ci95(values):
    """(mean, half-width of a 95% confidence interval) over replications."""
    v = np.asarray(values, dtype=float)
    if len(v) < 2:
        return float(v.mean()), 0.0
    return float(v.mean()), float(1.96 * v.std(ddof=1) / np.sqrt(len(v)))
