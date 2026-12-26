# Headcount Attrition: Survival Analysis

**Skills:** Survival analysis (Cox Proportional Hazards, Kaplan-Meier), applied statistics (log-rank test, proportional-hazards check), executive reporting.

## Problem
HR wants to answer two questions with one model:
1. Who is likely to resign next? Rank current employees by their chance of resigning in the next 12 months.
2. Why? Find which factors drive that risk, and by how much.

## Key results
- **Concordance index 0.84 on held-out employees** (0.837 test vs 0.840 train): for 84% of comparable employee pairs, the model correctly predicts who leaves first. Train and test agree, so there is no sign of overfitting.
- **Overtime is the strongest driver.** Employees working overtime resign at **2.2× the rate** of those who don't (95% CI 1.8–2.7, p < 0.001). The Kaplan-Meier curves confirm the gap without any model (log-rank p = 1.6e-19).
- 9 of 11 covariates are statistically significant (p < 0.05). Being single raises the rate by 47%; each previous employer adds 9%. Each step up in job level lowers it by 25%; each step up in job satisfaction by 13%.
- **The average active employee has a 2.3% chance of resigning in the next 12 months**, about 26 resignations in total. The 15 highest-risk employees are at 10–21%. 9 of those 15 work overtime, against 23% of all active employees.

![Hazard ratios](result/figures/hazard_ratio_barplot.png)

## Method
- **Cox Proportional Hazards** answers both questions at once [S2]. Hazard ratios explain *why*, and the predicted survival curve gives each employee a probability for *who*.
- **Survival format.** Tenure (`YearsAtCompany`) is the clock. Resigning is the event; still employed is right-censored, so current employees count as "stayed at least this long" instead of being dropped.
- **Covariates.** 11 hand-picked covariates with a plausible causal story on attrition, not every column. `YearsSinceLastPromotion` is deliberately left out. It can never exceed tenure (correlation 0.62 with the clock), so it mostly re-encodes "has already stayed long". It also failed the proportional-hazards test (p = 0.0007). Dropping it costs about 0.01 concordance and leaves the overtime effect unchanged.
- **Validation.** Fit on 80% of employees, scored on the other 20% with Harrell's concordance index [S5]. Then refit on all 1,470 employees for scoring. A small ridge penalty (`penalizer = 0.1`) keeps the fit stable with correlated covariates.
- **Assumption check.** The Schoenfeld-residual test checks, per covariate, that its effect stays constant over tenure [S4]. Each covariate is tested on two time scales and keeps the smaller p-value. All 11 pass after a Bonferroni correction for 11 tests (threshold 0.005). Age is borderline (p = 0.04).
- **Probability of resigning in the next 12 months** is conditional on the tenure already served: 1 − S(t + 1) / S(t) [S6]. Without conditioning, 1 − S(1) would be the chance of leaving in the first year after hiring, which is the wrong question for someone 10 years in.
- **Kaplan-Meier retention curves** and a log-rank test, overtime vs no overtime: the same finding without the Cox model's assumptions [S3].
- 5-slide executive PowerPoint: summary, drivers, retention curves, who is at risk, recommendations.

## Metrics
| Metric | Definition | Result |
|---|---|---|
| Concordance index (test) | Share of comparable employee pairs ranked in the right order of leaving; 0.5 = random, 1.0 = perfect | 0.837 |
| Hazard ratio | How many times faster a group resigns at any tenure (1.0 = no effect) | Overtime 2.19 |
| P(leave in next 12 months) | Conditional on tenure served so far | Mean 2.3%, top employee 21% |
| Proportional-hazards p-value | Schoenfeld test per covariate; below 0.005 (Bonferroni) = assumption fails | Lowest: Age 0.04 |

## Limitations
- **The dataset is fictional.** It was created by IBM data scientists to demonstrate HR analytics, not taken from a real company [S1]. The method transfers to real HR data, but the hazard ratios describe this dataset only.
- **One snapshot, no history.** Every covariate (income, job level, satisfaction, overtime) is measured once, not over time. For leavers it is unclear whether it was measured before they left. So overtime *coincides* with faster resignation, but this data cannot show that overtime *causes* it.
- **The 16.1% attrition rate is cumulative**, the share of everyone in the file who ever left. It is not an annual turnover rate and cannot be compared with yearly benchmarks.
- **Long tenures are not scored.** Only 9 of the 237 leavers had served 20+ years, so the baseline hazard there rests on a handful of events. 84 employees whose tenure has fewer than 100 colleagues still at risk (tenure above 19 years) get a risk score but no 12-month probability.
- **Tenure is in whole years.** The 44 employees with tenure 0 are set to 0.5 years. Many resignations cluster at year 10 in this data (18 of 237), so employees at 9 years rank high in the 12-month list (5 of the top 15).
- **Job level and monthly income move together** (correlation 0.95). Each hazard ratio is the effect *holding the other fixed*, so read them as a pair, not separately.
- **p-values are approximate.** The ridge penalty shrinks the coefficients slightly, and lifelines reports p-values as if it did not.

## Project structure
```
code/
  hr_attrition_analysis.ipynb  <- the analysis, step by step
  preprocessing.py             <- data loading and survival-format preparation
  cox_model.py                 <- fitting, validation, assumption checks, plots, risk ranking
  report_builder.py            <- executive PowerPoint report
data/
  IBM-HR-Employee-Attrition.csv  <- 1,470 employees, 35 columns [S1]
result/
  figures/                     <- hazard ratios, retention curves, risk distribution
  slides/                      <- Executive_Attrition_Report_<date>.pptx
```

## How to run
```
pip install -r requirements.txt
```
Open `code/hr_attrition_analysis.ipynb` and run it top to bottom (about 10 seconds).

## Sources
Data
- [S1] IBM HR Analytics Employee Attrition & Performance, a fictional dataset created by IBM data scientists: [Kaggle](https://www.kaggle.com/datasets/pavansubhasht/ibm-hr-analytics-attrition-dataset); [IEEE DataPort description](https://ieee-dataport.org/documents/ibm-hr-analytics-employee-attrition-performance)

Methods
- [S2] Cox, D. R. (1972). Regression models and life-tables. *Journal of the Royal Statistical Society, Series B*, 34(2), 187–220. [JSTOR](https://www.jstor.org/stable/2985181)
- [S3] Kaplan, E. L., & Meier, P. (1958). Nonparametric estimation from incomplete observations. *Journal of the American Statistical Association*, 53(282), 457–481. [JSTOR](https://www.jstor.org/stable/2281868)
- [S4] Grambsch, P. M., & Therneau, T. M. (1994). Proportional hazards tests and diagnostics based on weighted residuals. *Biometrika*, 81(3), 515–526. [JSTOR](https://www.jstor.org/stable/2337123)
- [S5] Harrell, F. E., Califf, R. M., Pryor, D. B., Lee, K. L., & Rosati, R. A. (1982). Evaluating the yield of medical tests. *JAMA*, 247(18), 2543–2546. [DOI](https://doi.org/10.1001/jama.1982.03320430047030)
- [S6] Davidson-Pilon, C. (2019). lifelines: survival analysis in Python. *Journal of Open Source Software*, 4(40), 1317. [DOI](https://doi.org/10.21105/joss.01317); predicting for censored subjects (`conditional_after`): [lifelines docs](https://lifelines.readthedocs.io/en/latest/Survival%20Regression.html)
