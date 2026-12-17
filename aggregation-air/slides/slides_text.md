# Aggregation Air: final presentation, slide text

Dumped from `slides/Aggregation_Air_Final_Presentation.pptx` with python-pptx by `slides/build_slides.py`. Every number comes from `outputs/metrics/metrics.json` or `src/config.py`.

Estimated speaking time at 140 words per minute: **14.2 min** (1,982 words of notes; 90–157 words per slide).

Suggested split (balanced for the participation grade): Itay presents slides 4 and 6–9 (data, cleaning, EDA, features) and 13 (classification); Quinn presents 1–3, 5 (system design), 10–12, 14 and 15. Either can read any slide's notes.

## Slide 1: Spatio-Temporal Analysis and Predictive Modeling of PM2.5 Concentrations Across the United States

- Aggregation Air  ·  Quinn McCarthy  ·  Itay Shemesh
- CPTS 475 Final Project  ·  December 2026
- 248
- monitoring sites
- 349,428
- cleaned site-days
- 9
- NOAA climate regions
- 2021–2024
- EPA AirData, daily

**Speaker notes** (90 words, about 39 s):

Hi everyone, we're Aggregation Air: I'm Quinn McCarthy, and this is Itay Shemesh. Our project looks at fine particulate matter, PM2.5, across the contiguous United States. We used four years of EPA monitoring data, from 2021 through 2024, and worked with 349,428 cleaned site-days from 248 monitoring sites in all 9 NOAA climate regions. We'll go from the question and data to the models, the results and their limits. Itay will present the data, cleaning, exploratory analysis, features and classification, and I'll take the system design and the regression results.

## Slide 2: Research Question

- “How do PM2.5 concentrations vary across seasons and geographic locations in the United States, which environmental and temporal factors are most strongly associated with unhealthy conditions, and how accurately can future PM2.5 concentrations be predicted using historical air-quality and meteorological data?”
- 1
- Where and when?
- Seasonal and regional patterns across the 9 NOAA climate regions
- 2
- What marks bad days?
- Factors associated with Unhealthy days (USG or worse, ≥ 35.5 µg/m³)
- 3
- Can we forecast it?
- Next-day PM2.5 at each site, using only data up to the day before

**Speaker notes** (131 words, about 56 s):

Here is our research question, which comes straight from our approved proposal. It has three parts. First: how do PM2.5 concentrations vary across seasons and across geographic regions of the United States? Second: which environmental and temporal factors are most strongly tied to unhealthy conditions? We call a day Unhealthy when the daily mean is 35.5 micrograms per cubic meter or more, which is where the EPA's Air Quality Index reaches the unhealthy-for-sensitive-groups range. And third: how accurately can we predict tomorrow's PM2.5 at a monitor using only data up to today? That last part matters for how we set everything up: every model input comes from the day before, so nothing from the day we're predicting can leak in. The rest of the talk answers these three parts in order.

## Slide 3: Motivation: Why PM2.5 Matters

- Fine particles (≤ 2.5 µm) reach deep into the lungs; EPA links them to heart and lung disease
- A next-day forecast lets sensitive groups and agencies act before a bad-air day
- Sudden spikes, like June 2023 in the chart, coincide with wildfire smoke
- EPA's public monitors cover the whole contiguous U.S.
- National daily mean PM2.5 across 248 sites, 2021–2024
- [figure: eda_national_daily.png]

**Speaker notes** (127 words, about 54 s):

Why does this matter? PM2.5 is particulate matter smaller than 2.5 micrometers. Particles that small get deep into the lungs, and some reach the bloodstream; the EPA links exposure to heart and lung disease. Daily levels can change quickly, so a good next-day forecast gives people with asthma, older adults and outdoor workers time to plan, and helps agencies decide when to issue alerts. The chart on the right is our national daily mean across all 248 sites. Most days sit in a narrow band, but there are sharp spikes, and the largest one, in June 2023, lines up with the Canadian wildfire smoke that reached much of the East that month. People most need a warning on those spike days, and they're the hardest to predict.

## Slide 4: Dataset and Source: EPA AirData Daily Files

- EPA AirData pre-generated daily summaries, 2021–2024: 32 zip files
- Target: daily mean PM2.5 per monitor (parameter 88101), µg/m³
- 3,242,020 raw PM2.5 rows × 29 columns
- Covariates: O3, CO, NO2, SO2, temperature, humidity, wind, joined by site, then county
- Share of PM2.5 site-days with each covariate
- Covariate | Same site | County fallback | Total
- O3 (ppm) | 55% | 24% | 79%
- CO (ppm) | 22% | 20% | 42%
- NO2 (ppb) | 33% | 20% | 54%
- SO2 (ppb) | 24% | 28% | 52%
- Temperature (°F) | 60% | 15% | 75%
- Relative humidity (%) | 29% | 20% | 49%
- Wind u/v (knots) | 40% | 16% | 55%
- Wind speed and direction were turned into u/v components before averaging.

**Speaker notes** (125 words, about 54 s):

Our data is the EPA's AirData pre-generated daily summary files. We downloaded 32 zip files: 8 parameters times 4 years. The target is the daily mean PM2.5 at each monitor, EPA parameter code 88101, in micrograms per cubic meter. The raw PM2.5 files alone have 3,242,020 rows and 29 columns. We added co-pollutants (ozone, carbon monoxide, nitrogen dioxide, sulfur dioxide) and weather (temperature, relative humidity and wind). Those come from different monitors, so we joined them at the same site when we could and otherwise used the county's daily mean. The table shows the coverage that gave us: ozone and temperature are there for most site-days, but carbon monoxide only for 42%. Missing values were filled and flagged, which we'll come back to under limitations.

## Slide 5: System Design and Workflow

- [figure: block_diagram_slides.png]
- Seven notebooks, shared code in src/; a validation gate ends every step
- Parquet data store; every file written atomically (temp file, then rename)
- Three parallel lanes on split CPU cores, each writing only its own files
- One metrics.json feeds the report and these slides; full re-run checks reproducibility

**Speaker notes** (137 words, about 59 s):

Quinn: this is the system design, my part of the proposal. The top row is the data pipeline: download the 32 EPA files, clean them, join the weather and co-pollutant covariates, and build features. Each step saves to a parquet store, and every file is written to a temporary name and then renamed, so a crash never leaves a half-written file. After features, the work splits into three lanes that run at the same time on separate shares of the CPU: regression, time series, and EDA plus classification. Each lane writes only its own files. Notebook seven joins them into one metrics file, the source of every number in this talk. Validation gates check each step, for example for leakage and row counts, and a full re-run from the raw data confirmed that the model results reproduce.

## Slide 6: Data Cleaning and Subset Funnel

- [chart: Monitoring sites at each cleaning step] Before completeness filter: 1,078; ≥ 85% of days valid: 635; Selected subset: 248
- 3,242,020
- raw PM2.5 rows
- →
- 349,428
- cleaned site-days
- Deduplicate: one event type, standard and sample duration per site-day, then average instruments
- Clamp small negatives [-5, 0) to 0 (4,199 values); drop 7 below -5
- Keep sites with ≥ 85% of 1,461 days valid
- Instructor subset: 248 sites spread over all 9 NOAA regions (seed 42)
- Result: 349,428 site-days (floor was 250,000)

**Speaker notes** (128 words, about 55 s):

Cleaning took several steps. One site can report several rows for the same day, from different instruments (EPA calls them POCs), sample durations, pollutant standards and event types. We kept one row per event type, standard and duration, then averaged across instruments to get one value per site per day. Readings between minus five and zero are normal instrument noise, so we set those 4,199 values to zero and dropped the 7 that were lower. Next, we kept only sites with at least 85% of all 1,461 days, which took us from 1,078 sites to 635. Last, the instructor asked for a manageable subset of at least 250,000 rows, so we allocated 248 sites across all 9 regions with a fixed random seed. That gave us 349,428 site-days.

## Slide 7: EDA: Seasons and Regions

- Daily PM2.5 by NOAA climate region and season (µg/m³)
- [figure: eda_season_region.png]
- Highest regional median: South (7.95 µg/m³); lowest: Northern Rockies & Plains (4.25)
- Summer median is highest (7.40); spring lowest (5.75)
- West and Northwest spread out in winter and fall (wood smoke, wildfire)
- Kruskal–Wallis p < 0.001 for both, but effects are small: ε² = 0.050 (region), 0.025 (season)

**Speaker notes** (128 words, about 55 s):

Now the exploratory analysis. This chart shows daily PM2.5 for each region, split by season. Two things stand out. First, regions differ: the South has the highest median at 7.95 micrograms, and the Northern Rockies and Plains the lowest at 4.25. Second, seasons differ, and not the same way everywhere. Nationally, summer has the highest median, 7.40, and spring the lowest, 5.75. But in the West and Northwest, winter and fall boxes stretch much higher, which fits wood smoke and wildfire season. A Kruskal–Wallis test says both differences are significant, p below 0.001. With this many rows, though, almost anything is significant, so we also report effect size: epsilon squared is 0.050 for region and 0.025 for season. The differences are detectable but small next to day-to-day swings.

## Slide 8: EDA: Map and Correlations

- Mean PM2.5 by monitoring site, 2021–2024 (µg/m³)
- [figure: eda_map_mean.png]
- What moves with same-day PM2.5
- [figure: slide_spearman.png]
- Highest site means: California's San Joaquin Valley; cleanest: northern Plains
- Yesterday's PM2.5 has the strongest rank correlation with today's (ρ = 0.68); same-day CO and NO₂ follow (ρ = 0.39, 0.35)

**Speaker notes** (135 words, about 58 s):

On the left, each dot is a monitoring site, colored by its four-year mean. The darkest dots, the highest averages, are in California's San Joaquin Valley, a basin known for poor air. The East and Midwest are moderate and fairly uniform, and the northern Plains are the cleanest. On the right is each variable's Spearman rank correlation with same-day PM2.5. The strongest link is yesterday's PM2.5, with a rho of 0.68. That's the first sign that recent history will dominate forecasting. Same-day carbon monoxide and nitrogen dioxide come next, at 0.39 and 0.35; the models only see the day before, where they drop to 0.32 and 0.31. Both come from combustion, like traffic and burning. Ozone is close to zero: it's a summer, sunlight-driven pollutant, so it doesn't move with PM2.5 in a simple way.

## Slide 9: Feature Engineering and Leakage-Safe Design

- PM2.5 history: lags 1–7 days; 3- and 7-day rolling mean, std, min, max (shifted one day)
- Day t−1 co-pollutants and weather; calendar terms of day t; site location and region
- Missing values: training-period medians plus a missing flag
- No AQI and no same-day values; lags built on a daily calendar, never by row
- 61
- model features, all known by the end of day t−1
- Chronological split (rows)
- Train
- from 2021-01
- to 2023-06
- 214,897 rows
- Validation
- from 2023-07
- to 2024-06
- 87,346 rows
- Test
- from 2024-07
- to 2024-12
- 43,574 rows
- Tuning used validation only; the test half-year was scored once, after tuning was frozen.

**Speaker notes** (144 words, about 62 s):

From the cleaned data we built 61 features. The core is PM2.5 history: the values from one to seven days back, plus three-day and seven-day rolling mean, standard deviation, minimum and maximum. Each rolling window is shifted by one day, so it never includes the day we're predicting. We added the previous day's co-pollutants and weather, calendar terms for the target day, and each site's location and region. Missing values are filled with medians from the training period only, and each gets a flag. The split on the right is chronological: train from January 2021 to June 2023, validation for one full year so it covers every season, and test from July 2024 to December 2024. AQI is never an input, since it's computed from same-day PM2.5. Lags use a daily calendar, so a data gap can't shift a value onto the wrong day.

## Slide 10: Models Tested

- # | Regression model | Scored on | Final fit (s)
- 1 | Seasonal baseline (site × month mean) | Full test | 0.03
- 2 | Linear regression | Full test | 0.55
- 3 | Ridge regression (α = 100) | Full test | 0.25
- 4 | Random forest | Full test | 78.8
- 5 | HistGradientBoosting | Full test | 3.33
- 6 | XGBoost | Full test | 1.05
- 7 | SARIMA (per site) | 18-site panel | —
- 8 | Prophet (per site; replaced LSTM) | 18-site panel | —
- Ref | Persistence (tomorrow = today) | Both | —
- Fit time = final refit on train + validation. Orange = champion (lowest validation RMSE).
- Simple models first, with fit times recorded
- SARIMA and Prophet forecast one day ahead on 18 sites (2 per region)
- Prophet replaced the proposed LSTM
- Unhealthy-day classifiers: persistence, logistic regression, random forest, XGBoost

**Speaker notes** (117 words, about 50 s):

We tested eight forecasting models, starting simple as the instructor asked, and we timed each final fit. The table runs from a seasonal baseline, the average for that site and month, through linear models to three tree ensembles. The random forest was the slowest, about 79 seconds, and no more accurate. Models seven and eight are time-series models, SARIMA and Prophet, fitted separately for each site. To keep that manageable we ran them on an 18-site panel, two sites per region, forecasting one day ahead. Prophet replaced the LSTM in our proposal. We also report persistence, which just predicts that tomorrow equals today. For Unhealthy days we trained four classifiers: persistence, logistic regression, random forest and XGBoost.

## Slide 11: Evaluation Strategy

- Tune on validation only; refit on train + validation; score the test set once
- Champion rule fixed in advance: lowest validation RMSE among models 1–6
- Regression: RMSE, MAE, pooled R², against the seasonal baseline and persistence
- Classification: PR-AUC, recall, F1 (Unhealthy = 0.434% of test days); threshold set on validation
- Errors broken down by season, region and extreme days
- [figure: eval_window_peak_7day.png]

**Speaker notes** (152 words, about 65 s):

Here's how we evaluated the models. Every model was tuned on the validation year only. After tuning, we refit on training plus validation and scored the test half-year exactly once. We fixed the rule for choosing the champion before testing: the lowest validation RMSE among models one to six. For regression we report RMSE, which punishes big misses, MAE, the typical miss, and R squared, against the seasonal baseline and persistence. Unhealthy days are only 0.434% of test site-days, so accuracy would be meaningless. For classification we use precision-recall AUC, recall and F1, with the decision threshold picked on validation. We also broke errors down by season, region and extreme days. The chart is the test week with the highest national mean. When the national mean jumps, the champion and persistence both catch it a day late, while the seasonal baseline stays flat. That lag is the limit of a one-day forecast.

## Slide 12: Regression Results

- XGBoost
- champion (validation RMSE)
- 0.355
- test R²
- 5.50
- test RMSE (µg/m³)
- 2.43
- test MAE (µg/m³)
- 6.78
- seasonal baseline RMSE
- Test error by model, full test set (Jul–Dec 2024)
- [figure: slide_rmse_mae.png]
- 18.9% lower RMSE than the seasonal baseline
- Lowest test RMSE: ridge (5.02); persistence 5.05
- 189 extreme days: XGBoost RMSE 65.70 vs 3.40 on all other days
- Panel RMSE: XGBoost 4.21, SARIMA 4.33, Prophet 4.48

**Speaker notes** (133 words, about 57 s):

Here are the regression results on the test set, July to December 2024. Our champion, chosen on validation, is XGBoost. On test it reaches an R squared of 0.355, an RMSE of 5.50 and an MAE of 2.43 micrograms per cubic meter. The seasonal baseline's RMSE is 6.78, so that's a 18.9% reduction. To be upfront: on test, ridge regression did better, with an RMSE of 5.02, and persistence got 5.05. We report XGBoost because that was our pre-set rule. Why the gap? Two days at one Massachusetts site went far above anything in the training data. Tree models can't predict above what they've seen, and ridge can, so those two days flip the ranking; without them, the tree models come out ahead. On the time-series panel, XGBoost also beat SARIMA and Prophet.

## Slide 13: Classification Results: Unhealthy Days (≥ 35.5 µg/m³)

- [figure: clf_pr_curves.png]
- 0.422
- PR-AUC
- 0.545
- Recall
- 0.372
- Precision
- Rare class: 189 of 43,574 test site-days (0.434%)
- XGBoost (chosen on validation; cards above) caught 103 of 189, with 174 false alarms
- Random forest had a slightly higher test PR-AUC (0.432)
- Persistence F1 0.459 vs XGBoost 0.442: bad days come in runs

**Speaker notes** (137 words, about 59 s):

For the classification task we predict whether tomorrow will be Unhealthy, meaning 35.5 or more, which is EPA's Unhealthy-for-Sensitive-Groups level or worse. These days are rare: only 189 of 43,574 test site-days, or 0.434%. So we compare models by the area under the precision-recall curve, shown here. The dashed line near the bottom is what random guessing would score. XGBoost was chosen on validation. On test its PR-AUC is 0.422, and at the threshold we picked on validation it caught 103 of the 189 Unhealthy days, a recall of 0.545, with 174 false alarms. Random forest scored slightly higher on test, 0.432. And again, persistence is hard to beat: just flagging a day as Unhealthy because yesterday was at least 34 gives an F1 of 0.459, slightly above XGBoost's 0.442. Unhealthy days tend to come in runs.

## Slide 14: Interpretation: Associated Factors and Scorecard

- Permutation importance, XGBoost (test set)
- [figure: slide_importance.png]
- PM2.5 history dominates: shuffling it raises RMSE by 1.91 µg/m³. Next: latitude, ozone, time of year, humidity, NO2.
- Success criteria from the proposal
- Variance Explained Target   Not met
- test R² 0.355 (target ≥ 0.85)
- Error Reduction Target   Met
- 18.9% lower RMSE than baseline (target ≥ 15%)
- Absolute Accuracy Target   Not met
- MAE is 31.4% of the test mean (target < 20%)
- Pattern Identification   Met
- 10 non-history associated factors (OLS p < 0.05; 4 robust) (target ≥ 3)
- Spatial-Temporal Insights   Met
- Kruskal–Wallis p < 0.001 for season and region (target < 0.05)

**Speaker notes** (141 words, about 60 s):

Which inputs matter most to the model? On the left is permutation importance: how much the error grows when we shuffle a feature. PM2.5 history dominates. Shuffling all the history features together raises RMSE by 1.91 micrograms. After that come smaller effects: latitude, ozone, time of year, humidity and NO2. So day-to-day persistence of pollution matters most, with location, season and weather adjusting it. These are associations at monitor locations, not causes. On the right is our scorecard against the five success criteria from the proposal. We met three of five. Pattern Identification counts as met, with a caveat: our p-values are optimistic because daily values are correlated, and only 4 of those factors stand out clearly from noise. We missed the R squared target of 0.85; looking back, that target was too ambitious for next-day forecasts that include wildfire extremes.

## Slide 15: Limitations, Ethics, Conclusions and Sources

- Conclusions
- PM2.5 differs by region and season, but effects are small (ε² ≤ 0.050)
- Recent PM2.5 history is the factor most strongly associated with next-day PM2.5
- XGBoost: 18.9% below the baseline (R² 0.355), but ridge and persistence did as well or better on test; extremes stay hard
- Limitations and ethics
- Associations at monitor locations, not causal effects or population exposure
- One-day horizon; extreme days (≥ 35.5 µg/m³) badly missed; huge n makes p-values near-automatic, so we report effect sizes
- Sparse rural and low-income monitoring; a missed Unhealthy day costs more than a false alarm; not a substitute for AirNow
- Future work: wildfire-smoke and forecast-weather inputs, extreme-aware losses, longer horizons
- Sources
- U.S. EPA (n.d.). AirData pre-generated daily summary files. aqs.epa.gov/aqsweb/airdata
- U.S. EPA (2024). Technical assistance document for the reporting of daily air quality (AQI).
- U.S. EPA (n.d.). Particulate matter (PM) basics.
- Karl & Koss (1984). NOAA U.S. climate regions.
- Pedregosa et al. (2011). Scikit-learn. JMLR 12.
- Chen & Guestrin (2016). XGBoost. KDD '16.
- Seabold & Perktold (2010). statsmodels. SciPy.
- Taylor & Letham (2018). Forecasting at scale (Prophet).
- Python 3.13.7; pandas 2.3.3, scikit-learn 1.10.0, xgboost 3.4.1, statsmodels 0.15.0, prophet 1.6.0
- Full APA references: report §23.
- AI use: Claude Code assisted with the code, report and slides; all results come from running the pipeline.

**Speaker notes** (157 words, about 67 s):

To wrap up, back to our three questions. Where and when: PM2.5 differs by region and season, highest in the South region and in summer, but those effects are small next to daily swings. What is associated with bad days: recent PM2.5 history by far, with location, season, ozone and humidity adding a little. How well can we forecast: XGBoost cut RMSE by 18.9% against the seasonal baseline, R squared 0.355, but ridge and persistence did as well or better on test, and extreme days stay hard. The limits: these are associations at monitor locations, not causes, and not what people actually breathe; covariates are patchy; and monitors are sparse in rural and low-income areas. A missed Unhealthy day costs more than a false alarm, so this complements official AirNow forecasts rather than replacing them. Next, we'd add wildfire smoke and forecast weather. Our sources are on the right. Thank you, and we're happy to take questions.

## Likely questions and answers

Preparation for the graded Q&A. Not a slide.

**Q: Why is your champion XGBoost when ridge had a lower test RMSE?**

A: We fixed the rule before looking at the test set: the champion is the model with the lowest validation RMSE among models 1–6. XGBoost won on validation (RMSE 4.09). On test, ridge had 5.02 vs XGBoost 5.50. Switching after seeing test results would be test-set selection, so we report the result as it came out and say so openly.

**Q: Why is R² so far below the 0.85 target?**

A: Next-day PM2.5 is noisy, and the test half-year has 189 extreme site-days (≥ 35.5 µg/m³) where every model misses by tens of µg/m³ (XGBoost RMSE 65.70 there vs 3.40 on other days). R² and RMSE are dominated by those few days. On the 18-site panel XGBoost's R² is 0.520. In hindsight 0.85 was too ambitious for a one-day forecast without smoke data.

**Q: How did you prevent data leakage?**

A: Every input comes from day t−1 or earlier, plus calendar terms of day t and static site facts. Rolling windows are shifted by one day, lags are computed on a daily calendar (not by row), imputation medians come from the training period only, AQI is never used, and the split is chronological with tuning on validation only. Each model's test score is recorded with a flag so it can't be re-run under a different configuration.

**Q: Why does persistence do so well?**

A: PM2.5 is strongly autocorrelated (Spearman ρ = 0.68 with the previous day), and bad days come in runs. Persistence's test RMSE is 5.05; for Unhealthy-day classification its F1 is 0.459 vs XGBoost 0.442. XGBoost is still better on PR-AUC (0.422 vs 0.354), meaning it ranks risky days better overall.

**Q: Why Prophet instead of the LSTM from the proposal?**

A: Time and compute: fitting one model per site, Prophet and SARIMA are fast and reproducible on a CPU. Both were run one step ahead on an 18-site panel (two per region). Panel RMSE: SARIMA 4.33, Prophet 4.48, XGBoost 4.21.

**Q: Your Kruskal–Wallis p-values are essentially zero. Isn't that a strong result?**

A: With 349,428 rows almost any difference is significant, so we report effect sizes: ε² = 0.050 for region and 0.025 for season. The differences are detectable but explain only a small share of the variation.

**Q: Why a subset of 248 sites instead of all monitors?**

A: The instructor asked for a manageable subset with at least 250,000 cleaned rows covering all years and a range of locations. After the completeness filter (635 eligible sites), we allocated 248 sites across all 9 regions with seed 42, giving 349,428 site-days.

**Q: Slide 8 shows CO correlated at 0.39 with PM2.5, but the model's inputs are weaker. Which is it?**

A: Both are right. The chart is the same-day correlation with PM2.5 (CO 0.39, NO₂ 0.35), the same values as the report's correlation figure. The models only use the day before, where the correlations are lower (CO 0.32, NO₂ 0.31), because same-day values aren't known when forecasting.

**Q: How did you handle missing covariates?**

A: Weather and co-pollutant monitors are rarer than PM2.5 monitors. We used the same-site value when it existed, otherwise the county's daily mean, then filled the rest with training-period medians and added a missing flag. Total coverage ranges from 42% (CO) to 79% (ozone).

**Q: Why PR-AUC rather than accuracy for Unhealthy days?**

A: Only 0.434% of test site-days are Unhealthy, so predicting 'Healthy' every day would be 99.6% accurate and useless. PR-AUC focuses on how well the model finds the rare positives.

**Q: What would you do with more time?**

A: Add wildfire-smoke data (for example satellite smoke plumes) and forecast weather rather than yesterday's observed weather, train with losses that weight extreme days, and extend to 2–3-day horizons.
