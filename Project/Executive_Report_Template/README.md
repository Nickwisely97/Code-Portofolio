# Executive Report Template

Shared design system for every project's executive PowerPoint report: colors, layout constants, and the building blocks (slide header/footer, stat cards, eyebrows, panels, tables, footnotes). Not a project on its own; every project that builds an executive report imports from here instead of redefining the same helpers locally. The folder also holds the matching chart style, so figures and decks share one look.

## Why this exists
Five projects build an executive report with it: Headcount Attrition, Temperature Forecast, Self-Order Terminal vs Cashier, 24-Hour Restaurant Staffing, and Snake and Ladder. Keeping the PowerPoint building blocks in one module means:
- A visual change (font size, color, spacing) made here applies to every project's next report build.
- Each project's own `report_builder.py` contains only what's specific to it: which numbers, which charts, how many slides, in what order.

## What's here
- `report_template.py`: the shared module. See its docstring for the exact API (`new_presentation`, `new_slide`, `add_stat_card`, `add_eyebrow`, `add_panel`, `add_table`, `add_footnote`, `save_report`, plus the color/layout constants `INK`, `ACCENT`, `BODY_CLR`, `SLIDE_W`, `MARGIN`, etc.).
- `chart_style.py` + `portfolio.mplstyle`: the matplotlib side of the same design. `chart_style.use()` applies it; `chart_style.ACCENT`, `MUTED`, `BAD`, `GOOD` and `highlight(labels, focus)` pick colors by meaning instead of by hex code.

## Design choices
- One ink color (`INK`, near-black) and one accent (`ACCENT`, muted teal). Each slide or chart highlights one thing in the accent; everything else stays ink or warm grey.
- Plain white slides. Stat cards and panels have no filled box, only a short rule on top.
- Georgia for slide titles, Calibri for body text. Calibri is kept because every layout was sized for its width.
- Section labels are in sentence case, not ALL CAPS.

## How a project uses it
A project's `code/report_builder.py` adds this folder to `sys.path` (relative to its own file location, so it works regardless of the notebook's working directory), imports the shared primitives, defines its own `KICKER`/`FOOTER` strings and slide content, and calls `save_report(...)` at the end instead of hand-rolling the `result/slides/<name>_<date>.pptx` path itself:

```python
import os, sys
_TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "Executive_Report_Template")
sys.path.insert(0, _TEMPLATE_DIR)
from report_template import (
    INK, ACCENT, BODY_CLR, LABEL_CLR, SLIDE_W, MARGIN,
    new_presentation, new_slide, add_stat_card, add_eyebrow, add_panel,
    add_table, save_report,
)

KICKER = "<Project name>"
FOOTER = "<Method>, <one-line tagline>"

def build_executive_report(..., output_dir):
    prs = new_presentation()
    s1 = new_slide(prs, KICKER, FOOTER, "Summary", 1, total_pages)
    # ...project-specific slide content...
    return save_report(prs, output_dir, "Executive_<Project>_Report")
```

The `../../../Executive_Report_Template` path assumes the standard layout `Project/<Category>/<Project Name>/code/report_builder.py`: three levels up from `code/` reaches `Project/`, where this folder lives as a sibling of every category folder (`Forecasting & Predictive Modeling/`, `Segmentation & Recommendation/`, `Game Analysis/`, etc.).

## Requirements
`python-pptx` (already listed in every project's own `requirements.txt` that uses this).
