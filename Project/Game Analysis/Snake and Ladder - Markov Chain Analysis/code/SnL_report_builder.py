"""
SnL_report_builder.py
Executive PowerPoint for the Snake and Ladder Markov-chain analysis, built on
the portfolio's shared design system (Project/Executive_Report_Template).

Why the deck is written as questions: like every deck in this portfolio, a
reader may open it cold or jump to one slide. Every content slide is titled
with the question it answers, and the line under the title gives the answer
in plain words. Titles and answer lines alone tell the story; the chart under
them is the evidence.

Why the answers are computed: each answer line is built from the same results
as the chart under it (expected steps, finish-time distribution, impact table,
dice comparison). Change the board or the dice count in the notebook's
Parameters cell and the answers rewrite themselves.

Sections:
  Cover, the answer on one slide, contents
  1  The board          : where a player is best and worst off (photo + heatmap), the rules
  2  Game length        : how long a game takes, and how predictable that is
  3  What changes it    : each snake and ladder, the number of dice
  4  Takeaways          : what players and board designers can do with this
  Appendix              : how the model works, limits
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

KICKER = "Snake and Ladder"
TOTAL = 16
CONTENT_W = SLIDE_W - 2 * MARGIN
BODY_TOP = 2.05

SECTIONS = {
    0: ("Overview", []),
    1: ("The board", ["Where on the board is a player best and worst off?", "What rules does the model play by?"]),
    2: ("Game length", ["How long does a game take?"]),
    3: ("What changes the length", ["Which snakes and ladders matter most?", "Does rolling more dice make the game faster?"]),
    4: ("Takeaways", ["What can players and board designers do with this?"]),
    "A": ("Appendix: method", ["How does the model work?", "What are the limits?"]),
}


def _picture(slide, path, left, top, max_w, max_h, center=True):
    """Place an image inside a box, keeping its aspect ratio."""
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
        add_text(s, MARGIN, 2.6, CONTENT_W, 0.9, [("How the analysis works" if key == "A" else name, 34, False, INK, False)],
                 font=HEAD_FONT)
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


def _el(row):
    return f"{int(row['Start'])} → {int(row['End'])}"


def build_executive_report(r, figures, output_dir):
    """
    r       : dict of results computed in the notebook:
              n_dice, board_size, snake_ladder_df, expected_steps (array, square 1..99),
              finish_stats (median, p10, p90, p99, mean, std, mode), impact_df, comparison_df,
              empty_board_steps (expected steps with no snakes or ladders)
    figures : dict of image paths: board_photo, heatmap, finish, impact, dice
    """
    d = _Deck()
    e = r["expected_steps"]
    fs = r["finish_stats"]
    sl = r["snake_ladder_df"]
    imp = r["impact_df"]
    cmp_ = r["comparison_df"].set_index("n_dice")["expected_steps"]
    n_ladders, n_snakes = int((sl["type"] == "Ladder").sum()), int((sl["type"] == "Snake").sum())

    best_sq = int(e.argmin()) + 1
    worst_sq = int(e.argmax()) + 1
    worst_snake = sl[(sl["type"] == "Snake") & (sl["start"] == worst_sq)]
    ladders, snakes = imp[imp["Type"] == "Ladder"], imp[imp["Type"] == "Snake"]
    saved, added = ladders["Impact"].sum(), -snakes["Impact"].sum()
    top_snake = snakes.loc[snakes["Impact"].idxmin()]
    second_snake = snakes.drop(top_snake.name).loc[lambda x: x["Impact"].idxmin()]
    top_ladder = ladders.loc[ladders["Impact"].idxmax()]
    bad_ladders = ladders[ladders["Impact"] < 0]
    best_n = int(cmp_.idxmin())
    max_n = int(cmp_.index.max())
    one = cmp_.loc[1] if 1 in cmp_.index else e[0]

    # --- 1. Cover ----------------------------------------------------------
    s = d.prs.slides.add_slide(d.prs.slide_layouts[6])
    d._next()
    add_text(s, MARGIN, 0.9, 4, 0.4, [("Probability case study", 13, True, ACCENT, False)])
    add_text(s, MARGIN, 1.35, CONTENT_W, 2.0, [("How long does a game of Snake and Ladder really take?", 36, False, INK,
                                               False)], font=HEAD_FONT)
    _rect(s, MARGIN, 3.45, 0.6, 0.035, ACCENT)
    add_text(s, MARGIN, 3.65, 8.4, 1.6, [
        (f"An exact analysis of one Indonesian Ular Tangga board: {r['board_size']} squares, {n_ladders} ladders and "
         f"{n_snakes} snakes. How long a game lasts, which snakes and ladders decide it, and whether more dice help.",
         16, False, BODY_CLR, False)])
    add_text(s, MARGIN, 5.55, 8.6, 1.0, [
        ("Method: absorbing Markov chain, solved exactly with the fundamental matrix (no simulation)", 12, False,
         LABEL_CLR, False),
        ("Board: the layout of a physical board, photographed in the project's docs folder; sources in the README",
         12, False, LABEL_CLR, False)], space_after=4)

    # --- 2. The answer -----------------------------------------------------
    s = d.content(0, "How long does a game take?",
                  f"About {fs['mean']:.0f} steps with one die, but anything from {fs['p10']:.0f} to {fs['p90']:.0f} "
                  f"is normal.")
    w = (CONTENT_W - 2 * 0.3) / 3
    cards = [
        (f"{fs['mean']:.1f}", "expected steps from square 1, one die"),
        (f"{fs['p10']:.0f}-{fs['p90']:.0f}", "steps: the middle 80% of games"),
        (f"{best_n} dice", f"the fastest game: {cmp_.loc[best_n]:.1f} steps on average"),
    ]
    for i, (v, lab) in enumerate(cards):
        add_stat_card(s, MARGIN + i * (w + 0.3), BODY_TOP + 0.15, v, lab, width=w, height=1.7, value_size=30,
                      label_size=13)
    add_text(s, MARGIN, 4.3, CONTENT_W, 0.3, [("Why", 13, True, LABEL_CLR, False)])
    _bullets(s, 4.65, [
        f"Snakes outweigh ladders: removed one at a time, the snakes add {added:.0f} steps and the ladders save "
        f"{saved:.0f}. Without any of them the game would take {r['empty_board_steps']:.0f} steps.",
        f"The snake at {_el(top_snake)} alone adds {-top_snake['Impact']:.0f} steps: it strikes just before the finish.",
        f"More dice help up to {best_n}; beyond that, big rolls overshoot square {r['board_size']}, which must be hit exactly.",
    ], height=2.1)

    # --- 3. Contents -------------------------------------------------------
    s = d.content(0, "What is in this deck?", "Each slide title is a question; the line under it is the answer.")
    rows = [(1, "The board", "4-6"), (2, "Game length", "7-8"), (3, "What changes the length", "9-11"),
            (4, "Takeaways", "12-13"), ("A", "Appendix: how the analysis works", "14-16")]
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

    # === 1. The board =====================================================
    d.section(1)
    worst_note = (f", the head of the snake down to {int(worst_snake['finish'].iloc[0])}" if len(worst_snake) else "")
    s = d.content(1, "Where on the board is a player best and worst off?",
                  f"Best on square {best_sq} ({e[best_sq - 1]:.0f} steps left), worst on square {worst_sq} "
                  f"({e[worst_sq - 1]:.0f}){worst_note}.")
    _picture(s, figures["board_photo"], MARGIN, BODY_TOP, 4.3, 3.95)
    _picture(s, figures["heatmap"], MARGIN + 4.55, BODY_TOP, CONTENT_W - 4.55, 3.95)
    add_footnote(s, MARGIN, 6.1, CONTENT_W,
                 "Left: the physical board the layout is taken from. Right: the same board as a heatmap of the expected "
                 "steps still needed from each square; darker means a longer way to go.")

    s = d.content(1, "What rules does the model play by?",
                  f"One player, {r['n_dice']} die, land exactly on {r['board_size']}; an overshoot bounces back.")
    add_table(s, MARGIN, BODY_TOP + 0.1, CONTENT_W, ["Rule", "As modelled"], [
        ("Board", f"{r['board_size']} squares, {n_ladders} ladders, {n_snakes} snakes, from the photographed board"),
        ("Start", "On square 1"),
        ("Finish", f"Exact landing on {r['board_size']}; an overshoot bounces back by the excess (98 + 5 → 97)"),
        ("Snake or ladder", "Counted as a step of its own: landing on it, then the climb or slide"),
        ("Extra turn on a 6", "Not modelled"),
        ("Dice", "Sum of 1 to 7 standard dice per turn, compared in section 3"),
    ], header_h=0.42, row_h=0.5, first_col_frac=0.26)
    add_footnote(s, MARGIN, 5.85, CONTENT_W,
                 "Rule sets differ: some start off the board, some keep the token still on an overshoot, and most move "
                 "up a ladder in the same turn. The README lists the variants and their effect.")

    # === 2. Game length ===================================================
    d.section(2)
    s = d.content(2, "How long does a game take?",
                  f"Half of all games end within {fs['median']:.0f} steps, but 1 in 10 takes more than {fs['p90']:.0f}.")
    _picture(s, figures["finish"], MARGIN, BODY_TOP, 5.7, 4.0, center=False)
    panel_left = MARGIN + 5.95
    panel_w = SLIDE_W - MARGIN - panel_left
    for i, (v, lab) in enumerate([
        (f"{fs['mode']:.0f}", "most likely single length (steps)"),
        (f"{fs['median']:.0f}", "median: half the games end by then"),
        (f"{fs['mean']:.1f}", "mean, pulled up by long games"),
        (f"{fs['p99']:.0f}", "99th percentile: the rare marathon"),
    ]):
        add_stat_card(s, panel_left, BODY_TOP + i * 1.0, v, lab, width=panel_w, height=0.9, value_size=22, label_size=11)
    add_footnote(s, MARGIN, 6.2, CONTENT_W,
                 f"Standard deviation {fs['std']:.1f} steps, almost as large as the mean: plan for a range, not one number.")

    # === 3. What changes the length =======================================
    d.section(3)
    s = d.content(3, "Which snakes and ladders matter most?",
                  f"The two snakes before the finish: {_el(top_snake)} adds {-top_snake['Impact']:.0f} steps, "
                  f"{_el(second_snake)} adds {-second_snake['Impact']:.0f}.")
    _picture(s, figures["impact"], MARGIN, BODY_TOP, CONTENT_W, 3.75)
    _bullets(s, 5.9, [
        f"The most useful ladder is {_el(top_ladder)}, saving {top_ladder['Impact']:.0f} steps. "
        + (f"{' and '.join(_el(x) for _, x in bad_ladders.iterrows())} slightly lengthen the game: they lift the player "
           "into a stretch with more snakes ahead." if len(bad_ladders) else ""),
        "Each bar removes one element and keeps all others, so the bars do not add up.",
    ], size=12, height=0.9)

    s = d.content(3, "Does rolling more dice make the game faster?",
                  f"Up to {best_n} dice: {one:.1f} steps with one, {cmp_.loc[best_n]:.1f} with {best_n}, then "
                  f"{cmp_.loc[max_n]:.1f} with {max_n}.")
    _picture(s, figures["dice"], MARGIN, BODY_TOP, 6.0, 3.9, center=False)
    _column(s, MARGIN + 6.25, BODY_TOP + 0.05, CONTENT_W - 6.25, "Why it turns", [
        "More dice cover the board in fewer steps.",
        f"But square {r['board_size']} must be hit exactly. Big sums overshoot and bounce back, so near the end a "
        "player with many dice waits longer for the one sum that fits.",
    ], size=12, height=3.8)

    # === 4. Takeaways =====================================================
    d.section(4)
    s = d.content(4, "What can players and board designers do with this?",
                  "Expect a long, uneven game: the last row decides most of it.")
    _column(s, MARGIN, BODY_TOP + 0.1, 4.35, "Players", [
        f"Budget time for about {fs['p90']:.0f} steps, not {fs['mean']:.0f}: one game in ten runs that long.",
        f"For a quicker game, roll {best_n} dice: {cmp_.loc[best_n]:.0f} steps on average instead of {one:.0f}.",
        "Nothing in the game is a choice, so no strategy changes the odds.",
    ], height=3.9)
    _column(s, MARGIN + 4.65, BODY_TOP + 0.1, 4.35, "Board designers", [
        f"The snakes at {int(top_snake['Start'])} and {int(second_snake['Start'])} set the game length more than any "
        "ladder. Shortening them is the strongest lever.",
        f"A long ladder late on the board ({_el(top_ladder)}) is worth far more than ladders near the start.",
        "Re-run the notebook with a new layout to test a design before printing it.",
    ], accent=INK, height=3.9)

    # === Appendix =========================================================
    d.section("A")
    s = d.content("A", "How does the model work?",
                  "The board is a Markov chain: each square is a state, and the dice decide where the next step goes.")
    steps = [
        ("1", "Squares as states", f"{r['board_size']} states; square {r['board_size']} absorbs the player and ends the game."),
        ("2", "Transition matrix", "Built in code from the layout and the dice-sum distribution, so the dice count is a parameter."),
        ("3", "Exact answers", "Fundamental matrix N = (I − Q)⁻¹: expected steps and variance from every square at once."),
        ("4", "What-if", "Remove one snake or ladder, or change the dice, rebuild the matrix and compare."),
    ]
    w = (CONTENT_W - 3 * 0.25) / 4
    for i, (n, head, body) in enumerate(steps):
        x = MARGIN + i * (w + 0.25)
        add_panel(s, x, BODY_TOP + 0.1, w, 3.0, accent=ACCENT)
        add_text(s, x, BODY_TOP + 0.2, w, 3.0, [(n, 26, False, ACCENT, False), (head, 14, True, INK, False),
                                                 (body, 12, False, BODY_CLR, False)], space_after=4)
    add_text(s, MARGIN, 5.5, CONTENT_W, 1.0, [
        ("The finish-time distribution comes from powers of the transition matrix; percentiles are read from it. "
         "Method: Grinstead & Snell, Introduction to Probability, §11.2.", 12, False, LABEL_CLR, False)])

    s = d.content("A", "What are the limits?", "One board, one player, and one way of counting steps.")
    _bullets(s, BODY_TOP + 0.1, [
        "A snake or ladder counts as its own step. Under the common rule that the climb or slide happens in the same "
        "turn, games are shorter (see the README); the rankings of snakes, ladders and dice counts stay the same.",
        "The numbers hold for this layout only; other boards give other lengths.",
        "No bonus roll on a 6 and no multi-player race: with several players each token moves independently.",
        "Impacts are measured one element at a time and interact, so they cannot be summed.",
    ], size=13, height=4.2)

    assert d.page == TOTAL, f"TOTAL is {TOTAL} but the deck has {d.page} slides"
    return save_report(d.prs, output_dir, "Executive_SnakeLadder_Report")
