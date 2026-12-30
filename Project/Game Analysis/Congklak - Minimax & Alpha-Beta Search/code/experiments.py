"""
experiments.py
The experiments, run the same way under both rule sets:

  1. Tournament      every simple rule plays every other one, and the
                     Minimax-6 benchmark
  2. Move quality    how often each simple rule picks the move the benchmark
                     rates best, and how many seeds a move gives away
  3. First move      how much moving first is worth
  4. Opening move    which first hole is best, and the first-turn haul

Why random openings: Minimax and the simple strategies are deterministic
apart from tie-breaks, so twenty games between the same two of them are
close to twenty copies of one game. The earlier version of this project
reported "the first player wins 70%" from such games. Here every game starts
with a short random opening (2 moves), and every opening is played twice
with the seats swapped. The games are then genuinely different, and neither
strategy gets the luckier seat.

Why confidence intervals: a win rate from 60 games carries an uncertainty of
roughly +/- 12 points. Every rate is reported with a 95% Wilson interval
[README S6], so a reader can see which differences are real.

Why self-play is left out of the strength table: a strategy playing itself
always scores 50%, which pulls every strategy toward the middle.

Why the strength table leaves out games against the benchmark: the table
ranks the simple rules against each other, the choice a player actually
makes. How each one does against Minimax-6 is its own table (benchmark),
so the benchmark does not pull the ranking around.

Why move quality, not only results: a game against Minimax-6 says whether a
rule wins, not how close it came. Move quality takes positions from real
games between the simple rules and asks the benchmark to value every legal
move. A rule "agrees" when its move is one of the best-valued; its "loss"
is how many seeds (in the search's store-difference units) the chosen move
is worth less than the best one. Random's figures are the average over all
legal moves.

Why the opening study uses deep search, not games: a game between unequal
strategies says more about the strategies than about the opening. Instead
each of the seven first moves is scored by a deep alpha-beta search from the
position it creates (the expected final store difference with best play to
that depth).
"""

import math
import os
import random
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations

import pandas as pd

import engine as E
import strategies as S


def wilson(k, n, z=1.96):
    """95% Wilson score interval for k successes out of n."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return mid - half, mid + half


def _play(task):
    name_a, name_b, rules, opening, seed = task
    random.seed(seed)
    r = E.play_game(S.STRATEGIES[name_a], S.STRATEGIES[name_b], rules, opening=opening)
    return {"rules": rules, "A": name_a, "B": name_b, "opening": tuple(opening), "score_a": r["score_a"],
            "score_b": r["score_b"], "winner": r["winner"], "turns": r["turns"]}


def run_tournament(names, rules, n_openings=30, opening_plies=2, seed=0, processes=None):
    """All pairs, each opening played twice with the seats swapped. Returns one row per game."""
    rng = random.Random(seed)
    openings = [[rng.randrange(E.N_HOLES) for _ in range(opening_plies)] for _ in range(n_openings)]
    tasks = []
    for a, b in combinations(names, 2):
        for k, op in enumerate(openings):
            s = rng.randrange(10 ** 9)
            tasks += [(a, b, rules, op, s), (b, a, rules, op, s + 1)]
    processes = processes or max(1, (os.cpu_count() or 2) - 2)
    with ProcessPoolExecutor(processes) as pool:
        rows = list(pool.map(_play, tasks, chunksize=4))
    return pd.DataFrame(rows)


def _long(games):
    """One row per strategy per game, from that strategy's side."""
    a = games.assign(strategy=games["A"], opponent=games["B"], seat="first",
                     points=games["winner"].map({"A": 1.0, "B": 0.0, "draw": 0.5}),
                     margin=games["score_a"] - games["score_b"])
    b = games.assign(strategy=games["B"], opponent=games["A"], seat="second",
                     points=games["winner"].map({"A": 0.0, "B": 1.0, "draw": 0.5}),
                     margin=games["score_b"] - games["score_a"])
    return pd.concat([a, b], ignore_index=True)


def strength(games, exclude=(S.BENCHMARK,)):
    """Score share (win = 1, draw = 0.5) per strategy and rule set, self-play and games against `exclude`
    left out, with a Wilson interval."""
    games = games[~games["A"].isin(exclude) & ~games["B"].isin(exclude)]
    rows = []
    for (rules, name), g in _long(games).groupby(["rules", "strategy"]):
        n, pts = len(g), g["points"].sum()
        lo, hi = wilson(pts, n)
        rows.append({"rules": rules, "strategy": name, "games": n, "score_share": pts / n, "ci_low": lo,
                     "ci_high": hi, "win_share": (g["points"] == 1).mean(), "avg_margin": g["margin"].mean()})
    out = pd.DataFrame(rows)
    out["rank"] = out.groupby("rules")["score_share"].rank(ascending=False, method="min").astype(int)
    return out.sort_values(["rules", "rank"]).reset_index(drop=True)


def benchmark_scores(games, bench=S.BENCHMARK):
    """Each simple rule's score share against the benchmark, with a Wilson interval."""
    g = _long(games)
    g = g[(g["opponent"] == bench) & (g["strategy"] != bench)]
    rows = []
    for (rules, name), x in g.groupby(["rules", "strategy"]):
        n, pts = len(x), x["points"].sum()
        lo, hi = wilson(pts, n)
        rows.append({"rules": rules, "strategy": name, "games_vs_benchmark": n, "score_vs_benchmark": pts / n,
                     "ci_low_vs_benchmark": lo, "ci_high_vs_benchmark": hi,
                     "margin_vs_benchmark": x["margin"].mean()})
    return pd.DataFrame(rows)


def _sample_positions(rules, n_positions, seed):
    """Positions with a real choice (2+ legal moves), taken from games between random pairs of simple rules."""
    rng = random.Random(seed)
    names = list(S.SIMPLE)
    out = []
    while len(out) < n_positions:
        a, b = rng.sample(names, 2)
        random.seed(rng.randrange(10 ** 9))
        board, turn = E.init_board(), "A"
        for _ in range(2):                                   # random 2-move opening, as in the tournament
            if E.game_over(board):
                break
            board, extra = E.apply_move(board, turn, rng.choice(E.legal_moves(board, turn)), rules)
            turn = turn if extra else E.other(turn)
        while not E.game_over(board):
            if len(E.legal_moves(board, turn)) > 1 and rng.random() < 0.15:
                out.append((board[:], turn))
            strat = S.SIMPLE[a if turn == "A" else b]
            board, extra = E.apply_move(board, turn, strat(board, turn, rules), rules)
            turn = turn if extra else E.other(turn)
    return out[:n_positions]


def _values(task):
    board, turn, rules, depth = task
    return S.move_values(board, turn, rules, depth)


def move_quality(rules, n_positions=1500, depth=6, seed=2, processes=None):
    """Per simple rule: share of positions where it picks a best-valued move, and the average loss in seeds."""
    pos = _sample_positions(rules, n_positions, seed)
    processes = processes or max(1, (os.cpu_count() or 2) - 2)
    with ProcessPoolExecutor(processes) as pool:
        vals = list(pool.map(_values, [(b, t, rules, depth) for b, t in pos], chunksize=8))
    rows = []
    for name, strat in S.SIMPLE.items():
        agree, loss = [], []
        for (b, t), v in zip(pos, vals):
            best = max(v.values())
            if name == "Random":
                agree.append(sum(x == best for x in v.values()) / len(v))
                loss.append(sum(best - x for x in v.values()) / len(v))
            else:
                m = strat(b, t, rules)
                agree.append(float(v[m] == best))
                loss.append(best - v[m])
        k = sum(agree)
        lo, hi = wilson(k, len(agree))
        rows.append({"rules": rules, "strategy": name, "positions": len(pos), "agreement": k / len(agree),
                     "agree_ci_low": lo, "agree_ci_high": hi, "avg_loss": sum(loss) / len(loss),
                     "median_loss": sorted(loss)[len(loss) // 2]})
    return pd.DataFrame(rows)


def benchmark(games, n_positions=1500):
    """Score against Minimax-6 and move quality, one row per simple rule and rule set."""
    mq = pd.concat([move_quality(r, n_positions) for r in (E.RELAY, E.ONE_LAP)], ignore_index=True)
    return benchmark_scores(games).merge(mq, on=["rules", "strategy"])


def win_matrix(games, rules):
    """Score share of the row strategy against the column strategy, both seats pooled."""
    g = _long(games[games["rules"] == rules])
    return g.pivot_table(index="strategy", columns="opponent", values="points", aggfunc="mean")


def _self_play(task):
    name, rules, seed = task
    random.seed(seed)
    strat = S.STRATEGIES[name]
    r = E.play_game(strat, strat, rules, record=True)
    return {"rules": rules, "strategy": name, "winner": r["winner"], "first_hole": r["trace"][0]["move"] + 1,
            "moves": "".join(str(x["move"]) for x in r["trace"])}


def first_move(names=(S.BENCHMARK,), n_selfplay=30, n_random=4000, seed=1,
               processes=None):
    """
    Share of decisive games won by the player who moves first, between equally strong players starting
    from the normal opening position: random vs random, and each listed strategy against itself.
    (The tournament cannot measure this: its random openings and seat swaps are there to cancel it.)
    Minimax self-play varies only through random tie-breaks, so the table counts how many of the games
    were actually different. The simple rules (apart from Random) have no randomness at all: against
    themselves they would replay one game, so they are left out.
    """
    rng = random.Random(seed)
    tasks = [(n, r, rng.randrange(10 ** 9)) for r in (E.RELAY, E.ONE_LAP) for n in names for _ in range(n_selfplay)]
    processes = processes or max(1, (os.cpu_count() or 2) - 2)
    with ProcessPoolExecutor(processes) as pool:
        sp = pd.DataFrame(list(pool.map(_self_play, tasks)))
    rows = []
    for rules in (E.RELAY, E.ONE_LAP):
        random.seed(seed)
        res = [E.play_game(S.random_strategy, S.random_strategy, rules)["winner"] for _ in range(n_random)]
        k, n = res.count("A"), len(res) - res.count("draw")
        rows.append({"rules": rules, "setting": "Random vs Random", "games": n, "first_player_wins": k / n,
                     "ci_low": wilson(k, n)[0], "ci_high": wilson(k, n)[1], "usual_first_hole": None,
                     "distinct_games": None})
        for name in names:
            g = sp[(sp["rules"] == rules) & (sp["strategy"] == name)]
            dec = g[g["winner"] != "draw"]
            k, n = int((dec["winner"] == "A").sum()), len(dec)
            rows.append({"rules": rules, "setting": f"{name} vs itself", "games": n,
                         "first_player_wins": k / n if n else float("nan"), "ci_low": wilson(k, n)[0],
                         "ci_high": wilson(k, n)[1], "usual_first_hole": int(g["first_hole"].mode().iloc[0]),
                         "distinct_games": g["moves"].nunique()})
    return pd.DataFrame(rows)


def _opening_value(task):
    rules, hole, depth = task
    board, extra = E.apply_move(E.init_board(), "A", hole, rules)
    to_move = "A" if extra else "B"
    val = S._search(board, to_move, "A", depth, -math.inf, math.inf, rules)
    return {"rules": rules, "hole": hole + 1, "extra_turn": extra, "depth": depth, "value_for_first_player": val}


def opening_study(rules_list=(E.RELAY, E.ONE_LAP), depth=8, processes=None):
    """Alpha-beta value of each first move, from the first player's side (store difference units)."""
    tasks = [(r, h, depth) for r in rules_list for h in range(E.N_HOLES)]
    processes = processes or max(1, (os.cpu_count() or 2) - 2)
    with ProcessPoolExecutor(processes) as pool:
        return pd.DataFrame(list(pool.map(_opening_value, tasks)))


def first_turn_haul(rules, max_moves=7):
    """Most seeds the first player can bank before the opponent moves at all: a search over chains of
    extra turns, up to `max_moves` moves long. A lower bound, since longer chains are not searched."""
    def best(board, depth):
        top = (-1, [])
        for m in E.legal_moves(board, "A"):
            nb, extra = E.apply_move(board, "A", m, rules)
            if extra and not E.game_over(nb) and depth < max_moves - 1:
                v, seq = best(nb, depth + 1)
                seq = [m + 1] + seq
            else:
                v, seq = (E.finalize(nb)[E.STORE_A] if E.game_over(nb) else nb[E.STORE_A]), [m + 1]
            if v > top[0]:
                top = (v, seq)
        return top
    seeds, holes = best(E.init_board(), 0)
    return {"rules": rules, "max_moves": max_moves, "seeds_banked": seeds,
            "share_of_all_seeds": seeds / (2 * E.N_HOLES * E.N_SEEDS), "holes_played": "-".join(map(str, holes))}


RESULT_FILES = {"games": "tournament_games.csv", "strength": "strength.csv", "benchmark": "benchmark.csv",
                "first_move": "first_move.csv",
                "openings": "opening_values.csv", "first_turn": "first_turn_haul.csv"}


def run_all(result_dir, n_openings=30, opening_depth=8, n_positions=1500, seed=0):
    """Every experiment under both rule sets; tables written to result_dir. Takes about 10 minutes."""
    names = list(S.STRATEGIES)
    games = pd.concat([run_tournament(names, r, n_openings=n_openings, seed=seed) for r in (E.RELAY, E.ONE_LAP)],
                      ignore_index=True)
    out = {"games": games, "strength": strength(games), "benchmark": benchmark(games, n_positions),
           "first_move": first_move(),
           "openings": opening_study(depth=opening_depth),
           "first_turn": pd.DataFrame([first_turn_haul(r) for r in (E.RELAY, E.ONE_LAP)])}
    os.makedirs(result_dir, exist_ok=True)
    for k, f in RESULT_FILES.items():
        out[k].to_csv(os.path.join(result_dir, f), index=False)
    return out


def update_first_move(result_dir):
    """Re-run only the first-move experiment and overwrite its table."""
    fm = first_move()
    fm.to_csv(os.path.join(result_dir, RESULT_FILES["first_move"]), index=False)
    return fm


def load_all(result_dir):
    out = {k: pd.read_csv(os.path.join(result_dir, f)) for k, f in RESULT_FILES.items()}
    return out


if __name__ == "__main__":
    import sys
    run_all(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "result"))
