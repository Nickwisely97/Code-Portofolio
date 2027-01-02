# Customer Segmentation: RFM, K-Means and Regularized Regression

**Skills:** Transaction data cleaning, RFM feature engineering, PCA, K-Means clustering with a choice of k that can be checked, out-of-time validation, walk-forward forecasting, Ridge / Lasso / Elastic Net, executive reporting.

## Problem
A UK online gift-ware retailer, many of whose customers are wholesalers, published every invoice line from December 2009 to December 2011 [S1]. The shop wants answers to three questions:
- **Which customer groups are there, and what is each worth?** Which ones should it look after, win or let go?
- **Do the groups mean anything afterwards?** A segmentation is only useful if the segments behave differently in the months that follow.
- **Who will spend next quarter?** Does a regression beat simply ranking customers by past spend? When does regularization (Ridge, Lasso) make a difference?

This project replaces three earlier, separate demos (complaint clustering, a PCA demo and a regularization demo). It puts the same techniques to work on one business question.

## Key results
Segments were built on 1 Sep 2011 from the 12 months before, on the 4,324 customers who bought in that year. They were checked against Sep-Nov 2011, which the segmentation never saw ([code/customer_segmentation_analysis.ipynb](code/customer_segmentation_analysis.ipynb)).

| Segment | Customers | Orders (median) | Spend (median) | Last purchase (median) | Bought again, next 3 months | Share of next-quarter revenue |
|---|---|---|---|---|---|---|
| **Best customers** | 881 (20%) | 8 | GBP 3,039 | 20 days ago | 85% | **67%** |
| Regulars | 1,547 (36%) | 3 | GBP 865 | 114 days ago | 52% | 20% |
| Newcomers | 391 (9%) | 1 | GBP 355 | 33 days ago | 52% | 7% |
| Lapsed | 1,505 (35%) | 1 | GBP 251 | 274 days ago | 25% | 6% |

- **One customer in five brings two thirds of next quarter's revenue.** Best customers also stay put: 79% were still best customers three months later.
- **Newcomers are won or lost in their first quarter.** Newcomers have been customers for a median of 57 days. Three months later 16% had become best customers, 29% regulars, and 34% had lapsed.
- **Lapsed customers rarely come back.** 38% dropped out of the active list altogether, and only 3% became best customers.
- **Customers form a continuum, not separate groups.** The silhouette is at most 0.37 for any k. Four segments is the most that stays stable (0.98 agreement across random starts) while keeping newcomers apart.
- **Ranking by last year's spend finds the top customers as well as any model.** Share of next-quarter revenue brought by the 20% ranked highest, for the two walk-forward tests:

| Method | Test from 1 Jun 2011 | Test from 1 Sep 2011 | Rank correlation (Sep) | RMSE, log spend (Sep) |
|---|---|---|---|---|
| Rule: last quarter's spend | 73.3% | 66.6% | 0.46 | 3.46 |
| **Rule: last 12 months' spend** | **76.9%** | **70.2%** | 0.54 | 3.47 |
| OLS | 73.5% | 67.7% | 0.55 | 2.90 |
| Ridge | 73.3% | 67.6% | 0.55 | 2.90 |
| Lasso | 73.3% | 67.5% | 0.55 | 2.90 |
| Elastic Net | 73.3% | 67.5% | 0.55 | 2.90 |

  - The regressions rank the whole list slightly better and have a much smaller log error: they predict who comes back at all.
  - For a campaign list, though, the simple rule is enough.
- **Regularization matters only with few customers.**
  - Trained on 50 customers, OLS has a log error of 4.07 against 3.03 for Ridge and 3.09 for Lasso. OLS also finds less revenue in its top 20% (59% vs 66%).
  - From about 1,000 customers the three are the same. On the full 12,823 training rows all three score 2.90.
- **Four numbers are nearly enough.** A strong Lasso keeps 4 of 21 numbers:
  - months with a purchase;
  - days since the last purchase;
  - orders;
  - 12-month spend.

  With them it finds 66.3% of revenue in the top 20%, against 67.5% with all of them. That is RFM plus regularity.

![Share of customers and of next-quarter revenue per segment](result/figures/segment_value.png)

## Method
1. **Cleaning** (`data_loader.py`). From 1,067,371 invoice lines the following are removed:
   - 34,335 exact duplicates, most of them where the two Excel sheets overlap (1-9 Dec 2010);
   - 235,151 lines without a Customer ID;
   - 3,662 non-product lines (postage, fees, manual adjustments);
   - 60 lines with a price of zero or less.

   That leaves 794,163 lines and 5,875 customers. Cancelled invoices (number starting with "C" [S1]) are kept as returns, so spend is net of returns.
2. **One row per customer on quarterly snapshots** (`features.py`). For each snapshot (1 Dec 2010, 1 Mar, 1 Jun, 1 Sep 2011), every customer who bought in the 12 months before gets:
   - recency, frequency and monetary value (RFM [S3][S4]);
   - the number of different products and the tenure (days since the very first purchase);
   - spend in each of the last 12 months;
   - return rate and country.

   Spend in the 3 months after the snapshot is the outcome. It is never used as an input.
3. **Segments on 1 Sep 2011** (`segmentation.py`). The previous study of this retailer also used RFM with K-Means [S2]. Here:
   - the five numbers are log-transformed and standardized;
   - K-Means [S6] groups them into 4 segments; k is chosen from the silhouette [S7], stability over 10 random starts (adjusted Rand index [S11]) and the size of the smallest segment;
   - PCA [S5] draws the two-axis customer map. Axis 1 (57% of the spread) is value; axis 2 (23%) is tenure;
   - segments are named from their centroids, so the names survive a new random start.
4. **Segment moves.** Every customer is assigned again on 1 Dec 2011 with the same scaling and centroids. "Not active" means no purchase in the 12 months before.
5. **Next-quarter spend** (`spend_model.py`). The target is log(1 + spend in the next 3 months), predicted from 21 numbers.
   - Two rules are the baseline: last quarter's spend and last 12 months' spend.
   - They are compared with OLS, Ridge [S8], Lasso [S9] and Elastic Net [S10]. Penalties are chosen by cross-validation (scikit-learn [S12]).
   - **Walk-forward:** each model learns only from snapshots before the test snapshot, tested on 1 Jun and 1 Sep 2011.
6. **Small-shop study.** 20 random samples each of 50, 100, 200, 500 and 1,000 training customers. OLS, Ridge and Lasso are fitted on each and scored on the 1 Sep 2011 test.
7. **Lasso scorecard.** The Lasso penalty is walked from strong to weak, recording which numbers it keeps and how accuracy grows.

## Metrics
- **Share of next-quarter revenue:** per segment, the segment's spend in Sep-Nov 2011 over all customers' spend.
- **Bought again:** at least one purchase in the 3 months after the snapshot.
- **Silhouette** [S7]: how much closer a customer is to its own segment than to the next one, from -1 to 1. Computed on a 3,000-customer sample.
- **Stability:** mean adjusted Rand index [S11] between K-Means runs with 10 different random starts (1 = identical segments).
- **Top-20% capture:** share of next-quarter revenue brought by the 20% of customers ranked highest.
- **Rank correlation:** Spearman correlation between predicted and actual next-quarter spend over all customers.
- **RMSE (log spend):** root mean squared error of log(1 + spend). MAE in GBP is in the result table.

## Limitations
- **One shop, two years.** A UK gift-ware retailer with many wholesalers, 2009-2011. The segments describe its customers, not online retail in general.
- **The test quarter is the run-up to Christmas,** the shop's busiest season. A spring quarter could rank the methods differently. The June test, a quieter quarter, gives the same order.
- **Revenue, not profit.** The data have no costs or margins, so "best" means highest spend.
- **22% of lines have no Customer ID** and are left out. Whoever made those purchases is invisible here.
- **No campaign was tested.** The actions per segment in the deck follow from the numbers, not from an experiment.
- **The segments are a convenient cut of a continuum.** A customer near a border can change segment without changing behaviour much.

## Project structure
```
Customer Segmentation - RFM, K-Means and Regularized Regression/
├── code/
│   ├── customer_segmentation_analysis.ipynb   # the analysis, step by step
│   ├── data_loader.py      # download, load and clean the invoice lines
│   ├── features.py         # one row per customer on each snapshot
│   ├── segmentation.py     # choice of k, K-Means, PCA map, naming, moves
│   ├── spend_model.py      # rules vs regressions, small-shop study, Lasso path
│   ├── pipeline.py         # runs everything and saves the result tables
│   ├── plotting.py         # charts
│   └── report_builder.py   # executive PowerPoint deck
├── data/
│   └── online_retail_II_raw.parquet   # all 1,067,371 raw lines (7 MB)
├── result/
│   ├── *.csv               # result tables
│   ├── figures/            # charts
│   └── slides/             # executive deck
├── requirements.txt
└── README.md
```

## How to run
```bash
pip install -r requirements.txt
cd code
jupyter notebook customer_segmentation_analysis.ipynb
```
- By default the notebook loads the saved result tables (`RUN_ANALYSIS = False`).
- Set `RUN_ANALYSIS = True` to rerun everything from the raw data (about a minute).
- If `data/online_retail_II_raw.parquet` is missing, it is rebuilt from the UCI download (about 5 minutes).
- The deck is built from shared code: it imports the design system from `Project/Executive_Report_Template`.

## Sources
- **[S1]** Chen, D. (2012). *Online Retail II* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D. CC BY 4.0. The source for: the retailer description, the date range, the meaning of invoice numbers starting with "C", and the columns.
- **[S2]** Chen, D., Sain, S. L., & Guo, K. (2012). Data mining for the online retail industry: A case study of RFM model-based customer segmentation using data mining. *Journal of Database Marketing & Customer Strategy Management*, 19(3), 197-208. https://doi.org/10.1057/dbm.2012.17. It comes from the dataset's donor and uses RFM with K-Means on the earlier, one-year version of this shop's data.
- **[S3]** Wei, J.-T., Lin, S.-Y., & Wu, H.-H. (2010). A review of the application of RFM model. *African Journal of Business Management*, 4(19), 4199-4206. The source for RFM as the standard description of customer value in direct marketing.
- **[S4]** Fader, P. S., Hardie, B. G. S., & Lee, K. L. (2005). RFM and CLV: Using iso-value curves for customer base analysis. *Journal of Marketing Research*, 42(4), 415-430. https://doi.org/10.1509/jmkr.2005.42.4.415. The source for recency and frequency as predictors of future purchasing.
- **[S5]** Jolliffe, I. T., & Cadima, J. (2016). Principal component analysis: a review and recent developments. *Philosophical Transactions of the Royal Society A*, 374(2065), 20150202. https://doi.org/10.1098/rsta.2015.0202
- **[S6]** Lloyd, S. P. (1982). Least squares quantization in PCM. *IEEE Transactions on Information Theory*, 28(2), 129-137. https://doi.org/10.1109/TIT.1982.1056489. The source for the K-Means algorithm.
- **[S7]** Rousseeuw, P. J. (1987). Silhouettes: A graphical aid to the interpretation and validation of cluster analysis. *Journal of Computational and Applied Mathematics*, 20, 53-65. https://doi.org/10.1016/0377-0427(87)90125-7
- **[S8]** Hoerl, A. E., & Kennard, R. W. (1970). Ridge regression: Biased estimation for nonorthogonal problems. *Technometrics*, 12(1), 55-67. https://doi.org/10.1080/00401706.1970.10488634
- **[S9]** Tibshirani, R. (1996). Regression shrinkage and selection via the lasso. *Journal of the Royal Statistical Society: Series B*, 58(1), 267-288. https://doi.org/10.1111/j.2517-6161.1996.tb02080.x
- **[S10]** Zou, H., & Hastie, T. (2005). Regularization and variable selection via the elastic net. *Journal of the Royal Statistical Society: Series B*, 67(2), 301-320. https://doi.org/10.1111/j.1467-9868.2005.00503.x
- **[S11]** Hubert, L., & Arabie, P. (1985). Comparing partitions. *Journal of Classification*, 2(1), 193-218. https://doi.org/10.1007/BF01908075. The source for the adjusted Rand index.
- **[S12]** Pedregosa, F., et al. (2011). Scikit-learn: Machine learning in Python. *Journal of Machine Learning Research*, 12, 2825-2830.
