"""
play_vs_computer.py
Play Congklak against any strategy in a terminal or notebook, under either
rule set. The game log is saved to result/ so a game can be replayed later.

    python code/play_vs_computer.py                    # relay rules vs Minimax-6
    python code/play_vs_computer.py one-lap Combo
    python code/play_vs_computer.py relay "Extra Turn"

Strategy names: Random, Most Seeds, Nearest Store, Extra Turn, Capture,
Defensive, Combo (the simple rules) and Minimax-6 (the benchmark). Playing
a simple rule is a way to learn it: its moves are fully predictable.

Why a separate file: it needs keyboard input, so the notebook cannot run it
top to bottom. The board is drawn from the human's seat, own holes at the
bottom, numbered 1..7 from the far end toward the store.
"""

import datetime
import os
import sys

import engine as E
import strategies as S

RESULT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "result")


def draw(board, human):
    """Text board from the human's seat."""
    me, opp = ("A", "B") if human == "A" else ("B", "A")
    mine = [board[i] for i in E.own_range(me)]
    theirs = [board[i] for i in E.own_range(opp)][::-1]
    pad = " " * 6
    return "\n".join([
        pad + "  ".join(f"[{v:2d}]" for v in theirs),
        f"[{board[E.store_of(opp)]:2d}]" + " " * (6 * E.N_HOLES + 2) + f"[{board[E.store_of(me)]:2d}]",
        pad + "  ".join(f"[{v:2d}]" for v in mine),
        pad + "  ".join(f" {i + 1:2d} " for i in range(E.N_HOLES)),
    ])


def play(computer="Minimax-6", rules=E.RELAY):
    strat = S.STRATEGIES[computer]
    human = "A" if input("Move first? (y/n): ").strip().lower().startswith("y") else "B"
    board, turn, log = E.init_board(), "A", []

    def say(msg):
        print(msg)
        log.append(msg)

    say(f"Congklak, {E.RULES[rules]}, you vs {computer}\n" + draw(board, human))
    while not E.game_over(board):
        if turn == human:
            legal = [m + 1 for m in E.legal_moves(board, human)]
            choice = None
            while choice not in legal:
                try:
                    choice = int(input(f"Your hole {legal}: "))
                except ValueError:
                    pass
            move = choice - 1
            say(f"You play hole {choice}")
        else:
            move = strat(board, turn, rules)
            say(f"{computer} plays hole {move + 1}")
        board, extra = E.apply_move(board, turn, move, rules)
        say(draw(board, human) + ("\n(extra turn)" if extra else ""))
        if not extra:
            turn = E.other(turn)

    final = E.finalize(board)
    you, them = final[E.store_of(human)], final[E.store_of(E.other(human))]
    say(f"\nFinal score: you {you}, {computer} {them}")
    os.makedirs(RESULT_DIR, exist_ok=True)
    path = os.path.join(RESULT_DIR, f"game_log_{computer.replace(' ', '-')}_{datetime.datetime.now():%Y%m%d-%H%M%S}.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(log))
    print(f"Log saved to {os.path.relpath(path)}")


if __name__ == "__main__":
    rules = sys.argv[1] if len(sys.argv) > 1 else E.RELAY
    play(sys.argv[2] if len(sys.argv) > 2 else "Minimax-6", rules)
