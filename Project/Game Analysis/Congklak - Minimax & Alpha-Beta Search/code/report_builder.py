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
tables in result/ (strength, benchmark, first move, opening values,
first-turn haul), so a re-run with more games or another rule rewrites the
answers too.

Why the strategies are simple rules: the deck is for players. Every
strategy compared is a rule a person can follow at the board by counting
seeds; the computer search (Minimax-6) appears only as the yardstick that
says how good each rule's moves are.

Sections:
  Cover, the answer on one slide, contents
  1  The game              : the rules (relay vs one lap), the simple rules tested
  2  Which rule wins       : strength, head to head
  3  How close to best play: move quality, results against the benchmark
  4  The rules matter      : rankings under both rule sets, the first move, the opening
  5  Takeaways
  Appendix                 : how the rules were measured, limits
"""

import os
import sys

from pptx.enum.text import PP_ALIGN
from pptx.util import Inches

from engine import ONE_LAP, RELAY, RULES
from strategies import BENCHMARK, RULE_TEXT

_TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "Executive_Report_Template")
sys.path.insert(0, _TEMPLATE_DIR)
from report_template import (  # noqa: E402
    INK, ACCENT, BODY_CLR, LABEL_CLR, DIVIDER, FOOTER_CLR, HEAD_FONT, SLIDE_W, MARGIN,
    new_presentation, new_slide, add_text, add_stat_card, add_panel, add_table, add_footnote, save_report, _rect,
)

KICKER = "Congklak strategy study"
TOTAL = 21
CONTENT_W = SLIDE_W - 2 * MARGIN
BODY_TOP = 2.05

SECTIONS = {
    0: ("Overview", []),
    1: ("The game", ["How is Congklak played?", "Which simple rules were tested?"]),
    2: ("Which rule wins", ["Which simple rule wins?", "How do the rules do head to head?"]),
    3: ("How close to best play", ["How often does each rule find the best move?",
                                   "Can a simple rule beat the computer?"]),
    4: ("The rules matter", ["Does the rule set change which rule wins?", "How much is moving first worth?",
                             "Which first move is best?"]),
    5: ("Takeaways", ["What should a player do?"]),
    "A": ("Appendix: method", ["How was each rule measured?", "What are the limits?"]),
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


def _pct(x):
    return f"{x:.0%}"


def build_executive_report(t, figures, output_dir):
    """
    t       : dict of result tables from experiments.run_all / load_all
              (games, strength, benchmark, first_move, openings, first_turn)
    figures : dict of figure paths: strength, win_matrix, move_quality, first_move, openings
    """
    d = _Deck()
    st = t["strength"]
    sr, sk = (st[st["rules"] == r].set_index("strategy") for r in (RELAY, ONE_LAP))
    order_r = sr["score_share"].sort_values(ascending=False)
    order_k = sk["score_share"].sort_values(ascending=False)
    top_r, second_r, top_k = order_r.index[0], order_r.index[1], order_k.index[0]
    bm = t["benchmark"]
    br, bk = (bm[bm["rules"] == r].set_index("strategy") for r in (RELAY, ONE_LAP))
    best_mq_r = br["agreement"].idxmax()
    best_mq_k = bk["agreement"].idxmax()
    fm = t["first_move"].set_index(["rules", "setting"])
    sp = f"{BENCHMARK} vs itself"
    fr, fk = fm.loc[(RELAY, sp)], fm.loc[(ONE_LAP, sp)]
    rr, rk = fm.loc[(RELAY, "Random vs Random")], fm.loc[(ONE_LAP, "Random vs Random")]
    ft = t["first_turn"].set_index("rules")
    op = t["openings"]
    opr, opk = op[op["rules"] == RELAY].set_index("hole"), op[op["rules"] == ONE_LAP].set_index("hole")
    best_hole_r = int(opr["value_for_first_player"].idxmax())
    best_hole_k = int(opk["value_for_first_player"].idxmax())
    spread_k = opk["value_for_first_player"].max() - opk["value_for_first_player"].min()
    rank = st.pivot(index="strategy", columns="rules", values="rank")
    games = t["games"]
    n_players = len(set(games["A"]) | set(games["B"]))
    games_per_pair = int(len(games) / games.groupby("rules").ngroups / (n_players * (n_players - 1) / 2))
    seeds_total = 98
    gap_clear = sr.loc[top_r, "ci_low"] > sr.loc[second_r, "ci_high"]
    n_pos = int(bm["positions"].iloc[0])

    # --- 1. Cover ----------------------------------------------------------
    s = d.prs.slides.add_slide(d.prs.slide_layouts[6])
    d._next()
    add_text(s, MARGIN, 0.9, 4, 0.4, [("Game strategy case study", 13, True, ACCENT, False)])
    add_text(s, MARGIN, 1.35, CONTENT_W, 2.0, [("Which simple Congklak rule wins, and do the rules of the game "
                                                "decide?", 36, False, INK, False)], font=HEAD_FONT)
    _rect(s, MARGIN, 3.45, 0.6, 0.035, ACCENT)
    add_text(s, MARGIN, 3.65, 8.4, 1.6, [
        (f"Seven rules of thumb a person can follow by counting seeds, played against each other and against a "
         f"computer benchmark, under relay sowing and under one-lap rules: {len(games):,} games.", 16, False,
         BODY_CLR, False)])
    add_text(s, MARGIN, 5.55, 8.6, 1.0, [
        (f"Method: rules engine, round-robin with random openings and seats swapped, {BENCHMARK} (alpha-beta search) "
         "as the yardstick", 12, False, LABEL_CLR, False),
        ("Rules: Indonesian sources on Congklak; every source is listed in the project README", 12, False, LABEL_CLR,
         False)], space_after=4)

    # --- 2. The answer -----------------------------------------------------
    same = top_r == top_k
    s = d.content(0, "Which simple rule wins, and do the rules of the game decide?",
                  (f"{top_r} wins under both rule sets" if same else
                   f"{top_r} wins under relay rules, {top_k} under one-lap rules")
                  + "; under relay sowing the first move matters even more than the rule.")
    w = (CONTENT_W - 2 * 0.3) / 3
    cards = [
        (_pct(sr.loc[top_r, "score_share"]), f"of points won by {top_r} against the other simple rules "
                                             f"(relay rules)"),
        (_pct(br.loc[best_mq_r, "agreement"]), f"of positions where {best_mq_r} picks the move the computer rates "
                                               f"best (relay rules)"),
        (f"{int(ft.loc[RELAY, 'seeds_banked'])} of {seeds_total}", "seeds or more the first player can bank "
                                                                   "before the opponent moves at all"),
    ]
    for i, (v, lab) in enumerate(cards):
        add_stat_card(s, MARGIN + i * (w + 0.3), BODY_TOP + 0.15, v, lab, width=w, height=1.7, value_size=28,
                      label_size=13)
    add_text(s, MARGIN, 4.3, CONTENT_W, 0.3, [("Why", 13, True, LABEL_CLR, False)])
    _bullets(s, 4.65, [
        f"Counting whether a hole's seeds end exactly in your store, for another turn, is the most useful single "
        f"thing to look for: {top_r} scores {_pct(sr.loc[top_r, 'score_share'])} and "
        f"{_pct(sk.loc[top_r, 'score_share'])} of points." if top_r in ("Extra Turn", "Combo") else
        f"{top_r} scores {_pct(sr.loc[top_r, 'score_share'])} and {_pct(sk.loc[top_r, 'score_share'])} of points.",
        (f"No simple rule comes close to the computer: under relay rules none took a single point from "
         f"{BENCHMARK}; under one-lap rules the best scored {_pct(bk['score_vs_benchmark'].max())}."
         if br["score_vs_benchmark"].max() == 0 else
         f"No simple rule comes close to the computer: the best scores {_pct(br['score_vs_benchmark'].max())} of "
         f"points against {BENCHMARK} under relay rules."),
        f"Under relay sowing the first player can chain extra turns and bank at least "
        f"{int(ft.loc[RELAY, 'seeds_banked'])} seeds before the opponent moves ({int(ft.loc[ONE_LAP, 'seeds_banked'])} "
        "under one-lap rules).",
    ], size=13, height=2.1)

    # --- 3. Contents -------------------------------------------------------
    s = d.content(0, "What is in this deck?", "Each slide title is a question; the line under it is the answer.")
    rows = [(1, "The game", "4-6"), (2, "Which rule wins", "7-9"), (3, "How close to best play", "10-12"),
            (4, "The rules matter", "13-16"), (5, "Takeaways", "17-18"), ("A", "Appendix: how the analysis works", "19-21")]
    y = BODY_TOP + 0.05
    for key, name, pages in rows:
        _rect(s, MARGIN, y, CONTENT_W, 0.01, DIVIDER)
        add_text(s, MARGIN, y + 0.1, 0.9, 0.5, [("A" if key == "A" else f"0{key}", 20, False, ACCENT, False)],
                 font=HEAD_FONT)
        add_text(s, MARGIN + 0.9, y + 0.1, 6.6, 0.8, [(name, 15, True, INK, False),
                                                      ("  ·  ".join(SECTIONS[key][1]), 11, False, LABEL_CLR, False)],
                 space_after=2)
        add_text(s, 8.4, y + 0.12, 1.1, 0.4, [(f"slides {pages}", 11, False, LABEL_CLR, False)], align=PP_ALIGN.RIGHT)
        y += 0.76

    # === 1. The game ======================================================
    d.section(1)
    s = d.content(1, "How is Congklak played?",
                  "Seven holes and seven seeds a side; traditionally the seeds keep moving in relays.")
    add_table(s, MARGIN, BODY_TOP + 0.1, CONTENT_W, ["The last seed lands in…", "Relay", "One lap"], [
        ("Your own store", "Move again", "Move again"),
        ("A hole that already has seeds", "Lift them all and keep sowing", "Turn ends"),
        ("An empty hole on your side", "Capture the hole opposite (nembak)", "Capture the hole opposite"),
        ("An empty hole on the other side", "Turn ends (mati)", "Turn ends"),
    ], header_h=0.45, row_h=0.55, first_col_frac=0.34)
    _bullets(s, 4.75, [
        "Both: sow through your own store, skip the opponent's; the game ends when one side is empty, and the seeds "
        "left on each side go to its owner.",
        "One lap is the rule set known internationally as Kalah. An earlier version of this project played it while "
        "calling it Congklak; both are now modelled.",
    ], size=12, height=1.6)

    s = d.content(1, "Which simple rules were tested?",
                  "Seven rules a person can follow by counting seeds, and one computer yardstick.")
    add_table(s, MARGIN, BODY_TOP + 0.05, CONTENT_W, ["Rule", "Which hole to play"],
              [(n, RULE_TEXT[n]) for n in RULE_TEXT] +
              [(f"{BENCHMARK} (benchmark)", "Computer search 6 moves ahead; not a rule a person can follow")],
              header_h=0.4, row_h=0.43, first_col_frac=0.25)
    add_footnote(s, MARGIN, 6.0, CONTENT_W,
                 "The rules only count the first lap: a hole's seeds against the distance to the store. Ties go to the hole "
                 "nearer the store. Hole 1 is the hole farthest from the store.")

    # === 2. Which rule wins ===============================================
    d.section(2)
    s = d.content(2, "Which simple rule wins?",
                  f"{top_r}, with {_pct(sr.loc[top_r, 'score_share'])} of points under relay rules"
                  + (f", clearly ahead of {second_r} ({_pct(sr.loc[second_r, 'score_share'])})." if gap_clear else
                     f"; {second_r} ({_pct(sr.loc[second_r, 'score_share'])}) is within the margin of error."))
    _picture(s, figures["strength"], MARGIN, BODY_TOP, CONTENT_W, 3.9)
    add_footnote(s, MARGIN, 6.1, CONTENT_W,
                 f"Share of points against the other simple rules (self-play and games against {BENCHMARK} left out); "
                 "bars are 95% Wilson intervals. Ordered by the relay-rules result.")

    beaten = _head_to_head(t, RELAY, top_r)
    s = d.content(2, "How do the rules do head to head?",
                  f"Under relay rules {top_r} beats every other simple rule; {BENCHMARK} beats them all."
                  if beaten else f"Under relay rules even {top_r} loses some match-ups; {BENCHMARK} beats them all.")
    _picture(s, figures["win_matrix"], MARGIN, BODY_TOP, CONTENT_W, 3.95)
    add_footnote(s, MARGIN, 6.1, CONTENT_W, "Each cell: the row strategy's share of points against the column "
                 f"strategy, both seats pooled. Above 50% means the row is stronger. {BENCHMARK} is the benchmark.")

    # === 3. How close to best play ========================================
    d.section(3)
    s = d.content(3, "How often does each rule find the best move?",
                  f"{best_mq_r} picks the computer's best move in {_pct(br.loc[best_mq_r, 'agreement'])} of positions "
                  f"under relay rules, against {_pct(br.loc['Random', 'agreement'])} for a random hole.")
    _picture(s, figures["move_quality"], MARGIN, BODY_TOP, CONTENT_W, 3.85)
    add_footnote(s, MARGIN, 6.05, CONTENT_W,
                 f"{n_pos:,} positions per rule set from games between the simple rules. {BENCHMARK} values every legal "
                 "move; seeds given away = best value minus the value of the rule's move. Random: average over all moves.")

    vs = bm.pivot(index="strategy", columns="rules", values="score_vs_benchmark")
    mr = bm.pivot(index="strategy", columns="rules", values="margin_vs_benchmark")
    order_vs = sorted(vs.index, key=lambda n: (-vs.loc[n, ONE_LAP], -mr.loc[n, ONE_LAP]))
    best_vs_k = order_vs[0]
    best_m_r = mr[RELAY].idxmax()
    s = d.content(3, "Can a simple rule beat the computer?",
                  (f"No: under relay rules not one game in {int(bm['games_vs_benchmark'].sum() / 2):,}; under one-lap rules "
                   f"{best_vs_k}, the best, scored {_pct(vs.loc[best_vs_k, ONE_LAP])} of points."
                   if vs[RELAY].max() == 0 else
                   f"Rarely: the best rule scores {_pct(vs[RELAY].max())} of points against {BENCHMARK} under relay "
                   f"rules and {_pct(vs[ONE_LAP].max())} under one-lap rules."))
    add_table(s, MARGIN, BODY_TOP + 0.1, 5.6, ["Rule", "Relay", "One lap"],
              [(n, f"{_pct(vs.loc[n, RELAY])}   ({mr.loc[n, RELAY]:+.0f})",
                f"{_pct(vs.loc[n, ONE_LAP])}   ({mr.loc[n, ONE_LAP]:+.0f})") for n in order_vs],
              header_h=0.42, row_h=0.42, first_col_frac=0.4)
    _column(s, MARGIN + 5.85, BODY_TOP + 0.1, CONTENT_W - 5.85, "What it means", [
        f"Share of points against {BENCHMARK} and, in brackets, the average seed margin per game: "
        f"{games_per_pair} games per rule and rule set, seats swapped.",
        f"Even the closest rule under relay rules ({best_m_r}) loses by {abs(mr.loc[best_m_r, RELAY]):.0f} of "
        "the 98 seeds a game.",
        "A simple rule looks at one move. The computer also sees the opponent's best reply, and the one after.",
    ], size=12, height=3.6)

    # === 4. The rules matter ==============================================
    d.section(4)
    moved = rank[(rank[RELAY] - rank[ONE_LAP]).abs() >= 2]
    s = d.content(4, "Does the rule set change which rule wins?",
                  ((f"The winner stays the same ({top_r}), but "
                    f"{_names(list(moved.index))} move{'s' if len(moved) == 1 else ''} two places or more.") if len(moved) else
                   f"The winner stays the same ({top_r}) and the order barely moves.") if same else
                  f"Yes: {top_r} wins under relay rules, {top_k} under one-lap rules.")
    ranks = st.pivot(index="strategy", columns="rules", values="score_share").sort_values(RELAY, ascending=False)
    add_table(s, MARGIN, BODY_TOP + 0.1, 5.6, ["Rule", "Relay", "One lap"],
              [(n, f"#{int(rank.loc[n, RELAY])}  {_pct(ranks.loc[n, RELAY])}", f"#{int(rank.loc[n, ONE_LAP])}  "
                f"{_pct(ranks.loc[n, ONE_LAP])}") for n in ranks.index], header_h=0.42, row_h=0.42, first_col_frac=0.45)
    _column(s, MARGIN + 5.85, BODY_TOP + 0.1, CONTENT_W - 5.85, "What changes", _rank_notes(st), size=12, height=3.6)

    s = d.content(4, "How much is moving first worth?",
                  f"Under relay sowing the computer moving first won {int(round(fr['first_player_wins'] * fr['games']))} "
                  f"of {int(fr['games'])} games against itself; under one-lap rules {_pct(fk['first_player_wins'])}.")
    _picture(s, figures["first_move"], MARGIN, BODY_TOP, 5.6, 3.9, center=False)
    _column(s, MARGIN + 5.85, BODY_TOP + 0.05, CONTENT_W - 5.85, "Why", [
        f"Seven seeds in hole 1 end exactly in the store: an extra turn. Under relay rules the first player can chain "
        f"such turns and bank at least {int(ft.loc[RELAY, 'seeds_banked'])} of {seeds_total} seeds before the opponent "
        "moves.",
        f"Even random play shows it: {_pct(rr['first_player_wins'])} first-player wins (one lap "
        f"{_pct(rk['first_player_wins'])}).",
        f"The computer's games differ through random tie-breaks: {int(fr['distinct_games'])} of {int(fr['games'])} were "
        "distinct.",
    ], size=12, height=3.9)

    s = d.content(4, "Which first move is best?",
                  f"Under relay sowing hole {best_hole_r} by far; under one-lap rules the openings are within "
                  f"{spread_k:.1f} seeds of each other.")
    _picture(s, figures["openings"], MARGIN, BODY_TOP, CONTENT_W, 3.6)
    add_footnote(s, MARGIN, 5.85, CONTENT_W,
                 "Value of each first move by an alpha-beta search 8 moves deep, in store-difference units from the first "
                 f"player's side. Best one-lap opening: hole {best_hole_k}. Hole 1 is the hole farthest from the store.")

    # === 5. Takeaways =====================================================
    d.section(5)
    s = d.content(5, "What should a player do?",
                  "Count for the extra turn first; under relay rules open with hole 1 and never give the first move away.")
    h2h = None
    if "Combo" in sr.index and "Extra Turn" in sr.index:
        import experiments as X
        h2h = {r: X.win_matrix(games, r).loc["Combo", "Extra Turn"] for r in (RELAY, ONE_LAP)}
    _column(s, MARGIN, BODY_TOP + 0.1, 4.35, "Playing", _play_notes(sr, sk, br, rank, best_hole_r, h2h), size=12,
            height=3.9)
    _column(s, MARGIN + 4.65, BODY_TOP + 0.1, 4.35, "Setting up a fair game", [
        "Under relay rules the first move is a large advantage. Play two games with the seats swapped, or keep the "
        "traditional simultaneous start.",
        "Agree on the capture rule first: some regions allow nembak only after one full lap.",
        "To learn the rules, play them against the computer: play_vs_computer.py takes any rule as the opponent.",
    ], accent=INK, height=3.9)

    # === Appendix =========================================================
    d.section("A")
    s = d.content("A", "How was each rule measured?",
                  "Results against each other, results against the computer, and the quality of every move.")
    steps = [
        ("1", "Rules engine", "One function plays a move under relay or one-lap rules: relays, extra turns, captures."),
        ("2", "Tournament", f"Every pair, {games_per_pair} games per rule set: random 2-move openings, each with the "
                            "seats swapped."),
        ("3", "Benchmark", f"{BENCHMARK}: alpha-beta search 6 moves deep; an extra turn keeps the same player."),
        ("4", "Move quality", f"{n_pos:,} positions per rule set; the benchmark values every legal move."),
    ]
    w = (CONTENT_W - 3 * 0.25) / 4
    for i, (n, head, body) in enumerate(steps):
        x = MARGIN + i * (w + 0.25)
        add_panel(s, x, BODY_TOP + 0.1, w, 3.0, accent=ACCENT)
        add_text(s, x, BODY_TOP + 0.2, w, 3.0, [(n, 26, False, ACCENT, False), (head, 14, True, INK, False),
                                                 (body, 12, False, BODY_CLR, False)], space_after=4)

    s = d.content("A", "What are the limits?", "Seven rules, one board size, one capture rule, a benchmark of limited depth.")
    _bullets(s, BODY_TOP + 0.1, [
        "The traditional simultaneous first turn and multi-round play with 'burnt' holes are not modelled.",
        "Captures are allowed at any time; some regions allow them only after a full lap.",
        f"{games_per_pair} games per pair: differences smaller than the 95% intervals are not proven.",
        "The rules are fixed; real players mix them and also watch the opponent. People were not tested.",
        f"{BENCHMARK} is strong, not perfect: its 'best move' is the best within 6 moves of look-ahead.",
    ], size=13, height=4.2)

    assert d.page == TOTAL, f"TOTAL is {TOTAL} but the deck has {d.page} slides"
    return save_report(d.prs, output_dir, "Executive_Congklak_Report")


def _above_random(st, rules):
    """Rules whose score share is above the upper end of Random's 95% interval."""
    g = st[st["rules"] == rules].set_index("strategy")
    return g[g["score_share"] > g.loc["Random", "ci_high"]].sort_values("score_share", ascending=False).index.tolist()


def _names(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def _rank_notes(st):
    """Which rules beat a random player under each rule set, and the biggest rank moves."""
    ar, ak = _above_random(st, RELAY), _above_random(st, ONE_LAP)
    n_simple = st["strategy"].nunique() - 1
    out = [f"Under relay rules only {_names(ar)} score clearly above a random player: the relay chain "
           "makes the other rules little better than chance." if len(ar) < n_simple else
           "Under relay rules every rule scores clearly above a random player.",
           f"Under one-lap rules, where one lap is the whole move, counting pays: "
           + ("every rule beats a random player." if len(ak) == n_simple else f"{_names(ak)} beat a random player.")]
    rank = st.pivot(index="strategy", columns="rules", values="rank")
    moved = [(n, int(r[RELAY]), int(r[ONE_LAP])) for n, r in rank.iterrows()
             if abs(r[RELAY] - r[ONE_LAP]) >= 2 and n != "Random"]
    if moved:
        out.append("Moves of two places or more: " + "; ".join(f"{n} #{a} → #{b}" for n, a, b in moved) + ".")
    return out


def _play_notes(sr, sk, br, rank, best_hole_r, h2h):
    top = sr["score_share"].idxmax()
    out = [f"Before each move, count: do a hole's seeds reach exactly your store? Take that extra turn. {top} wins "
           "under both rule sets."]
    if top == "Extra Turn" and h2h is not None:
        out.append(f"Hunting captures on top of that does not help: Combo scores {_pct(h2h[RELAY])} and "
                   f"{_pct(h2h[ONE_LAP])} against Extra Turn.")
    out += [f"Open with hole {best_hole_r} under relay rules: its 7 seeds end in the store and start a chain of extra "
            "turns.",
            f"A rule sees one move: at best it matches the computer's choice {_pct(br['agreement'].max())} of the time. "
            "Watch the opponent's reply too."]
    return out


def _head_to_head(t, rules, name):
    """True if `name` scores above 50% against every other simple rule under `rules`."""
    import experiments as X
    m = X.win_matrix(t["games"], rules)
    return bool((m.loc[name].drop([name, BENCHMARK], errors="ignore").dropna() > 0.5).all())
