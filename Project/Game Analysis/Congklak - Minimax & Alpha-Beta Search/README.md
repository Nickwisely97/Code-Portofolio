# Congklak: Minimax, Alpha-Beta & Monte Carlo Tree Search

**Skills:** Adversarial search (minimax with alpha-beta pruning, Monte Carlo tree search), game simulation, fair tournament design, confidence intervals, executive reporting.

## Problem
Congklak is a traditional Indonesian mancala game: 7 holes and 7 seeds a side, plus a store at each end [S1][S2]. It is a public, non-confidential stand-in for comparing decision strategies. Three questions:
- **Which strategy wins**, and by how much, when tested fairly?
- **Do the rules decide?** The traditional game keeps sowing in relays; the Western game Kalah stops after one lap [S3]. An earlier version of this project played Kalah while calling it Congklak. Both rule sets are now modelled.
- **How much is moving first worth**, and which first move is best?

## Key results
Round-robin tournament of 7 strategies, 60 games per pair and rule set, 2,520 games in total ([code/congklak_analysis.ipynb](code/congklak_analysis.ipynb)). The score share counts a win as 1 and a draw as ½. The interval is a 95% Wilson interval [S7].

| Strategy | Traditional (relay): score share | Rank | Kalah (one lap): score share | Rank |
|---|---|---|---|---|
| **Minimax-6** | **90%** (87–93%) | 1 | **90%** (86–93%) | 1 |
| Minimax-3 | 73% | 2 | 64% | 3 |
| Heuristic | 62% | 3 | 49% | 5 |
| MCTS | 54% | 4 | 52% | 4 |
| Lookahead | 49% | 5 | 66% | 2 |
| Greedy | 20% | 6 | 29% | 6 |
| Random | 2% | 7 | 0% | 7 |

- **Searching deeper wins under both rule sets.** Minimax-6 beats every other strategy head to head.
- **Below the top, the rules change the order.** Heuristic chases extra turns. It is #3 under relay rules and #5 under Kalah, because extra turns are worth far more when they chain. Lookahead predicts one reply. It is #2 under Kalah but #5 under relay rules, because a relay reply is hard to foresee.
- **MCTS with 400 playouts per move sits in the middle** (#4 under both rules). It uses no hand-made evaluation and loses to Heuristic under relay rules.
- **Under relay rules, moving first is close to decisive.**
  - Minimax-6 playing itself from the standard start: the first player won **30 of 30** games (26 of them distinct). Under Kalah the first player won 72% (95% interval 54–85%).
  - Even random play gives the first player 64% of decisive games, against 52% under Kalah.
- **The reason is a chain of extra turns.** Hole 1 (farthest from the store) holds 7 seeds, so its last seed lands exactly in the store and earns another turn. Under relay rules the first player can chain such turns and bank **at least 46 of the 98 seeds** before the opponent moves. Under Kalah the same search finds only 2.
- **Best first move.** Under relay rules it is hole 1, by far: an 8-move search values it at +60 seeds, against −37 to −50 for every other hole. Under Kalah all openings lie within 4.5 seeds of each other, and hole 5 is best (+1.5).

![Strategy strength under both rule sets](result/figures/strategy_strength.png)

## Rules
| The last seed lands in... | Traditional (relay) | Kalah (one lap) |
|---|---|---|
| Your own store | Move again [S1][S2] | Move again [S3] |
| A hole that already has seeds (either side) | Lift them all and keep sowing [S1][S2] | Turn ends [S3] |
| An empty hole on your side | Capture the seeds in the hole opposite (*nembak*) [S1][S2] | Capture the hole opposite [S3] |
| An empty hole on the opponent's side | Turn ends (*mati*) [S1][S2] | Turn ends |

- **Both rule sets:**
  - Sowing passes through your own store and skips the opponent's [S1][S2][S3].
  - The game ends when one side is empty; the seeds left on each side go to their owner.
- **As modelled:**
  - **One player moves first.** Traditionally both players start at the same time [S2]. That start is not modelled.
  - **One round.** Multi-round play, where holes a player cannot refill are "burnt", is not modelled [S2].
  - **Capture is allowed from the first move.** Some regional rule sets allow *nembak* only after a full lap; none of the sources used here states that rule, so it is treated as a variant (see Limitations).

## Method
- **Rules engine** ([code/engine.py](code/engine.py)). One `apply_move` function serves both rule sets. Relay sowing is capped at 500 laps as a safety stop; the cap was never reached. The Kalah mode was checked against the earlier engine: 0 mismatches over 3,000 random games.
- **Seven strategies** ([code/strategies.py](code/strategies.py)):
  - **Random**: any legal hole.
  - **Greedy**: the best store difference right after the move.
  - **Heuristic**: how many people play. Extra turn first, then the biggest gain, then the hole nearest the store.
  - **Lookahead**: its own move plus the greedy reply of whoever moves next, which is itself after an extra turn.
  - **Minimax-3 / Minimax-6**: alpha-beta search [S4] 3 or 6 moves deep.
    - An extra turn keeps the same player on move.
    - Leaf positions are scored as store difference + ½ × difference in seeds still in play. Finished games are scored exactly.
  - **MCTS**: Monte Carlo tree search with the UCT rule [S5] and 400 random playouts per move, with no hand-made evaluation.
- **Fair tournament** ([code/experiments.py](code/experiments.py)):
  - each pair plays 30 random 2-move openings, each twice with the seats swapped, so neither the first-move advantage nor one lucky opening favours a side;
  - self-play is left out of the strength table;
  - 95% Wilson intervals [S7].
- **First-move study.** Equal players start from the standard position:
  - Random vs Random, 4,000 games;
  - each search strategy against itself, 30 games;
  - Heuristic is deterministic, so every game against itself would be the same game; it is left out of this study;
  - the number of distinct games is reported.
- **Opening study.** An alpha-beta search 8 moves deep values each of the 7 first moves.
- **First-turn haul.** A search over chains of up to 7 sowings finds the most seeds the first player can bank before the opponent's first move. A paper from ITB runs a similar exhaustive search of first-turn options [S1].
- **Executive deck** (18 slides) built on the shared portfolio template: question titles with section dividers, every answer computed from the results.
- **Play against the computer:** [code/play_vs_computer.py](code/play_vs_computer.py) lets you pick an opponent and a rule set, and writes a game log to `result/`.

## Metrics
| Metric | Definition | Result |
|---|---|---|
| Score share | (wins + ½ draws) / games, against all other strategies | Minimax-6: 90% under both rule sets |
| 95% interval | Wilson score interval for the score share [S7] | Minimax-6 relay: 87–93% |
| Head to head | Row strategy's score share against one column strategy, both seats pooled | Minimax-6 vs Minimax-3, relay: 74% |
| First-player win share | First-player wins / decisive games, from the standard start | Minimax-6 vs itself: 100% relay, 72% Kalah |
| Opening value | Alpha-beta value of a first move at depth 8, in seeds of store difference | Relay hole 1: +60; Kalah best (hole 5): +1.5 |
| First-turn haul | Most seeds banked before the opponent's first move (chains of up to 7 sowings) | Relay: 46 of 98; Kalah: 2 |
| Game length | Moves per game in the tournament | Relay mean 29; Kalah mean 59 |

## Limitations
- **The traditional start is not modelled.** Both players traditionally begin at the same time [S2], which removes most of the first-move advantage measured here. One-player-first is the Kalah convention [S3].
- **One capture rule.** *Nembak* is allowed from the first move. A "capture only after one full lap" rule would weaken the opening chains and could change the opening results.
- **One round, one board size.** The multi-round game with burnt holes and boards with other hole counts (for example the 14- and 16-hole boards studied in [S6]) are not covered.
- **The sample per pair is small.** With 60 games per pair, differences inside the 95% intervals are not proven. MCTS (54%) and Lookahead (49%) under relay rules overlap, for example.
- **Search is limited by speed.**
  - Minimax-6 takes about 1.5 s per game, and MCTS takes 0.6–3.2 s per game.
  - Deeper search or more playouts could reorder the top.
  - Perfect-play results like those for Kalah [S8] are not attempted here.
- **The first-turn haul is a lower bound.** Only chains of up to 7 sowings were searched, because a full search did not finish.

## Project structure
```
code/
  congklak_analysis.ipynb  <- STEP-by-STEP analysis; RUN_EXPERIMENTS=False loads the saved results
  engine.py                <- rules engine for relay sowing and Kalah
  strategies.py            <- the seven strategies (incl. alpha-beta minimax and MCTS)
  experiments.py           <- tournament, first-move, opening and first-turn studies (parallel)
  plotting.py              <- all charts, shared portfolio chart style
  report_builder.py        <- executive PowerPoint report
  play_vs_computer.py      <- play a game against any strategy in the terminal
result/
  *.csv                    <- tournament games, strength, first move, opening values, first-turn haul
  figures/                 <- strategy strength, head-to-head matrix, first move, opening values
  slides/                  <- Executive_Congklak_Report_<date>.pptx
```

## How to run
```
pip install -r requirements.txt
```
Open `code/congklak_analysis.ipynb` and run it top to bottom. By default it loads the saved results in `result/`. Set `RUN_EXPERIMENTS = True` to replay all experiments: about 12 minutes on 10 processes.

To play against the computer (defaults: `relay` rules, `Minimax-6`):
```
cd code
python play_vs_computer.py kalah MCTS
```

## Sources
- [S1] Nugroho, S. A. (2012). *Algoritma Exhaustive Search dalam Permainan Congklak*. Makalah IF3051 Strategi Algoritma, Institut Teknologi Bandung. [PDF](https://informatika.stei.itb.ac.id/~rinaldi.munir/Stmik/2012-2013/Makalah2012/Makalah-IF3051-2012-040.pdf). Course paper, not peer reviewed. States the board (7 holes a side, 98 seeds), relay sowing, the extra turn, the capture and the turn ending in an empty opponent hole, and searches the first-turn options exhaustively.
- [S2] Southeast Asian mancala (Congkak / Congklak). [Wikipedia](https://en.wikipedia.org/wiki/Southeast_Asian_mancala). Encyclopedia source. Its rules section has no inline citations. Used for the rules above, the simultaneous start and burnt holes.
- [S3] Kalah: single-lap sowing, extra turn in your own store, capture of the opposite house. [Wikipedia](https://en.wikipedia.org/wiki/Kalah). Encyclopedia source.
- [S4] Knuth, D. E., & Moore, R. W. (1975). An analysis of alpha-beta pruning. *Artificial Intelligence*, 6(4), 293–326. [doi:10.1016/0004-3702(75)90019-3](https://doi.org/10.1016/0004-3702(75)90019-3)
- [S5] Kocsis, L., & Szepesvári, C. (2006). Bandit based Monte-Carlo planning. In *Machine Learning: ECML 2006*, LNCS 4212, 282–293. Springer. [doi:10.1007/11871842_29](https://doi.org/10.1007/11871842_29)
- [S6] Utomo, R. B. (2017). Sirkuit Hamilton dalam permainan congklak. *AdMathEdu*, 7(1). [doi:10.12928/admathedu.v7i1.7400](https://journal.uad.ac.id/index.php/AdMathEdu/article/view/7400). Studies congklak boards with 14 and 16 holes.
- [S7] Wilson, E. B. (1927). Probable inference, the law of succession, and statistical inference. *Journal of the American Statistical Association*, 22(158), 209–212. [doi:10.1080/01621459.1927.10502953](https://doi.org/10.1080/01621459.1927.10502953)
- [S8] Irving, G., Donkers, J., & Uiterwijk, J. (2000). Solving Kalah. *ICGA Journal*, 23(3), 139–147. [PDF](http://graphics.stanford.edu/~irving/papers/irving2000_kalah.pdf). Shows that small Kalah boards are first-player wins under perfect play.
