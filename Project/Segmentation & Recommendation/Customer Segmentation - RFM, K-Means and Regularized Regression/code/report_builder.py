"""
report_builder.py
Executive PowerPoint for the customer segmentation study, built on the
portfolio's shared design system (Project/Executive_Report_Template).

Why the deck is written as questions: like every deck in this portfolio, a
reader may open it cold or jump to one slide. Every content slide is titled
with the question it answers, and the line under the title gives the answer
in plain words, computed from the result tables in result/. Titles and
answer lines alone tell the story; the chart under them is the evidence.

Sections:
  Cover, the answer on one slide, contents
  1  The data                  : where the numbers come from, what is known per customer
  2  The segments              : the customer map, what each segment is worth, how customers move
  3  Who will spend next       : rules vs models, when regularization matters, a short scorecard
  4  Takeaways                 : what to do per segment
  Appendix                     : why four segments, limits
"""

import os
import sys

import pandas as pd
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches

_TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "Executive_Report_Template")
sys.path.insert(0, _TEMPLATE_DIR)
from report_template import (  # noqa: E402
    INK, ACCENT, BODY_CLR, LABEL_CLR, DIVIDER, FOOTER_CLR, HEAD_FONT, SLIDE_W, MARGIN,
    new_presentation, new_slide, add_text, add_stat_card, add_panel, add_table, add_footnote, save_report, _rect,
)

from spend_model import FEATURE_LABELS  # noqa: E402

KICKER = "Customer segmentation study"
TOTAL = 19
CONTENT_W = SLIDE_W - 2 * MARGIN
BODY_TOP = 2.05

SECTIONS = {
    0: ("Overview", []),
    1: ("The data", ["Where do the numbers come from?", "What does the shop know about each customer?"]),
    2: ("The segments", ["Which customer groups are there?", "What is each group worth?",
                         "Where do customers move next?"]),
    3: ("Who will spend next", ["Can a model beat a simple ranking?", "When does regularization matter?",
                                "How few numbers are enough?"]),
    4: ("Takeaways", ["What should the shop do with each segment?"]),
    "A": ("Appendix: method", ["Why four segments?", "What are the limits?"]),
}


def _picture(slide, path, left, top, max_w, max_h, center=True):
    pic = slide.shapes.add_picture(path, Inches(left), Inches(top), width=Inches(max_w))
    if pic.height > Inches(max_h):
        ratio = Inches(max_h) / pic.height
        pic.height = Inches(max_h)
        pic.width = int(pic.width * ratio)
    if center:
        pic.left = int(Inches(left) + (Inches(max_w) - pic.width) / 2)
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
        add_text(s, MARGIN, 2.6, CONTENT_W, 0.9, [("How the analysis works" if key == "A" else name, 34, False, INK,
                                                   False)], font=HEAD_FONT)
        _rect(s, MARGIN, 3.55, 0.6, 0.035, ACCENT)
        add_text(s, MARGIN, 3.75, CONTENT_W, 2.6, [("Questions in this section", 12, True, LABEL_CLR, False)]
                 + [(q, 16, False, BODY_CLR, False) for q in questions], space_after=8)
        _rect(s, MARGIN, 6.83, CONTENT_W, 0.01, DIVIDER)
        add_text(s, MARGIN, 6.94, 7.6, 0.28, [(KICKER, 10, False, FOOTER_CLR, False)])
        add_text(s, 8.39, 6.94, 1.11, 0.28, [(f"{n} / {TOTAL}", 10, False, FOOTER_CLR, False)], align=PP_ALIGN.RIGHT)
        return s


def _bullets(slide, top, lines, size=14, height=2.3, left=MARGIN, width=CONTENT_W):
    add_text(slide, left, top, width, height, [(f"•  {l}", size, False, BODY_CLR, False) for l in lines if l],
             space_after=8)


def _column(slide, left, top, width, heading, lines, accent=ACCENT, size=13, height=3.6):
    add_panel(slide, left, top, width, height, accent=accent)
    add_text(slide, left, top + 0.12, width, height,
             [(heading, 14, True, accent, False)] + [(l, size, False, BODY_CLR, False) for l in lines], space_after=8)


def _pct(x, d=0):
    return f"{x:.{d}%}"


def _gbp(x):
    return f"GBP {x:,.0f}"


def build_executive_report(t, figures, output_dir):
    """
    t       : dict of result tables from pipeline.run_all / load_all
    figures : dict of figure paths: customer_map, segment_value, segment_moves, choose_k, forecast_scores,
              small_shop, scorecard
    """
    d = _Deck()
    cl = t["cleaning"].set_index("step")["lines"]
    pr = t["profile"].set_index("segment")
    mv = t["moves"].set_index("segment")
    ld = t["loadings"]
    sc = t["scores"].copy()
    sc["test_snapshot"] = sc["test_snapshot"].astype(str)
    last_test = sorted(sc["test_snapshot"].unique())[-1]
    sl = sc[sc["test_snapshot"] == last_test].set_index("method")
    best_model = sl[sl["kind"] == "model"]["top20_capture"].idxmax()
    rule12 = sl.loc["Last 12 months"]
    ss = t["small_sample"].groupby(["train_customers", "method"])["rmse_log"].mean().unstack()
    n_small = int(ss.index.min())
    ols_gain = 1 - ss.loc[n_small, "Ridge"] / ss.loc[n_small, "OLS"]
    same_from = int(ss.index[(ss["OLS"] / ss["Ridge"] - 1) < 0.01].min())
    lp = t["lasso_path"].sort_values("n_features")
    full = lp.iloc[-1]
    small_card = lp[lp["n_features"] <= 4].iloc[-1]
    ck = t["choose_k"].set_index("k")
    n_cust = int(pr["customers"].sum())
    best, new, lap = pr.loc["Best customers"], pr.loc["Newcomers"], pr.loc["Lapsed"]

    # --- 1. Cover ----------------------------------------------------------
    s = d.prs.slides.add_slide(d.prs.slide_layouts[6])
    d._next()
    add_text(s, MARGIN, 0.9, 5, 0.4, [("Customer analytics case study", 13, True, ACCENT, False)])
    add_text(s, MARGIN, 1.35, CONTENT_W, 2.0, [("Which customers matter most, and who will buy again?", 36, False,
                                                INK, False)], font=HEAD_FONT)
    _rect(s, MARGIN, 3.45, 0.6, 0.035, ACCENT)
    add_text(s, MARGIN, 3.65, 8.4, 1.6, [
        (f"Two years of invoices from a UK online gift-ware shop: {n_cust:,} active customers on 1 Sep 2011, "
         "grouped into four segments and checked against what they did in the next three months.", 16, False,
         BODY_CLR, False)])
    add_text(s, MARGIN, 5.55, 8.6, 1.0, [
        ("Method: RFM customer table, PCA customer map, K-Means segments, regularized regression (Ridge, Lasso) "
         "tested walk-forward", 12, False, LABEL_CLR, False),
        ("Data: UCI Online Retail II (CC BY 4.0); every source is listed in the project README", 12, False,
         LABEL_CLR, False)], space_after=4)

    # --- 2. The answer -----------------------------------------------------
    s = d.content(0, "Which customers matter most, and who will buy again?",
                  f"One customer in {round(1 / best['share_of_customers'])} brings {_pct(best['share_of_next_revenue'])} "
                  "of next quarter's revenue; ranking by last year's spend finds them as well as any model.")
    w = (CONTENT_W - 2 * 0.3) / 3
    cards = [
        (_pct(best["share_of_next_revenue"]), f"of the next three months' revenue came from the best "
                                              f"{_pct(best['share_of_customers'])} of customers"),
        (_pct(mv.loc["Newcomers", "Lapsed"]),
         "of newcomers had already lapsed three months later"),
        (_pct(rule12["top20_capture"]), "of next-quarter revenue found by ranking customers on last year's spend "
                                        f"(best model: {_pct(sl.loc[best_model, 'top20_capture'])})"),
    ]
    for i, (v, lab) in enumerate(cards):
        add_stat_card(s, MARGIN + i * (w + 0.3), BODY_TOP + 0.15, v, lab, width=w, height=1.7, value_size=28,
                      label_size=13)
    add_text(s, MARGIN, 4.3, CONTENT_W, 0.3, [("Why", 13, True, LABEL_CLR, False)])
    _bullets(s, 4.65, [
        f"Best customers buy every few weeks: {_pct(best['bought_again'])} bought again within three months, against "
        f"{_pct(lap['bought_again'])} of the lapsed.",
        f"Newcomers are decided early: {_pct(mv.loc['Newcomers', 'Best customers'])} became best customers, "
        f"{_pct(mv.loc['Newcomers', 'Lapsed'])} lapsed.",
        f"Regularization pays only with few customers: with {n_small} it cuts the forecast error "
        f"{_pct(ols_gain)}; with thousands it changes nothing.",
    ], size=13, height=2.1)

    # --- 3. Contents -------------------------------------------------------
    s = d.content(0, "What is in this deck?", "Each slide title is a question; the line under it is the answer.")
    rows = [(1, "The data", "4-6"), (2, "The segments", "7-10"), (3, "Who will spend next", "11-14"),
            (4, "Takeaways", "15-16"), ("A", "Appendix: how the analysis works", "17-19")]
    y = BODY_TOP + 0.1
    for key, name, pages in rows:
        _rect(s, MARGIN, y, CONTENT_W, 0.01, DIVIDER)
        add_text(s, MARGIN, y + 0.12, 0.9, 0.5, [("A" if key == "A" else f"0{key}", 20, False, ACCENT, False)],
                 font=HEAD_FONT)
        add_text(s, MARGIN + 0.9, y + 0.12, 6.6, 0.9, [(name, 15, True, INK, False),
                                                       ("  ·  ".join(SECTIONS[key][1]), 11, False, LABEL_CLR, False)],
                 space_after=2)
        add_text(s, 8.4, y + 0.14, 1.1, 0.4, [(f"slides {pages}", 11, False, LABEL_CLR, False)], align=PP_ALIGN.RIGHT)
        y += 0.88

    # === 1. The data ======================================================
    d.section(1)
    s = d.content(1, "Where do the numbers come from?",
                  f"{int(cl['Invoice lines published']):,} invoice lines; {int(cl['Lines kept']):,} are products bought "
                  f"by a known customer.")
    add_table(s, MARGIN, BODY_TOP + 0.1, 5.6, ["Step", "Lines"],
              [(st, f"{int(v):,}") for st, v in cl.items()], header_h=0.4, row_h=0.4, first_col_frac=0.75)
    _column(s, MARGIN + 5.85, BODY_TOP + 0.1, CONTENT_W - 5.85, "The shop", [
        "A UK online retailer of gift-ware; many of its customers are wholesalers.",
        "Every invoice line from 1 Dec 2009 to 9 Dec 2011, published by the UCI repository.",
        f"Lines without a customer ({_pct(cl['Lines without a Customer ID removed'] / cl['Invoice lines published'])}) "
        "cannot count towards anyone's history.",
    ], size=12, height=3.9)

    s = d.content(1, "What does the shop know about each customer?",
                  "Five numbers describe a customer: the classic recency, frequency and spend, plus range and tenure.")
    add_table(s, MARGIN, BODY_TOP + 0.1, CONTENT_W, ["Number", "Meaning (12 months before 1 Sep 2011)", "Typical customer"], [
        ("Recency", "Days since the last purchase", f"{t['segments']['recency'].median():.0f} days"),
        ("Frequency", "Separate orders", f"{t['segments']['frequency'].median():.0f} orders"),
        ("Monetary", "Spend net of returns", _gbp(t["segments"]["monetary"].median())),
        ("Products", "Different products bought", f"{t['segments']['n_products'].median():.0f}"),
        ("Tenure", "Days since the very first purchase", f"{t['segments']['tenure'].median():.0f} days"),
    ], header_h=0.42, row_h=0.5, first_col_frac=0.2)
    add_footnote(s, MARGIN, 5.4, CONTENT_W,
                 f"Typical = median of the {n_cust:,} customers who bought at least once in the 12 months before 1 Sep "
                 f"2011. Spend is very uneven: the largest customer spent {_gbp(t['segments']['monetary'].max())}.")

    # === 2. The segments ==================================================
    d.section(2)
    s = d.content(2, "Which customer groups are there?",
                  f"Four: best customers, regulars, newcomers and lapsed. Two axes carry "
                  f"{_pct(ld['explained'].iloc[0] + ld['explained'].iloc[1])} of the differences.")
    _picture(s, figures["customer_map"], MARGIN, BODY_TOP, 6.0, 4.2, center=False)
    _column(s, MARGIN + 6.2, BODY_TOP + 0.05, CONTENT_W - 6.2, "How to read it", [
        "Each dot is a customer. Right: buys more, more often, more recently.",
        "Up: has been a customer for longer.",
        "Newcomers sit low: recent, but new. Lapsed sit left: long-standing, but quiet.",
    ], size=12, height=4.0)

    s = d.content(2, "What is each group worth?",
                  f"Best customers: {_pct(best['share_of_customers'])} of customers, "
                  f"{_pct(best['share_of_next_revenue'])} of the next quarter's revenue.")
    _picture(s, figures["segment_value"], MARGIN, BODY_TOP, CONTENT_W, 2.6)
    add_table(s, MARGIN, BODY_TOP + 2.7, CONTENT_W, ["Segment", "Customers", "Orders", "Spend", "Last purchase",
                                                     "Customer for"],
              [(n, f"{int(r['customers']):,}", f"{r['orders']:.0f}", _gbp(r["spend_gbp"]), f"{r['recency_days']:.0f} days ago",
                f"{r['tenure_days']:.0f} days") for n, r in pr.iterrows()],
              header_h=0.32, row_h=0.28, first_col_frac=0.22)
    add_footnote(s, MARGIN, 6.4, CONTENT_W, "Medians per segment, 12 months before 1 Sep 2011. Revenue and 'bought "
                 "again': 1 Sep to 30 Nov 2011, not used to build the segments.")

    s = d.content(2, "Where do customers move next?",
                  f"Best customers stay ({_pct(mv.loc['Best customers', 'Best customers'])}); newcomers split: "
                  f"{_pct(mv.loc['Newcomers', 'Best customers'])} up, {_pct(mv.loc['Newcomers', 'Lapsed'])} lapsed.")
    _picture(s, figures["segment_moves"], MARGIN, BODY_TOP, 6.0, 3.6, center=False)
    _column(s, MARGIN + 6.2, BODY_TOP + 0.05, CONTENT_W - 6.2, "What it means", [
        f"Regulars can go either way: {_pct(mv.loc['Regulars', 'Best customers'])} moved up, "
        f"{_pct(mv.loc['Regulars', 'Lapsed'] + mv.loc['Regulars', 'Not active'])} slipped.",
        f"{_pct(mv.loc['Lapsed', 'Not active'])} of the lapsed were no longer active at all.",
        "The first three months after a first order are when a newcomer is won or lost.",
    ], size=12, height=3.8)

    # === 3. Who will spend next ===========================================
    d.section(3)
    s = d.content(3, "Can a model beat a simple ranking?",
                  f"Not at picking the top: last year's spend finds {_pct(rule12['top20_capture'])} of revenue in the top "
                  f"20%, the best model {_pct(sl.loc[best_model, 'top20_capture'])}.")
    _picture(s, figures["forecast_scores"], MARGIN, BODY_TOP, CONTENT_W, 3.3)
    _bullets(s, BODY_TOP + 3.45, [
        f"The models rank the whole list slightly better (rank correlation {sl.loc['Lasso', 'spearman']:.2f} vs "
        f"{rule12['spearman']:.2f}) and give smaller errors on the log scale, but the top of the list is found by "
        "past spend.",
        "Tested walk-forward: each model learns only from earlier quarters.",
    ], size=12, height=1.2)

    s = d.content(3, "When does regularization matter?",
                  f"With few customers: at {n_small} Ridge cuts the error {_pct(ols_gain)} against plain regression; from "
                  f"{same_from:,} on it makes no difference.")
    _picture(s, figures["small_shop"], MARGIN, BODY_TOP, 5.7, 3.9, center=False)
    _column(s, MARGIN + 5.95, BODY_TOP + 0.05, CONTENT_W - 5.95, "Why", [
        "The 21 numbers overlap: the 12 monthly spends add up to the yearly spend.",
        "With few customers, plain regression gives such overlapping numbers wild weights. Ridge and Lasso hold "
        "them back.",
        "A small shop or a new market should use them; a shop with thousands of customers can use either.",
    ], size=12, height=3.9)

    s = d.content(3, "How few numbers are enough?",
                  f"{int(small_card['n_features'])}: the Lasso keeps {int(small_card['n_features'])} of "
                  f"{int(full['n_features']) + 1} numbers and loses {(full['top20_capture'] - small_card['top20_capture']) * 100:.1f} "
                  "points of revenue found.")
    _picture(s, figures["scorecard"], MARGIN, BODY_TOP, CONTENT_W, 3.2)
    kept = [FEATURE_LABELS.get(f.strip(), f.strip()) for f in small_card["features"].split(",")]
    _bullets(s, BODY_TOP + 3.35, [
        f"The {len(kept)} it keeps: {'; '.join(kept).lower()}. That is RFM plus how many months a customer buys in.",
        "Of the monthly spends, the last three months carry the most weight; a year ago counts again (seasonal buyers).",
    ], size=12, height=1.3)

    # === 4. Takeaways =====================================================
    d.section(4)
    s = d.content(4, "What should the shop do with each segment?",
                  "Protect the best, win newcomers in their first three months, and spend little on the lapsed.")
    cols = [
        ("Best customers", ACCENT, [f"{_pct(best['share_of_customers'])} of customers, "
                                    f"{_pct(best['share_of_next_revenue'])} of revenue.",
                                    "Keep them: service, early access, account contact."]),
        ("Regulars", INK, [f"{_pct(pr.loc['Regulars', 'share_of_customers'])} of customers, "
                           f"{_pct(pr.loc['Regulars', 'share_of_next_revenue'])} of revenue.",
                           "Nudge the ones moving up; watch the ones going quiet."]),
        ("Newcomers", ACCENT, [f"{_pct(new['share_of_customers'])} of customers; "
                               f"{_pct(mv.loc['Newcomers', 'Lapsed'])} lapse within 3 months.",
                               "Follow up after the first order."]),
        ("Lapsed", INK, [f"{_pct(lap['share_of_customers'])} of customers, {_pct(lap['share_of_next_revenue'])} of "
                         "revenue.", "Cheap win-back only; most will not return."]),
    ]
    w4 = (CONTENT_W - 3 * 0.25) / 4
    for i, (head, acc, lines) in enumerate(cols):
        _column(s, MARGIN + i * (w4 + 0.25), BODY_TOP + 0.1, w4, head, lines, accent=acc, size=12, height=3.0)
    add_footnote(s, MARGIN, 5.4, CONTENT_W, "To rank customers for a campaign, last year's spend is enough. A model "
                 "is worth it to predict who comes back, or with few customers, regularized.")

    # === Appendix =========================================================
    d.section("A")
    s = d.content("A", "Why four segments?",
                  f"Customers form a continuum (silhouette at most {ck['silhouette'].max():.2f}); four is the most that "
                  "stays stable and keeps newcomers apart.")
    _picture(s, figures["choose_k"], MARGIN, BODY_TOP, CONTENT_W, 2.8)
    _bullets(s, BODY_TOP + 2.95, [
        f"Two or three segments score slightly better ({ck.loc[3, 'silhouette']:.2f} vs {ck.loc[4, 'silhouette']:.2f}) "
        "but merge newcomers with regulars, who need different treatment.",
        f"Four segments are stable ({ck.loc[4, 'stability']:.2f} agreement across random starts) and the smallest "
        f"holds {_pct(ck.loc[4, 'smallest_segment'])} of customers; from six on, segments change with the random start.",
        "K-Means uses the five numbers on a log scale, standardized; PCA only draws the map.",
    ], size=12, height=1.9)

    s = d.content("A", "What are the limits?", "One shop, one season, and spend alone; no margins or campaign results.")
    _bullets(s, BODY_TOP + 0.1, [
        "One UK gift-ware shop with many wholesalers, 2009-2011. The segments describe this shop's customers.",
        "The test quarter (Sep-Nov 2011) is the run-up to Christmas, the shop's busiest season.",
        "Revenue, not profit: the data have no costs or margins.",
        f"{_pct(cl['Lines without a Customer ID removed'] / cl['Invoice lines published'])} of lines have no customer "
        "and are left out.",
        "No campaign was tested: the actions per segment follow from the numbers, not from an experiment.",
    ], size=13, height=4.2)

    assert d.page == TOTAL, f"TOTAL is {TOTAL} but the deck has {d.page} slides"
    return save_report(d.prs, output_dir, "Executive_Customer_Segmentation_Report")
