"""
report_builder.py
Executive PowerPoint for the Congklak strategy study, built on the
portfolio's shared design system (Project/Executive_Report_Template).

Why the deck is written as questions: like every deck in this portfolio, a
reader may open it cold or jump to one slide. Every content slide is titled
with the question it answers, and the line under the title gives the answer
in plain words. Titles and answer lines alone tell the story; the chart under
them is the evidence.

Why the answers are computed: each answer line is built from the result
tables in result/ (strength, first move, opening values, first-turn haul), so
a re-run with more games or another strategy rewrites the answers too.

Sections:
  Cover, the answer on one slide, contents
  1  The game          : the rules (traditional relay vs Kalah), the strategies
  2  Who wins          : strength under traditional rules, head to head
  3  The rules matter  : rankings under both rules, the first move, the opening
  4  Takeaways
  Appendix             : how the strategies search, limits
"""

import os
import sys

from pptx.enum.text import PP_ALIGN
from pptx.util import Inches

from engine import KALAH, RELAY, RULES

_TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "Executive_Report_Template")
sys.path.insert(0, _TEMPLATE_DIR)
from report_template import (  # noqa: E402
    INK, ACCENT, BODY_CLR, LABEL_CLR, DIVIDER, FOOTER_CLR, HEAD_FONT, SLIDE_W, MARGIN,
    new_presentation, new_slide, add_text, add_stat_card, add_panel, add_table, add_footnote, save_report, _rect,
)

KICKER = "Congklak strategy study"
TOTAL = 18
CONTENT_W = SLIDE_W - 2 * MARGIN
BODY_TOP = 2.05

SECTIONS = {
    0: ("Overview", []),
    1: ("The game", ["How is Congklak played?", "Which strategies were tested?"]),
    2: ("Who wins", ["Which strategy wins under traditional rules?", "How do the strategies do head to head?"]),
    3: ("The rules matter", ["Do the rules change who wins?", "How much is moving first worth?",
                             "Which first move is best?"]),
    4: ("Takeaways", ["What should a player do?"]),
    "A": ("Appendix: method", ["How do the search strategies work?", "What are the limits?"]),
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


def build_executive_report(t, figures, output_dir):
    """
    t       : dict of result tables from experiments.run_all / load_all
              (games, strength, first_move, openings, first_turn)
    figures : dict of figure paths: strength, win_matrix, first_move, openings
    """
    d = _Deck()
    st = t["strength"]
    sr, sk = (st[st["rules"] == r].set_index("strategy") for r in (RELAY, KALAH))
    order_r, order_k = sr["score_share"].sort_values(ascending=False), sk["score_share"].sort_values(ascending=False)
    top_r, second_r = order_r.index[0], order_r.index[1]
    top_k = order_k.index[0]
    fm = t["first_move"].set_index(["rules", "setting"])
    sp = "Minimax-6 vs itself"
    fr, fk = fm.loc[(RELAY, sp)], fm.loc[(KALAH, sp)]
    rr, rk = fm.loc[(RELAY, "Random vs Random")], fm.loc[(KALAH, "Random vs Random")]
    ft = t["first_turn"].set_index("rules")
    op = t["openings"]
    opr, opk = op[op["rules"] == RELAY].set_index("hole"), op[op["rules"] == KALAH].set_index("hole")
    best_hole_r = int(opr["value_for_first_player"].idxmax())
    best_hole_k = int(opk["value_for_first_player"].idxmax())
    spread_k = opk["value_for_first_player"].max() - opk["value_for_first_player"].min()
    rank = st.pivot(index="strategy", columns="rules", values="rank")
    moved = rank[(rank[RELAY] - rank[KALAH]).abs() >= 2]
    games_per_pair = int(len(t["games"]) / t["games"].groupby("rules").ngroups /
                         (len(sr) * (len(sr) - 1) / 2))
    seeds_total = 98
    gap_clear = sr.loc[top_r, "ci_low"] > sr.loc[second_r, "ci_high"]

    # --- 1. Cover ----------------------------------------------------------
    s = d.prs.slides.add_slide(d.prs.slide_layouts[6])
    d._next()
    add_text(s, MARGIN, 0.9, 4, 0.4, [("Game strategy case study", 13, True, ACCENT, False)])
    add_text(s, MARGIN, 1.35, CONTENT_W, 2.0, [("Which Congklak strategy wins, and do the rules decide?", 36, False, INK,
                                               False)], font=HEAD_FONT)
    _rect(s, MARGIN, 3.45, 0.6, 0.035, ACCENT)
    add_text(s, MARGIN, 3.65, 8.4, 1.6, [
        (f"Seven strategies, from random play to tree search, in a round-robin tournament under traditional relay "
         f"sowing and under Kalah rules: {len(t['games']):,} games in total.", 16, False, BODY_CLR, False)])
    add_text(s, MARGIN, 5.55, 8.6, 1.0, [
        ("Method: rules engine, alpha-beta minimax, Monte Carlo tree search, random openings with seats swapped", 12,
         False, LABEL_CLR, False),
        ("Rules: Indonesian sources on Congklak; every source is listed in the project README", 12, False, LABEL_CLR,
         False)], space_after=4)

    # --- 2. The answer -----------------------------------------------------
    s = d.content(0, "Which strategy wins, and do the rules decide?",
                  f"{top_r} wins under traditional rules, but the bigger effect is the rules: relay sowing hands the "
                  f"first player a huge head start.")
    w = (CONTENT_W - 2 * 0.3) / 3
    cards = [
        (f"{sr.loc[top_r, 'score_share']:.0%}", f"of points won by {top_r} under traditional rules"),
        (f"{fr['first_player_wins']:.0%}", f"of games won by the first player when Minimax-6 plays itself "
                                           f"(Kalah: {fk['first_player_wins']:.0%})"),
        (f"{int(ft.loc[RELAY, 'seeds_banked'])} of {seeds_total}", "seeds or more the first player can bank "
                                                                   "before the opponent moves at all"),
    ]
    for i, (v, lab) in enumerate(cards):
        add_stat_card(s, MARGIN + i * (w + 0.3), BODY_TOP + 0.15, v, lab, width=w, height=1.7, value_size=28,
                      label_size=13)
    add_text(s, MARGIN, 4.3, CONTENT_W, 0.3, [("Why", 13, True, LABEL_CLR, False)])
    _bullets(s, 4.65, [
        f"{top_r} wins under both rule sets ({sr.loc[top_r, 'score_share']:.0%} and {sk.loc[top_r, 'score_share']:.0%} "
        "of points); below it, the order depends on the rules.",
        f"In relay sowing one turn can chain many extra turns: the first player can bank at least "
        f"{int(ft.loc[RELAY, 'seeds_banked'])} seeds before the opponent moves, against "
        f"{int(ft.loc[KALAH, 'seeds_banked'])} under Kalah.",
        "Traditional play starts with both players moving at the same time, a rule not modelled here.",
    ], height=2.1)

    # --- 3. Contents -------------------------------------------------------
    s = d.content(0, "What is in this deck?", "Each slide title is a question; the line under it is the answer.")
    rows = [(1, "The game", "4-6"), (2, "Who wins", "7-9"), (3, "The rules matter", "10-13"),
            (4, "Takeaways", "14-15"), ("A", "Appendix: how the analysis works", "16-18")]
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

    # === 1. The game ======================================================
    d.section(1)
    s = d.content(1, "How is Congklak played?",
                  "Seven holes and seven seeds a side; traditionally the seeds keep moving in relays.")
    add_table(s, MARGIN, BODY_TOP + 0.1, CONTENT_W, ["The last seed lands in…", "Traditional (relay)", "Kalah (one lap)"], [
        ("Your own store", "Move again", "Move again"),
        ("A hole that already has seeds", "Lift them all and keep sowing", "Turn ends"),
        ("An empty hole on your side", "Capture the hole opposite (nembak)", "Capture the hole opposite"),
        ("An empty hole on the other side", "Turn ends (mati)", "Turn ends"),
    ], header_h=0.45, row_h=0.55, first_col_frac=0.34)
    _bullets(s, 4.75, [
        "Both: sow through your own store, skip the opponent's; the game ends when one side is empty, and the seeds "
        "left on each side go to its owner.",
        "Kalah is the one-lap rule set common in the West. An earlier version of this project played Kalah while "
        "calling it Congklak; both are now modelled.",
    ], size=12, height=1.6)

    s = d.content(1, "Which strategies were tested?", "Seven, from no thought at all to tree search.")
    add_table(s, MARGIN, BODY_TOP + 0.1, CONTENT_W, ["Strategy", "How it chooses a move"], [
        ("Random", "Any legal hole"),
        ("Greedy", "Best store difference right after the move"),
        ("Heuristic", "How many people play: extra turn first, then the biggest gain, then the hole nearest the store"),
        ("Lookahead", "Own move plus the greedy reply of whoever moves next"),
        ("Minimax-3 / -6", "Alpha-beta search 3 or 6 moves deep"),
        ("MCTS", "Monte Carlo tree search: 400 random playouts per move, no hand-made evaluation"),
    ], header_h=0.42, row_h=0.5, first_col_frac=0.22)
    add_footnote(s, MARGIN, 5.9, CONTENT_W,
                 f"Each pair plays {games_per_pair} games per rule set: random 2-move openings, each played twice with the "
                 "seats swapped.")

    # === 2. Who wins ======================================================
    d.section(2)
    s = d.content(2, "Which strategy wins under traditional rules?",
                  f"{top_r}, with {sr.loc[top_r, 'score_share']:.0%} of points"
                  + (f", clearly ahead of {second_r} ({sr.loc[second_r, 'score_share']:.0%})." if gap_clear else
                     f"; {second_r} ({sr.loc[second_r, 'score_share']:.0%}) is within the margin of error."))
    _picture(s, figures["strength"], MARGIN, BODY_TOP, CONTENT_W, 3.9)
    add_footnote(s, MARGIN, 6.1, CONTENT_W,
                 "Share of points against all other strategies (self-play excluded); bars are 95% Wilson intervals. "
                 "Ordered by the traditional-rules result.")

    s = d.content(2, "How do the strategies do head to head?",
                  f"Under traditional rules {top_r} beats every other strategy." if _head_to_head(t, RELAY, top_r) else
                  f"Under traditional rules even {top_r} loses some match-ups.")
    _picture(s, figures["win_matrix"], MARGIN, BODY_TOP, CONTENT_W, 3.95)
    add_footnote(s, MARGIN, 6.1, CONTENT_W, "Each cell: the row strategy's share of points against the column "
                 "strategy, both seats pooled. Above 50% means the row strategy is stronger.")

    # === 3. The rules matter ==============================================
    d.section(3)
    s = d.content(3, "Do the rules change who wins?",
                  (f"The winner stays the same ({top_r}), but "
                   f"{', '.join(moved.index)} move{'s' if len(moved) == 1 else ''} two places or more." if len(moved) else
                   f"The winner stays the same ({top_r}) and the order barely moves.") if top_r == top_k else
                  f"Yes: {top_r} wins under traditional rules, {top_k} under Kalah.")
    ranks = st.pivot(index="strategy", columns="rules", values="score_share").sort_values(RELAY, ascending=False)
    add_table(s, MARGIN, BODY_TOP + 0.1, 5.6, ["Strategy", "Traditional", "Kalah"],
              [(n, f"#{int(rank.loc[n, RELAY])}  {ranks.loc[n, RELAY]:.0%}", f"#{int(rank.loc[n, KALAH])}  "
                f"{ranks.loc[n, KALAH]:.0%}") for n in ranks.index], header_h=0.42, row_h=0.42, first_col_frac=0.4)
    _column(s, MARGIN + 5.85, BODY_TOP + 0.1, CONTENT_W - 5.85, "What changes", [
        f"Heuristic, which chases extra turns, is #{int(rank.loc['Heuristic', RELAY])} under relay rules and "
        f"#{int(rank.loc['Heuristic', KALAH])} under Kalah: extra turns are worth far more when they chain.",
        f"Lookahead, which predicts one reply, is #{int(rank.loc['Lookahead', KALAH])} under Kalah but "
        f"#{int(rank.loc['Lookahead', RELAY])} under relay rules: a relay reply is hard to foresee.",
    ], size=12, height=3.6)

    s = d.content(3, "How much is moving first worth?",
                  f"Under relay sowing a strong first player won {int(round(fr['first_player_wins'] * fr['games']))} of "
                  f"{int(fr['games'])} games against an equal opponent; under Kalah {fk['first_player_wins']:.0%}.")
    _picture(s, figures["first_move"], MARGIN, BODY_TOP, 5.9, 3.9, center=False)
    _column(s, MARGIN + 6.15, BODY_TOP + 0.05, CONTENT_W - 6.15, "Why", [
        f"Seven seeds in hole 1 end exactly in the store: an extra turn. Under relay rules the first player can chain "
        f"such turns and bank at least {int(ft.loc[RELAY, 'seeds_banked'])} of {seeds_total} seeds before the opponent moves.",
        f"Even random play shows it: {rr['first_player_wins']:.0%} first-player wins (Kalah {rk['first_player_wins']:.0%}).",
        f"Self-play games differ through random tie-breaks: {int(fr['distinct_games'])} of {int(fr['games'])} were "
        "distinct.",
    ], size=12, height=3.9)

    s = d.content(3, "Which first move is best?",
                  f"Under relay sowing hole {best_hole_r} by far; under Kalah the openings are within "
                  f"{spread_k:.1f} seeds of each other.")
    _picture(s, figures["openings"], MARGIN, BODY_TOP, CONTENT_W, 3.6)
    add_footnote(s, MARGIN, 5.85, CONTENT_W,
                 "Value of each first move by an alpha-beta search 8 moves deep, in store-difference units from the first "
                 f"player's side. Best Kalah opening: hole {best_hole_k}. Hole 1 is the hole farthest from the store.")

    # === 4. Takeaways =====================================================
    d.section(4)
    s = d.content(4, "What should a player do?",
                  "Look a few moves ahead, chase extra turns, and under relay rules never give the first move away.")
    _column(s, MARGIN, BODY_TOP + 0.1, 4.35, "Playing", [
        f"Open with hole {best_hole_r} under relay rules: it ends in the store and starts a chain of extra turns.",
        "Prefer moves that end in your store or capture; the Heuristic player does just that and beats Greedy.",
        f"Searching a few moves ahead is worth more than any single rule of thumb: {top_r} tops both tables.",
    ], height=3.9)
    _column(s, MARGIN + 4.65, BODY_TOP + 0.1, 4.35, "Setting up a fair game", [
        "Under relay rules the first move is a large advantage. Play two games with the seats swapped, or keep the "
        "traditional simultaneous start.",
        "Agree on the capture rule first: some regions allow nembak only after one full lap.",
    ], accent=INK, height=3.9)

    # === Appendix =========================================================
    d.section("A")
    s = d.content("A", "How do the search strategies work?",
                  "Minimax assumes the best reply; MCTS samples random games and keeps the move that wins most.")
    steps = [
        ("1", "Rules engine", "Applies one move with relay sowing, extra turns and captures; the same code for both rule sets."),
        ("2", "Minimax", "Alpha-beta search; an extra turn keeps the same player; leaves scored by store + ½ seeds in play."),
        ("3", "MCTS", "400 playouts per move; UCT balances trying new moves and replaying good ones."),
        ("4", "Fair tests", "Random 2-move openings, seats swapped, self-play left out, 95% Wilson intervals."),
    ]
    w = (CONTENT_W - 3 * 0.25) / 4
    for i, (n, head, body) in enumerate(steps):
        x = MARGIN + i * (w + 0.25)
        add_panel(s, x, BODY_TOP + 0.1, w, 3.0, accent=ACCENT)
        add_text(s, x, BODY_TOP + 0.2, w, 3.0, [(n, 26, False, ACCENT, False), (head, 14, True, INK, False),
                                                 (body, 12, False, BODY_CLR, False)], space_after=4)

    s = d.content("A", "What are the limits?", "One board size, one capture rule, and search limited by speed.")
    _bullets(s, BODY_TOP + 0.1, [
        "The traditional simultaneous first turn and multi-round play with 'burnt' holes are not modelled.",
        "Captures are allowed at any time; some regions allow them only after a full lap.",
        f"{games_per_pair} games per pair: differences smaller than the 95% intervals are not proven.",
        "Search strength is limited by speed: depth 6 for Minimax and 400 playouts for MCTS. Stronger settings could reorder the top.",
    ], size=13, height=4.2)

    assert d.page == TOTAL, f"TOTAL is {TOTAL} but the deck has {d.page} slides"
    return save_report(d.prs, output_dir, "Executive_Congklak_Report")


def _head_to_head(t, rules, name):
    """True if `name` scores above 50% against every other strategy under `rules`."""
    import experiments as X
    m = X.win_matrix(t["games"], rules)
    return bool((m.loc[name].drop(name, errors="ignore").dropna() > 0.5).all())
