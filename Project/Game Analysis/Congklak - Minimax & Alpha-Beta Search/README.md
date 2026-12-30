# Congklak: Simple Rules vs a Minimax Benchmark

**Skills:** Game simulation, rule-based strategy design, adversarial search (minimax with alpha-beta pruning) as a benchmark, fair tournament design, confidence intervals, executive reporting.

## Problem
Congklak is a traditional Indonesian mancala game: 7 holes and 7 seeds a side, plus a store at each end [S1][S2]. It is a public, non-confidential stand-in for comparing decision rules. Every strategy tested is a **rule of thumb a person can follow at the board** by counting seeds. A computer search (Minimax-6) is used only as the yardstick. Three questions:
- **Which simple rule wins**, and how close does it come to strong play?
- **Do the rules of the game decide?** The traditional game keeps sowing in relays (**relay**); the rule set known internationally as Kalah stops after one lap (**one lap**) [S3]. An earlier version of this project played one-lap rules while calling them Congklak. Both rule sets are now modelled.
- **How much is moving first worth**, and which first move is best?

## Key results
Round-robin tournament of the 7 simple rules and the benchmark: 60 games per pair and rule set, 3,360 games ([code/congklak_analysis.ipynb](code/congklak_analysis.ipynb)).
- The score share counts a win as 1 and a draw as ½, against the other simple rules.
- The interval is a 95% Wilson interval [S6].
- Best move: the share of 2,000 positions per rule set where the rule picks the move Minimax-6 rates best.

| Rule | Which hole to play | Relay: score share | One lap: score share | Best move, relay / one lap |
|---|---|---|---|---|
| **Extra Turn** | A hole whose seeds end exactly in your store; else Most Seeds | **76%** (71–80%) | **90%** (86–93%) | 50% / 54% |
| Combo | Extra Turn, else Capture, else Nearest Store | 69% | 63% | 52% / 60% |
| Most Seeds | The hole with the most seeds | 45% | 44% | 29% / 21% |
| Random | Any hole with seeds | 43% | 19% | 30% / 27% |
| Capture | Last seed ends in your empty hole facing seeds (take the biggest); else Nearest Store | 41% | 58% | 41% / 48% |
| Defensive | Your fullest hole facing an empty enemy hole; else Nearest Store | 40% | 34% | 32% / 31% |
| Nearest Store | The filled hole closest to your store | 36% | 42% | 42% / 45% |

- **Count for the extra turn.** Extra Turn wins under both rule sets and beats every other simple rule head to head.
  - Hunting captures on top of it does not help. Combo scores only 45% (relay) and 31% (one lap) against Extra Turn.
- **Under relay sowing, only Extra Turn and Combo beat a random player.** The other four rules score 36–45%: no better than Random (43%, interval 38–49%).
  - A person can count where the first lap ends. After that the relay chain carries the seeds far beyond what was counted, so those rules are close to chance.
  - Under one-lap rules, where one lap is the whole move, every rule beats Random, and Capture climbs from #5 to #3.
- **No simple rule comes close to the computer.**
  - Under relay rules not one of 420 games against Minimax-6 was won or drawn; the closest rule lost by 54 of the 98 seeds a game on average.
  - Under one-lap rules, Extra Turn did best with 8% of points.
  - At best a rule picks the benchmark's move in about half the positions (50–60%), against 27–30% for a random hole.
- **Under relay rules, moving first is close to decisive.**
  - Minimax-6 playing itself from the standard start: the first player won **30 of 30** games (28 of them distinct). Under one-lap rules the first player won 71% (95% interval 53–85%).
  - Even random play gives the first player 64% of decisive games, against 52% under one-lap rules.
- **The reason is a chain of extra turns.** Hole 1 (farthest from the store) holds 7 seeds, so its last seed lands exactly in the store and earns another turn. Under relay rules the first player can chain such turns and bank **at least 46 of the 98 seeds** before the opponent moves. Under one-lap rules the same search finds only 2.
- **Best first move.** Under relay rules it is hole 1, by far: an 8-move search values it at +60 seeds, against −37 to −50 for every other hole. The Extra Turn rule finds it by counting. Under one-lap rules all openings lie within 4.5 seeds of each other.

![Strength of the simple rules under both rule sets](result/figures/strategy_strength.png)

## Rules
| The last seed lands in... | Relay (traditional) | One lap |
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
- **Rules engine** ([code/engine.py](code/engine.py)). One `apply_move` function serves both rule sets. Relay sowing is capped at 500 laps as a safety stop; the cap was never reached.
- **Simple rules** ([code/strategies.py](code/strategies.py)):
  - **Only the first lap is counted.** A rule looks only at what a person can count at the board: the seeds in a hole against the distance to the store.
  - **The counts are exact.** The last seed ends in the store when (hole + seeds) mod 15 equals the store position, because one lap is 7 own holes + own store + 7 enemy holes.
    - Over 400 random games per rule set, every predicted extra turn and every predicted capture happened (0 wrong).
    - Under relay sowing, more than half of all extra turns come from the chain itself. No person can foresee those.
  - **Ties go to the hole nearer the store**, so each rule is fully predictable.
  - **Most Seeds** is the easy choice that the ITB paper names as the usual approach [S1].
  - **Dropped:** the earlier Greedy, Lookahead and MCTS players simulated the whole relay chain, which no person can do.
- **Benchmark: Minimax-6.** Alpha-beta search [S4] 6 moves deep.
  - An extra turn keeps the same player on move.
  - Leaf positions are scored as store difference + ½ × difference in seeds still in play. Finished games are scored exactly.
- **Fair tournament** ([code/experiments.py](code/experiments.py)):
  - each pair plays 30 random 2-move openings, each twice with the seats swapped, so neither the first-move advantage nor one lucky opening favours a side;
  - the strength table counts only games between simple rules, with self-play left out;
  - 95% Wilson intervals [S6].
- **Move quality:**
  - 2,000 positions per rule set, each with at least 2 legal moves, are taken from games between the simple rules;
  - Minimax-6 values every legal move;
  - a rule *agrees* when its move is one of the best-valued; *seeds given away* is the best value minus the value of the rule's move;
  - Random's figures are averaged over all legal moves.
- **First-move study.** Equal players start from the standard position:
  - Random vs Random, 4,000 games;
  - Minimax-6 vs itself, 30 games;
  - the simple rules are deterministic, so against themselves they would replay one game; they are left out.
- **Opening study.** An alpha-beta search 8 moves deep values each of the 7 first moves.
- **First-turn haul.** A search over chains of up to 7 sowings finds the most seeds the first player can bank before the opponent's first move. The ITB paper runs a similar exhaustive search of first-turn options [S1].
- **Executive deck** (21 slides) built on the shared portfolio template: question titles with section dividers, every answer computed from the results.
- **Play against the computer:** [code/play_vs_computer.py](code/play_vs_computer.py) takes any simple rule or Minimax-6 as the opponent, under either rule set, and writes a game log to `result/`. Playing a simple rule is a way to learn it.

## Metrics
| Metric | Definition | Result |
|---|---|---|
| Score share | (wins + ½ draws) / games, against the other simple rules | Extra Turn: 76% relay, 90% one lap |
| 95% interval | Wilson score interval [S6] | Extra Turn relay: 71–80% |
| Head to head | Row rule's score share against one column rule, both seats pooled | Extra Turn vs Combo: 55% relay, 69% one lap |
| Score vs benchmark | Score share against Minimax-6 | 0% for every rule (relay); best 8% (one lap) |
| Agreement | Share of positions where the rule's move is one the benchmark rates best | Best: Combo 52% relay, 60% one lap |
| Seeds given away | Average of (best move value − chosen move value), depth-6 search | Best: Extra Turn 8.0 relay; Combo 2.8 one lap |
| First-player win share | First-player wins / decisive games, from the standard start | Minimax-6 vs itself: 100% relay, 71% one lap |
| Opening value | Alpha-beta value of a first move at depth 8, in seeds of store difference | Relay hole 1: +60; One lap best (hole 5): +1.5 |
| First-turn haul | Most seeds banked before the opponent's first move (chains of up to 7 sowings) | Relay: 46 of 98; One lap: 2 |
| Game length | Moves per game in the tournament | Relay mean 35; One lap mean 63 |

## Limitations
- **Fixed rules, not people.** Real players mix rules, watch the opponent and learn. The rules here never change their mind, and no human games were played.
- **Better moves do not always mean more wins.**
  - Under one-lap rules, Combo makes slightly better moves on average than Extra Turn (60% vs 54% agreement) but loses their games.
  - A few decisive moves matter more than the average.
- **The benchmark is strong, not perfect.**
  - Its "best move" is the best within 6 moves of look-ahead.
  - Perfect-play results like those for the one-lap game [S7] are not attempted here.
- **The traditional start is not modelled.** Both players traditionally begin at the same time [S2], which removes most of the first-move advantage measured here. One-player-first is the one-lap (Kalah) convention [S3].
- **One capture rule.** *Nembak* is allowed from the first move. A "capture only after one full lap" rule would weaken the opening chains and could change the results.
- **One round, one board size.** The multi-round game with burnt holes and boards with other hole counts (for example the 14- and 16-hole boards studied in [S5]) are not covered.
- **The sample per pair is small.** With 60 games per pair, differences inside the 95% intervals are not proven. Extra Turn (76%) and Combo (69%) under relay rules overlap, for example.
- **The first-turn haul is a lower bound.** Only chains of up to 7 sowings were searched, because a full search did not finish.

## Project structure
```
code/
  congklak_analysis.ipynb  <- STEP-by-STEP analysis; RUN_EXPERIMENTS=False loads the saved results
  engine.py                <- rules engine for relay and one-lap sowing
  strategies.py            <- the seven simple rules and the Minimax-6 benchmark
  experiments.py           <- tournament, move quality, first-move, opening and first-turn studies (parallel)
  plotting.py              <- all charts, shared portfolio chart style
  report_builder.py        <- executive PowerPoint report
  play_vs_computer.py      <- play a game against any rule or the benchmark in the terminal
result/
  *.csv                    <- tournament games, strength, benchmark, first move, opening values, first-turn haul
  figures/                 <- strength, head-to-head matrix, move quality, first move, opening values
  slides/                  <- Executive_Congklak_Report_<date>.pptx
```

## How to run
```
pip install -r requirements.txt
```
Open `code/congklak_analysis.ipynb` and run it top to bottom. By default it loads the saved results in `result/`. Set `RUN_EXPERIMENTS = True` to replay all experiments: about 3 minutes on 10 processes.

To play against the computer (defaults: `relay` rules, `Minimax-6`):
```
cd code
python play_vs_computer.py relay "Extra Turn"     # or: one-lap
```

## Sources
- [S1] Nugroho, S. A. (2012). *Algoritma Exhaustive Search dalam Permainan Congklak*. Makalah IF3051 Strategi Algoritma, Institut Teknologi Bandung. [PDF](https://informatika.stei.itb.ac.id/~rinaldi.munir/Stmik/2012-2013/Makalah2012/Makalah-IF3051-2012-040.pdf). Course paper, not peer reviewed.
  - States the board (7 holes a side, 98 seeds), relay sowing, the extra turn, the capture and the turn ending in an empty opponent hole.
  - Names "the hole with the most seeds" as the easiest way to choose a move, and searches the first-turn options exhaustively.
- [S2] Southeast Asian mancala (Congkak / Congklak). [Wikipedia](https://en.wikipedia.org/wiki/Southeast_Asian_mancala). Encyclopedia source. Its rules section has no inline citations. Used for the rules above, the simultaneous start and burnt holes.
- [S3] Kalah: single-lap sowing, extra turn in your own store, capture of the opposite house. [Wikipedia](https://en.wikipedia.org/wiki/Kalah). Encyclopedia source.
- [S4] Knuth, D. E., & Moore, R. W. (1975). An analysis of alpha-beta pruning. *Artificial Intelligence*, 6(4), 293–326. [doi:10.1016/0004-3702(75)90019-3](https://doi.org/10.1016/0004-3702(75)90019-3)
- [S5] Utomo, R. B. (2017). Sirkuit Hamilton dalam permainan congklak. *AdMathEdu*, 7(1). [doi:10.12928/admathedu.v7i1.7400](https://journal.uad.ac.id/index.php/AdMathEdu/article/view/7400). Studies congklak boards with 14 and 16 holes.
- [S6] Wilson, E. B. (1927). Probable inference, the law of succession, and statistical inference. *Journal of the American Statistical Association*, 22(158), 209–212. [doi:10.1080/01621459.1927.10502953](https://doi.org/10.1080/01621459.1927.10502953)
- [S7] Irving, G., Donkers, J., & Uiterwijk, J. (2000). Solving Kalah. *ICGA Journal*, 23(3), 139–147. [PDF](http://graphics.stanford.edu/~irving/papers/irving2000_kalah.pdf). Shows that small Kalah boards are first-player wins under perfect play.
