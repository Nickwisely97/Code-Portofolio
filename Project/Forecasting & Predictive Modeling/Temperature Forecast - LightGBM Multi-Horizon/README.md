# Temperature Forecast: LightGBM Multi-Horizon

**Skills:** Time-series forecasting, LightGBM, climatology and anomaly modeling, walk-forward backtesting against baselines, API data pipelines, data-quality checks, executive reporting.

## Problem
A planner who books cooling capacity, stocks cold drinks or schedules outdoor work wants the temperature for every hour of the next two weeks in five Indonesian cities (Jakarta, Surabaya, Bandung, Medan, Semarang).

The real question is not "how small is the error" but: **how far ahead does a machine-learning model beat the rules a planner gets for free, and by how much?** The free rules are:
- **Persistence:** tomorrow looks like today.
- **Climatology:** a normal day for this date and hour.
- **Climatology + 7-day anomaly:** a normal day, shifted by this week's warm or cool spell.

## Key results
Walk-forward backtest over 12 months (Dec 2025 – Dec 2026), 6 folds, 384 forecasts × 336 hours = 129,024 scored hours per city ([result/summary_metrics.csv](result/summary_metrics.csv)):

| City | Model MAE (°C) | Best simple rule | Persistence | Model vs best rule | Model vs persistence |
|---|---|---|---|---|---|
| Jakarta | **0.58** | 0.60 | 0.74 | −5% | −22% |
| Surabaya | **0.65** | 0.69 | 0.82 | −6% | −21% |
| Bandung | **0.69** | 0.75 | 0.89 | −8% | −22% |
| Medan | **0.67** | 0.69 | 0.87 | −4% | −23% |
| Semarang | **0.64** | 0.71 | 0.84 | −10% | −24% |

"Best simple rule" is climatology + 7-day anomaly; for Medan, plain climatology is equally good (0.69).

- **The model has the lowest error in all 70 city × day combinations** (5 cities × 14 days ahead).
- **The error barely grows after day 3:** 0.58 °C on day 1, 0.66 °C on day 14 (average of the 5 cities). Without a weather-model input, what stays predictable beyond a few days is the season and the current warm or cool spell. The model learns a sharper version of that rule.
- **The gain over the best simple rule is real but small, and not guaranteed.** Refitted before each 2-month fold, the model beats the best rule in 26 of 30 city-folds. Jakarta and Medan each lose 2 folds, by up to 7%.
- **The misses cluster in the El Niño months.** El Niño began in June 2026 [S11][S12]. Before it, the monthly bias averages about zero. In the El Niño months the forecast runs +0.16 °C too low on average, growing from +0.14 °C in August to +0.56 °C in December ([result/error_by_month.csv](result/error_by_month.csv)). Rain fell to 20–40% of normal from June to September. The months after ran hotter than normal, and the model, with no El Niño input, caught the long warm season late. The model was not changed for this; the context is reported so the error can be read correctly.
- **The data source mattered more than the model.** Open-Meteo's default source drifted +0.7 °C away from ERA5-Land after 2024 (1.7 °C at its worst, July 2026). An earlier version of this project read that drift as a heat wave, and its model lost to persistence in 4 of 5 cities.

![MAE by day ahead, model vs simple rules](result/figures/mae_by_horizon.png)

![Monthly bias and rain, El Niño months shaded](result/figures/error_by_month.png)

**Recommendation:**
- **Days 4–14:** use the model. It is 6% better than climatology + anomaly and 24% better than persistence on those days.
- **Days 1–3:** compare with BMKG's forecast, which runs a full weather model.
- **Close the data gap:** ERA5-Land arrives 5 days late, so today's 14-day forecast reaches only about 9 days into the real future. Hourly station observations would close that gap.

## Data
| Source | What | Used for |
|---|---|---|
| Open-Meteo Historical API, **ERA5-Land** [S1][S2] | Hourly temperature and humidity since 2019, 0.1° grid (about 10 km) | Training and scoring ("truth") |
| Open-Meteo Historical API, **ERA5** [S1][S3] | Hourly wind, rain and cloud cover (ERA5-Land has none on Open-Meteo) | Model inputs |
| **BMKG** public forecast API [S4] | BMKG's 3-day forecast for one kelurahan per city, every 3 hours | Live benchmark only; each fetch is saved as a snapshot |

**Why ERA5-Land is requested by name.** Open-Meteo's default (`best_match`) combines several datasets [S1][S5]. For Jakarta it ran 0.2 °C warmer than ERA5-Land in 2019–2024 and 0.9 °C warmer in 2025–2026. A single reanalysis keeps the series consistent. Its price is a delay of about 5 days [S1].

![Data source check, Jakarta](result/figures/source_check.png)

## Method
- **Climatology + anomaly.** For each hour of the day, the normal temperature is fitted as a smooth seasonal curve (2 harmonics of the day of year), only on data before the forecast date. The model predicts the anomaly (actual − normal), so a warm spell looks the same in any season. A tree model cannot extrapolate. It predicted the old level when it was trained on raw temperatures.
- **Direct multi-horizon LightGBM** [S6][S7]. One model per city predicts every hour from 1 to 336 hours ahead, with "hours ahead" as a feature. Errors do not compound hour by hour as in a recursive model.
- **Features, all known at the forecast hour:**
  - the anomaly now, its lags (1–24 h) and means (24 h to 30 days);
  - the anomaly at the same hour on the last 1–3 days;
  - temperature, humidity, wind, rain and cloud;
  - target-side calendar (hour, day of year) and the normal at the target.
- **Walk-forward backtest** [S8][S9]. The last 12 months are split into 6 two-month folds. Before each fold, the climatology and the model are refitted on earlier data, and no training label falls inside the fold. A forecast is issued every 23 hours (so the issue hour walks around the clock) and all 336 hours are scored. All baselines are scored on exactly the same hours.
- **Live forecast** from the last ERA5-Land hour, with an 80% band. The band is the 10th–90th percentile of the same city's backtest errors on the same day ahead.
- **Error by month.** The backtest bias is broken down by calendar month, next to rain and cloud against the same month's 2019–2024 average, to show when the model misses and under what weather.
- **Executive deck** (22 slides): question titles with section dividers, every answer computed from the result tables.

## Metrics
| Metric | Definition | Result |
|---|---|---|
| MAE | Mean absolute error in °C, over all scored hours | 0.58–0.69 °C by city |
| MAE by day ahead | Same, per horizon day 1–14 | 0.58 °C (day 1) → 0.66 °C (day 14) |
| Skill vs baseline | 1 − MAE(model) / MAE(baseline) [S10] | 4–10% vs best rule, 21–24% vs persistence |
| Fold wins | 2-month folds where the model beats the best rule | 26 of 30 |
| Bias | Mean of actual − forecast (above 0 = forecast too low) | −0.01 to +0.14 °C by city |
| Bias by month | Same, per calendar month, mean of 5 cities | +0.02 °C before El Niño, +0.16 °C from June 2026 (+0.56 °C in December) |
| Daily max / min bias | Actual − forecast of each day's highest and lowest hour | Tmax +0.3 to +0.5 °C (too low in every city); Tmin −0.2 to +0.1 °C |

## Limitations
- **Scored against reanalysis, not thermometers.** ERA5-Land is a model reconstruction on a 10 km grid. A city-centre station reads warmer (urban heat) and swings more within the day, so the errors against a real station would be larger.
- **No weather-model input.** The model cannot see a front, a monsoon surge or a tropical cyclone coming. That is why the error flattens after day 3 instead of staying low, and why BMKG should be preferred for days 1–3 until it is scored.
- **BMKG is shown, not scored.** BMKG's past forecasts are not archived publicly. Each run saves a snapshot to `data/<city>/bmkg_<date>.parquet`, so its accuracy can be measured after a few weeks.
- **The forecast starts in the past.** ERA5-Land arrives about 5 days late. The live forecast is issued from the last available hour, so about 5 of its 14 days are already over when it is published.
- **One year of backtest, and an El Niño year.** From June 2026 a strong El Niño dried the season and the months after ran up to about +1 °C above normal; that is when the forecast runs too low. The model has no ENSO input, and its behaviour in a La Niña year is untested. With one El Niño in the test, the link is a pattern, not a proof.
- **Heat peaks are under-forecast.** Daily maxima come out 0.3–0.5 °C too low on average: near the afternoon peak the model hedges toward normal. For heat warnings, add a margin or use BMKG.
- **Forest fires are context, not an input.** The same 2026 drought fed forest and peat fires in Sumatra and Kalimantan [S13]. None of the five cities lies in the priority fire provinces, and smoke is not in this data.
- **Grid point, not city average.** Each city is one ERA5-Land grid cell near its centre. BMKG's forecast is for one kelurahan, which is not the same location.

## Project structure
```
code/
  temperature_forecast.ipynb  <- the analysis, STEP by STEP (start here)
  data_fetcher.py             <- Open-Meteo (ERA5-Land + ERA5) and BMKG download, caching, source check
  preprocessing.py            <- climatology, anomalies, origin features, direct multi-horizon frame, baselines
  model.py                    <- LightGBM training, walk-forward folds, metrics, live forecast
  pipeline.py                 <- runs everything for all cities; also a command-line entry point
  plotting.py                 <- all figures, shared portfolio chart style
  report_builder.py           <- executive PowerPoint report
data/<city>/
  history.parquet             <- cached hourly history (ERA5-Land + ERA5)
  bmkg_<date>.parquet         <- BMKG forecast snapshots
result/
  summary_metrics.csv         <- MAE, RMSE, bias per city and method
  mae_by_horizon_day.csv      <- MAE per day ahead, per city and method
  error_by_month.csv          <- bias per month, temperature, rain and cloud vs normal (El Niño context)
  city_detail_result/<city>/  <- backtest predictions (all methods), 14-day forecast
  figures/                    <- source check, accuracy, skill, error by month, example, forecasts, feature importance
  slides/                     <- Executive_Temperature_Report_<date>.pptx
```

## How to run
```
pip install -r requirements.txt
```
- Notebook: open `code/temperature_forecast.ipynb` and run it top to bottom (about 5 minutes). Set `FORCE_REFRESH = True` to download fresh data.
- Command line: `python code/pipeline.py --cities Jakarta Bandung --refresh`

## Sources
Data
- [S1] Open-Meteo Historical Weather API: models, ERA5-Land resolution, 5-day delay: [documentation](https://open-meteo.com/en/docs/historical-weather-api). Zippenfenig, P. (2023). Open-Meteo.com Weather API. Zenodo. [DOI](https://doi.org/10.5281/zenodo.7970649)
- [S2] Muñoz-Sabater, J., et al. (2021). ERA5-Land: a state-of-the-art global reanalysis dataset for land applications. *Earth System Science Data*, 13, 4349–4383. [DOI](https://doi.org/10.5194/essd-13-4349-2021)
- [S3] Hersbach, H., et al. (2020). The ERA5 global reanalysis. *Quarterly Journal of the Royal Meteorological Society*, 146, 1999–2049. [DOI](https://doi.org/10.1002/qj.3803)
- [S4] BMKG public weather forecast API (per kelurahan, 3 days), terms of use require "Sumber: BMKG": [data page](https://www.bmkg.go.id/data/prakiraan-cuaca); [API example and terms](https://github.com/infoBMKG/data-cuaca); [Ketentuan Penggunaan](https://www.bmkg.go.id/ketentuan-penggunaan)
- [S5] Open-Meteo blog: the historical API combines ERA5-Land and ERA5 by default, single datasets can be selected: [Historical Weather API with high resolution data](https://openmeteo.substack.com/p/historical-weather-api-with-high)

Methods
- [S6] Ke, G., et al. (2017). LightGBM: a highly efficient gradient boosting decision tree. *Advances in Neural Information Processing Systems*, 30. [Paper](https://papers.nips.cc/paper/6907-lightgbm-a-highly-efficient-gradient-boosting-decision-tree)
- [S7] Ben Taieb, S., Bontempi, G., Atiya, A. F., & Sorjamaa, A. (2012). A review and comparison of strategies for multi-step ahead time series forecasting. *Expert Systems with Applications*, 39(8), 7067–7083. [DOI](https://doi.org/10.1016/j.eswa.2012.01.039)
- [S8] Hyndman, R. J., & Athanasopoulos, G. (2021). *Forecasting: Principles and Practice* (3rd ed.), §5.10 Time series cross-validation. [OTexts](https://otexts.com/fpp3/tscv.html)
- [S9] Tashman, L. J. (2000). Out-of-sample tests of forecasting accuracy: an analysis and review. *International Journal of Forecasting*, 16(4), 437–450. [DOI](https://doi.org/10.1016/S0169-2070(00)00065-0)
- [S10] Murphy, A. H. (1993). What is a good forecast? An essay on the nature of goodness in weather forecasting. *Weather and Forecasting*, 8(2), 281–293. [DOI](https://doi.org/10.1175/1520-0434(1993)008%3C0281:WIAGFA%3E2.0.CO;2)

Climate context (2026)
- [S11] NOAA Climate Prediction Center. ENSO Diagnostic Discussion, 11 June 2026: El Niño conditions observed, El Niño Advisory issued. [PDF](https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_disc_jun2026/ensodisc.pdf). Latest discussion: [CPC](https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_advisory/ensodisc.shtml)
- [S12] BMKG on El Niño 2026 entering the strong category (Bappenas national dialogue, 4 August 2026), reported by Kompas: [BMKG: El Nino 2026 Masuki Kategori Kuat](https://nasional.kompas.com/read/2026/08/05/05280051/bmkg--el-nino-2026-masuki-kategori-kuat-berpotensi-jadi-sangat-kuat). BMKG's own release: [BMKG Perkuat Antisipasi Dampak El Nino 2026](https://www.bmkg.go.id/berita/utama/bmkg-perkuat-antisipasi-dampak-el-nino-2026-fokus-jaga-ketersediaan-air-dan-cegah-karhutla). News report of an official statement; the BMKG page is the primary source.
- [S13] BMKG's priority provinces for forest and land fires during the 2026 El Niño (Riau, Jambi, South Sumatra, West, Central and South Kalimantan), reported by Kompas: [BMKG Waspadai Karhutla di 6 Provinsi](https://nasional.kompas.com/read/2026/05/23/16243641/bmkg-waspadai-karhutla-di-6-provinsi-saat-el-nino-dan-kemarau-2026). Note: WALHI argues the fires are not caused by El Niño alone but by land clearing in concessions ([WALHI](https://www.walhi.or.id/en/karhutla-sebagai-kejahatan-negara-korporasi)); this is an advocacy source.
