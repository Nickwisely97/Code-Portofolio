"""
strategies.py
Seven simple rules a person can follow at the board, and one computer
benchmark. Every strategy has the same signature,
strategy(board, player, rules) -> hole 0..6, so any two can play each other
under either rule set. Hole 0 is the hole farthest from the player's store.

  Random         any hole with seeds (the floor: no thought at all)
  Most Seeds     the hole with the most seeds; the easiest choice, named as
                 the usual approach in an ITB paper on Congklak [README S1]
  Nearest Store  the filled hole closest to your store
  Extra Turn     a hole whose seeds end exactly in your store (another turn);
                 otherwise Most Seeds
  Capture        a hole whose last seed ends in an empty hole on your side
                 facing seeds (nembak), the biggest such capture; otherwise
                 Nearest Store
  Defensive      if one of your filled holes faces an empty enemy hole, it can
                 be captured: play the fullest such hole; otherwise Nearest Store
  Combo          Extra Turn, else Capture, else Nearest Store

  Minimax-6      benchmark only: alpha-beta search 6 moves deep. It shows how
                 far each simple rule is from strong play; it is not a
                 strategy a person can follow.

Why the simple rules only count the first lap: a person can count the seeds
in a hole against the distance to the store, and so see where the last seed
of the first lap lands. Under relay sowing the chain after that is beyond
mental arithmetic. So the rules use only what a player can count on the
board, and both checks they make are exact under both rule sets:
  - the last seed ends in the store when (hole + seeds) mod 15 == 7
    (15 = own 7 holes + own store + 7 enemy holes; the enemy store is skipped);
  - it ends in an empty own hole, capturing, when that position is one of
    your holes, the hole is empty and the seeds do not go round a full lap.
Earlier versions of this project used Greedy, Lookahead and MCTS players.
They simulate the whole relay chain, which no person can do, so they are
gone.

Why the benchmark scores the end of the game exactly: when the game ends,
the seeds left in each side's holes go to that side's store. The evaluation
inside the search weights seeds still in play by 0.5 (they are not safe
yet), but at a finished game it uses the true final score. An extra turn
keeps the same player on move inside the search.

Ties are broken the same way every time (the hole nearer the store wins),
so each simple rule is fully predictable, as a person following it would
be; experiments.py adds random openings so that games still differ.
"""

import math
import random

from engine import N_HOLES, RELAY, STORE_A, STORE_B, apply_move, finalize, game_over, legal_moves, other, score_diff

SEED_WEIGHT = 0.5
LAP = 2 * N_HOLES + 1          # positions on one lap from the mover's seat: 7 holes, own store, 7 enemy holes
STORE_POS = N_HOLES            # position of the own store on that lap


def _sides(board, player):
    """(own holes, enemy holes), each listed from its owner's seat. Own hole i faces enemy hole 6 - i."""
    a, b = board[0:N_HOLES], board[N_HOLES + 1:STORE_B]
    return (a, b) if player == "A" else (b, a)


def _landing(hole, seeds):
    """Position of the last seed on the first lap: 0..6 own holes, 7 own store, 8..14 enemy holes."""
    return (hole + seeds) % LAP


def _extra_turn_holes(own):
    return [m for m in range(N_HOLES) if own[m] and _landing(m, own[m]) == STORE_POS]


def _captures(own, enemy):
    """{hole: seeds visible in the enemy hole that would be captured}."""
    out = {}
    for m in range(N_HOLES):
        s = own[m]
        if not s or s >= LAP:
            continue
        t = _landing(m, s)
        if t < N_HOLES and t != m and own[t] == 0 and enemy[N_HOLES - 1 - t] > 0:
            out[m] = enemy[N_HOLES - 1 - t]
    return out


def _nearest_store(own):
    return max(m for m in range(N_HOLES) if own[m])


def _most_seeds(own):
    return max(range(N_HOLES), key=lambda m: (own[m], m))


# ─── The simple rules ───────────────────────────────────────────────────────
def random_strategy(board, player, rules=RELAY):
    return random.choice(legal_moves(board, player))


def most_seeds_strategy(board, player, rules=RELAY):
    own, _ = _sides(board, player)
    return _most_seeds(own)


def nearest_store_strategy(board, player, rules=RELAY):
    own, _ = _sides(board, player)
    return _nearest_store(own)


def extra_turn_strategy(board, player, rules=RELAY):
    own, _ = _sides(board, player)
    ex = _extra_turn_holes(own)
    return max(ex) if ex else _most_seeds(own)


def capture_strategy(board, player, rules=RELAY):
    own, enemy = _sides(board, player)
    cap = _captures(own, enemy)
    return max(cap, key=lambda m: (cap[m], m)) if cap else _nearest_store(own)


def defensive_strategy(board, player, rules=RELAY):
    own, enemy = _sides(board, player)
    threatened = [m for m in range(N_HOLES) if own[m] and enemy[N_HOLES - 1 - m] == 0]
    return max(threatened, key=lambda m: (own[m], m)) if threatened else _nearest_store(own)


def combo_strategy(board, player, rules=RELAY):
    own, enemy = _sides(board, player)
    ex = _extra_turn_holes(own)
    if ex:
        return max(ex)
    cap = _captures(own, enemy)
    return max(cap, key=lambda m: (cap[m], m)) if cap else _nearest_store(own)


# ─── Benchmark: minimax with alpha-beta ─────────────────────────────────────
def evaluate(board, player):
    """Store difference plus half the seed difference still in play; exact at the end of the game."""
    if game_over(board):
        return score_diff(finalize(board), player)
    a, b = sum(board[0:N_HOLES]), sum(board[N_HOLES + 1:STORE_B])
    seeds = a - b if player == "A" else b - a
    return score_diff(board, player) + SEED_WEIGHT * seeds


def _search(board, to_move, root, depth, alpha, beta, rules):
    if depth == 0 or game_over(board):
        return evaluate(board, root)
    maximizing = to_move == root
    best = -math.inf if maximizing else math.inf
    for m in legal_moves(board, to_move):
        nb, extra = apply_move(board, to_move, m, rules)
        val = _search(nb, to_move if extra else other(to_move), root, depth - 1, alpha, beta, rules)
        if maximizing:
            best = max(best, val)
            alpha = max(alpha, best)
        else:
            best = min(best, val)
            beta = min(beta, best)
        if alpha >= beta:
            break
    return best


def move_values(board, player, rules=RELAY, depth=6):
    """{hole: search value} for every legal move, from `player`'s side."""
    out = {}
    for m in legal_moves(board, player):
        nb, extra = apply_move(board, player, m, rules)
        out[m] = _search(nb, player if extra else other(player), player, depth - 1, -math.inf, math.inf, rules)
    return out


def make_minimax(depth):
    def strategy(board, player, rules=RELAY):
        vals = move_values(board, player, rules, depth)
        best = max(vals.values())
        return random.choice([m for m, v in vals.items() if v == best])
    strategy.__name__ = f"minimax_{depth}"
    return strategy


BENCHMARK = "Minimax-6"

SIMPLE = {
    "Random": random_strategy,
    "Most Seeds": most_seeds_strategy,
    "Nearest Store": nearest_store_strategy,
    "Extra Turn": extra_turn_strategy,
    "Capture": capture_strategy,
    "Defensive": defensive_strategy,
    "Combo": combo_strategy,
}

RULE_TEXT = {
    "Random": "Any hole with seeds",
    "Most Seeds": "The hole with the most seeds",
    "Nearest Store": "The filled hole closest to your store",
    "Extra Turn": "A hole whose seeds end exactly in your store; else Most Seeds",
    "Capture": "Last seed ends in your empty hole facing seeds (take the biggest); else Nearest Store",
    "Defensive": "Your fullest hole facing an empty enemy hole; else Nearest Store",
    "Combo": "Extra Turn, else Capture, else Nearest Store",
}

STRATEGIES = {**SIMPLE, BENCHMARK: make_minimax(6)}
