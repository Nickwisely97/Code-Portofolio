"""
chart_style.py
Shared matplotlib look for every figure in this portfolio, the chart-side
twin of report_template.py.

Why this exists: each project used to style its own charts (seaborn
whitegrid here, a dark dashboard theme there, plain matplotlib defaults
elsewhere), so the portfolio had no consistent visual voice and several
figures fell back on the default blue/orange palette. Loading one style
file from every project means a figure from any project looks like it came
from the same author, and it matches the executive decks it gets pasted
into.

Usage, from a project's code/ folder (module or notebook):

    import os, sys
    sys.path.insert(0, os.path.join("..", "..", "..", "Executive_Report_Template"))
    import chart_style
    chart_style.use()

Then pick colors by meaning instead of hard-coding hex values:

    ax.plot(x, y, color=chart_style.ACCENT)       # the series that matters
    ax.plot(x, y2, color=chart_style.MUTED)       # context / comparison
    ax.bar(..., color=chart_style.highlight(labels, "Jakarta"))

The same "../../../Executive_Report_Template" layout assumption as
report_template.py applies: Project/<Category>/<Project Name>/code/.
"""

import os

import matplotlib.pyplot as plt

STYLE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "portfolio.mplstyle")

# Same tokens as report_template.py, with a leading "#" for matplotlib.
INK = "#1E2328"
ACCENT = "#2F6F73"
MUTED = "#B8B3A9"       # context series and non-highlighted bars
GRID = "#E4E1DA"
BAD = "#A4473B"          # "raises risk", "breaches SLA"
GOOD = "#5E7D3A"         # "lowers risk", "meets SLA"
CYCLE = ["#2F6F73", "#1E2328", "#A4473B", "#7D8C4A", "#8E8A83", "#7A5C7E"]

# Diverging and sequential maps that stay readable in greyscale.
CMAP_SEQ = "cividis"
CMAP_DIV = "BrBG"


def use():
    """Apply the portfolio style to every figure created after this call."""
    plt.style.use(STYLE_PATH)


def highlight(labels, focus, color=ACCENT, other=MUTED):
    """One color per label: `color` for the label(s) in focus, `other` for the rest."""
    focus = {focus} if isinstance(focus, str) else set(focus)
    return [color if lab in focus else other for lab in labels]
