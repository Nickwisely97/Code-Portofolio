"""
config.py
Paths, data loaders and result folders for the 24-hour restaurant staffing
project.

Why a separate module: every number the model uses lives in data/*.csv, not
in the code. Changing an assumption, a shift time or a policy means editing
a CSV and re-running the notebook; the code never needs to change. This
module is the only place that knows where those files are.
"""

import os

import pandas as pd

CODE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(CODE_DIR)
DATA_DIR = os.path.join(PROJECT_DIR, "data")
RESULT_DIR = os.path.join(PROJECT_DIR, "result")

# One result folder per experiment, so outputs of different questions never mix.
STAGES = {
    "baseline": "01_baseline_roster",
    "policy": "02_policy_cost",
    "contract": "03_contract_mix",
    "hours": "04_opening_hours",
    "absence": "05_absence",
}


def load_assumptions():
    """Every model parameter with its tested range and source."""
    return pd.read_csv(os.path.join(DATA_DIR, "assumptions.csv"))


def base_params(assumptions=None):
    """Parameter name -> base value, as floats."""
    a = load_assumptions() if assumptions is None else assumptions
    return dict(zip(a["parameter"], a["value"].astype(float)))


def load_shifts(scenario="open_24h"):
    """Shift definitions of one opening-hours scenario."""
    s = pd.read_csv(os.path.join(DATA_DIR, "shifts.csv"))
    s = s[s["scenario"] == scenario].copy()
    s["break_offsets"] = s["break_offsets"].astype(str).str.split("|").apply(lambda v: [int(x) for x in v])
    return s.reset_index(drop=True)


def load_demand():
    """Weekday customers per clock hour, 0-23."""
    return pd.read_csv(os.path.join(DATA_DIR, "demand_profile.csv"))


def load_constraints():
    """The constraint catalogue: every hard and soft rule with its equation."""
    return pd.read_csv(os.path.join(DATA_DIR, "constraints.csv"))


def stage_dir(stage):
    path = os.path.join(RESULT_DIR, STAGES[stage])
    os.makedirs(path, exist_ok=True)
    return path


def save_table(df, stage, filename):
    path = os.path.join(stage_dir(stage), filename)
    df.to_csv(path, index=False)
    return path
