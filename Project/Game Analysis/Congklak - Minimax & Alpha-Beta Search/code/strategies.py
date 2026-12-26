"""
strategies.py
Seven ways to choose a move, from no thought at all to tree search. Every
strategy has the same signature, strategy(board, player, rules) -> hole 0..6,
so any two can play each other under either rule set.

  Random      any legal hole
  Greedy      the move with the best store difference right after it
  Heuristic   how many people play: take an extra turn if one is on offer,
              else the biggest immediate gain (a "nembak" capture usually),
              else empty the hole closest to the store
  Lookahead   own move, then the greedy reply of whoever moves next (which
              is the same player again after an extra turn)
  Minimax-3   alpha-beta search, 3 moves deep
  Minimax-6   alpha-beta search, 6 moves deep
  MCTS        Monte Carlo tree search: no hand-made evaluation, it plays
              hundreds of random games from each candidate and keeps the
              move that wins most often (UCT selection)

Why the search counts an extra turn as a move by the same player: in both
rule sets landing in your own store means you move again. A search that
flipped to the opponent there would score positions that cannot happen.
The earlier Lookahead did exactly that; it is fixed here.

Why Minimax scores the end of the game exactly: when the game ends, the seeds
left in each side's holes go to that side's store. The evaluation inside the
search weights seeds still in play by 0.5 (they are not safe yet), but at a
finished game it uses the true final score.

Ties between equally good moves are broken at random, so two deterministic
strategies do not replay the same game; experiments.py adds random openings
for the same reason.
"""

import math
import random

from engine import (N_HOLES, RELAY, STORE_A, STORE_B, apply_move, finalize, game_over, legal_moves, other,
                    score_diff)

SEED_WEIGHT = 0.5


def _pick(moves, scores):
    best = max(scores)
    return random.choice([m for m, s in zip(moves, scores) if s == best])


def random_strategy(board, player, rules=RELAY):
    return random.choice(legal_moves(board, player))


def greedy_strategy(board, player, rules=RELAY):
    moves = legal_moves(board, player)
    return _pick(moves, [score_diff(apply_move(board, player, m, rules)[0], player) for m in moves])


def heuristic_strategy(board, player, rules=RELAY):
    """Extra turn first, then the biggest immediate gain, then the hole nearest the store."""
    moves = legal_moves(board, player)
    base = score_diff(board, player)
    scores = []
    for m in moves:
        nb, extra = apply_move(board, player, m, rules)
        scores.append((1 if extra else 0, score_diff(nb, player) - base, m))
    return max(scores)[2]


def lookahead_strategy(board, player, rules=RELAY):
    moves = legal_moves(board, player)
    scores = []
    for m in moves:
        nb, extra = apply_move(board, player, m, rules)
        nxt = player if extra else other(player)
        if not game_over(nb):
            nb, _ = apply_move(nb, nxt, greedy_strategy(nb, nxt, rules), rules)
        scores.append(score_diff(nb, player))
    return _pick(moves, scores)


# ─── Minimax with alpha-beta ────────────────────────────────────────────────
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


def make_minimax(depth):
    def strategy(board, player, rules=RELAY):
        moves = legal_moves(board, player)
        scores = []
        for m in moves:
            nb, extra = apply_move(board, player, m, rules)
            scores.append(_search(nb, player if extra else other(player), player, depth - 1,
                                  -math.inf, math.inf, rules))
        return _pick(moves, scores)
    strategy.__name__ = f"minimax_{depth}"
    return strategy


# ─── Monte Carlo tree search ────────────────────────────────────────────────
class _Node:
    __slots__ = ("board", "to_move", "parent", "move", "children", "untried", "visits", "wins")

    def __init__(self, board, to_move, parent=None, move=None):
        self.board, self.to_move, self.parent, self.move = board, to_move, parent, move
        self.children = []
        self.untried = [] if game_over(board) else legal_moves(board, to_move)
        self.visits, self.wins = 0, 0.0      # wins from the view of the player who moved INTO this node


def _rollout(board, to_move, rules):
    while not game_over(board):
        board, extra = apply_move(board, to_move, random.choice(legal_moves(board, to_move)), rules)
        if not extra:
            to_move = other(to_move)
    f = finalize(board)
    return "A" if f[STORE_A] > f[STORE_B] else "B" if f[STORE_B] > f[STORE_A] else None


def make_mcts(iterations=400, c=1.4):
    def strategy(board, player, rules=RELAY):
        root = _Node(board, player)
        for _ in range(iterations):
            node = root
            while not node.untried and node.children:                     # selection (UCT)
                log_n = math.log(node.visits)
                node = max(node.children, key=lambda ch: ch.wins / ch.visits + c * math.sqrt(log_n / ch.visits))
            if node.untried:                                               # expansion
                m = node.untried.pop(random.randrange(len(node.untried)))
                nb, extra = apply_move(node.board, node.to_move, m, rules)
                child = _Node(nb, node.to_move if extra else other(node.to_move), node, m)
                node.children.append(child)
                node = child
            winner = _rollout(node.board, node.to_move, rules)             # simulation
            while node is not None:                                        # backpropagation
                node.visits += 1
                mover = node.parent.to_move if node.parent else None
                if mover is not None:
                    node.wins += 1.0 if winner == mover else 0.5 if winner is None else 0.0
                node = node.parent
        return max(root.children, key=lambda ch: ch.visits).move
    strategy.__name__ = f"mcts_{iterations}"
    return strategy


STRATEGIES = {
    "Random": random_strategy,
    "Greedy": greedy_strategy,
    "Heuristic": heuristic_strategy,
    "Lookahead": lookahead_strategy,
    "Minimax-3": make_minimax(3),
    "Minimax-6": make_minimax(6),
    "MCTS": make_mcts(400),
}
