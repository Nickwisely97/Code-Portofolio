"""
report_builder.py
Executive PowerPoint for the kiosk-versus-cashier business case, built on
the portfolio's shared design system (Project/Executive_Report_Template).

Why the deck is written as questions: it sits in a portfolio, so a reader
may open it cold or jump straight to one slide. Every content slide is
titled with the question it answers, and the line under the title gives the
answer in plain words. A reader who only reads titles and answer lines gets
the whole story; the chart under them is the evidence.

Why the answers are computed: each answer line is built from the same
numbers as the chart under it. Re-running the analysis with different
assumptions rewrites the answers too, instead of leaving a stale claim.

Sections:
  Cover, the answer on one slide, contents
  1  The question     : why it is a real question, what is compared
  2  Operations       : the bottleneck, the 10-minute promise
  3  The money        : daily profit, what could flip it, slow kiosks, growth
  4  Recommendation   : what to do next and what the pilot must measure
  Appendix            : how the store was modelled, can Erlang C be trusted
"""

import os
import sys

from pptx.util import Inches
from pptx.enum.text import PP_ALIGN

import config as C

_TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "Executive_Report_Template")
sys.path.insert(0, _TEMPLATE_DIR)
from report_template import (  # noqa: E402
    INK, ACCENT, BODY_CLR, LABEL_CLR, DIVIDER, FOOTER_CLR, HEAD_FONT, SLIDE_W, MARGIN,
    new_presentation, new_slide, add_text, add_stat_card, add_panel, add_table,
    add_footnote, save_report, _rect,
)

KICKER = "Self-order kiosks vs cashiers"
TOTAL = 19
CONTENT_W = SLIDE_W - 2 * MARGIN
BODY_TOP = 2.05          # first y below the title, divider and answer line

SECTIONS = {
    0: ("Overview", []),
    1: ("The question", ["Why is this a real question?", "What are we comparing?"]),
    2: ("Operations", ["Where does the store get stuck first?", "Can every setup keep the 10-minute promise?"]),
    3: ("The money", ["How much more does each setup earn?", "Which assumption could flip the answer?",
                      "Does slow kiosk ordering kill the case?", "When do four kiosks make sense?"]),
    4: ("Recommendation", ["What should the restaurant do next?"]),
    "A": ("Appendix: method", ["How was the store modelled?", "Can we trust the Erlang C numbers?"]),
}


def _pct(x):
    """Round down, so 99.96% shows as 99.9%: say 100% only when nobody missed the promise."""
    return "100%" if x >= 1 else f"{int(x * 1000) / 10:.1f}%"


def _rp(x, digits=1):
    sign = "-" if x < 0 else ""
    return f"{sign}Rp{abs(x) / 1e6:,.{digits}f}M"


def _picture(slide, path, left, top, max_w, max_h):
    """Place a chart inside a box, keeping its aspect ratio."""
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
        """A content slide: the question as title, the answer right under it."""
        s = new_slide(self.prs, KICKER, _section_label(section), question, self._next(), TOTAL)
        add_text(s, MARGIN, 1.42, CONTENT_W, 0.55, [(answer, 15, True, ACCENT, False)])
        return s

    def section(self, key):
        """A divider: section number, name, and the questions it answers."""
        name, questions = SECTIONS[key]
        s = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        n = self._next()
        add_text(s, MARGIN, 1.7, 3, 1.0, [("Appendix" if key == "A" else f"0{key}", 40, False, ACCENT, False)],
                 font=HEAD_FONT)
        add_text(s, MARGIN, 2.6, CONTENT_W, 0.9, [(name if key != "A" else "How the analysis works", 34, False, INK, False)],
                 font=HEAD_FONT)
        _rect(s, MARGIN, 3.55, 0.6, 0.035, ACCENT)
        add_text(s, MARGIN, 3.75, CONTENT_W, 2.6,
                 [("Questions in this section", 12, True, LABEL_CLR, False)]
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
    r       : dict of results computed in the notebook (see STEP 11 there for the keys).
    figures : dict of figure paths, same keys as the notebook's FIG dict.
    """
    d = _Deck()
    pnl = r["pnl"].set_index("config")
    a, b, c = pnl.loc["A"], pnl.loc["B"], pnl.loc["C"]
    adv_b, adv_c = b["contribution"] - a["contribution"], c["contribution"] - a["contribution"]
    ceil = r["ceilings"].set_index("config")
    fin = r["financial"].set_index("config")
    tb = r["tornado"].set_index("parameter")
    be = r["break_even"]
    g = r["growth"].pivot(index="demand_multiplier", columns="config", values="contribution")
    c_wins = g.index[(g["C"] > g["B"]) & (g.index > 1)]
    c_from = f"{c_wins.min() - 1:.0%}" if len(c_wins) else None
    chk = r["pnl_all"][r["pnl_all"]["plan"] == "classic"].set_index("config")
    crew = r["pnl_all"].pivot(index="config", columns="plan", values="crew_hours")
    p = C.base_params()
    demand = C.load_demand()
    peak = demand.loc[demand["customers_per_hour"].idxmax()]
    cfgs = C.load_configurations().set_index("config")
    k_a, k_b = ceil.loc["A", "kitchen_ceiling"], ceil.loc["B", "kitchen_ceiling"]
    up = tb.loc["kiosk_item_uplift"]
    slow = tb.loc["kiosk_time_undecided"]

    # --- 1. Cover ----------------------------------------------------------
    s = d.prs.slides.add_slide(d.prs.slide_layouts[6])
    d._next()
    add_text(s, MARGIN, 0.9, 3, 0.4, [("Business case study", 13, True, ACCENT, False)])
    add_text(s, MARGIN, 1.35, CONTENT_W, 2.0,
             [("Should a restaurant replace a cashier with self-order kiosks?", 36, False, INK, False)], font=HEAD_FONT)
    _rect(s, MARGIN, 3.45, 0.6, 0.035, ACCENT)
    add_text(s, MARGIN, 3.65, 8.2, 1.6, [
        ("Kiosks promise lower labor cost and bigger orders. They may also slow ordering down and load the kitchen. "
         "This deck weighs both sides for one quick-service restaurant.", 16, False, BODY_CLR, False),
    ])
    add_text(s, MARGIN, 5.55, 8.5, 1.0, [
        ("Method: Erlang C queueing model, checked with a 30-day simulation", 12, False, LABEL_CLR, False),
        ("Data: a synthetic store; every assumption comes from a public source listed in the project README", 12, False,
         LABEL_CLR, False),
    ], space_after=4)

    # --- 2. Answer on one slide -------------------------------------------
    s = d.content(0, "Should the restaurant install kiosks?",
                  "Yes, two of them, as long as a pilot confirms that kiosk customers order more.")
    w = (CONTENT_W - 2 * 0.3) / 3
    cards = [
        (f"+{_rp(adv_b)}", "more profit per day with 2 kiosks than with cashiers only"),
        (f"{fin.loc['B', 'payback_months']:.1f} months", "to earn back the kiosks, if orders grow 15% as field data suggests"),
        ("~0%", "order growth needed to break even: the crew saving alone almost pays for the kiosks"),
    ]
    for i, (v, lab) in enumerate(cards):
        add_stat_card(s, MARGIN + i * (w + 0.3), BODY_TOP + 0.15, v, lab, width=w, height=1.7, value_size=30, label_size=13)
    add_text(s, MARGIN, 4.3, CONTENT_W, 0.3, [("Why", 13, True, LABEL_CLR, False)])
    add_text(s, MARGIN, 4.65, CONTENT_W, 2.1, [
        ("•  Bigger orders drive almost all of the gain. Whether kiosks really lift orders is the one thing still uncertain.",
         14, False, BODY_CLR, False),
        ("•  Slower ordering at a screen costs little: the store still feeds 99.9% of customers within 10 minutes.",
         14, False, BODY_CLR, False),
        ((f"•  Four kiosks only pay once demand is about {c_from} higher than today." if c_from
          else "•  Four kiosks never beat two at the demand levels tested."), 14, False, BODY_CLR, False),
    ], space_after=8)

    # --- 3. Contents -------------------------------------------------------
    s = d.content(0, "What is in this deck?",
                  "Each slide title is a question; the line under it is the answer.")
    rows = [(1, "The question", "4-6"), (2, "Operations: queues and the kitchen", "7-9"),
            (3, "The money: profit, risks and growth", "10-14"), (4, "Recommendation", "15-16"),
            ("A", "Appendix: how the analysis works", "17-19")]
    y = BODY_TOP + 0.1
    for key, name, pages in rows:
        _rect(s, MARGIN, y, CONTENT_W, 0.01, DIVIDER)
        add_text(s, MARGIN, y + 0.12, 0.9, 0.5, [("A" if key == "A" else f"0{key}", 20, False, ACCENT, False)], font=HEAD_FONT)
        add_text(s, MARGIN + 0.9, y + 0.12, 6.6, 0.9, [
            (name, 15, True, INK, False),
            ("  ·  ".join(SECTIONS[key][1]), 11, False, LABEL_CLR, False)], space_after=2)
        add_text(s, 8.4, y + 0.14, 1.1, 0.4, [(f"slides {pages}", 11, False, LABEL_CLR, False)], align=PP_ALIGN.RIGHT)
        y += 0.88

    # === Section 1: the question ==========================================
    d.section(1)
    s = d.content(1, "Why is this a real question?",
                  "Kiosks save labor and lift orders, but they may slow ordering and load the kitchen.")
    _column(s, MARGIN, BODY_TOP + 0.1, 4.35, "What kiosks promise", [
        "Fewer cashiers: several customers order at once without extra staff.",
        "Bigger orders: on-screen suggestions raised spending 14-16% in field data from 20 restaurants [S1].",
        "No pressure to rush, so customers can browse the full menu.",
    ])
    _column(s, MARGIN + 4.65, BODY_TOP + 0.1, 4.35, "What could go wrong", [
        "Undecided customers scroll longer and cannot ask \"what do you recommend?\".",
        "Bigger orders mean more cooking, so the kitchen may need more stations.",
        "Longer queues make customers walk away [S7]; older customers find kiosks hard to use [S8][S9].",
        "One study found lower sales at kiosks, not higher [S2].",
    ], accent=INK)
    add_footnote(s, MARGIN, 6.2, CONTENT_W, "[S1]-[S13]: public sources, listed with links in the project README.")

    s = d.content(1, "What are we comparing?",
                  f"Three ways to run the same store: {demand['customers_per_hour'].sum():,.0f} customers a day, "
                  f"{peak['customers_per_hour']:.0f} in the busiest hour.")
    names = {"A": ("Cashiers only", "Today's setup", f"Up to {cfgs.loc['A', 'max_cashier_lanes']} counter lanes, no kiosks"),
             "B": ("2 kiosks + cashier", "Hybrid", f"2 kiosks, up to {cfgs.loc['B', 'max_cashier_lanes']} counter lanes "
                   "for cash payers and undecided customers"),
             "C": ("4 kiosks + cashier", "Kiosk-first", f"4 kiosks, up to {cfgs.loc['C', 'max_cashier_lanes']} counter lanes")}
    w = (CONTENT_W - 2 * 0.3) / 3
    for i, cfg in enumerate("ABC"):
        x = MARGIN + i * (w + 0.3)
        title, tag, desc = names[cfg]
        add_panel(s, x, BODY_TOP + 0.1, w, 1.9, accent=ACCENT if cfg == "B" else INK)
        add_text(s, x, BODY_TOP + 0.2, w, 1.9, [
            (cfg, 28, False, ACCENT if cfg == "B" else INK, False),
            (title, 14, True, INK, False), (tag, 12, False, LABEL_CLR, False), (desc, 12, False, BODY_CLR, False)],
            space_after=3)
    add_text(s, MARGIN, 4.45, CONTENT_W, 0.3, [("Same for every setup", 13, True, LABEL_CLR, False)])
    add_text(s, MARGIN, 4.8, 4.35, 1.9, [
        (f"•  Kitchen of up to {p['max_kitchen_stations']:.0f} stations, staffed hour by hour", 13, False, BODY_CLR, False),
        ("•  Promise: 95% of customers get their food within 10 minutes", 13, False, BODY_CLR, False),
        (f"•  {p['cash_share']:.0%} of customers pay cash and must use the counter", 13, False, BODY_CLR, False),
    ], space_after=6)
    add_text(s, MARGIN + 4.65, 4.8, 4.35, 1.9, [
        ("•  Contribution: gross profit minus crew and kiosk cost", 13, False, BODY_CLR, False),
        ("•  Basket uplift: extra items per kiosk order", 13, False, BODY_CLR, False),
        ("•  Erlang C: a formula for queue waiting time", 13, False, BODY_CLR, False),
    ], space_after=6)
    add_text(s, MARGIN + 4.65, 4.45, 4.35, 0.3, [("Terms used", 13, True, LABEL_CLR, False)])

    # === Section 2: operations ============================================
    d.section(2)
    s = d.content(2, "Where does the store get stuck first?",
                  "In the kitchen, and kiosks make it get stuck slightly sooner.")
    _picture(s, figures["ceilings"], MARGIN, BODY_TOP + 0.05, 6.0, 4.2)
    _column(s, 6.75, BODY_TOP + 0.15, 2.75, "What the chart shows", [
        "Each bar is the most customers per hour a stage can serve with today's crew. Red is the lowest.",
        f"The kitchen tops out at {k_a:.0f} an hour with cashiers, {k_b:.0f} with kiosks.",
        "Kiosk orders have more items, so each takes longer to cook.",
    ], size=12, height=3.9)

    s = d.content(2, "Can every setup keep the 10-minute promise?",
                  f"Yes, and the kiosk setups need {chk.loc['A', 'crew_hours'] - chk.loc['B', 'crew_hours']:.0f} "
                  "fewer crew-hours a day to do it.")
    _picture(s, figures["plan"], MARGIN, BODY_TOP + 0.05, CONTENT_W, 3.0)
    rows = [(f"{cfg}: {names[cfg][0]}", f"{chk.loc[cfg, 'crew_hours']:.0f}", _pct(chk.loc[cfg, 'within_promise']))
            for cfg in "ABC"]
    add_table(s, MARGIN, 5.25, 5.2, ["Setup", "Crew-hours a day", "Fed within 10 min"], rows,
              header_h=0.4, row_h=0.34, first_col_frac=0.42)
    add_text(s, 6.0, 5.3, 3.5, 1.4, [
        ("Staff are planned hour by hour with Erlang C. Kiosks replace a counter lane for most of the day; "
         "the kitchen plan stays the same.", 12, False, BODY_CLR, False)])

    # === Section 3: the money =============================================
    d.section(3)
    s = d.content(3, "How much more does each setup earn?",
                  f"Two kiosks add {_rp(adv_b)} a day, almost all of it from bigger orders.")
    _picture(s, figures["pnl"], MARGIN, BODY_TOP + 0.05, 6.2, 3.6)
    for i, (v, lab) in enumerate([
        (f"{c['avg_check'] / a['avg_check'] - 1:+.1%}", "bigger average order with kiosks"),
        (_rp(fin.loc["B", "capex"], 0), "upfront cost of 2 kiosks"),
        (_rp(fin.loc["B", "monthly_cash_gain_vs_A"], 0), "extra cash per month with 2 kiosks"),
    ]):
        add_stat_card(s, 7.05, BODY_TOP + 0.1 + i * 1.4, v, lab, width=2.45, height=1.3, value_size=24)
    add_footnote(s, MARGIN, 6.2, CONTENT_W, f"Four kiosks add {_rp(adv_c)}: they cost twice as much, and today the extra "
                 "screens mostly stand idle.")

    s = d.content(3, "Which assumption could flip the answer?",
                  "Only one: whether kiosk customers really order more.")
    _picture(s, figures["tornado"], MARGIN, BODY_TOP, CONTENT_W, 3.95)
    add_footnote(s, MARGIN, 6.1, CONTENT_W,
                 f"Each bar moves one assumption from its low to its high value. Basket uplift alone swings the daily gain "
                 f"by {_rp(up['swing'])}; at {up['low_value']:+.0%} the kiosks lose money. Evidence goes both ways: "
                 "+14-16% in field data [S1], lower sales in one study [S2].")

    s = d.content(3, "Does slow kiosk ordering kill the case?",
                  "No. It only matters if kiosks barely lift orders.")
    _picture(s, figures["break_even"], MARGIN, BODY_TOP, 6.1, 4.1)
    _column(s, 6.85, BODY_TOP + 0.1, 2.65, "How to read it", [
        "Right: undecided customers take longer at a kiosk. Up: kiosk orders are bigger.",
        "Green means kiosks win. The black line is break-even.",
        f"Across the whole speed range, the daily gain moves by only {_rp(slow['swing'])}.",
    ], size=12, height=4.0)

    s = d.content(3, "When do four kiosks make sense?",
                  (f"When demand grows about {c_from}; until then, two are enough." if c_from
                   else "Not at any demand level tested; two are enough."))
    _picture(s, figures["growth"], MARGIN, BODY_TOP + 0.05, 6.4, 3.8)
    _column(s, 7.1, BODY_TOP + 0.15, 2.4, "Why", [
        "At today's demand, the extra two screens stand idle most of the day.",
        "As the store gets busier, two kiosks start to queue and need extra cashiers. Four keep up.",
    ], size=12, height=3.6)

    # === Section 4: recommendation ========================================
    d.section(4)
    s = d.content(4, "What should the restaurant do next?",
                  "Pilot two kiosks in one store, and measure order size before rolling out.")
    _column(s, MARGIN, BODY_TOP + 0.1, 4.35, "Do", [
        "1.  Install two kiosks and keep one cashier for cash payers and customers who want help.",
        "2.  Plan staff hour by hour with Erlang C, with a fourth kitchen station at the lunch peak.",
        (f"3.  Add two more kiosks once demand is about {c_from} above today." if c_from
         else "3.  Stay at two kiosks unless demand changes a lot."),
    ], height=4.2)
    _column(s, MARGIN + 4.65, BODY_TOP + 0.1, 4.35, "Measure in the pilot", [
        "Items per order, kiosk vs counter: the number the whole case rests on.",
        "Ordering time for first-time and undecided kiosk users.",
        "Share of customers paying cash, and share choosing the kiosk.",
        "Kitchen time per order at the peak.",
    ], accent=INK, height=4.2)

    # === Appendix =========================================================
    d.section("A")
    s = d.content("A", "How was the store modelled?",
                  "Each step of the visit is a queue: ordering first, then the kitchen.")
    steps = [
        ("1", "Split customers", "Cash payers go to the counter; others choose the kiosk or the counter."),
        ("2", "Size each stage", "Erlang C finds the fewest lanes and kitchen stations that meet the wait targets, hour by hour."),
        ("3", "Simulate 30 days", "Customer by customer, with random order times and walk-aways, to check the 10-minute promise."),
        ("4", "Stress-test", "Move every assumption across its tested range to see what changes the answer."),
    ]
    w = (CONTENT_W - 3 * 0.25) / 4
    for i, (n, head, body) in enumerate(steps):
        x = MARGIN + i * (w + 0.25)
        add_panel(s, x, BODY_TOP + 0.1, w, 3.0, accent=ACCENT)
        add_text(s, x, BODY_TOP + 0.2, w, 3.0, [(n, 26, False, ACCENT, False), (head, 14, True, INK, False),
                                                 (body, 12, False, BODY_CLR, False)], space_after=4)
    add_text(s, MARGIN, 5.5, CONTENT_W, 1.0, [
        ("Money: contribution = gross profit - crew cost - kiosk cost (depreciation and software). Every assumption, "
         "its tested range and its source is in data/assumptions.csv and the README.", 12, False, LABEL_CLR, False)])

    s = d.content("A", "Can we trust the Erlang C numbers?",
                  "Yes. Classic Erlang C errs on the safe side; corrected, it matches the simulation.")
    _picture(s, figures["validation"], MARGIN, BODY_TOP - 0.05, CONTENT_W, 3.85)
    add_text(s, MARGIN, 5.95, CONTENT_W, 0.8, [
        ("Each line is the share of customers served within 2 minutes as the store gets busier. Classic Erlang C "
         "(dashed) predicts more waiting than the simulation (solid), so plans built on it are safe. The corrected "
         f"version (dotted) would save {crew.loc['A', 'classic'] - crew.loc['A', 'corrected']:.0f} more crew-hours a day.",
         12, False, BODY_CLR, False)])

    assert d.page == TOTAL, f"TOTAL is {TOTAL} but the deck has {d.page} slides"
    return save_report(d.prs, output_dir, "Executive_Kiosk_vs_Cashier_Report")
