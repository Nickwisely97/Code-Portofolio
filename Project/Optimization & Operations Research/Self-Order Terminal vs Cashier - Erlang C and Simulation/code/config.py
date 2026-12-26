"""
config.py
Loads every input of the analysis from data/ and hands it to the rest of
the code as plain Python objects.

Why this exists: the business case rests on assumptions (how long people
take to order, how much a kiosk lifts the basket, what a kiosk costs), and
a reader should be able to find and change all of them in ONE place. That
place is data/assumptions.csv: one row per assumption, with a base value, a
low/high range for the sensitivity analysis, and the public source behind
it. Nothing numeric about the store is hard-coded in the modules.

Files read:
  data/assumptions.csv            parameter, group, value, low, high, unit, description, source
  data/configurations.csv         front-end designs compared (A cashier-only, B hybrid, C kiosk-first)
  data/demand_profile.csv         customers per hour, 07:00-23:00
  data/order_size_distribution.csv  items per order and their probability

Outputs are written per analysis stage, so the result of each question
stays separate:
  result/01_erlang_capacity/      what today's crew can handle (Erlang C)
  result/02_erlang_vs_simulation/ where Erlang C is right and where it is not
  result/03_operating_day/        hour-by-hour staffing plan, daily P&L, simulation check
  result/04_sensitivity/          tornado chart, break-even map, demand growth
  result/05_financial/            monthly P&L and kiosk payback
  result/slides/                  executive deck
"""

import os

import pandas as pd

CODE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(CODE_DIR, "..", "data")
RESULT_DIR = os.path.join(CODE_DIR, "..", "result")

STAGES = {
    "capacity": "01_erlang_capacity",
    "validation": "02_erlang_vs_simulation",
    "day": "03_operating_day",
    "sensitivity": "04_sensitivity",
    "financial": "05_financial",
}


def load_assumptions():
    """The full assumptions table (one row per parameter)."""
    return pd.read_csv(os.path.join(DATA_DIR, "assumptions.csv"))


def base_params(assumptions=None):
    """{parameter: base value} for every row of assumptions.csv."""
    a = load_assumptions() if assumptions is None else assumptions
    return dict(zip(a["parameter"], a["value"].astype(float)))


def load_configurations():
    return pd.read_csv(os.path.join(DATA_DIR, "configurations.csv"))


def load_demand():
    return pd.read_csv(os.path.join(DATA_DIR, "demand_profile.csv"))


def load_order_sizes():
    return pd.read_csv(os.path.join(DATA_DIR, "order_size_distribution.csv"))


def stage_dir(stage):
    """result/<NN_stage>/, created if needed. `stage` is a key of STAGES or 'slides'."""
    name = STAGES.get(stage, stage)
    path = os.path.join(RESULT_DIR, name)
    os.makedirs(path, exist_ok=True)
    return path


def save_table(df, stage, filename):
    path = os.path.join(stage_dir(stage), filename)
    df.to_csv(path, index=False)
    return path
