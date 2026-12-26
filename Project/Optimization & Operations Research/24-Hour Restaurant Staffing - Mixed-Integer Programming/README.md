# 24-Hour Restaurant Staffing: Mixed-Integer Programming

**Skills:** Mixed-integer linear programming (PuLP + HiGHS), workforce rostering, large neighbourhood search with a proven lower bound, Monte Carlo simulation, scenario analysis, executive reporting.

## Problem
A quick-service restaurant is open 24 hours a day. Every month someone has to decide who works which shift, with which break, on every day, and the roster has to satisfy:

- Indonesian labor law: a 40-hour week of at most 5 work days in any 7, overtime caps and overtime pay, and the less-than-21-days rule for daily workers
- the company's own policies: a weekend day off, no long runs of nights, no isolated work days
- demand that has two sharp meal peaks and a long quiet night, but still needs at least two people on duty at 04:00

The business question: **how many crew does the restaurant need, what do they cost, and which rules make the roster expensive?**

The project builds the month as one mixed-integer linear program. It then uses the same model to price each policy, test daily workers, test closing at night, and simulate absences.

## Key results
Base case: one store with about 360 customers on a weekday (the size of an average KFC Indonesia store [S17]), January 2027, every law and policy in force.

| | Result |
|---|---|
| Crew | **13 full-timers** |
| Coverage | 93.2% of the 1,610 crew-hours needed (110 short, 727 over) |
| Labor cost | Rp101.5M a month, 14.5% of sales; 5.2 customers per crew-hour |
| Optimality | Rp129.8M objective vs a proven lower bound of Rp129.0M: **gap 0.6%** |
| Compliance | 12 of 12 rules re-checked on the finished roster, 0 violations |
| Fairness | Every full-timer works 21-22 days, 6-7 night shifts, at most 4 overtime hours |

- **The minimum crew sets the head count.** Two people must be on duty in every hour, which alone is about 9 full-time equivalents. The Saturday-or-Sunday-off rule then forces enough people for the weekend, so weekdays carry spare crew: 2,230 crew-hours on the floor for 1,610 needed.
- **The shortfall is narrow, and all of it is on weekends.** 82% falls in meal hours (12:00, 13:00, 19:00), where a 9-hour shift cannot be added for one busy hour. 18% falls at night, while one of the two night crew is on break. Weekdays are fully covered: 86% of the surplus is on weekdays.
- **Full coverage is expensive.** Covering every crew-hour needs 24 crew and about Rp81M more a month.
- **The weekend-off rule is the only costly policy:** Rp12.2M a month. Without it the model hires 2 more crew and coverage rises to 99.6%. The other four policies cost nothing measurable: their lower bound does not move.
- **Daily workers pay.** Up to 6 daily workers (9 full-timers + 6) save Rp16.1M a month and lift coverage to 98.0%.
- **Closing 01:00-07:00 pays at this size,** by Rp6.6M a month: Rp34.4M of labor saved against Rp27.9M of gross profit lost. The night is 6.1% of sales here, and staying open pays only above 7.5%.
- **Absences cost about 1.7 points of coverage** (93.2% to 91.5% on average). One extra person in the peak hours costs Rp7.9M a month and brings it back to 92.5%.

**Recommendation:** start with 13 full-timers rostered by the model each month, and add daily workers for weekends and peaks. Pilot closing at night while night sales stay below the break-even, and test a weekend-off rotation. Each lever was tested on its own, so run them together before deciding.

![Coverage by hour](result/01_baseline_roster/crew_needed_vs_scheduled.png)

## Shifts and break codes
Three 9-hour shifts (8 hours of work plus a 1-hour break) cover the day, overlapping by one hour at each handover. The break may fall in the middle hour of the shift, give or take an hour. Every roster cell is a shift letter plus the break hour:

| Shift | Time | Allowed breaks | Codes | Overtime |
|---|---|---|---|---|
| A, morning | 08:00-17:00 | 11:00, 12:00, 13:00 | A11, A12, A13 | up to 2 h after (to 19:00, covers the dinner rise) |
| B, afternoon | 16:00-01:00 | 19:00, 20:00, 21:00 | B19, B20, B21 | up to 2 h before (from 14:00) |
| C, night | 00:00-09:00 | 03:00, 04:00, 05:00 | C03, C04, C05 | none |

How to read a cell: `A12+2` is shift A with the break at 12:00 and 2 overtime hours. `2+B20` is 2 overtime hours before shift B, with the break at 20:00.

Why these times:
- A starts at 08:00, so one shift covers the breakfast rise and the whole lunch peak.
- B starts at 16:00 and ends after the late-evening trade at 01:00, so the dinner peak sits in the middle of it.
- C starts at 00:00 so the night crew overlaps with B for the close and hands over to A at 08:00-09:00, during the morning rise.
- Overtime is placed where it helps: after A and before B, both at the lunch-to-dinner transition.

In the closed-at-night scenario, A moves to 07:00-16:00 (breaks 10/11/12) and there is no C shift.

## The model
Every equation is written out in [data/model_formulation.md](data/model_formulation.md), and every rule, with its source, is in [data/constraints.csv](data/constraints.csv). In short:

**Decision variable.** $x_{e,d,s,b} = 1$ if crew member $e$ works shift $s$ on day $d$ with the break at hour $b$. A variable therefore says *whether* someone works, *which* shift, and *when* the break is. Overtime has separate 1st-hour and 2nd-hour variables, so the 1.5x / 2x overtime pay stays linear.

**Objective (minimise per month).**

$$\min\ \sum_{e \in FT} c^{FT} h_e + \sum_{e \in PT,d} c^{PT} w_{e,d} + \text{overtime pay} + \text{night allowance} + \pi^{-}\sum_t \sigma^{-}_t + \pi^{+}\sum_t \sigma^{+}_t + \text{fairness}$$

**Hard constraints** (never broken):

| | Rule | Source |
|---|---|---|
| H0 | The break is in the middle hour of the shift, ±1 h (the code fixes it) | Company rule |
| H1 | At most one shift per person per day | Definition |
| H2 | Only hired crew work | Definition |
| H3 | At most 5 work days in any 7 consecutive days (40-hour week) | [S1][S2] |
| H4, H5 | Overtime only next to a worked shift, at most 2 h per shift | Company; [S2] |
| H6 | At most 18 overtime hours in any 7 days | [S2] |
| H7 | At least 8 hours of rest between shifts (B→A, B→C and A→C on consecutive days are forbidden) | Company |
| H8 | Daily workers work fewer than 21 days in the month | [S4] |
| P1-P5 | Company policies: Saturday or Sunday off every weekend; at most 2 days off in a row; no isolated work day; at most 3 nights in a row; no overtime two days running | Company, priced in experiment 2 |

**Soft constraints** (allowed, at a price in the objective):

| | Rule | Penalty |
|---|---|---|
| S1 | Crew on the floor ≥ crew needed, every hour | Rp250,000 per crew-hour short; Rp1,000 per crew-hour over |
| S2-S4 | Fair spread of night shifts, overtime hours and work days | Rp10,000-20,000 per unit of spread between the most and least loaded person |

**Solving.** The full model has about 11,700 variables after aggregation. HiGHS alone does not find a good roster for the whole month in reasonable time, so it is solved in three steps:
1. *Exact break aggregation.* The break hour affects only coverage, so the solver decides who works each shift, and how many people take their break at each hour. Breaks are handed to people afterwards. Nothing is lost.
2. *Aggregate model.* The same model with people counted instead of named is a relaxation of the full model. It solves to optimality in about a second and gives a **proven lower bound** on the cost of any roster.
3. *Large neighbourhood search.* Starting from a valid roster, it repeatedly frees part of the problem and lets HiGHS re-optimise that part exactly: a few people for the whole month, two hired crew plus the daily workers or spare full-timers (so the head count can change), or everybody inside a 7-10 day window. Every accepted roster is feasible for the full model, and the gap to the lower bound is reported.

An independent checker ([code/roster.py](code/roster.py), `check_compliance`) re-tests every rule on the finished roster, from the shift start and end times alone.

## Metrics
| Metric | Why it matters |
|---|---|
| Coverage: share of the needed crew-hours that are on the floor, and crew-hours short / over | Service: shortfalls are slower service at the peaks |
| Head count: full-timers and daily workers | Hiring decision |
| Labor cost per month, and as a share of sales | Cost; US quick-service benchmarks put labor at about 25-30% of sales [S14][S15], a figure that includes managers and higher wage levels, so it is only a rough upper reference here |
| Customers per crew-hour | Labor productivity, the store-level version of sales per labor hour [S16] |
| Fairness: spread of work days, nights and overtime between people | Acceptance of the roster by crew |
| Cost of each policy: the saving when the policy is dropped | What each rule costs the business |
| Gap to the lower bound | How close the roster is to the best possible one |

## Assumptions
Every number lives in [data/assumptions.csv](data/assumptions.csv) with its low and high value and its source. The main ones:

| Assumption | Base | Range | Source |
|---|---|---|---|
| Customers per day (weekday) | 360 (about Rp21.6M of sales a day), peaks at 12:00 and 18:00-19:00; 6.1% between 01:00 and 07:00 | synthetic hourly shape | Sized to the average KFC Indonesia store: Rp5.93T revenue over 762 stores in 2023 is about Rp21M a store a day, or about 355 transactions at Rp60k [S17]. The hourly shape is an assumption; late-night trade is a small but real share of QSR sales [S8] |
| Weekend demand | 1.15x a weekday | 1.0-1.4x | QSR visits are spread fairly evenly over the week; casual dining is about 1.4x on weekend days [S10][S11] |
| Crew needed per hour | serving crew n = ⌈customers × 3 min / 60 / 0.85⌉; need = max(2, n + 1 support crew if n ≥ 3) | 2.5-5 min per customer | Assumption (needs store data); support only in busy hours, because in quiet hours the serving crew cleans and restocks between customers |
| Monthly wage | Rp5,729,876 (UMP DKI Jakarta 2026) × 1.30 on-costs | +15% | [S9] |
| Overtime pay | 1/173 of the monthly wage per hour; 1.5x first hour, 2x after | fixed | PP 35/2021 Art. 31 [S3] |
| Daily-worker pay | monthly wage / 21 per day worked × 1.10 | 1.05-1.20 | PP 36/2021 [S5]; fewer than 21 days a month [S4] |
| Night allowance | Rp35,000 per night shift | Rp20-60k | Night work duties, UU 13/2003 Art. 76 [S6]; amount assumed |
| Shortfall penalty | Rp250,000 per crew-hour short | Rp50k-2M, tested | Assumption; see the service trade-off |
| Absence rate | 3.5% of shifts | 1.5-5% | One restaurant chain about 3.5% [S12]; hotels about 5% [S13]; weak evidence |
| Average check, gross margin | Rp60,000, 65% | Rp50-75k, 55-70% | Assumption |

## Experiments
| # | Experiment | What changes | Output |
|---|---|---|---|
| 1 | Baseline roster | Nothing: every law and policy applies | [result/01_baseline_roster](result/01_baseline_roster/) |
| 1b | Service trade-off | Shortfall penalty from Rp50k to Rp2M per crew-hour (aggregate model) | `service_level_tradeoff.csv` |
| 2 | Cost of each policy | P1-P5 dropped one at a time, then all together; each run starts from the baseline roster, so it can only improve on it | [result/02_policy_cost](result/02_policy_cost/) |
| 3 | Contract mix | Up to 2, 4 or 6 daily workers allowed | [result/03_contract_mix](result/03_contract_mix/) |
| 4 | Opening hours | Closed 01:00-07:00: no C shift, A moves to 07:00 | [result/04_opening_hours](result/04_opening_hours/) |
| 5 | Absences | 200 simulated months with each shift missed at 3.5%; baseline vs a roster planned with +1 crew in hours needing 4 or more | [result/05_absence](result/05_absence/) |

Results of each experiment (each run is 2 minutes of search; the baseline is 6 minutes):

| Experiment | Crew | Coverage | Labor cost / month | Objective / month | Gap | vs baseline |
|---|---|---|---|---|---|---|
| Baseline | 13 | 93.2% | Rp101.5M | Rp129.8M | 0.6% | - |
| Without weekend-off rule (P1) | 15 | 99.6% | Rp115.0M | Rp117.6M | 1.4% | **-Rp12.2M** |
| Without P2, P3, P4 or P5 (each) | 13 | 93.2% | Rp101.5M | Rp129.8M | 0.6% | Rp0 |
| Without all five policies | 15 | 99.6% | Rp114.9M | Rp117.4M | 1.3% | -Rp12.4M |
| Up to 2 daily workers | 12 + 2 | 95.0% | Rp101.1M | Rp122.0M | 0.4% | -Rp7.8M |
| Up to 4 daily workers | 11 + 4 | 96.9% | Rp104.4M | Rp117.7M | 0.4% | -Rp12.0M |
| Up to 6 daily workers | 9 + 6 | 98.0% | Rp104.7M | Rp113.7M | 0.2% | **-Rp16.1M** |
| Closed 01:00-07:00 | 9 | 91.4% | Rp67.0M | - | 0.0% | +Rp6.6M net after lost gross profit |
| +1 crew in peak hours (absences) | 14 | 93.8% planned, 92.5% after absences | Rp109.4M | - | - | +Rp7.9M labor |

The objective is labor cost plus the shortfall penalty (and small fairness and over-cover terms). A saving in the objective can therefore come from better coverage as well as from lower wages: dropping the weekend rule raises labor cost but removes most of the shortfall.

The output is a 21-slide executive PowerPoint, written for a reader who may open it cold. Every slide title is the question it answers, with the answer in one line under it. After the one-slide answer and a contents page, it has four sections (the question, the baseline roster, experiments, recommendation) and an appendix on the method, each opened by a divider slide.

## Limitations
- **Break timing vs the law.** UU 13/2003 Art. 79 (as amended by UU 6/2023) asks for a break of at least 30 minutes after 4 hours of continuous work [S7]. The latest break slot in each shift (start + 5 h, e.g. A13) comes after 5 hours of work. If the company reads the law strictly, the third slot should be dropped (only start + 3 and start + 4). That is a one-line change in [data/shifts.csv](data/shifts.csv).
- **Labor law may have changed.** This project follows UU 6/2023 and PP 35/2021, the rules in force when it was written. Check for newer regulations before using the rules.
- **Not proven optimal.** The roster comes from a neighbourhood search, not a completed branch-and-bound. The gap to the proven lower bound is reported for every run. Policy savings are measured from the same starting roster, so they compare like with like. A saving could still be understated by the gap.
- **Synthetic demand.** The hourly profile, minutes per customer and the weekend factor are assumptions. Store data (transactions per hour) would replace them.
- **Absences are independent.** Real absences cluster (illness, holidays, Mondays), and the evidence for the rate is weak [S12][S13].
- **The shortfall penalty is a business choice.** Rp250k per crew-hour short is about 5.7x the hourly cost of a full-timer (about Rp44k). It turns service into money; the service trade-off chart shows how the head count changes with it.
- **Average check is not sourced.** Rp60,000 per transaction is an assumption. It sets sales, and so the labor share and the night-closing break-even.
- **Levers are tested one at a time.** Daily workers, night closing and the weekend rule interact (for example, closing at night removes the C shift that the weekend rule constrains), so the combined saving is not the sum.

## Project structure
```
24-Hour Restaurant Staffing - Mixed-Integer Programming/
├── code/
│   ├── workforce_roster.ipynb    # Main notebook: STEP 01-11, runs everything
│   ├── config.py                 # Paths, loaders, result folders per stage
│   ├── model.py                  # The MILP, the aggregate bound, the starting roster, the search
│   ├── roster.py                 # Break assignment, roster tables, coverage, KPIs, compliance check
│   ├── experiments.py            # Baseline, service trade-off, policy cost, contract mix, opening hours, absences
│   ├── plotting.py               # Charts (shared portfolio chart style)
│   └── report_builder.py         # Executive PowerPoint
├── data/
│   ├── assumptions.csv           # Every parameter with low/high values and source
│   ├── shifts.csv                # Shift times, break windows, overtime options per scenario
│   ├── demand_profile.csv        # Weekday customers per hour, 00:00-23:00
│   ├── constraints.csv           # Every hard and soft rule with its equation and source
│   └── model_formulation.md      # The full mathematical model
├── result/
│   ├── 01_baseline_roster/       # Roster (person x day), shift list, solution set, coverage, KPIs, compliance
│   ├── 02_policy_cost/
│   ├── 03_contract_mix/
│   ├── 04_opening_hours/         # Includes the closed-at-night roster
│   ├── 05_absence/
│   └── slides/                   # Executive_Staffing_Report_<date>.pptx
├── requirements.txt
└── README.md
```

The roster comes in three forms in `result/01_baseline_roster/`:
- `roster_january_2027.csv`: one row per person, one column per day, cells like `A12`, `A12+2`, `2+B20` or `-`
- `roster_shifts_january_2027.csv`: one row per shift worked, with start, end, break, overtime and pay
- `solution_set_january_2027.csv`: every decision variable equal to 1, e.g. `x_FT01_20270104_A12`

## How to run
```
pip install -r requirements.txt
```
Open `code/workforce_roster.ipynb` and run it top to bottom. A full run takes about 30 minutes, because each roster is searched for 2-6 minutes. Set `QUICK = True` in STEP 01 for a 5-minute run with shorter searches. To test another store, edit the CSV files in `data/`. The deck uses the shared template in [Executive_Report_Template](../../Executive_Report_Template/).

## Sources
Labor law (Indonesia)
- [S1] UU 6/2023 (Cipta Kerja), Art. 77 amending UU 13/2003, working time: [Wikisource, p. 558](https://id.wikisource.org/wiki/Halaman:Undang-Undang_Republik_Indonesia_Nomor_6_Tahun_2023.pdf/558); [Bisnis.com explainer on the weekly rest days](https://kabar24.bisnis.com/read/20230102/15/1614113/membedah-redaksional-njlimet-perppu-cipta-kerja-soal-libur-karyawan-tetap-2-hari-seminggu-kok)
- [S2] PP 35/2021, working time and overtime limits (4 h a day, 18 h a week): [Hukumonline](https://www.hukumonline.com/klinik/a/batas-waktu-kerja-lembur-cl4293/); [WageIndicator](https://wageindicator.org/id-id/bekerja-di-indonesia/hukum-tenaga-kerja/jam-kerja/waktu-kerja-lembur); [full text](https://pasal.id/peraturan/pp/pp-35-2021)
- [S3] PP 35/2021 Art. 31, overtime pay (1/173 of the monthly wage, 1.5x then 2x): [Bisnis.com](https://ekonomi.bisnis.com/read/20260201/12/1949069/catat-begini-aturan-lembur-dan-cara-hitung-upah-lembur)
- [S4] PP 35/2021 Art. 10, daily workers fewer than 21 days a month: [Hukumonline](https://www.hukumonline.com/klinik/a/bedanya-pekerja-harian-lepas-dan-pekerja-bulanan-cl4436/)
- [S5] PP 36/2021, daily wage = monthly wage / 21 (6-day week: / 25): [Hukumonline](https://www.hukumonline.com/klinik/a/begini-cara-menghitung-upah-pekerja-harian-lt531ffe7aec517/); [full text](https://peraturan.go.id/files3/pp-no-36-tahun-2021_asli.pdf)
- [S6] UU 13/2003 Art. 76, night work duties of the employer: [Wikisource, p. 18](https://id.wikisource.org/wiki/Halaman:UU_13_2003.pdf/18); [Indonesiabaik.id](https://indonesiabaik.id/motion_grafis/mau-pekerjakan-wanita-di-malam-hari-syarat-ini-harus-dipenuhi)
- [S7] UU 13/2003 Art. 79 (as amended), rest breaks: [Hukumonline](https://www.hukumonline.com/klinik/a/begini-aturan-jam-istirahat-kerja-lt50f816c60eee1/); [Wikisource, p. 19](https://id.wikisource.org/wiki/Halaman:UU_13_2003.pdf/19)
- [S9] UMP DKI Jakarta 2026, Rp5,729,876: [Bisnis.com](https://ekonomi.bisnis.com/read/20251224/12/1939424/sah-ump-dki-jakarta-2026-naik-617-tembus-rp572-juta)

Demand and operations
- [S8] Late-night QSR trade: [Restaurant Business](https://www.restaurantbusinessonline.com/financing/chains-find-some-success-late-night); [YipitData](https://www.yipitdata.com/resources/blog/whos-winning-in-late-night); [Restaurant Dive](https://www.restaurantdive.com/news/late-night-traffic-rising-fast-food-chains/691853/)
- [S10] Placer.ai, out-of-home dining in 2025 (visits by day of week): [report](https://www.placer.ai/anchor/reports/out-of-home-dining-in-2025-performance-consumer-trends)
- [S11] Axios, restaurant visits on weekends vs weekdays: [article](https://www.axios.com/2024/05/14/restaurants-eating-out-rates-weekend-weekday)
- [S12] Nation's Restaurant News, employee absence management: [article](https://nrn.com/restaurant-labor/best-practices-on-employee-absence-management)
- [S13] Florida International University, hotel absenteeism study: [PDF](https://digitalcommons.fiu.edu/record/18433/files/V8n290e.pdf)
- [S14] 7shifts, restaurant labor cost percentage: [article](https://www.7shifts.com/blog/restaurant-labor-cost-percentage-2026-data-usa/) (scheduling-software vendor)
- [S15] DoorDash, restaurant labor cost percentage: [article](https://merchants.doordash.com/en-us/blog/restaurant-labor-cost-percentage) (delivery-platform vendor)
- [S16] 7shifts, sales per labor hour: [article](https://www.7shifts.com/blog/restaurant-sales-per-labor-hour-splh/) (vendor)
- [S17] PT Fast Food Indonesia (KFC Indonesia) revenue and store count, 2023-2024: [Detik](https://finance.detik.com/bursa-dan-valas/d-7882743/rugi-kfc-membengkak-jadi-rp-796-miliar); [Bisnis.com](https://market.bisnis.com/read/20250423/192/1871408/kfc-fast-kurangi-2883-karyawan-sepanjang-2024-rugi-membengkak). 2024 (Rp4.87T, 715 stores, about Rp18.7M a store a day) was hit by a consumer boycott, so 2023 is used. The average includes mall stores with shorter hours and delivery sales.

On the evidence: [S14]-[S16] come from vendors that sell to restaurants. They are used only as rough benchmarks, not as inputs to the model. The weekend multiplier is set between two sources that describe different restaurant segments [S10][S11]; its plausible range (1.0-1.4) is recorded in assumptions.csv but not swept in this run. The absence rate rests on one chain's figure and a hotel study, so it is treated as uncertain.
