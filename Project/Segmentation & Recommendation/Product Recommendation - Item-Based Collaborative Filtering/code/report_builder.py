"""
report_builder.py
Executive PowerPoint for the product recommendation study, built on the
portfolio's shared design system (Project/Executive_Report_Template).

Why the deck is written as questions: like every deck in this portfolio, a
reader may open it cold or jump to one slide. Every content slide is titled
with the question it answers, and the line under the title gives the answer
in plain words, computed from the result tables in result/. Titles and
answer lines alone tell the story; the chart under them is the evidence.

Sections:
  Cover, the answer on one slide, contents
  1  The data                 : what the purchase history looks like
  2  Which list works         : reminders vs recommendations, who gains, every quarter, list length
  3  What the shop gets       : products bought together
  4  Takeaways                : what to show each customer
  Appendix                    : how it is tested, limits
"""

import os
import sys

from pptx.enum.text import PP_ALIGN
from pptx.util import Inches

_TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "Executive_Report_Template")
sys.path.insert(0, _TEMPLATE_DIR)
from report_template import (  # noqa: E402
    INK, ACCENT, BODY_CLR, LABEL_CLR, DIVIDER, FOOTER_CLR, HEAD_FONT, SLIDE_W, MARGIN,
    new_presentation, new_slide, add_text, add_stat_card, add_panel, add_table, add_footnote, save_report, _rect,
)

KICKER = "Product recommendation study"
TOTAL = 17
CONTENT_W = SLIDE_W - 2 * MARGIN
BODY_TOP = 2.05
MAIN = "2011-09-01"

SECTIONS = {
    0: ("Overview", []),
    1: ("The data", ["What does the purchase history look like?"]),
    2: ("Which list works", ["Does a reminder beat a recommendation?", "Who gains from recommendations?",
                             "Does it hold in every quarter?", "How long should the list be?"]),
    3: ("What the shop gets", ["Which products go together?"]),
    4: ("Takeaways", ["What should each customer see?"]),
    "A": ("Appendix: method", ["How is it tested?", "What are the limits?"]),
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


def build_executive_report(t, figures, output_dir):
    """
    t       : dict of result tables from pipeline.run_all / load_all
    figures : dict of figure paths: method_scores, quarters, by_history, list_length
    """
    d = _Deck()
    cl = t["cleaning"].set_index("step")["lines"]
    info = t["data_info"].assign(snapshot=t["data_info"]["snapshot"].astype(str)).set_index("snapshot")
    im = info.loc[MAIN]
    sc = t["scores"].assign(snapshot=t["scores"]["snapshot"].astype(str))
    hr = sc.pivot_table(index=["goal", "method"], columns="snapshot", values="hit_rate")
    main = sc[sc["snapshot"] == MAIN].set_index(["goal", "method"])
    any_, new = main.loc["Any item"], main.loc["New items"]
    bh = t["by_history"].set_index(["goal", "method", "history"])["hit_rate"]
    bk = t["by_k"].set_index(["method", "k"])["hit_rate"]
    tog = t["together"]
    snaps = sorted(sc["snapshot"].unique())
    cf_new_wins = int(sum(hr.loc[("New items", "Item-item CF"), s] == hr.loc["New items"][s].max() for s in snaps))
    again_wins = int(sum(hr.loc[("Any item", "Buy again"), s] == hr.loc["Any item"][s].max() for s in snaps))
    cf_vs_pop = new.loc["Item-item CF", "hit_rate"] / new.loc["Popular", "hit_rate"] - 1

    # --- 1. Cover ----------------------------------------------------------
    s = d.prs.slides.add_slide(d.prs.slide_layouts[6])
    d._next()
    add_text(s, MARGIN, 0.9, 5, 0.4, [("Customer analytics case study", 13, True, ACCENT, False)])
    add_text(s, MARGIN, 1.35, CONTENT_W, 2.0, [("Which ten products should each customer see?", 36, False, INK,
                                                False)], font=HEAD_FONT)
    _rect(s, MARGIN, 3.45, 0.6, 0.035, ACCENT)
    add_text(s, MARGIN, 3.65, 8.4, 1.6, [
        (f"A UK online gift-ware shop with {int(im['items']):,} products. Five ways to pick a list of ten, tested on "
         f"what {int(im['test_customers']):,} customers actually bought in the next three months.", 16, False,
         BODY_CLR, False)])
    add_text(s, MARGIN, 5.55, 8.6, 1.0, [
        ("Method: item-item collaborative filtering against popularity, trending and buy-again lists, tested out of "
         "time on three quarters", 12, False, LABEL_CLR, False),
        ("Data: UCI Online Retail II (CC BY 4.0); every source is listed in the project README", 12, False,
         LABEL_CLR, False)], space_after=4)

    # --- 2. The answer -----------------------------------------------------
    s = d.content(0, "Which ten products should each customer see?",
                  "Mostly what they already buy; recommendations earn their place for products they have never bought.")
    w = (CONTENT_W - 2 * 0.3) / 3
    cards = [
        (_pct(any_.loc["Buy again", "hit_rate"]), "of customers bought again from a list of their own top ten products"),
        (_pct(new.loc["Item-item CF", "hit_rate"]), "bought a new product from a 'customers also bought' list "
                                                    f"(best-sellers: {_pct(new.loc['Popular', 'hit_rate'])})"),
        (_pct(bh.loc[("New items", "Item-item CF", "1 order")]),
         "of one-order customers bought a new product from that list: they gain most"),
    ]
    for i, (v, lab) in enumerate(cards):
        add_stat_card(s, MARGIN + i * (w + 0.3), BODY_TOP + 0.15, v, lab, width=w, height=1.7, value_size=28,
                      label_size=13)
    add_text(s, MARGIN, 4.3, CONTENT_W, 0.3, [("Why", 13, True, LABEL_CLR, False)])
    _bullets(s, 4.65, [
        "Many customers are wholesalers who re-order the same lines: a reminder list is hard to beat.",
        f"For products a customer has never bought, 'customers who bought this also bought' finds "
        f"{_pct(cf_vs_pop)} more buyers than the best-seller list.",
        "A mixed list (five reminders, five suggestions) keeps most of both.",
    ], size=13, height=2.1)

    # --- 3. Contents -------------------------------------------------------
    s = d.content(0, "What is in this deck?", "Each slide title is a question; the line under it is the answer.")
    rows = [(1, "The data", "4-5"), (2, "Which list works", "6-10"), (3, "What the shop gets", "11-12"),
            (4, "Takeaways", "13-14"), ("A", "Appendix: how the analysis works", "15-17")]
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
    s = d.content(1, "What does the purchase history look like?",
                  f"Sparse: a typical customer bought {im['median_products_per_customer']:.0f} of "
                  f"{int(im['items']):,} products in a year.")
    add_table(s, MARGIN, BODY_TOP + 0.1, 5.6, ["12 months before 1 Sep 2011", "Count"], [
        ("Invoice lines published (2009-2011)", f"{int(cl['Invoice lines published']):,}"),
        ("Product lines with a known customer", f"{int(cl['Lines kept']):,}"),
        ("Customers who bought", f"{int(im['train_customers']):,}"),
        ("Products bought", f"{int(im['items']):,}"),
        ("Products per customer (median)", f"{im['median_products_per_customer']:.0f}"),
        ("Customer x product pairs with a purchase", _pct(im["matrix_filled"], 1)),
        ("Customers who bought again, next 3 months", f"{int(im['test_customers']):,}"),
    ], header_h=0.4, row_h=0.42, first_col_frac=0.75)
    _column(s, MARGIN + 5.85, BODY_TOP + 0.1, CONTENT_W - 5.85, "The shop", [
        "A UK online retailer of gift-ware; many of its customers are wholesalers.",
        "Only whether a customer bought a product counts, not how many units: wholesale quantities would drown "
        "everyone else.",
        f"{_pct(1 - im['matrix_filled'], 1)} of the customer x product grid is empty: that is what a recommendation "
        "has to fill.",
    ], size=12, height=3.9)

    # === 2. Which list works ==============================================
    d.section(2)
    s = d.content(2, "Does a reminder beat a recommendation?",
                  f"For any purchase, yes: {_pct(any_.loc['Buy again', 'hit_rate'])} against "
                  f"{_pct(any_.loc['Item-item CF', 'hit_rate'])}. For new products, CF is best at "
                  f"{_pct(new.loc['Item-item CF', 'hit_rate'])}.")
    _picture(s, figures["method_scores"], MARGIN, BODY_TOP, CONTENT_W, 3.0)
    _bullets(s, BODY_TOP + 3.15, [
        "Hit rate: share of customers who bought at least one of their ten products in Sep-Nov 2011.",
        f"The mix (5 + 5) keeps {_pct(any_.loc['Buy again + CF', 'hit_rate'])} on any item; its five suggestions "
        f"alone reach {_pct(new.loc['Buy again + CF', 'hit_rate'])} on new products, about what ten best-sellers do.",
    ], size=12, height=1.6)

    s = d.content(2, "Who gains from recommendations?",
                  f"Light buyers: CF finds a new product for {_pct(bh.loc[('New items', 'Item-item CF', '1 order')])} of "
                  f"one-order customers, {_pct(bh.loc[('New items', 'Item-item CF', 'More than 10')])} of the heaviest.")
    _picture(s, figures["by_history"], MARGIN, BODY_TOP, 5.9, 4.0, center=False)
    _column(s, MARGIN + 6.1, BODY_TOP + 0.05, CONTENT_W - 6.1, "Why", [
        "A customer with one order has not yet seen most of what people like them buy: there is a lot to suggest.",
        "Heavy buyers have already bought the obvious matches; what is left is harder to guess.",
        "CF beats best-sellers for every group of customers.",
    ], size=12, height=4.0)

    s = d.content(2, "Does it hold in every quarter?",
                  f"Buy again wins on any item in {again_wins} of {len(snaps)} quarters; CF wins on new products in "
                  f"{cf_new_wins} of {len(snaps)}.")
    _picture(s, figures["quarters"], MARGIN, BODY_TOP, CONTENT_W, 3.3)
    tr_jun = hr.loc[("New items", "Trending"), "2011-06-01"]
    _bullets(s, BODY_TOP + 3.45, [
        f"The exception: from June, trending products found a new product for {_pct(tr_jun)} of customers, against "
        f"{_pct(hr.loc[('New items', 'Item-item CF'), '2011-06-01'])} for CF. Trending swings with the month: from "
        f"September it fell to {_pct(hr.loc[('New items', 'Trending'), '2011-09-01'])}.",
        "Each test uses only the 12 months before its start date.",
    ], size=12, height=1.3)

    s = d.content(2, "How long should the list be?",
                  f"Short lists favour reminders most: with one product, buy again hits {_pct(bk.loc[('Buy again', 1)])}, "
                  f"CF {_pct(bk.loc[('Item-item CF', 1)])}.")
    _picture(s, figures["list_length"], MARGIN, BODY_TOP, 5.9, 4.0, center=False)
    _column(s, MARGIN + 6.1, BODY_TOP + 0.05, CONTENT_W - 6.1, "What it means", [
        f"Going from 10 to 20 products adds {(bk.loc[('Buy again', 20)] - bk.loc[('Buy again', 10)]) * 100:.0f} "
        f"points for buy again, {(bk.loc[('Item-item CF', 20)] - bk.loc[('Item-item CF', 10)]) * 100:.0f} for CF.",
        "One slot (an e-mail subject, a banner) should be a reminder.",
        "Longer lists (a catalogue page) leave room for suggestions.",
    ], size=12, height=4.0)

    # === 3. What the shop gets ============================================
    d.section(3)
    top = tog.iloc[0]
    s = d.content(3, "Which products go together?",
                  "Colour and size variants of the same product, and matching sets: what a shop assistant would "
                  "suggest.")
    add_table(s, MARGIN, BODY_TOP + 0.05, CONTENT_W, ["Best-seller  +  the product most bought with it", "Bought by", "Bought both"],
              [(f"{r['product']}  +  {r['most_bought_with']}", f"{int(r['bought_by']):,}",
                _pct(r["share_of_buyers_who_bought_both"])) for _, r in tog.head(8).iterrows()],
              header_h=0.36, row_h=0.4, first_col_frac=0.72)
    add_footnote(s, MARGIN, 5.95, CONTENT_W,
                 f"The eight products bought by the most customers, 12 months before 1 Sep 2011. 'Bought both': share of "
                 f"the best-seller's buyers who also bought the partner (e.g. {_pct(top['share_of_buyers_who_bought_both'])} "
                 "for the first row). Partners bought by fewer than 50 customers are left out.")

    # === 4. Takeaways =====================================================
    d.section(4)
    s = d.content(4, "What should each customer see?",
                  "Their own favourites first, then 'customers also bought'; best-sellers only when there is no history.")
    cols = [
        ("Returning buyers", ACCENT, [f"Remind first: {_pct(any_.loc['Buy again', 'hit_rate'])} buy again from "
                                      "their own list.", "Put re-orders in the first slots."]),
        ("New-product slots", INK, [f"Use CF: {_pct(new.loc['Item-item CF', 'hit_rate'])} vs "
                                    f"{_pct(new.loc['Popular', 'hit_rate'])} for best-sellers.",
                                    "Each suggestion comes with its reason: the product it was bought with."]),
        ("Light buyers", ACCENT, ["Suggest more: they gain the most from CF.",
                                  "The first orders are where a new customer is won."]),
    ]
    w3 = (CONTENT_W - 2 * 0.3) / 3
    for i, (head, acc, lines) in enumerate(cols):
        _column(s, MARGIN + i * (w3 + 0.3), BODY_TOP + 0.1, w3, head, lines, accent=acc, size=12, height=3.0)
    add_footnote(s, MARGIN, 5.4, CONTENT_W, "Trending beat CF on new products in one quarter of three (from June): "
                 "worth testing as a separate slot, not as the main list.")

    # === Appendix =========================================================
    d.section("A")
    s = d.content("A", "How is it tested?",
                  "Out of time: learn from the 12 months before a date, score on what customers bought in the 3 months after.")
    add_table(s, MARGIN, BODY_TOP + 0.05, CONTENT_W, ["Method", "How the ten products are picked"], [
        ("Popular", "Bought by the most customers in the last 12 months; the same list for everyone"),
        ("Trending", "The same, over the last 30 days"),
        ("Buy again", "The customer's own products, the most re-ordered first"),
        ("Item-item CF", "Products bought by the same customers as the customer's own (cosine similarity)"),
        ("Buy again + CF", "Five of the customer's own products, then five new ones from CF"),
    ], header_h=0.36, row_h=0.42, first_col_frac=0.22)
    _bullets(s, BODY_TOP + 2.75, [
        "Any item: the customer bought at least one of the ten. New items: at least one they had never bought before "
        "(products they already bought are left out of the list).",
        f"Three tests (from {', '.join(s_[:7] for s_ in snaps)}); only customers who bought in both periods count.",
    ], size=12, height=1.6)

    s = d.content("A", "What are the limits?", "A replay of past purchases, not a test with real customers.")
    _bullets(s, BODY_TOP + 0.1, [
        "A hit means the customer bought the product, not that the list caused it: many would have bought anyway. "
        "Only an A/B test measures the extra sales.",
        "One UK gift-ware shop with many wholesalers, 2009-2011.",
        "Products first sold after the start date cannot be recommended (the cold-start problem).",
        f"{_pct(cl['Lines without a Customer ID removed'] / cl['Invoice lines published'])} of lines have no customer "
        "and are left out.",
        "Ranks only by purchase history; price, margin and stock are not considered.",
    ], size=13, height=4.2)

    assert d.page == TOTAL, f"TOTAL is {TOTAL} but the deck has {d.page} slides"
    return save_report(d.prs, output_dir, "Executive_Product_Recommendation_Report")
