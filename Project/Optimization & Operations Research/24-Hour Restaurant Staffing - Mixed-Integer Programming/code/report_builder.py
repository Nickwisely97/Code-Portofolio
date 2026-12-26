"""
report_builder.py
Executive PowerPoint for the 24-hour staffing case, built on the
portfolio's shared design system (Project/Executive_Report_Template).

Why the deck is written as questions: it sits in a portfolio, so a reader
may open it cold or jump straight to one slide. Every content slide is
titled with the question it answers, and the line under the title gives
the answer in plain words. Titles and answer lines alone tell the story;
the chart under them is the evidence.

Why the answers are computed: each answer line is built from the same
results as the chart under it, so re-running the model with different
assumptions rewrites the answers too.

Sections:
  Cover, the answer on one slide, contents
  1  The question     : why 24-hour staffing is hard, how shifts and rules are set up
  2  Baseline roster  : how many crew, where it is short, legal and fair, cost of full coverage
  3  Experiments      : policy costs, daily workers, closing at night, absences
  4  Recommendation
  Appendix            : how the model works, how close to optimal the roster is
"""

import os
import sys

from pptx.enum.text import PP_ALIGN
from pptx.util import Inches

_TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "Executive_Report_Template")
sys.path.insert(0, _TEMPLATE_DIR)
from report_template import (  # noqa: E402
    INK, ACCENT, BODY_CLR, LABEL_CLR, DIVIDER, FOOTER_CLR, HEAD_FONT, SLIDE_W, MARGIN,
    new_presentation, new_slide, add_text, add_stat_card, add_panel, add_table,
    add_footnote, save_report, _rect,
)

import config as C  # noqa: E402

KICKER = "24-hour restaurant staffing"
TOTAL = 21
CONTENT_W = SLIDE_W - 2 * MARGIN
BODY_TOP = 2.05

SECTIONS = {
    0: ("Overview", []),
    1: ("The question", ["Why is staffing a 24-hour restaurant hard?", "How are the shifts and rules set up?"]),
    2: ("Baseline roster", ["How many crew does the month need?", "Where is the roster short?",
                            "Is the roster legal and fair?", "What would full coverage cost?"]),
    3: ("Experiments", ["Which company policy costs the most?", "Do daily workers make the roster cheaper?",
                        "Should the restaurant close at night?", "How much do absences hurt?"]),
    4: ("Recommendation", ["What should the restaurant do?"]),
    "A": ("Appendix: method", ["How does the model work?", "How close to the best possible roster is this?"]),
}


def _rp(x, digits=1):
    sign = "-" if x < 0 else ""
    return f"{sign}Rp{abs(x) / 1e6:,.{digits}f}M"


def _picture(slide, path, left, top, max_w, max_h):
    pic = slide.shapes.add_picture(path, Inches(left), Inches(top), width=Inches(max_w))
    if pic.height > Inches(max_h):
        ratio = Inches(max_h) / pic.height
        pic.height = Inches(max_h)
        pic.width = int(pic.width * ratio)
    return pic


def _section_label(key):
    name = SECTIONS[key][0]
    return name if key in ("A", 0) else f"{key}. {name}"


class _Deck:
    def __init__(self):
        self.prs = new_presentation()
        self.page = 0

    def _next(self):
        self.page += 1
        return self.page

    def content(self, section, question, answer):
        s = new_slide(self.prs, KICKER, _section_label(section), question, self._next(), TOTAL)
        add_text(s, MARGIN, 1.42, CONTENT_W, 0.55, [(answer, 15, True, ACCENT, False)])
        return s

    def section(self, key):
        name, questions = SECTIONS[key]
        s = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        n = self._next()
        add_text(s, MARGIN, 1.7, 3, 1.0, [("Appendix" if key == "A" else f"0{key}", 40, False, ACCENT, False)],
                 font=HEAD_FONT)
        add_text(s, MARGIN, 2.6, CONTENT_W, 0.9, [("How the analysis works" if key == "A" else name, 34, False, INK, False)],
                 font=HEAD_FONT)
        _rect(s, MARGIN, 3.55, 0.6, 0.035, ACCENT)
        add_text(s, MARGIN, 3.75, CONTENT_W, 2.6, [("Questions in this section", 12, True, LABEL_CLR, False)]
                 + [(q, 16, False, BODY_CLR, False) for q in questions], space_after=8)
        _rect(s, MARGIN, 6.83, CONTENT_W, 0.01, DIVIDER)
        add_text(s, MARGIN, 6.94, 7.6, 0.28, [(KICKER, 10, False, FOOTER_CLR, False)])
        add_text(s, 8.39, 6.94, 1.11, 0.28, [(f"{n} / {TOTAL}", 10, False, FOOTER_CLR, False)], align=PP_ALIGN.RIGHT)
        return s


def _column(slide, left, top, width, heading, lines, accent=ACCENT, size=13, height=3.6):
    add_panel(slide, left, top, width, height, accent=accent)
    add_text(slide, left, top + 0.12, width, height,
             [(heading, 14, True, accent, False)] + [(l, size, False, BODY_CLR, False) for l in lines], space_after=8)


def build_executive_report(r, figures, output_dir):
    """
    r       : dict of results from the notebook (STEP 11 lists the keys).
    figures : dict of figure paths, same keys as the notebook's FIG dict.
    """
    d = _Deck()
    p = C.base_params()
    k = r["kpis"]
    cov = r["coverage"]
    pol = r["policy"].set_index("policy")
    single = pol.drop(index=["none (baseline)", "all"])
    top_pol = single["saving_per_month"].idxmax()
    top = single.loc[top_pol]
    allp = pol.loc["all"]
    mix = r["mix"].set_index("pt_pool")
    best_pt = mix["objective"].idxmin()
    hrs = r["hours"].iloc[1]
    ab = r["absence"]
    short = cov.groupby("clock_hour")["under"].sum()
    total_short = max(short.sum(), 1)
    weekend_short = cov.loc[cov["weekend"], "under"].sum() / total_short
    meal = short[short.index.isin(range(10, 22))]
    meal_share = meal.sum() / total_short
    night_share_short = short[short.index.isin(range(0, 8))].sum() / total_short
    peak_list = ", ".join(f"{h:02d}:00" for h in sorted(meal[meal > 0].sort_values(ascending=False).head(3).index))
    trade = r["trade"].sort_values("coverage")
    full = trade.iloc[-1]
    base_trade = r["trade"].loc[r["trade"]["under_cover_penalty"] == p["under_cover_penalty"]].iloc[0]
    comp = r["compliance"]
    n_rules = int((comp["status"] != "not applied").sum())
    n_ok = int((comp["status"] == "ok").sum())
    close_wins = hrs["net_gain_from_closing"] > 0

    # --- 1. Cover ----------------------------------------------------------
    s = d.prs.slides.add_slide(d.prs.slide_layouts[6])
    d._next()
    add_text(s, MARGIN, 0.9, 4, 0.4, [("Business case study", 13, True, ACCENT, False)])
    add_text(s, MARGIN, 1.35, CONTENT_W, 2.0, [("How many crew does a 24-hour restaurant need, and which rules make it "
                                               "expensive?", 34, False, INK, False)], font=HEAD_FONT)
    _rect(s, MARGIN, 3.6, 0.6, 0.035, ACCENT)
    add_text(s, MARGIN, 3.8, 8.4, 1.5, [
        ("A month-long roster for a quick-service restaurant that never closes: who works which shift, with which break, "
         "on every day of January 2027, under Indonesian labor law and the company's own policies.", 16, False,
         BODY_CLR, False)])
    add_text(s, MARGIN, 5.55, 8.6, 1.0, [
        ("Method: mixed-integer linear programming (HiGHS), with a proven lower bound", 12, False, LABEL_CLR, False),
        ("Data: a synthetic store; every assumption comes from a public source listed in the project README", 12, False,
         LABEL_CLR, False)], space_after=4)

    # --- 2. The answer -----------------------------------------------------
    s = d.content(0, "What does the month need?",
                  f"{k['full_time']:.0f} full-time crew for {_rp(k['labor_cost'], 0)} a month; the costliest rule is "
                  f"\"{_policy_short(top_pol)}\".")
    w = (CONTENT_W - 2 * 0.3) / 3
    cards = [
        (f"{k['full_time']:.0f} crew", f"full-timers cover {k['coverage']:.0%} of the {k['required_crew_hours']:,.0f} "
                                       "crew-hours needed"),
        (_rp(k["labor_cost"], 0), f"labor cost per month, {k['labor_cost_share']:.0%} of sales"),
        (_rp(top["saving_per_month"], 0), f"a month: the cost of the costliest policy, "
                                          f"\"{_policy_short(top_pol)}\""),
    ]
    for i, (v, lab) in enumerate(cards):
        add_stat_card(s, MARGIN + i * (w + 0.3), BODY_TOP + 0.15, v, lab, width=w, height=1.7, value_size=28, label_size=13)
    add_text(s, MARGIN, 4.3, CONTENT_W, 0.3, [("Why", 13, True, LABEL_CLR, False)])
    lines = [
        f"Fixed 9-hour shifts cannot follow short peaks: {meal_share:.0%} of the shortfall falls in meal hours "
        f"({peak_list}).",
        (f"Daily workers on weekends save {_rp(mix.loc[best_pt, 'saving_per_month'], 0)} a month with up to "
         f"{best_pt:.0f} of them." if best_pt else "Daily workers do not lower the cost."),
        (f"Closing 01:00-07:00 would save {_rp(hrs['labor_saving'], 0)} of labor but lose "
         f"{_rp(hrs['lost_gross_profit'], 0)} of gross profit, so staying open pays." if not close_wins else
         f"Closing 01:00-07:00 saves {_rp(hrs['labor_saving'], 0)} of labor and loses only "
         f"{_rp(hrs['lost_gross_profit'], 0)} of gross profit."),
    ]
    add_text(s, MARGIN, 4.65, CONTENT_W, 2.1, [(f"•  {l}", 14, False, BODY_CLR, False) for l in lines], space_after=8)

    # --- 3. Contents -------------------------------------------------------
    s = d.content(0, "What is in this deck?", "Each slide title is a question; the line under it is the answer.")
    rows = [(1, "The question", "4-6"), (2, "Baseline roster", "7-11"), (3, "Experiments", "12-16"),
            (4, "Recommendation", "17-18"), ("A", "Appendix: how the analysis works", "19-21")]
    y = BODY_TOP + 0.1
    for key, name, pages in rows:
        _rect(s, MARGIN, y, CONTENT_W, 0.01, DIVIDER)
        add_text(s, MARGIN, y + 0.12, 0.9, 0.5, [("A" if key == "A" else f"0{key}", 20, False, ACCENT, False)], font=HEAD_FONT)
        add_text(s, MARGIN + 0.9, y + 0.12, 6.6, 0.9, [(name, 15, True, INK, False),
                                                       ("  ·  ".join(SECTIONS[key][1]), 11, False, LABEL_CLR, False)],
                 space_after=2)
        add_text(s, 8.4, y + 0.14, 1.1, 0.4, [(f"slides {pages}", 11, False, LABEL_CLR, False)], align=PP_ALIGN.RIGHT)
        y += 0.88

    # === 1. The question ==================================================
    d.section(1)
    night_share = r["hours"].iloc[0]["night_sales_share"]
    s = d.content(1, "Why is staffing a 24-hour restaurant hard?",
                  "Demand has two sharp peaks and a long quiet night, but shifts are 9 hours and rules are many.")
    _column(s, MARGIN, BODY_TOP + 0.1, 2.85, "Demand", [
        f"{cov['customers'].sum():,.0f} customers in January, peaks at 12:00 and 18:00-19:00.",
        f"Only {night_share:.0%} come between 01:00 and 07:00, yet at least 2 crew must be on duty.",
        f"Weekends are {p['weekend_multiplier'] - 1:.0%} busier."], height=4.2)
    _column(s, MARGIN + 3.07, BODY_TOP + 0.1, 2.85, "Law", [
        "40-hour week: at most 5 work days in any 7.",
        "Overtime: at most 18 h a week, paid 1.5x for the first hour, 2x after.",
        "Daily workers: fewer than 21 days a month."], accent=INK, height=4.2)
    _column(s, MARGIN + 6.14, BODY_TOP + 0.1, 2.86, "Company policy", [
        "Saturday or Sunday off every weekend.",
        "At most 2 days off in a row, no isolated work day.",
        "At most 3 nights in a row, no overtime two days running."], accent=INK, height=4.2)

    s = d.content(1, "How are the shifts and rules set up?",
                  "Three 9-hour shifts that overlap by an hour; each shift code also fixes the break hour.")
    add_table(s, MARGIN, BODY_TOP + 0.1, CONTENT_W,
              ["Shift", "Time", "Break at", "Codes", "Overtime"],
              [("A morning", "08:00-17:00", "11, 12 or 13", "A11 A12 A13", "up to 2 h after"),
               ("B afternoon", "16:00-01:00", "19, 20 or 21", "B19 B20 B21", "up to 2 h before"),
               ("C night", "00:00-09:00", "03, 04 or 05", "C03 C04 C05", "none")],
              header_h=0.45, row_h=0.42, first_col_frac=0.2)
    add_text(s, MARGIN, 4.2, CONTENT_W, 2.5, [
        ("How to read a roster cell", 13, True, LABEL_CLR, False),
        ("A12 = shift A with the break at 12:00.   A12+2 = the same plus 2 overtime hours (to 19:00).   "
         "2+B20 = 2 overtime hours before shift B (from 14:00).", 13, False, BODY_CLR, False),
        ("The model", 13, True, LABEL_CLR, False),
        ("One linear program decides every code for every person and day. Hard rules can never be broken; "
         "missing coverage is allowed but costs Rp250k per crew-hour, so the model weighs it against wages.",
         13, False, BODY_CLR, False)], space_after=6)

    # === 2. Baseline ======================================================
    d.section(2)
    s = d.content(2, "How many crew does the month need?",
                  f"{k['full_time']:.0f} full-timers, covering {k['coverage']:.1%} of the crew-hours needed.")
    _picture(s, figures["req"], MARGIN, BODY_TOP + 0.05, CONTENT_W, 3.3)
    add_text(s, MARGIN, 5.55, CONTENT_W, 1.2, [
        (f"They are on the floor {k['scheduled_crew_hours']:,.0f} crew-hours for {k['required_crew_hours']:,.0f} needed. "
         "Most of the surplus is on weekdays: the weekend rule sets the head count, and quiet hours still need the "
         "minimum crew.", 13, False, BODY_CLR, False)])

    s = d.content(2, "Where is the roster short?",
                  f"{meal_share:.0%} of the {k['under_crew_hours']:,.0f} crew-hours short fall in meal hours, "
                  f"{night_share_short:.0%} during night-shift breaks.")
    _picture(s, figures["heat"], MARGIN, BODY_TOP, 6.0, 4.3)
    _column(s, 6.75, BODY_TOP + 0.1, 2.75, "Why", [
        f"{weekend_short:.0%} of it is on Saturdays and Sundays: the weekend-off rule thins the busiest days.",
        "A 9-hour shift that covers the lunch peak also covers the quiet afternoon.",
        "At night only 2 are on duty, so while one takes the break the other is alone for an hour.",
        "Adding a person for one peak hour a day costs a full monthly wage, more than the shortfall it removes."],
        size=12, height=4.1)

    s = d.content(2, "Is the roster legal and fair?",
                  f"Yes: {n_ok} of {n_rules} rules re-checked on the finished roster with zero violations.")
    _picture(s, figures["fair"], MARGIN, BODY_TOP, CONTENT_W, 2.6)
    add_text(s, MARGIN, 4.85, CONTENT_W, 1.8, [
        (f"Every full-timer works {k['work_days_min']:.0f}-{k['work_days_max']:.0f} days, "
         f"{k['nights_min']:.0f}-{k['nights_max']:.0f} night shifts and at most {k['overtime_max']:.0f} overtime hours "
         "in the month.", 13, False, BODY_CLR, False),
        ("The check reads only the roster's start and end times and tests rest hours, 7-day windows, weekends, night "
         "runs and overtime again, without using the model.", 12, False, LABEL_CLR, False)], space_after=6)

    s = d.content(2, "What would full coverage cost?",
                  f"Covering every crew-hour takes {full['full_time']:.0f} crew instead of {k['full_time']:.0f}.")
    _picture(s, figures["trade"], MARGIN, BODY_TOP, 6.2, 3.9)
    _column(s, 6.95, BODY_TOP + 0.1, 2.55, "How to read it", [
        "Each point re-solves the plan with a different cost per crew-hour short.",
        f"The last points of coverage are the most expensive: going from {k['coverage']:.0%} to "
        f"{full['coverage']:.0%} adds {_rp(full['labor_cost'] - k['labor_cost'], 0)} a month.",
        f"The points come from the aggregate model, a lower bound: it needs {base_trade['full_time']:.0f} crew where "
        f"the real roster needs {k['full_time']:.0f}."], size=12, height=4.0)

    # === 3. Experiments ===================================================
    d.section(3)
    s = d.content(3, "Which company policy costs the most?",
                  f"\"{_policy_short(top_pol)}\": dropping it saves {_rp(top['saving_per_month'], 0)} a month; "
                  + _policy_effect(top, k))
    _picture(s, figures["policy"], MARGIN, BODY_TOP, CONTENT_W, 3.7)
    add_footnote(s, MARGIN, 6.0, CONTENT_W,
                 f"Dropping all five policies saves {_rp(allp['saving_per_month'], 0)}. Each run starts from the baseline "
                 "roster, so a saving measures the policy, not search luck. Savings include the value of coverage gained.")

    s = d.content(3, "Do daily workers make the roster cheaper?",
                  (f"Yes: with up to {best_pt:.0f} daily workers the month costs {_rp(mix.loc[best_pt, 'saving_per_month'], 0)} "
                   "less." if best_pt and mix.loc[best_pt, "saving_per_month"] > 0 else "No: they do not lower the cost."))
    _picture(s, figures["mix"], MARGIN, BODY_TOP, 6.2, 3.9)
    _column(s, 6.95, BODY_TOP + 0.1, 2.55, "Why", [
        "Daily workers are paid only for days worked and can work both weekend days.",
        "They fill the weekend peaks, so fewer full-timers are needed for the weekend rule.",
        "By law they must stay under 21 days a month."], size=12, height=4.0)

    s = d.content(3, "Should the restaurant close at night?",
                  (f"No: closing 01:00-07:00 saves {_rp(hrs['labor_saving'], 0)} of labor but loses "
                   f"{_rp(hrs['lost_gross_profit'], 0)} of gross profit." if not close_wins else
                   f"Yes: closing 01:00-07:00 saves {_rp(hrs['net_gain_from_closing'], 0)} a month net."))
    _picture(s, figures["hours"], MARGIN, BODY_TOP, 5.6, 3.9)
    _column(s, 6.4, BODY_TOP + 0.1, 3.1, "The break-even", [
        f"Night customers are {hrs['night_sales_share']:.1%} of sales here.",
        f"Staying open pays as long as they are above {hrs['breakeven_night_sales_share']:.1%}.",
        "The night share here is an assumption; check it against the store's own sales data [S8]."], size=12, height=4.0)

    base_ab, buf_ab = ab.iloc[0], ab.iloc[-1]
    s = d.content(3, "How much do absences hurt?",
                  f"A {p['absence_rate']:.1%} absence rate cuts coverage from {base_ab['planned_coverage']:.1%} to "
                  f"{base_ab['coverage_with_absence_mean']:.1%}.")
    _picture(s, figures["absence"], MARGIN, BODY_TOP, 6.2, 3.9)
    _column(s, 6.95, BODY_TOP + 0.1, 2.55, "A buffer", [
        f"Planning one extra person in peak hours costs {_rp(buf_ab['labor_cost'] - base_ab['labor_cost'], 0)} a month.",
        f"It lifts coverage after absences to {buf_ab['coverage_with_absence_mean']:.1%}.",
        "Each simulated month misses shifts at random, 200 times."], size=12, height=4.0)

    # === 4. Recommendation ================================================
    d.section(4)
    s = d.content(4, "What should the restaurant do?",
                  _recommendation_line(k, best_pt, mix, close_wins))
    _column(s, MARGIN, BODY_TOP + 0.1, 4.35, "Do", [
        f"1.  Today: hire {k['full_time']:.0f} full-timers and roster them with the model each month.",
        (f"2.  Add up to {best_pt:.0f} daily workers for weekend and peak days: "
         f"{_rp(mix.loc[best_pt, 'saving_per_month'], 0)} a month." if best_pt
         else "2.  Keep full-timers only."),
        (f"3.  Pilot closing 01:00-07:00 ({_rp(hrs['net_gain_from_closing'], 0)} a month net) only while night "
         f"sales stay under {hrs['breakeven_night_sales_share']:.1%}." if close_wins else "3.  Stay open 24 hours."),
        f"4.  Review \"{_policy_short(top_pol)}\": it costs {_rp(top['saving_per_month'], 0)} a month. A rotation "
        "(e.g. 3 of 5 weekends off) is the next scenario to test.",
        ("Each lever was tested on its own; run them together before deciding." )], height=4.3, size=12)
    _column(s, MARGIN + 4.65, BODY_TOP + 0.1, 4.35, "Measure", [
        "Customers and minutes of work per hour, to replace the assumed demand.",
        "Absence rate by day and shift, to size a buffer.",
        "Night sales share against the break-even.",
        "Whether peak shortfalls really cost sales, to set the shortfall penalty."], accent=INK, height=4.3)

    # === Appendix =========================================================
    d.section("A")
    s = d.content("A", "How does the model work?",
                  "One mixed-integer linear program: minimise labor + shortfall cost subject to every rule.")
    steps = [
        ("x", "Decision", "x[e, d, A12] = 1: crew e works shift A on day d with the break at 12:00. Overtime has its "
                          "own 1st / 2nd-hour variables."),
        ("min", "Objective", "Full-time pay + daily-worker days + overtime (1.5x, 2x) + night allowance + "
                             "Rp250k per crew-hour short + fairness."),
        ("s.t.", "Constraints", "Coverage every hour; 40-hour week; overtime caps; 8 h rest; weekend, day-off, "
                                "night and overtime policies."),
        ("LB", "Solving", "An aggregate model gives a proven lower bound; a neighbourhood search finds the roster."),
    ]
    w = (CONTENT_W - 3 * 0.25) / 4
    for i, (n, head, body) in enumerate(steps):
        x = MARGIN + i * (w + 0.25)
        add_panel(s, x, BODY_TOP + 0.1, w, 3.4, accent=ACCENT)
        add_text(s, x, BODY_TOP + 0.2, w, 3.4, [(n, 24, False, ACCENT, False), (head, 14, True, INK, False),
                                                 (body, 12, False, BODY_CLR, False)], space_after=4)
    add_text(s, MARGIN, 5.8, CONTENT_W, 0.9, [
        ("Every equation is written out in data/model_formulation.md; every rule with its source is in "
         "data/constraints.csv.", 12, False, LABEL_CLR, False)])

    s = d.content("A", "How close to the best possible roster is this?",
                  f"Within {k['gap']:.1%} of a proven lower bound on the monthly cost.")
    _picture(s, figures["search"], MARGIN, BODY_TOP, 6.2, 3.6)
    _column(s, 6.95, BODY_TOP + 0.1, 2.55, "What this means", [
        "No roster that follows every rule can cost less than the dashed line.",
        f"The roster found costs {_rp(k['objective'], 1)} against a bound of {_rp(k['lower_bound'], 1)}.",
        "The gap is the most any better roster could still save."], size=12, height=4.0)

    assert d.page == TOTAL, f"TOTAL is {TOTAL} but the deck has {d.page} slides"
    return save_report(d.prs, output_dir, "Executive_Staffing_Report")


def _recommendation_line(k, best_pt, mix, close_wins):
    lead = f"Start with {k['full_time']:.0f} full-timers"
    if best_pt and mix.loc[best_pt, "saving_per_month"] > 0:
        lead += " plus daily workers for weekends"
    tail = "then pilot closing at night" if close_wins else "and stay open 24 hours"
    return f"{lead}; {tail}, and review the weekend-off policy."


def _policy_effect(row, base):
    """What dropping a policy changes, in words: fewer crew, or more crew that now pay for themselves."""
    n = row["crew_saved"]
    if n > 0:
        return f"{n:.0f} fewer crew are needed."
    if n < 0:
        return f"{-n:.0f} more crew become worth hiring and coverage rises to {row['coverage']:.1%}."
    return "the head count stays the same."


def _policy_short(pid):
    return {"P1_weekend_off": "Saturday or Sunday off", "P2_max_consecutive_off": "At most 2 days off in a row",
            "P3_no_isolated_workday": "No isolated work day", "P4_max_consecutive_nights": "At most 3 nights in a row",
            "P5_no_consecutive_overtime": "No overtime two days running"}[pid]
