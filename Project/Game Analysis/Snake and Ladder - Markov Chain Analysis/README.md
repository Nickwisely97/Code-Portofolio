# Snake and Ladder: Markov Chain Analysis

**Skills:** Absorbing Markov chains, exact probability analysis (fundamental matrix), sensitivity analysis, executive reporting.

## Problem
Snake and Ladder is a public, non-confidential stand-in for a stochastic process. Its layout here is taken from a real Indonesian *Ular Tangga* board (photos in [docs/](docs/)). Three questions:
- **How long does a game take**, and how predictable is that?
- **Which snakes and ladders matter most?**
- **Does rolling more dice per turn make the game faster?**

## Key results
Exact results for one player and one die, from square 1 ([code/snake_and_ladder_analysis.ipynb](code/snake_and_ladder_analysis.ipynb)):

| Measure | Value |
|---|---|
| Expected steps to finish | **79.9** |
| Standard deviation | 61.9 |
| Median / 90th percentile | 62 / 160 steps |
| Most likely single length | 30 steps |
| Same board without snakes and ladders | 33.0 steps |

- **The length is hard to predict.** The spread is almost as large as the mean, and 10% of games take more than 160 steps. Plan for a range, not one number.
- **Snakes outweigh ladders.** Removed one at a time, the ladders save 37 steps in total and the snakes add 91. The two snakes just before the finish do the most damage: **97 → 57 adds 27 steps** and **99 → 80 adds 21**. The longest useful ladder is 69 → 95 (saves 17).
- **Two short ladders slightly hurt.** 8 → 14 and 89 → 91 lengthen the game a little, because they lift the player into a stretch with more snake risk ahead.
- **More dice is faster only up to a point.** Expected length falls from 79.9 steps (1 die) to **45.5 (3 dice, the optimum)**, then rises again to 68.9 with 7 dice. Big rolls keep overshooting square 100, which must be hit exactly.

![Expected steps to finish from each square](result/figures/board_heatmap.png)

## Rules and assumptions
| Rule | As modeled | Note |
|---|---|---|
| Board | 100 squares, 9 ladders, 9 snakes, layout from the board in [docs/](docs/) | A specific Ular Tangga board, not a standard layout |
| Start | On square 1 | Many rule sets and published models start off the board, on a "square 0" [S3][S4] |
| Finish | Exact landing on 100; an overshoot bounces back by the excess (98 + 5 → 97) | One of the common variants; others make the token stay put [S3] |
| Snake or ladder | Counted as a **step of its own**: landing on its start is one step, the climb or slide is the next | See Limitations |
| Extra turn on a 6 | Not modeled | |
| Players | One player; with several players each token moves independently [S1] | |

## Method
- **Absorbing Markov chain** with 100 states; square 100 is the absorbing state [S2].
- **Transition matrix built in code** from the board layout and the dice-sum distribution, so the number of dice is a parameter. This also fixed a bug in an earlier hand-built Excel matrix, whose finish square in the 2-dice sheet was not absorbing.
- **Exact results, no simulation** [S2]:
  - expected steps from every square: t = N·1, with the fundamental matrix N = (I − Q)⁻¹;
  - variance: (2N − I)·t − t²;
  - finish-time distribution and percentiles: powers of the transition matrix, up to 600 steps.
- **Impact of each snake or ladder:** expected length with vs without that single element, all others kept.
- **Fastest route:** from square 1, always move to the reachable square with the fewest expected steps left. It is the luckiest possible game, not a strategy, because the player does not choose the roll.
- **Executive deck** (16 slides) built on the shared portfolio template: question titles with section dividers, every answer computed from the results. The board photo is shown next to its heatmap.

## Metrics
| Metric | Definition | Result |
|---|---|---|
| Expected steps | Mean number of steps to absorption from square 1 | 79.9 |
| Standard deviation | Square root of the exact variance | 61.9 |
| Percentiles | Smallest step count k with P(finished by k) ≥ p | 10%: 24 · 50%: 62 · 90%: 160 · 99%: 302 |
| Element impact | E[steps without element] − E[steps with it] | +17.1 (ladder 69 → 95) to −27.3 (snake 97 → 57) |
| Dice optimum | Dice count with the lowest expected steps | 3 dice, 45.5 steps |

## Limitations
- **A snake or ladder costs its own step.** Most rule books move the token up the ladder or down the snake in the same turn. Under that rule the same board takes **66.6 turns** on average (standard deviation 50.5, median 52), checked separately with the exact chain and a 200,000-game simulation. The rankings do not change: 3 dice remain the optimum and 97 → 57 remains the most damaging snake.
- **One board.** The numbers hold for this layout only. Other boards, such as the one studied in [S1], give different lengths.
- **Impacts do not add up.** Each element is removed on its own. Removing two at once does not change the length by the sum of their impacts, because elements interact.
- **No extra turn on a 6, one player.** House rules such as a bonus roll on a 6 would shorten the game and are not modeled.

## Project structure
```
code/
  snake_and_ladder_analysis.ipynb  <- Parameters cell (board, dice) at the top, then STEP-by-STEP analysis
  SnL_markov_chain.py              <- transition matrix and Markov-chain calculations
  SnL_visualizations.py            <- all charts, shared portfolio chart style
  SnL_report_builder.py            <- executive PowerPoint report
docs/                              <- photos of the physical board the layout comes from
result/
  figures/                         <- board photo (cropped), heatmap, impact ranking, distributions, dice comparison
  slides/                          <- Executive_SnakeLadder_Report_<date>.pptx
```

## How to run
```
pip install -r requirements.txt
```
Open `code/snake_and_ladder_analysis.ipynb` and run it top to bottom. No external data is needed. To analyze another board or dice count, edit the Parameters cell.

## Sources
- [S1] Althoen, S. C., King, L., & Schilling, K. (1993). How long is a game of Snakes and Ladders? *The Mathematical Gazette*, 77(478), 71–76. [Cambridge](https://www.cambridge.org/core/services/aop-cambridge-core/content/view/03EFBC49CFB29C48B33AF04A794C7796/S0025557200152283a.pdf/div-class-title-how-long-is-a-game-of-snakes-and-ladders-div.pdf). Treats the game as an absorbing Markov chain and asks the same question: the expected length of a one-player game.
- [S2] Grinstead, C. M., & Snell, J. L. (1997). *Introduction to Probability* (2nd rev. ed.), §11.2 Absorbing Markov Chains: fundamental matrix, time to absorption and its variance. American Mathematical Society. [Free edition](https://stats.libretexts.org/Bookshelves/Probability_Theory/Introductory_Probability_(Grinstead_and_Snell)/11%3A_Markov_Chains/11.02%3A_Absorbing_Markov_Chains)
- [S3] Snakes and ladders: history and rule variants (exact roll to finish, bounce back or stay, starting off the board). [Wikipedia](https://en.wikipedia.org/wiki/Snakes_and_ladders). Encyclopedia source; the bounce-back rule is also in published how-to-play guides, e.g. [Bigjigs Toys](https://bigjigstoys.co.uk/blogs/posts/how-to-play-snakes-and-ladders) (vendor page).
- [S4] Burkardt, J. Snakes and ladders: the board as a 101-state transition matrix, with the player starting on square 0. Florida State University. [Page](https://people.sc.fsu.edu/~jburkardt/c_src/snakes_and_ladders/snakes_and_ladders.html)
