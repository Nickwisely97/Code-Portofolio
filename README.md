# Nick Wisely's Code Portfolio

Applied data science projects, organized by technique. Each folder matches a skill category on my CV, so every claim there has working code behind it.

## Featured projects

| | |
|---|---|
| **[Snake and Ladder: Markov Chain Analysis](<Project/Game Analysis/Snake and Ladder - Markov Chain Analysis>)**<br>Every square of the board solved exactly as an absorbing Markov chain: a game takes 80 turns on average, two snakes near the finish add 48 turns between them, and 3 dice per turn is the fastest way to play. | ![](<Project/Game Analysis/Snake and Ladder - Markov Chain Analysis/result/figures/board_heatmap.png>) |
| **[Self-Order Kiosk vs Cashier](<Project/Optimization & Operations Research/Self-Order Terminal vs Cashier - Erlang C and Simulation>)**<br>Do kiosks pay off, or do slower ordering and bigger baskets cost more in queues and kitchen capacity? Erlang C sizes each stage hour by hour and a simulation checks the plan: two kiosks add about Rp2.0M a day, and the case rests almost entirely on whether kiosks lift the basket. | ![](<Project/Optimization & Operations Research/Self-Order Terminal vs Cashier - Erlang C and Simulation/result/04_sensitivity/break_even_B_kiosk_time_undecided_x_kiosk_item_uplift.png>) |
| **[Headcount Attrition: Survival Analysis](<Project/Forecasting & Predictive Modeling/Headcount Attrition - Survival Analysis>)**<br>One Cox model ranks who is likely to resign in the next 12 months (C-index 0.84) and explains why. Employees working overtime resign at 2.2× the rate of those who don't. | ![](<Project/Forecasting & Predictive Modeling/Headcount Attrition - Survival Analysis/result/figures/hazard_ratio_barplot.png>) |
| **[Temperature Forecast: LightGBM](<Project/Forecasting & Predictive Modeling/Temperature Forecast - LightGBM Multi-Horizon>)**<br>Hourly 14-day forecasts for five Indonesian cities, tested in a 12-month walk-forward backtest against the rules a planner gets for free: 21–24% lower error than "tomorrow looks like today" and 4–10% lower than "normal plus this week's anomaly". | ![](<Project/Forecasting & Predictive Modeling/Temperature Forecast - LightGBM Multi-Horizon/result/figures/mae_by_horizon.png>) |
| **[Battleship: Monte Carlo Strategy Simulation](<Project/Game Analysis/Battleship - Monte Carlo Strategy Simulation>)**<br>A probability-density attacker sinks the fleet in 45 shots vs 95 for random firing, and any predictable ship placement collapses once the opponent learns it. | ![](<Project/Game Analysis/Battleship - Monte Carlo Strategy Simulation/result/figures/shots_cdf.png>) |

## All projects

### Forecasting & Predictive Modeling
| Project | Technique | Key result |
|---|---|---|
| [Headcount Attrition: Survival Analysis](<Project/Forecasting & Predictive Modeling/Headcount Attrition - Survival Analysis>) | Cox Proportional Hazards, Kaplan-Meier | C-index 0.84; overtime raises resignation risk 2.2× |
| [Temperature Forecast: LightGBM Multi-Horizon](<Project/Forecasting & Predictive Modeling/Temperature Forecast - LightGBM Multi-Horizon>) | LightGBM on temperature anomalies, direct multi-horizon, walk-forward backtest vs baselines | 14-day hourly MAE 0.58–0.69 °C; beats every simple rule in all 5 cities |

### Optimization & Operations Research
| Project | Technique | Key result |
|---|---|---|
| [Self-Order Kiosk vs Cashier: Erlang C and Simulation](<Project/Optimization & Operations Research/Self-Order Terminal vs Cashier - Erlang C and Simulation>) | Erlang C staffing, discrete-event simulation, sensitivity and break-even analysis | Two kiosks earn +Rp2.0M/day; break-even basket uplift about 0%; kitchen is the bottleneck |
| [24-Hour Restaurant Staffing: Mixed-Integer Programming](<Project/Optimization & Operations Research/24-Hour Restaurant Staffing - Mixed-Integer Programming>) | Mixed-integer programming (PuLP + HiGHS) with shift-and-break variables, large neighbourhood search with a proven lower bound, Monte Carlo absences | 13 crew roster within 0.6% of optimal under Indonesian labor law; the weekend-off rule costs Rp12M/month, daily workers save Rp16M |

### Segmentation & Recommendation
| Project | Technique | Key result |
|---|---|---|
| [Customer Segmentation: RFM, K-Means and Regularized Regression](<Project/Segmentation & Recommendation/Customer Segmentation - RFM, K-Means and Regularized Regression>) | RFM features, PCA map, K-Means, OLS / Ridge / Lasso / Elastic Net, walk-forward test | 20% of customers bring 67% of next-quarter revenue; last year's spend ranks them as well as any model; regularization matters only below about 1,000 customers |
| [Product Recommendation: Item-Based Collaborative Filtering](<Project/Segmentation & Recommendation/Product Recommendation - Item-Based Collaborative Filtering>) | Item-item collaborative filtering vs popularity, trending and buy-again lists, out-of-time test on 3 quarters | Buy again hits 85% of customers; for products a customer never bought, CF hits 43% vs 32% for best-sellers |

### Game Analysis
Board games used as a **public, non-confidential stand-in** for the decision-modeling and stochastic-process work I do professionally: same techniques, no proprietary data.

| Project | Technique | Key result |
|---|---|---|
| [Battleship: Monte Carlo Strategy Simulation](<Project/Game Analysis/Battleship - Monte Carlo Strategy Simulation>) | Monte Carlo simulation, probability modeling, paired hypothesis tests | Best strategy needs 45 shots vs 95 for random |
| [Snake and Ladder: Markov Chain Analysis](<Project/Game Analysis/Snake and Ladder - Markov Chain Analysis>) | Absorbing Markov chains | 3 dice per turn is fastest; more dice slows the game |
| [Congklak: Simple Rules vs a Minimax Benchmark](<Project/Game Analysis/Congklak - Minimax & Alpha-Beta Search>) | Rule-based strategies, alpha-beta benchmark, fair tournament | Counting for the extra turn wins 76–90% of points; no simple rule beats the computer |

## Roadmap
- A/B testing and SQL analysis project
- Weibull reliability analysis
- Duplicate-ticket detection with trigram TF-IDF

## Conventions
- Every project folder has `code/`, optionally `data/` and `result/`, a `README.md`, and a `requirements.txt`.
- Executive PowerPoint reports share one design system: [`Project/Executive_Report_Template`](Project/Executive_Report_Template).
