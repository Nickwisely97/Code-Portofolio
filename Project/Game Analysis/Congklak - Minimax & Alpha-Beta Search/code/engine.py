"""
engine.py
Congklak rules engine: the board, legal moves, one move with all its
consequences, and a full game between two strategies.

Why two rule sets: the earlier version of this project called itself
"traditional Congklak" but played one-lap rules (known internationally as
Kalah), where a move sows one lap and the turn ends. Traditional Congklak
sows in relays: when the last seed lands
in a hole that already holds seeds, the player lifts them all and keeps
sowing. One relay turn can move dozens of seeds, so the two rule sets can
reward very different play. Both are implemented, and every experiment can
run under either, so the project can ask whether the best strategy depends on
the rules.

Board layout (a flat list of 16 numbers):

    index   0..6   : player A's holes, left to right from A's seat
    index   7      : A's store (lumbung / lubang induk)
    index   8..14  : player B's holes
    index   15     : B's store

Sowing runs 0 -> 1 -> ... -> 15 -> 0, through the mover's own store and
skipping the opponent's. Hole i of A faces hole 14 - i of B.

Relay rules (RELAY), the traditional game as described in Indonesian sources (README S1-S3):
  - last seed in own store              -> another turn
  - last seed in a hole that had seeds  -> lift all of them, keep sowing
  - last seed in an empty own hole      -> "nembak": capture that seed and the
                                           opposite hole into the store, turn ends
                                           (if the opposite hole is empty, the
                                           turn just ends)
  - last seed in an empty opponent hole -> turn ends ("mati")
One-lap rules (ONE_LAP, the Kalah rules): one lap only; own store -> another turn; empty own hole
-> capture as above; anything else ends the turn.

Both: the game ends when either side has no seeds left in its holes, and the
seeds still in each side's holes go to that side's store. Captures are
allowed at any time (some sources require one full lap first; README).
Not modelled: the traditional simultaneous first turn and multi-round play
with "burnt" holes.
"""

import random

N_HOLES = 7
N_SEEDS = 7
STORE_A = N_HOLES                 # 7
STORE_B = 2 * N_HOLES + 1         # 15
BOARD_LEN = 2 * N_HOLES + 2       # 16
RELAY, ONE_LAP = "relay", "one-lap"
RULES = {RELAY: "Relay", ONE_LAP: "One lap"}
MAX_LAPS = 500                    # safety cap on relay chains; see relay_cap_hits


def init_board(n_seeds=N_SEEDS):
    return [n_seeds] * N_HOLES + [0] + [n_seeds] * N_HOLES + [0]


def other(player):
    return "B" if player == "A" else "A"


def own_range(player):
    return range(0, N_HOLES) if player == "A" else range(N_HOLES + 1, STORE_B)


def store_of(player):
    return STORE_A if player == "A" else STORE_B


def legal_moves(board, player):
    """Hole numbers 0..6 (from the player's own seat) that hold seeds."""
    off = 0 if player == "A" else N_HOLES + 1
    return [i for i in range(N_HOLES) if board[off + i] > 0]


def game_over(board):
    return sum(board[0:N_HOLES]) == 0 or sum(board[N_HOLES + 1:STORE_B]) == 0


def finalize(board):
    """End of game: the seeds left on each side go to that side's store."""
    b = board[:]
    b[STORE_A] += sum(b[0:N_HOLES])
    b[STORE_B] += sum(b[N_HOLES + 1:STORE_B])
    for i in list(range(0, N_HOLES)) + list(range(N_HOLES + 1, STORE_B)):
        b[i] = 0
    return b


relay_cap_hits = 0


def apply_move(board, player, move, rules=RELAY):
    """Play hole `move` (0..6 from the player's seat). Returns (new_board, extra_turn)."""
    global relay_cap_hits
    b = board[:]
    my_store, opp_store = (STORE_A, STORE_B) if player == "A" else (STORE_B, STORE_A)
    lo, hi = (0, N_HOLES) if player == "A" else (N_HOLES + 1, STORE_B)
    pos = move if player == "A" else N_HOLES + 1 + move
    seeds, b[pos] = b[pos], 0
    laps = 0
    while True:
        while seeds:
            pos = (pos + 1) % BOARD_LEN
            if pos == opp_store:
                continue
            b[pos] += 1
            seeds -= 1
        if pos == my_store:
            return b, True
        if b[pos] > 1 and rules == RELAY:           # hole already had seeds: lift and continue
            laps += 1
            if laps > MAX_LAPS:
                relay_cap_hits += 1
                return b, False
            seeds, b[pos] = b[pos], 0
            continue
        if b[pos] == 1 and lo <= pos < hi:           # landed in an empty own hole: nembak
            opp = 2 * N_HOLES - pos
            if b[opp] > 0:
                b[my_store] += b[opp] + 1
                b[pos] = b[opp] = 0
        return b, False


def score_diff(board, player):
    """Store difference from `player`'s side."""
    return board[STORE_A] - board[STORE_B] if player == "A" else board[STORE_B] - board[STORE_A]


def play_game(strategy_a, strategy_b, rules=RELAY, opening=None, max_turns=1000, record=False):
    """
    Play one game. `opening` is an optional list of forced moves played first,
    alternating with the turn order (used for random openings and the opening
    study). Returns dict(score_a, score_b, winner, turns, trace).
    """
    board = init_board()
    turn, n = "A", 0
    forced = list(opening or [])
    trace = []
    while not game_over(board) and n < max_turns:
        n += 1
        if forced:
            move = forced.pop(0)
            if move not in legal_moves(board, turn):
                move = random.choice(legal_moves(board, turn))
        else:
            strat = strategy_a if turn == "A" else strategy_b
            move = strat(board, turn, rules)
        board, extra = apply_move(board, turn, move, rules)
        if record:
            trace.append({"turn": n, "player": turn, "move": move, "store_A": board[STORE_A],
                          "store_B": board[STORE_B], "board": board[:]})
        if not extra:
            turn = other(turn)
    final = finalize(board)
    a, b = final[STORE_A], final[STORE_B]
    return {"score_a": a, "score_b": b, "winner": "A" if a > b else "B" if b > a else "draw", "turns": n,
            "trace": trace}
