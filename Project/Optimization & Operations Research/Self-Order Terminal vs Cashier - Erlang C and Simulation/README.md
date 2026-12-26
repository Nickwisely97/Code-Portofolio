# Self-Order Terminal vs Cashier: Erlang C and Simulation

**Skills:** Queueing theory (Erlang C, M/M/c with a variability correction), discrete-event simulation, staffing optimization, sensitivity and break-even analysis, executive reporting.

## Problem
A quick-service restaurant is deciding whether to replace a counter lane with self-order kiosks. The case for kiosks is well known: lower labor cost and bigger baskets. The worry is less often modelled:

- Ordering may get slower. Customers scroll through the menu and cannot ask a cashier "what do you recommend?", so undecided and first-time customers take longer at a screen than at a counter.
- Bigger baskets mean more items per order, so the kitchen has more to cook and may need more stations.
- Longer queues make some customers walk away.

The business question: **do kiosks make the store better off, or do they end up costing more through queues and kitchen capacity?**

The project answers it as a business analyst would. It uses Erlang C to size every stage of the store, a simulation to check that the plan keeps the service promise, and a sensitivity analysis to find which assumption the decision really depends on.

## Key results
Base case: a 630-customer day with a 12:00 peak of 90 customers per hour. Three setups are compared:

| | A: cashier only | B: 2 kiosks + cashiers | C: 4 kiosks + cashiers |
|---|---|---|---|
| Kitchen ceiling, 3 stations | ~111 orders/hr | ~108 orders/hr | ~108 orders/hr |
| Crew-hours per day (Erlang C plan) | 66 | 59 | 59 |
| Customers fed within 10 min (simulated) | 100% | 99.9% | 99.9% |
| Average check | Rp60,200 | Rp64,900 | Rp64,900 |
| Daily contribution vs A | baseline | **+Rp2.0M** | +Rp1.8M |
| Break-even basket uplift | n/a | **-0.4%** | +0.8% |
| Payback at +15% uplift | n/a | ~1.3 months | ~2.8 months |

- The kitchen, not the counter, is the bottleneck in every setup. Kiosk orders carry more items, which lowers the kitchen ceiling from about 111 to 108 orders per hour.
- With an hour-by-hour Erlang C staffing plan, all three setups keep the 10-minute promise. Kiosks save crew at the counter (one lane fewer for most of the day), and the kitchen plan is the same in all three.
- Basket uplift decides the case. Across its tested range (-5% to +30%) it swings B's daily advantage by about Rp4.5M, and at -5% the kiosks lose money. Every other assumption only moves the size of the advantage.
- The slow-kiosk worry is real but small. Across the whole tested range of kiosk ordering time for undecided customers (90-210 s), B's advantage moves by about Rp0.4M a day, through customers who walk away at the peak. Four kiosks absorb it entirely.
- Two kiosks are the right number today. Four start to pay once demand is about 20% higher, and pull clearly ahead at +40-60%, when two kiosks can no longer keep up.
- Classic Erlang C is cautious: it over-predicts waiting because real service times vary less than it assumes. With a variability correction it matches the simulation closely, and the resulting plan saves 3-4 crew-hours a day.

**Recommendation:** pilot B (two kiosks plus a cashier for cash payers and undecided customers) in one store, staff the kitchen with the hourly Erlang C plan, and measure items per order by channel before rolling out further.

![Break-even map](result/04_sensitivity/break_even_B_kiosk_time_undecided_x_kiosk_item_uplift.png)

## Kiosk vs cashier: what the evidence says

| | Self-order kiosk | Human cashier |
|---|---|---|
| Speed | Vendors report faster orders (~90 s vs 2.5-3 min at the counter) [S4], and several kiosks serve in parallel | Faster for undecided customers: a cashier can recommend and steer the order |
| Basket size | Field data from 20 restaurants: +14-16% spend [S1]; vendors claim 15-30% [S5][S6] | A trained cashier can upsell too; one study found lower sales at kiosks than at the counter [S2] |
| Labor | Fewer counter lanes needed | One person per open lane |
| Customer experience | Time to browse without a cashier waiting, but a line forming behind the user adds pressure and smaller orders [S3] | Human contact and help; preferred by older and first-time customers [S8][S9][S10] |
| Inclusion | Digital exclusion of older adults is well documented [S8][S9][S10] | Accessible to everyone, including cash payers |
| Cost | $2-7k hardware plus $50-300 per month software per kiosk [S11] | Wage at UMP DKI Jakarta 2026 plus on-costs [S12] |
| Queue risk | Slow users block a screen; queues make customers leave [S7] | Queue length depends on lanes open |

Two findings pull in opposite directions on the number this case depends on: the Uni Hamburg field data [S1] found kiosks lift spend, while the UNT thesis [S2] found lower kiosk sales. Most of the larger uplift figures come from kiosk vendors [S4][S5][S6] and should be read as upper bounds. That disagreement is why the recommendation is a pilot that measures the basket.

## Metrics
| Metric | Why it matters |
|---|---|
| Service level per stage: share of customers who wait less than 120 s to order (target 80%) and to start cooking (target 90%) | Standard Erlang C measure; used to size counter lanes and kitchen stations each hour |
| End-to-end promise: share of customers fed within 10 minutes (target 95%) | What the customer actually experiences; checked by simulation |
| Utilization per stage | Shows the bottleneck and how close it runs to saturation |
| Capacity ceiling (orders per hour) | The demand level at which a stage can no longer keep up |
| Walk-away share | The revenue cost of queues |
| Crew-hours per day, cost per order | The labor side of the case |
| Average check, gross profit | The revenue side of the case |
| Daily contribution vs cashier-only | The decision metric: gross profit minus crew cost minus kiosk cost |
| Break-even uplift, payback months | How much has to go right for kiosks to pay |

## Assumptions
Every number lives in [data/assumptions.csv](data/assumptions.csv), with its low and high values and its source. The main ones:

| Assumption | Base | Tested range | Source |
|---|---|---|---|
| Undecided customers (need help choosing) | 35% | 15-60% | Assumption; the core hypothesis |
| Customers paying cash (must use the counter) | 25% | 10-50% | Assumption; needs store data |
| Non-cash customers who choose the kiosk | 70% | 40-90% | ~40% early in a rollout [S6]; higher assumed for a mature rollout |
| Counter order time, decided / undecided | 45 s / 90 s | ±30% | Assumption; vendor figure of 2.5-3 min includes queuing [S4] |
| Kiosk order time, decided | 55 s | 33-77 s | Assumption; vendor figure ~90 s [S4] |
| Kiosk order time, undecided | 150 s | 90-210 s | Assumption; older and first-time users find kiosks slow [S8][S9][S10] |
| Kitchen time per order | 55 s + 15 s per item | 12-20 s per item | Assumption; needs store data |
| Kiosk basket uplift (extra items per kiosk order) | +15% | -5% to +30% | +14-16% [S1]; 15-30% vendors [S5][S6]; lower sales [S2] |
| Price per item, gross margin | Rp21,500, 65% | Rp16-28.5k, 55-70% | Assumption |
| Monthly wage | Rp5,729,876 × 1.30 on-costs | up to +15% | UMP DKI Jakarta 2026 [S12] |
| Kiosk hardware / software | $2,500 / $150 per month | $2-7k / $50-300 | Vendor price guides [S11] |
| Walk-away threshold | 5 min expected wait | 3-10 min | Assumption; 57% leave when 5 people are in line [S7] |
| Service targets | 80% order in 2 min, 90% start cooking in 2 min, 95% fed in 10 min | fixed | Business targets |

Demand follows a 16-hour profile in [data/demand_profile.csv](data/demand_profile.csv) (630 customers a day, peaks at 12:00 and 18:00). Order size is 1-5 items with a mean of 2.8 before any kiosk uplift.

## Method
The store is a two-stage queue: customers order (at a counter lane or a kiosk), then the order joins one kitchen queue.

1. Channel split. Cash payers go to the counter. Non-cash customers choose the kiosk with probability "adoption", and the rest go to the counter. Each stream is Poisson, so each ordering channel is its own M/M/c queue.
2. Erlang C per stage. Erlang C gives the service level, mean wait and utilization for each stage. A variability correction (Allen-Cunneen style, waits scaled by (1+CV²)/2) accounts for service times that vary less than the exponential distribution assumes.
3. Hourly staffing plan. For each hour, the smallest number of counter lanes and kitchen stations that meets the targets. A lane is added beyond that minimum when the gross profit it saves from walk-aways is worth more than its hourly labor cost.
4. Simulation check. A discrete-event simulation runs 30 days per setup with Gamma-distributed service times, a crew that changes every hour, and customers who walk away from long queues. All setups see the same customers (common random numbers), so the differences between setups are not noise.
5. Money. Daily contribution = gross profit - crew cost - kiosk cost (depreciation and software). Payback = kiosk capex / monthly cash gain vs cashier-only.
6. Sensitivity. A tornado chart moves one assumption at a time to its low and high value. A two-dimensional break-even map covers kiosk ordering time × basket uplift. A bisection finds the break-even uplift. A demand sweep runs from 0.6× to 1.6× today's demand.

The output is a 19-slide executive PowerPoint written for a reader who may open it cold. Every slide title is the question it answers, with the answer in one line under it. After the one-slide answer and a contents page, it has four sections (the question, operations, the money, recommendation) and an appendix on the method, each opened by a divider slide.

## Experiment design for the pilot
The model shows which number to measure. The pilot is designed to measure it.

- Design: two-store difference-in-differences. One store gets setup B and a comparable store stays on A, for 4 weeks of baseline and 6-8 weeks after installation. A switchback design (kiosks on or off by day) is the alternative if only one store is available.
- Primary metric: items per order and average check, by channel.
- Secondary metrics: ordering time by channel and by first-time vs returning customers, kiosk adoption, cash share, kitchen time per order at the peak, walk-aways (customers who enter and leave without ordering), and the 10-minute promise.
- Guardrail: the 10-minute promise must stay at or above 95% in every peak hour.
- Decision rule: roll out B if the measured uplift is above the break-even (about 0%) with a confidence interval that excludes it. Revisit four kiosks when demand is about 20% above today.
- Novelty effect: compare the first two weeks with the rest, and do not decide on the first weeks alone.

## Limitations
- Demand, order times and kitchen times are assumptions, not store data. The pilot replaces them.
- Undecided customers are assumed to be spread evenly across channels. In practice they may prefer the counter, which would make kiosks look faster.
- The kitchen is modelled as identical parallel stations with no batching or menu mix.
- Every item has the same price and margin, and walk-aways are the only cost of waiting (no loss of future visits).
- Erlang C assumes each hour is in steady state. The simulation carries queues over from one hour to the next and shows this matters little here.

## Project structure
```
Self-Order Terminal vs Cashier - Erlang C and Simulation/
├── code/
│   ├── sot_analysis.ipynb        # Main notebook: STEP 01-11, runs everything
│   ├── config.py                 # Paths, loaders, result folders per stage
│   ├── erlang.py                 # Erlang B/C, service level, minimum servers
│   ├── store_model.py            # Channel split, hourly staffing plan, daily P&L
│   ├── simulation.py             # Discrete-event simulation with walk-aways
│   ├── experiments.py            # Capacity sweep, validation, sensitivity, finance
│   ├── plotting.py               # Charts (shared portfolio chart style)
│   └── report_builder.py         # Executive PowerPoint
├── data/
│   ├── assumptions.csv           # Every parameter with low/high values and source
│   ├── configurations.csv        # Setups A, B, C
│   ├── demand_profile.csv        # Customers per hour, 07:00-22:00
│   └── order_size_distribution.csv
├── result/
│   ├── 01_erlang_capacity/       # Service level vs demand, capacity ceilings
│   ├── 02_erlang_vs_simulation/  # Erlang C, corrected Erlang C and simulation
│   ├── 03_operating_day/         # Hourly plan, simulation check, daily P&L
│   ├── 04_sensitivity/           # Tornado, break-even maps, demand growth
│   ├── 05_financial/             # Monthly P&L, payback by uplift
│   └── slides/                   # Executive_Kiosk_vs_Cashier_Report_<date>.pptx
├── requirements.txt
└── README.md
```

## How to run
```
pip install -r requirements.txt
```
Open `code/sot_analysis.ipynb` and run it top to bottom (about 20 seconds). To test another store, edit the CSV files in `data/`. The deck uses the shared template in [Executive_Report_Template](../../Executive_Report_Template/).

## Sources
- [S1] University of Hamburg (2023). Self-order kiosks increase spending: field data from 20 restaurants, +14-16%. https://www.uni-hamburg.de/en/newsroom/forschung/2023/0816-fv-24-bwl-marketing.html
- [S2] Torres (2019). Master's thesis on self-service kiosks in quick-service restaurants, University of North Texas. Found faster service but lower sales at kiosks. https://digital.library.unt.edu/ark:/67531/metadc1505242/
- [S3] Temple University study via Phys.org (2024). When a line forms behind them, kiosk users feel pressure and order less. https://phys.org/news/2024-04-food-kiosk-youre.html
- [S4] Petpooja (vendor). Self-service kiosk vs counter billing in QSRs: ~90 s per kiosk order vs 2.5-3 min at the counter. https://blog.petpooja.com/industry-business-guides/self-service-kiosk-vs-counter-billing-qsr/
- [S5] QSR Magazine, Tillster study (vendor). Kiosk demand on the rise; 15-30% higher order values. https://www.qsrmagazine.com/uncategorized/study-kiosk-demand-rise-quick-service/
- [S6] U.S. Chamber of Commerce. PDQ case: about 40% of orders on kiosks, about 25% higher average ticket. https://www.uschamber.com/co/good-company/the-leap/self-ordering-kiosk-sales
- [S7] Kiosk Marketplace, Tillster survey (vendor). A line of five people makes 57% of guests leave. https://www.kioskmarketplace.com/blogs/consumer-demand-for-restaurant-kiosks-is-on-the-rise
- [S8] MDPI Behavioral Sciences (2023). Older adults' acceptance of self-service kiosks in Malaysia. https://www.mdpi.com/2076-328X/13/4/284
- [S9] Frontiers in Public Health (2025). Kiosks and digital exclusion of older adults in Korea. https://public-pages-files-2025.frontiersin.org/journals/public-health/articles/10.3389/fpubh.2025.1660819/pdf
- [S10] The Nation Thailand. "Feeling dumb in a smart restaurant": older customers and ordering screens. https://www.nationthailand.com/life/30364218
- [S11] Kiosk cost guides (vendors): Chowbus https://www.chowbus.com/blog/restaurant-kiosk-cost, Otter https://lp.tryotter.com/blog/restaurant-tips/restaurant-kiosk-cost, Square https://squareup.com/us/en/point-of-sale/restaurants/kiosk-software
- [S12] Bisnis.com (2025). UMP DKI Jakarta 2026 set at Rp5,729,876 (+6.17%). https://ekonomi.bisnis.com/read/20251224/12/1939424/sah-ump-dki-jakarta-2026-naik-617-tembus-rp572-juta
- [S13] Wikipedia. M/M/c queue (Erlang C formula and its waiting-time distribution). https://en.wikipedia.org/wiki/M/M/c_queue
- Further reading: Restroworks, self-ordering kiosk statistics (vendor compilation, including Appetize's -40% order time). https://www.restroworks.com/blog/self-ordering-kiosk-restaurant-statistics-2025/

Sources marked "vendor" sell kiosks or kiosk software. Their figures are used only as upper bounds or ranges, never as the base case without independent support.
