"""
erlang.py
Erlang C (the M/M/c queue): the closed-form calculator a business analyst
uses to size a service desk, here applied to one stage of the restaurant at
a time (the cashier lanes, the kiosks, or the kitchen).

Why Erlang C, and why only per stage: it answers "with c servers and this
demand, what share of customers wait more than t seconds?" instantly and
transparently, which is exactly what a staffing plan needs. But it assumes
a single queue, Poisson arrivals, exponential service times and customers
who never give up. The restaurant is two queues in a row (order, then
kitchen), so Erlang C can only check each stage against its own target;
the end-to-end promise ("food within 10 minutes") is checked by the
simulation in simulation.py.

Notation (all times in seconds, rates per second inside the formulas):
  lam    arrival rate (customers per HOUR at the public API, for readability)
  mean_s mean service time in seconds; mu = 1 / mean_s
  c      number of servers
  a      offered load = lam / mu (in Erlangs); rho = a / c is utilization

Formulas:
  Erlang B by recursion: B(0) = 1, B(k) = a B(k-1) / (k + a B(k-1))
  Erlang C:  C = c B / (c - a (1 - B))                (probability of waiting)
  Service level:  P(W <= t) = 1 - C exp(-(c mu - lam) t)
  Mean wait:      Wq = C / (c mu - lam)

Optional variability correction (Allen-Cunneen style): real service times
vary less than exponential ones (CV < 1). Scaling the waiting time by
k = (1 + cv^2) / 2 gives a quick M/G/c approximation. The planning in this
project uses plain Erlang C (cv = 1, the conservative choice); the
corrected version is only shown next to the simulation to explain the gap.
"""

import math


def erlang_c(c, a):
    """Probability that an arriving customer has to wait (1.0 if the stage is overloaded)."""
    if c <= 0 or a >= c:
        return 1.0
    b = 1.0
    for k in range(1, c + 1):
        b = a * b / (k + a * b)
    return c * b / (c - a * (1 - b))


def utilization(lam, mean_s, c):
    return (lam / 3600.0) * mean_s / c if c > 0 else math.inf


def service_level(lam, mean_s, c, t, cv=1.0):
    """Share of customers who start service within t seconds."""
    if lam <= 0:
        return 1.0
    lam_s, mu = lam / 3600.0, 1.0 / mean_s
    a = lam_s / mu
    if c <= 0 or a >= c:
        return 0.0
    k = (1 + cv ** 2) / 2
    return 1 - erlang_c(c, a) * math.exp(-(c * mu - lam_s) * t / k)


def prob_wait_longer(lam, mean_s, c, t, cv=1.0):
    """P(W > t). When the stage is overloaded, the excess share of demand (1 - c / a) is returned instead."""
    if lam <= 0:
        return 0.0
    a = (lam / 3600.0) * mean_s
    if c <= 0:
        return 1.0
    if a >= c:
        return 1 - c / a
    return 1 - service_level(lam, mean_s, c, t, cv)


def mean_wait(lam, mean_s, c, cv=1.0):
    """Average wait before service starts, in seconds (inf if overloaded)."""
    if lam <= 0:
        return 0.0
    lam_s, mu = lam / 3600.0, 1.0 / mean_s
    a = lam_s / mu
    if c <= 0 or a >= c:
        return math.inf
    k = (1 + cv ** 2) / 2
    return erlang_c(c, a) / (c * mu - lam_s) * k


def capacity(mean_s, c):
    """Maximum sustainable arrival rate (customers per hour) before the queue grows without limit."""
    return c * 3600.0 / mean_s


def min_servers(lam, mean_s, t, level, c_min=1, c_max=50, cv=1.0):
    """Smallest c in [c_min, c_max] meeting P(W <= t) >= level, or None if even c_max fails."""
    for c in range(c_min, c_max + 1):
        if service_level(lam, mean_s, c, t, cv) >= level:
            return c
    return None


def stage_metrics(lam, mean_s, c, t, cv=1.0):
    """Every Erlang C number for one stage, as a dict."""
    a = (lam / 3600.0) * mean_s
    return {
        "arrivals_per_hour": lam,
        "mean_service_s": mean_s,
        "servers": c,
        "utilization": utilization(lam, mean_s, c),
        "p_wait": erlang_c(c, a) if lam > 0 else 0.0,
        "mean_wait_s": mean_wait(lam, mean_s, c, cv),
        "service_level": service_level(lam, mean_s, c, t, cv),
        "capacity_per_hour": capacity(mean_s, c) if c > 0 else 0.0,
    }
