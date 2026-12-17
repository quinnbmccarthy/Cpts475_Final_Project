# Spatio-Temporal Analysis and Predictive Modeling of PM2.5 Concentrations Across the United States

::: byline
Team Aggregation Air: Quinn McCarthy and Itay Shemesh
:::

::: byline-sub
CPTS 475 Final Project Report, December 2026
:::

## 1. Title

Spatio-Temporal Analysis and Predictive Modeling of PM2.5 Concentrations Across the United States.

## 2. Team Information

**Team:** Aggregation Air. **Members:** Quinn McCarthy and Itay Shemesh. **Course:** CPTS 475, Data Science.

## 3. Objective

The project answers the research question from our approved proposal:

> How do PM2.5 concentrations vary across seasons and geographic locations in the United States, which environmental and temporal factors are most strongly associated with unhealthy conditions, and how accurately can future PM2.5 concentrations be predicted using historical air-quality and meteorological data?

The proposal broke this into five goals:

1. **Seasonal and geographic variance:** quantify how PM2.5 levels differ across regions and seasons.
2. **Factor identification:** identify the meteorological and temporal factors associated with elevated PM2.5.
3. **Forecasting feasibility:** test whether several years of history support accurate short-term forecasts.
4. **Model comparison:** find which model family gives the most reliable forecasts.
5. **Secondary classification:** predict whether a day will be "Unhealthy" (USG or worse, ≥ 35.5 µg/m³) rather than only predicting a concentration.

We made the forecasting task concrete as follows: predict the daily mean PM2.5 at a monitoring site on day *t* using only information available at the end of day *t−1*, plus the calendar and the site's fixed attributes.

## 4. Motivation

Fine particulate matter (PM2.5) is small enough to reach deep into the lungs, and both long- and short-term exposure are associated with respiratory and cardiovascular illness. Exposure is uneven. It depends on where people live, the season, and short episodes such as wildfire smoke, which can push a city's air from clean to unhealthy within a day. Knowing when and where high days occur helps agencies that issue alerts and people in sensitive groups who plan time outdoors. Forecasters also need to know whether a model beats assuming tomorrow equals today.

The data also make this hard to model. The monitoring network is irregular, weather monitors are far sparser than PM2.5 monitors, and daily values are strongly autocorrelated and heavy-tailed. A forecast that looks good on average can still miss the few days that matter most for health. The classification label used throughout is PM2.5 ≥ 35.5 µg/m³, the lower edge of the AQI category "Unhealthy for Sensitive Groups" (U.S. EPA, 2024).

## 5. Dataset and Source

**Source.** All data come from the U.S. EPA's AirData pre-generated daily summary files (U.S. EPA, n.d.), downloaded from <https://aqs.epa.gov/aqsweb/airdata/> (no login needed). We used 32 zip files: eight file types for each of the four years 2021–2024, about 129.4 MB in total (Table 1). Each zip holds one CSV with one row per monitor, instrument (POC), day, sample duration and pollutant standard, carrying state, county and site codes, coordinates, the daily arithmetic mean, the observation count and the exceptional-event flag. Because EPA regenerates these files periodically, the size and SHA-256 hash of every file are recorded in `outputs/tables/raw_files.csv`.

| File (daily_<x>_YYYY.zip)   | Parameter code(s)   | Variable                    | Unit           |   Files |   Size (MB) |
|:----------------------------|:--------------------|:----------------------------|:---------------|--------:|------------:|
| 88101                       | 88101               | PM2.5 FRM/FEM mass (target) | µg/m³          |       4 |        37.0 |
| 44201                       | 44201               | Ozone                       | ppm            |       4 |        18.7 |
| 42101                       | 42101               | Carbon monoxide             | ppm            |       4 |         6.9 |
| 42602                       | 42602               | Nitrogen dioxide            | ppb            |       4 |         9.0 |
| 42401                       | 42401               | Sulfur dioxide              | ppb            |       4 |        11.8 |
| TEMP                        | 62101               | Temperature                 | °F             |       4 |        15.7 |
| WIND                        | 61103, 61104        | Wind speed and direction    | knots, degrees |       4 |        23.1 |
| RH_DP                       | 62201               | Relative humidity           | %              |       4 |         7.3 |

: Table 1. EPA AirData files used. Sizes are summed over the four yearly zips.

**Size.** The four PM2.5 files hold 3,242,020 rows × 29 columns, which matches the figure in our proposal. After cleaning and the instructor-approved subset, the analysis table has **349,428** site-days from 248 sites in all 9 NOAA climate regions. The modeling table has 345,817 rows once days without a previous-day value are dropped. The instructor's approval (October 15) required a manageable subset covering all years and a range of locations, with at least 250,000 observations after cleaning; the subset meets both conditions (Section 13).

**Variables.** The target is the daily mean PM2.5 (parameter 88101, µg/m³). The covariates are ozone, CO, NO₂ and SO₂, temperature, wind (converted to east–west *u* and north–south *v* components) and relative humidity. Each enters the models only as its value on day *t−1*. AQI is never used as an input.

**Quality issues and coverage.** A site can report several rows for the same day, so rows were deduplicated in a fixed order (Section 13). Continuous monitors report small negative values. Weather and gas monitors are much rarer than PM2.5 monitors, so when a covariate was missing at the site we used the county's daily mean. Even with this fallback, coverage ranges from 41.8% for CO to 79.2% for O3 (Table 2). The remaining gaps are filled with training-split medians plus a 0/1 missing flag, so the covariate features are partly imputed for roughly half of all site-days. The ozone file has no one-hour duration, so the most common one ("8-HR RUN AVG BEGIN HOUR") was used.

| Covariate   | Same site   | County fallback   | Total coverage   | Sample duration used    |
|:------------|:------------|:------------------|:-----------------|:------------------------|
| o3          | 54.8%       | 24.4%             | 79.2%            | 8-HR RUN AVG BEGIN HOUR |
| co          | 22.3%       | 19.6%             | 41.8%            | 1 HOUR                  |
| no2         | 33.5%       | 20.3%             | 53.7%            | 1 HOUR                  |
| so2         | 24.2%       | 27.8%             | 51.9%            | 1 HOUR                  |
| temp        | 60.3%       | 14.9%             | 75.2%            | 1 HOUR                  |
| rh          | 29.1%       | 19.8%             | 48.9%            | 1 HOUR                  |
| u           | 39.6%       | 15.7%             | 55.3%            | 1 HOUR                  |
| v           | 39.6%       | 15.7%             | 55.3%            | 1 HOUR                  |

: Table 2. Share of the cleaned site-days that received each covariate from the same site or from the county fallback.

## 6. Methodology

The work followed one pipeline of seven notebooks, shown in Figure 1 (Section 7).

1. **Preparation.** Load the four PM2.5 files, keep the contiguous United States, deduplicate, handle outliers, apply the ≥85% completeness rule, draw a region-stratified subset of sites, and join the t−1 covariates (county mean when the site has none).
2. **Exploratory analysis.** National series, seasonal and regional distributions, site maps, rank correlations, an STL decomposition, and Kruskal–Wallis tests of how strongly season and region separate the distributions.
3. **Features and splits.** Lag, rolling-window, calendar and location features from past values only; a chronological train/validation/test split.
4. **Modeling.** Six regression models (seasonal baseline, linear, ridge, random forest, histogram gradient boosting, XGBoost) tuned on validation and scored once on test; SARIMA and Prophet fit per site on an 18-site panel, because they model one series at a time; four classifiers for Unhealthy days.
5. **Evaluation.** All models compared on the full test set and the panel alongside a persistence reference; errors broken down by season, region and extreme days; associated factors measured by permutation importance, OLS with robust standard errors and Spearman correlations; each success criterion and failure condition scored from these numbers.

Each step ends with scripted checks that stop the pipeline when one fails (Section 15). The three model notebooks ran in parallel.

## 7. Block Diagram

![Figure 1. Pipeline as implemented, from the EPA files to the report, slides and reproducibility re-run.](block_diagram.png){height=2.8in}

Figure 1 shows the pipeline we actually ran. The top row is the shared data path: download, cleaning and subset, covariate join, and features. The chronological split feeds three parallel branches: regression, SARIMA and Prophet on the panel, and EDA plus classification. They meet in notebook 07, which writes `metrics.json`, the source of every model metric; supporting tables are in `outputs/tables/`, and the post-hoc check in Table 9 is computed in `report/build_report.py` (`report/tables/posthoc_out_of_range.csv`). The metrics were frozen before the report, slides and independent re-run were produced. This differs from the proposal's diagram in three places: Prophet stands in for the LSTM, the time-series models run on a panel rather than every site, and a reproducibility re-run is added.

## 8. Tools and Techniques

**Platform and libraries.** The pipeline was written in Python and run on a Windows 11 desktop with 24 cores. The seven notebooks share code in a `src/` package; the README explains how to run them. The versions that produced the results were Python 3.13.7, pandas 2.3.3, NumPy 2.5.5, pyarrow 26.0.1, scikit-learn 1.10.0, XGBoost 3.4.1, statsmodels 0.15.0, SciPy 1.18.1, Prophet 1.6.0, Matplotlib 3.11.2, joblib 1.6.0, pypandoc / pandoc 1.17 and python-pptx 1.0.2. Data work used pandas and NumPy; scikit-learn and XGBoost provided the regression and classification models, statsmodels SARIMA, STL and OLS with HC1 errors, SciPy the rank tests, Prophet model 8, joblib the parallel per-site fits, and Matplotlib every figure.

**Feature engineering.** PM2.5 lags 1–7; 3- and 7-day rolling mean, standard deviation, minimum and maximum, computed after a one-day shift; t−1 values of the eight covariates; month, day of week, a day-of-year sine/cosine pair and a season index; and latitude, longitude and nine region indicators. Each feature that needed imputation also gets a missing-value flag, for 61 inputs in total.

**Models.** The eight regression models are (1) a seasonal baseline (each site's monthly mean, falling back to the region's), (2) linear regression, (3) ridge regression, (4) random forest, (5) scikit-learn's histogram gradient boosting (HistGB, our "gradient boosting" model), (6) XGBoost, (7) SARIMA with annual Fourier terms and (8) Prophet with a t−1 PM2.5 regressor. The classifiers are a persistence score (yesterday's PM2.5), class-balanced logistic regression, a balanced random forest and XGBoost with positive-class weighting.

**LSTM → Prophet.** The proposal listed model 8 as "Prophet / LSTM". We used Prophet, for time and compute: an LSTM would have needed a deep-learning framework and its own tuning loop (sequence length, layers, epochs), while Prophet fits each panel site in at most 0.55 s on a CPU and is reproducible.

**Statistics.** Kruskal–Wallis tests with the ε² effect size, Spearman rank correlations, OLS with heteroskedasticity-robust (HC1) standard errors, permutation importance and STL decomposition.

## 9. Evaluation Metrics

**Regression** (µg/m³ unless noted). The proposal named five metrics, and reporting them together shows when a model is better on typical days but worse on extremes.

- **MAE** is the typical absolute miss, in the units of the data and easy to explain to a non-specialist.
- **RMSE** squares errors before averaging, so the largest misses dominate it. Those are the pollution episodes that matter most for health, which is why RMSE is used to pick the champion.
- **R²** is the share of test-set variance explained. We pool it over all test rows (one `r2_score` call over 43,574 site-days) rather than averaging per-site values, which are unstable at sites with little variation. Pooled R² includes differences between sites as well as day-to-day changes, so it is not a per-site skill score.
- **MAPE** is error relative to the observed value, computed only on observations ≥ 1 µg/m³ because near-zero days would make it explode. **MedAE**, the median absolute error, is barely affected by the few extreme days.

**References for comparison.** The seasonal baseline is the benchmark named in success criterion 2. We also report a **persistence reference**: tomorrow's forecast is today's value. It needs no fitting and is not a candidate for champion. It is the standard benchmark for a one-day-ahead forecast.

**Classification.** Unhealthy days are 0.43% of test rows, so accuracy is meaningless: predicting "Healthy" every day would score 99.6%. We report precision, recall and F1 for the Unhealthy class, plus ROC-AUC and PR-AUC. PR-AUC is the main ranking metric: its chance level equals the positive rate, and it falls sharply when a model raises false alarms among the many healthy days, which ROC-AUC hides. Each classifier's threshold maximizes F1 on validation and is applied unchanged to test.

**Segments.** Errors are also broken down by season, by region and for extreme days. We define an extreme day as PM2.5 ≥ 35.5 µg/m³; the proposal wrote "> 35.5", and we use "≥" to match the AQI category boundary.

## 10. Success Criteria

The proposal's five success criteria, quoted word for word:

1. **Variance Explained Target:** The top-performing predictive model achieves R² ≥ 0.85 on the unobserved chronological test set.
2. **Error Reduction Target:** The champion model demonstrates at least a 15% reduction in RMSE relative to the historical seasonal baseline model.
3. **Absolute Accuracy Target:** MAE remains below 20% of the test set's mean PM2.5 concentration.
4. **Pattern Identification:** The analysis successfully isolates at least three statistically significant environmental/temporal features driving elevated pollution levels.
5. **Spatial-Temporal Insights:** Demonstrates statistically significant seasonal and geographic variance across target U.S. regions.

Table 3 scores each one from the frozen metrics. Three were met and two were not.

| #   | Criterion                 | Measured                                                                    | Target            | Verdict   |
|:----|:--------------------------|:----------------------------------------------------------------------------|:------------------|:----------|
| 1   | Variance Explained Target | Champion (XGBoost) test R² = 0.355                                          | R² ≥ 0.85         | Not met   |
| 2   | Error Reduction Target    | RMSE 6.78 → 5.50: 18.9% reduction                                           | ≥ 15% reduction   | Met       |
| 3   | Absolute Accuracy Target  | MAE 2.43 / test mean 7.74 = 31.4%                                           | < 20%             | Not met   |
| 4   | Pattern Identification    | 10 non-history features (5 under the strict reading)                        | ≥ 3 features      | Met       |
| 5   | Spatial-Temporal Insights | Kruskal–Wallis p = 0 for season and region (below floating-point underflow) | p < 0.05 for both | Met       |

: Table 3. Success-criteria scorecard (test set, July–December 2024).

**Variance Explained Target: Not met.** The champion, XGBoost, was chosen by the lowest validation RMSE. Its test R² is 0.355, and the best test R² of any model is 0.463 (Ridge), so the target would have been missed whichever model was chosen. For a one-day-ahead forecast of a noisy, heavy-tailed daily series, 0.85 was not realistic (Section 11).

**Error Reduction Target: Met.** Test RMSE fell from 6.78 (seasonal baseline) to 5.50, an 18.9% reduction. A monthly climatology cannot see yesterday's value, so any model with lag features clears this bar easily.

**Absolute Accuracy Target: Not met.** The champion's MAE of 2.43 µg/m³ is 31.4% of the test mean (7.74 µg/m³), against a target below 20%. Low concentrations make this hard: a 2–3 µg/m³ miss is small in absolute terms but large relative to a mean under 8.

**Pattern Identification: Met** (with caveats). Under the rule recorded in the evaluation notebook, a feature counts if it is in the champion's top 10 non-history features by permutation importance and has an OLS p < 0.05 with HC1 (heteroskedasticity-robust) errors. 10 features qualify (Table 4); under a stricter reading (top 10 of *all* features), 5 qualify, and the verdict is the same. Significance is close to automatic here: the OLS fit uses 214,897 training rows, where even tiny associations have p far below 0.05. HC1 errors also do not account for correlation between days at the same site or between sites on the same day, so these p-values overstate certainty. Requiring permutation importance above twice its standard deviation leaves four features (o3_lag1, rh_lag1, no2_lag1, co_lag1), still ≥ 3; for 5 of the 10, the standard deviation is at least as large as the importance. Direction matters too: 7 of the 10 are negative associations (higher values go with *lower* next-day PM2.5), so "elevated pollution" fits only the rest. The coefficients are per unit of each feature with the PM2.5 lags held fixed: ozone's is per ppm, so 0.01 ppm more ozone the day before goes with 0.13 µg/m³ lower PM2.5 the next day. Temperature is positively correlated with next-day PM2.5 on its own (ρ = 0.17) but its coefficient turns negative once recent PM2.5 and the other features are held fixed, so the positive correlation does not carry over to the conditional model. The magnitudes are modest. Shuffling yesterday's PM2.5 alone raises RMSE by 1.78 µg/m³; the largest non-history feature raises it by 0.051 µg/m³. The covariates are associated with next-day PM2.5, far more weakly than recent PM2.5.

| Feature            |   Permutation importance (µg/m³) |   Rank (all features) |   OLS coefficient | Direction   |   p (HC1) |
|:-------------------|---------------------------------:|----------------------:|------------------:|:------------|----------:|
| lat                |                           0.0514 |                     2 |           -0.0254 | −           |   6.7e-08 |
| o3_lag1            |                           0.0384 |                     4 |          -13.4898 | −           |   3.1e-14 |
| doy_sin            |                           0.0269 |                     6 |           -0.4775 | −           |   1.6e-50 |
| rh_lag1            |                           0.0246 |                     7 |           -0.0202 | −           |   5.1e-86 |
| no2_lag1           |                           0.0145 |                    10 |            0.0285 | +           |   3.3e-11 |
| temp_lag1          |                           0.0144 |                    11 |           -0.0204 | −           |   3.4e-67 |
| v_lag1             |                           0.0066 |                    13 |           -0.0637 | −           |   6.7e-39 |
| u_lag1             |                           0.0047 |                    14 |           -0.0235 | −           |   7.8e-08 |
| co_lag1            |                           0.0030 |                    16 |            0.9613 | +           |   3.8e-05 |
| region_Ohio_Valley |                           0.0019 |                    17 |            0.4844 | +           |   8.3e-04 |

: Table 4. Non-history features counted for criterion 4: permutation importance on the champion (increase in test RMSE) and OLS with HC1 standard errors on the training split. Coefficients are per unit of each feature (ozone and CO in ppm, NO₂ in ppb, temperature °F, humidity %, wind knots), conditional on all other features, including the PM2.5 lags. Direction is the coefficient's sign.


| Factor   |   Groups |       n |      H | p             |    ε² |
|:---------|---------:|--------:|-------:|:--------------|------:|
| Season   |        4 | 349,428 |  8,688 | 0 (underflow) | 0.025 |
| Region   |        9 | 349,428 | 17,578 | 0 (underflow) | 0.050 |

: Table 5. Kruskal–Wallis tests on all cleaned site-days. ε² = H/(n−1).

**Spatial-Temporal Insights: Met.** Both Kruskal–Wallis tests reject equal distributions (Table 5), but with 349,428 site-days any visible difference is significant, and the differences are small: season explains about 2.5% of the rank variance (ε² = 0.025) and region about 5.0% (ε² = 0.050). Median PM2.5 ranges from 4.25 µg/m³ (Northern Rockies and Plains) to 7.95 µg/m³ (South) across regions, and from 5.75 (Spring) to 7.40 (Summer) across seasons. Most variation is between days and sites within the same region and season.

## 11. Failure Criteria

**Unmet criteria.** Two success criteria were not met: variance explained (R² 0.355 against 0.85) and absolute accuracy (MAE 31.4% of the mean against 20%). Of the proposal's four failure conditions, one occurred: the champion's test R² is below 0.50 (Table 6).

| Failure condition (proposal)                                 | Occurred   | Evidence                                                     |
|:-------------------------------------------------------------|:-----------|:-------------------------------------------------------------|
| Predictive models fail to outperform the historical baseline | No         | every learned model beat the baseline (RMSE 6.78); best 5.02 |
| Test R² < 0.50                                               | Yes        | champion test R² 0.355                                       |
| A key region had to be excluded                              | No         | all 9 regions present in the data and on the panel           |
| No coherent links between variables and PM2.5                | No         | 10 qualifying non-history associated factors                 |

: Table 6. Failure conditions from the proposal and whether each occurred.

**What did not work.** *Model selection did not carry over to test.* The five learned models were nearly tied on validation (RMSE 4.086 to 4.138); XGBoost won that near-tie but ranked behind Ridge and linear regression on test. *The tuned models did not clearly beat persistence.* Persistence has a lower test RMSE (5.05) than the champion (5.50), while the champion keeps a lower MAE (2.43 against 2.63): the models are better on ordinary days and worse on the largest spikes. *Every model predicts extreme days badly.* On the 189 test site-days at or above 35.5 µg/m³ the champion's RMSE is 65.7, against 3.40 on other days (Section 14).

**What we learned.** In these data, next-day PM2.5 behaves mostly like persistence plus noise; the t−1 weather and co-pollutant values add a little information but cannot anticipate the onset of a smoke episode. Tree ensembles cannot predict beyond the range of values they were trained on, which cost them on test (Section 14). R² ≥ 0.85 for one-day-ahead site-level forecasts was too ambitious, and the proposal should have included a persistence benchmark from the start.

**No contingency runs.** The proposal listed contingency strategies (feature expansion, narrower scope, target reformulation). We ran none of them after seeing the test scores. The classification task, also listed as a contingency, was planned from the start as goal 5.

## 12. Project Timeline

**Milestones.** Proposal submitted October 7; dataset approved by the instructor, with conditions, October 15; midpoint check-in November 4; presentations the weeks of December 7 and December 14. The final end-to-end run that produced the metrics, tables and figures in this report took place on December 16. It followed the proposal's order (extraction, cleaning, EDA, features, models, tuning, comparison, visualization, report), but as one scripted, gated run rather than separate weekly phases.

**Scope changes from the proposal.**

- **Instructor conditions (October 15):** a site subset with at least 250,000 cleaned observations, simple models first with training times recorded, a chronological split, lags and rolling values from past data only, and no AQI as an input.
- **Prophet instead of LSTM** for model 8 (Section 8).
- **18-site panel:** SARIMA and Prophet were fit on 18 sites, two per region, rather than all 248, because both fit one series at a time.
- **One-day horizon** for every forecast.
- **Year-long validation window:** the proposal suggested training on 2021–2023 and validating in "mid 2024". We trained on 2021-01-01 to 2023-06-30 and validated on 2023-07-01 to 2024-06-30, so validation covers every season once; the test set is 2024-07-01 to 2024-12-31.
- **Minor changes:** HistGradientBoosting for gradient boosting; box plots only (no violin plots); no pollutant-ratio features; a binary Unhealthy label rather than multiclass AQI; seaborn, geopandas, TensorFlow and Colab were not needed.
- **Cuts:** none of the planned deadline cuts was needed. Every planned model, figure and check ran.

## 13. Implementation Details

**Cleaning.** Rows were deduplicated in a fixed order: (a) keep one exceptional-event type per sample, in the priority Included > None > Excluded; (b) drop rows that differ only in pollutant standard; (c) keep the best sample duration per site-day, in the priority 24-hour > 24-hour block average > 1-hour, where a 1-hour day needs at least 18 hourly observations (this dropped 20,630 partial days); (d) average across instruments. Values in [-5, 0) were set to 0 (4,199 values); values below -5 or above 1,000 were dropped (7 and 0). Values more than 3×IQR outside their site's quartiles were flagged (18,280) but kept, and the flag is never a model input. Exceptional events such as smoke days were kept. A site qualified if it had valid data on at least 85% of the 1,461 days; 635 of 1,078 sites did. Table 7 shows the row count after each step.

::: floatr

| Step                                                          |      Rows |
|:--------------------------------------------------------------|----------:|
| raw rows (4 x daily_88101)                                    | 3,242,020 |
| Parameter Code == 88101                                       | 3,242,020 |
| contiguous US (drop AK, HI, PR, VI, GU, MP, AS, CC, 80)       | 3,168,936 |
| (a) one Event Type per sample                                 | 3,168,559 |
| (b) drop Pollutant Standard duplicates                        | 3,168,559 |
| (c) best Sample Duration per site-day (1 HOUR needs >=18 obs) | 1,507,664 |
| (d) mean across POCs -> site-days                             | 1,173,483 |
| tidy: parsed dates, unique (site, date), sorted               | 1,173,483 |
| outliers: drop < -5 or > 1000 (clamp [-5,0) to 0)             | 1,173,476 |
| sites with >= 85% of 1461 days valid                          |   894,948 |
| subset: allocated sites (seed 42)                             |   349,428 |

: Table 7. Cleaning funnel. Step (c) is the large drop because most site-days were reported under several durations.

:::

**Subset.** The eligible sites average r̄ = 1409.4 rows each, so the target of 350,000 rows needs K = round(350,000/r̄) = 248 sites. Each region first received min(5, eligible) sites; the remaining slots were split in proportion to eligible counts, and sites were drawn with seed 42 (Table 8). The result, 349,428 rows, fell inside the 300,000–400,000 target band, so no adjustment was needed.

|                |   Northwest |   West |   Southwest |   Northern Rockies and Plains |   Upper Midwest |   Ohio Valley |   South |   Southeast |   Northeast |
|:---------------|------------:|-------:|------------:|------------------------------:|----------------:|--------------:|--------:|------------:|------------:|
| Eligible sites |          25 |    102 |          57 |                            43 |              62 |           102 |      67 |          65 |         112 |
| Sites selected |          12 |     38 |          23 |                            18 |              24 |            38 |      27 |          26 |          42 |

: Table 8. Sites eligible and selected per NOAA climate region.

**Covariates and wind.** For each covariate file we kept one sample duration (1-hour if present) and averaged across instruments. Wind speed *ws* and direction *θ* became *u* = −*ws*·sin θ and *v* = −*ws*·cos θ at the site; the county fallback averages *u* and *v*, never degrees, because direction is circular. The join key is the zero-padded state, county and site code plus the date.

**Features and leakage control.** Each site was reindexed to a daily calendar before computing lags, so "lag 1" is always the previous calendar day, not the previous available row. Rolling statistics use `shift(1)` before the window, with minimum counts of 2 (3-day) and 4 (7-day). Rows missing the target or the t−1 value were dropped; other missing values were filled with the training-split median and flagged, and the medians stay fixed when the final models are refit on train plus validation. Scalers are fit on train for tuning and refit on train plus validation for the final model. Scripted checks verified all of this: a recompute of 200 random rows; a *future-perturbation test*, in which adding 1,000 µg/m³ to every value after a cutoff left every earlier feature unchanged; imputation medians equal to train-only medians; and an exact feature list with no AQI and no same-day value.

**Final configurations.** Section 17 lists the configuration chosen for each regression model by validation RMSE (Table 15). SARIMA searched *p*, *q* ∈ {0, 1, 2} by AIC with *d* = 0, a constant, seasonal order (1,0,1,7) and annual Fourier terms (*K* = 2). The chosen orders were (1, 0, 2) at 9 sites, (2, 0, 2) at 8 sites, (0, 0, 2) at 1 site; no site needed the fallback order. Prophet used weekly and yearly seasonality with yesterday's PM2.5 as a regressor.

**Test discipline.** Before a model touched the test set, its final configuration and a hash of it were recorded (a *test-once flag*); scoring it again under a different configuration would stop the run. The three model notebooks ran in parallel after the features were built.

## 14. Experimentation and Results

### Regression on the full test set

Table 9 compares the six regression models and the persistence reference on all 43,574 test site-days from 246 sites; Figure 2 shows the same comparison as bars.

| Model                       |   Val RMSE |   Test RMSE |   Test RMSE excl. 2 days |   MAE |    R² |   MAPE (%) |   MedAE |   Fit (s) |   Tuning (s) |
|:----------------------------|-----------:|------------:|-------------------------:|------:|------:|-----------:|--------:|----------:|-------------:|
| Seasonal baseline           |      5.475 |       6.784 |                    5.286 | 3.604 | 0.019 |     65.218 |   2.677 |      0.03 |         0.03 |
| Linear regression           |      4.111 |       5.022 |                    3.870 | 2.487 | 0.462 |     40.858 |   1.738 |      0.55 |         0.47 |
| Ridge                       |      4.111 |       5.021 |                    3.869 | 2.487 | 0.463 |     40.854 |   1.736 |      0.25 |         0.83 |
| Random forest               |      4.138 |       5.323 |                    3.833 | 2.441 | 0.396 |     39.946 |   1.677 |     78.76 |       352.25 |
| HistGradientBoosting        |      4.095 |       5.535 |                    3.804 | 2.450 | 0.347 |     39.915 |   1.691 |      3.33 |        19.27 |
| XGBoost                     |      4.086 |       5.499 |                    3.786 | 2.429 | 0.355 |     39.698 |   1.679 |      1.05 |         4.56 |
| Persistence reference (t−1) |          — |       5.052 |                        — | 2.633 | 0.456 |     40.110 |   1.700 |         — |            — |

: Table 9. Full test set (n = 43,574 site-days), models 1–6 and the persistence reference; µg/m³ except R² and MAPE. Val RMSE picked the champion. Test RMSE excl. 2 days is the post-hoc diagnostic described below. Fit is the final refit on train+validation; tuning is summed over the grid.

Every learned model clearly beats the seasonal baseline, whose R² of 0.019 shows that a monthly average explains almost none of the day-to-day variation. The learned models were almost tied on validation, so the choice of champion was close. On test, the two linear models have the lowest RMSE and the highest R² (0.463), while the three tree ensembles have the lowest MAE and MedAE: the linear models do better on the largest values and the trees on typical days. Persistence sits between the two groups on RMSE. For the champion, a typical forecast misses by about 39.7% of the observed value (MAPE), and half of all forecasts are within 1.68 µg/m³ (MedAE). Every model's RMSE rises from validation to test, more for the trees than for the linear models, which reverses their order.

![Figure 2. Test RMSE and MAE by model on the full test set (left) and the 18-site panel (right).](eval_rmse_mae_bar.png){height=2.0in}

In Figure 2, the gap between the baseline and everything else is the main feature; the learned models differ from each other by much less than they differ from the baseline. On the panel (right), SARIMA and Prophet fall in the same band as the regression models.

**Training times.** The instructor asked us to start with simple models and time them (last two columns of Table 9). The linear models refit in under a second. Random forest took 78.8 s for the final fit and 352.3 s for its grid, with no accuracy gain over XGBoost, which refit in about a second. On the panel, SARIMA took a median 13.2 s per site (including the order search) and Prophet 0.26 s.

### Why the ranking flips: two out-of-range days

The largest PM2.5 value in the training and validation data is 302.5 µg/m³. Two test site-days exceeded it, both at site 250092006 in Essex County, Massachusetts: November 9 (321.9 µg/m³) and November 10 (833.8 µg/m³). A tree ensemble's prediction is an average of training targets, so it cannot go above the range it has seen. On the second day XGBoost predicted 46.2 µg/m³, while ridge, extrapolating linearly from yesterday's 321.9, predicted 224.1. Because RMSE squares errors, these two rows out of 43,574 move the totals noticeably. The "excl. 2 days" column of Table 9 recomputes the saved test predictions without them. This is a post-hoc diagnostic only: nothing was refit, the scorecard uses the full test set, and no verdict changes. Without the two rows, XGBoost has the lowest RMSE (3.786, R² 0.506) and the validation ranking holds. So the model comparison on this test period depends on a few days, but the R² target was not missed because of them: even without them, no model comes near 0.85.

### Panel comparison with SARIMA and Prophet

Table 10 compares all eight models on the 18-site panel (3,284 test site-days).

| Model                       |   RMSE |   MAE |    R² |   MAPE (%) |   MedAE |
|:----------------------------|-------:|------:|------:|-----------:|--------:|
| Seasonal baseline           |  5.919 | 3.998 | 0.050 |     69.002 |   2.907 |
| Linear regression           |  4.299 | 2.743 | 0.499 |     41.193 |   1.836 |
| Ridge                       |  4.298 | 2.742 | 0.499 |     41.186 |   1.838 |
| Random forest               |  4.230 | 2.672 | 0.515 |     39.719 |   1.762 |
| HistGradientBoosting        |  4.231 | 2.684 | 0.515 |     40.053 |   1.770 |
| XGBoost                     |  4.207 | 2.665 | 0.520 |     39.722 |   1.777 |
| SARIMA                      |  4.330 | 2.738 | 0.492 |     40.994 |   1.815 |
| Prophet                     |  4.482 | 2.892 | 0.456 |     39.361 |   1.931 |
| Persistence reference (t−1) |  4.725 | 2.891 | 0.395 |     40.310 |   1.800 |

: Table 10. Panel test set (18 sites, two per region, n = 3,284): all eight models and the persistence reference.

On the panel, XGBoost has the lowest RMSE (4.207). The tree models, linear models and SARIMA (4.330) are within 0.12 µg/m³ of each other, a gap too small to read as a real difference without intervals (Section 18). Prophet (4.482) is clearly behind SARIMA but still ahead of persistence (4.725). The out-of-range site is not on the panel, which is why the trees lead here. On these 18 sites, fitting SARIMA or Prophet per site did not beat one pooled XGBoost model.

### Errors by season, region and extreme days


::: floatr

| Season   |   XGBoost |   Ridge |   Persistence |
|:---------|----------:|--------:|--------------:|
| Summer   |      3.97 |    4.00 |          4.42 |
| Fall     |      6.72 |    5.87 |          5.67 |
| Winter   |      3.95 |    4.09 |          4.28 |

: Table 11. Test RMSE (µg/m³) by season for the champion, ridge and persistence (all models: `outputs/tables/eval_segments_season.csv`).

:::

The test period covers only July–December, so "Winter" means December alone and there is no spring (Table 11). Fall is the hardest season for every model (champion RMSE 6.72, against 3.97 in Summer and 3.95 in Winter). Fall contains the out-of-range November days, and it is the only season where persistence (5.67) beats both ridge (5.87) and XGBoost.
By region (Figure 3), XGBoost has the lowest RMSE of the five learned models in 5 of the 9 regions, ranging from 2.68 µg/m³ in the Southeast to 10.19 µg/m³ in the Northeast. The Northeast decides the overall ranking: the champion's RMSE there (10.19) is well above ridge (8.41) and persistence (7.54). Elsewhere its largest errors are in the Northern Rockies and Plains and the West, where summer smoke episodes are common. A per-site residual figure (`outputs/figures/eval_residuals_sites.png`) was made but is omitted here to save space.

![Figure 3. Test RMSE by NOAA climate region for the baseline, ridge, the champion and persistence.](eval_error_by_region.png){height=1.85in}


::: floatr

| Model                       |   RMSE, extreme (≥ 35.5) |   RMSE, not extreme |
|:----------------------------|-------------------------:|--------------------:|
| Seasonal baseline           |                    73.75 |                4.75 |
| Linear regression           |                    55.38 |                3.46 |
| Ridge                       |                    55.39 |                3.46 |
| Random forest               |                    61.58 |                3.46 |
| HistGradientBoosting        |                    66.06 |                3.43 |
| XGBoost                     |                    65.70 |                3.40 |
| Persistence reference (t−1) |                    48.01 |                3.95 |

: Table 12. Test RMSE (µg/m³) on extreme days (PM2.5 ≥ 35.5) and on all other days.

:::

Table 12 isolates the 189 extreme site-days. Every model's RMSE on them is an order of magnitude larger than on ordinary days. Persistence is the least bad on extremes (48.0), likely because a smoke episode usually lasts several days and yesterday's value already reflects it; the learned models pull predictions toward typical values.

### Classification of Unhealthy days

Table 13 gives test results for the four classifiers. Each threshold was chosen on validation (342 Unhealthy days out of 87,346); the test set has 189 out of 43,574.

| Classifier          |   Threshold (from val) |   Precision |   Recall |    F1 |   ROC-AUC |   PR-AUC |   TP |   FP |   FN |
|:--------------------|-----------------------:|------------:|---------:|------:|----------:|---------:|-----:|-----:|-----:|
| Persistence (t-1)   |                 34.000 |       0.434 |    0.487 | 0.459 |     0.939 |    0.354 |   92 |  120 |   97 |
| Logistic regression |                  0.994 |       0.390 |    0.354 | 0.371 |     0.953 |    0.269 |   67 |  105 |  122 |
| Random forest       |                  0.605 |       0.425 |    0.492 | 0.456 |     0.938 |    0.432 |   93 |  126 |   96 |
| XGBoost             |                  0.914 |       0.372 |    0.545 | 0.442 |     0.940 |    0.422 |  103 |  174 |   86 |

: Table 13. Test results for the Unhealthy class. Logistic, RF and XGBoost thresholds are probabilities; persistence's is yesterday's PM2.5 in µg/m³.

XGBoost, chosen by validation PR-AUC, reaches a test PR-AUC of 0.422, about 97 times the 0.43% positive rate, and catches 54% of Unhealthy days. Random forest has a slightly higher test PR-AUC (0.432). The learned classifiers' thresholds are high because class weighting pushes their scores up; the scores rank days but are not calibrated probabilities. Persistence, flagging a day whenever yesterday was at or above 34.0 µg/m³, has the best F1 (0.459 against 0.442): the trained classifiers rank days better overall but do not beat the simple rule at its chosen operating point. XGBoost misses 86 Unhealthy days against 174 false alarms (Section 20 discusses that trade-off).

![Figure 4. ROC (left) and precision–recall (right) curves of the four classifiers on the test set.](eval_roc_pr.png){height=1.75in}

Figure 4 shows why we rank classifiers by PR-AUC. All four ROC curves look excellent (AUC 0.938–0.953) because there are so many healthy days. The precision–recall panel separates them: at low recall the two tree models keep far higher precision than persistence, and at higher recall all three converge. Logistic regression has the best ROC-AUC but the worst PR curve.

## 15. Validation and Test Cases

**Splits.** The data were split by date, never at random (Table 14). Validation covers one full year so that tuning sees every season, and the test set is the last six months of 2024. The splits differ: training contains the 2021 and 2023 smoke summers, so its Unhealthy rate (0.79%) is 2.0 times validation's (0.39%) and 1.8 times test's (0.43%), and its mean is higher. The test set has no spring, so its season mix differs from both earlier splits.

| Split   |    Rows |   Mean PM2.5 (µg/m³) | Unhealthy rate   | First date   | Last date   |
|:--------|--------:|---------------------:|:-----------------|:-------------|:------------|
| train   | 214,897 |                8.091 | 0.79%            | 2021-01-02   | 2023-06-30  |
| val     |  87,346 |                7.367 | 0.39%            | 2023-07-01   | 2024-06-30  |
| test    |  43,574 |                7.737 | 0.43%            | 2024-07-01   | 2024-12-31  |

: Table 14. Chronological splits of the modeling table. Training starts 2021-01-02, not 2021-01-01: the first day has no previous-day value.

**Tuning and test discipline.** Hyperparameters, thresholds and the champion were chosen on validation alone, with no cross-validation (shuffled folds would leak future days into training). Final models were refit on train plus validation and scored on test once, under the configuration recorded by their test-once flags (Section 13). We report point estimates without significance tests on model differences.

**One-step forecasting for SARIMA and Prophet.** Both models predict each test day from observations up to the day before. A scripted check confirmed this: at site 420710007, on 5 random test dates, every later observation was set to missing and the date re-predicted. The largest change was 0 for SARIMA and 8.9e-16 µg/m³ for Prophet, which is floating-point rounding, so neither model sees future values.

**Scripted checks.** Checks after every step verified, among other things, that no feature used future or same-day information, that every test row had a finite prediction, and that every reported metric recomputes from the saved predictions. All 33 recorded check runs before this report passed. The logs are in `outputs/logs/`.

Reproducibility re-run: all seven notebooks were run again from the raw zips into a separate folder (outputs_rerun/), and Gate 11 compared the 1565 numeric values that the two metrics.json files share, leaving out the wall-clock timings on its exclusion list. Gate 11 FAILED, but only on 3 wall-clock timing keys that its exclusion list did not cover: lanes.clf.runtime_seconds (original 111.5, re-run 116); lanes.eda.runtime_seconds (original 4.3, re-run 4.6); lanes.ts.fit_wall_seconds (original 46.2, re-run 48.2). All model metrics reproduced: every other value matched within a relative 1e-6. The core counts matched, the frozen files were unchanged since the metrics-frozen commit, and the re-run wrote one test-once flag per model.

**Baselines.** Every model is compared with two references, the seasonal baseline named in the proposal and the persistence forecast; both appear in every results table.

**Representative test cases.** We looked at two windows of the national daily mean over all test sites: the 7-day window with the highest national mean in the test period, 2024-07-22 to 2024-07-28 (Figure 5), and an ordinary fortnight in December, 2024-12-08 to 2024-12-21 (Figure 6).

::::: {.pair style="width: 90%; margin-left: auto; margin-right: auto"}
::: {style="flex: 2.110 1 0"}

![Figure 5. Peak week, 2024-07-22 to 2024-07-28: observed national mean PM2.5 and next-day forecasts.](eval_window_peak_7day.png)

:::
::: {style="flex: 2.110 1 0"}

![Figure 6. Ordinary fortnight, 2024-12-08 to 2024-12-21: observed national mean PM2.5 and next-day forecasts.](eval_window_ordinary_14day.png)

:::
:::::

In the peak week (Figure 5), the national mean stays within a narrow band (10.5 µg/m³ on average): averaging over 246 sites smooths out local episodes, so national-scale peaks are mild. XGBoost tracks the level and lags the jump on the 27th by one day, as persistence does, while the seasonal baseline stays flat. Site-level RMSE in this week is 4.61 for XGBoost against 6.43 for the baseline. In the ordinary fortnight (Figure 6), XGBoost follows the shape of the series but sits above it on most days. Its national-mean RMSE (0.80) is slightly worse than persistence (0.78); at site level it is 3.80, against 4.35 for persistence and 4.52 for the baseline.

## 16. Graphs, Plots, and Performance Figures

Exploratory figures first, then performance figures; concentrations are daily means in µg/m³.

![Figure 7. National daily mean PM2.5 across the 248 sites, 2021–2024, with a 30-day rolling mean.](figs/eda_national_daily.png){height=1.8in}

Figure 7 shows a typical level near the overall mean of 7.87 µg/m³ with a mild summer rise and no long-term trend. Two large episodes stand out: summer 2021, and the June 2023 Canadian wildfire smoke, which coincides with the national mean's four-year high. They are why the training split has the highest Unhealthy rate.

![Figure 8. Daily PM2.5 by NOAA climate region and season (boxes: quartiles; whiskers: 1.5×IQR; outliers not drawn).](figs/eda_season_region.png){height=1.95in}

Figure 8 breaks the data down by region and season. Summer has the highest median in 7 of the 9 regions. The Northwest's median is highest in fall and winter (6.7 and 6.7 µg/m³, against 5.0 in summer). The West's fall, summer and winter medians are similar (6.4–6.9), but its winter and fall days spread much higher (75th percentile 12.4 and 11.5 µg/m³), consistent with winter inversions and residential wood smoke. The Northern Rockies and Plains have the lowest typical values but tall summer whiskers. The highest Unhealthy share for any region-season is 2.6% (Northern Rockies and Plains, Summer). The boxes overlap heavily, which matches the small ε² values in Section 10.

::::: {.pair}
::: {style="flex: 1.989 1 0"}

![Figure 9. Mean PM2.5 by monitoring site, 2021–2024 (longitude/latitude scatter).](figs/eda_map_mean.png)

:::
::: {style="flex: 1.966 1 0"}

![Figure 10. Share of days at or above 35.5 µg/m³ by monitoring site.](figs/eda_map_unhealthy_share.png)

:::
:::::

Figure 9 shows the spatial pattern. The highest site means are in California's San Joaquin Valley: the top 4 sites are in Fresno, Kern and Kings counties, with means of 13.6–15.2 µg/m³. The lowest is in Wyoming (2.29 µg/m³), and the East is moderately and evenly elevated. Figure 10 shows that Unhealthy days are concentrated in a few places: the same San Joaquin Valley sites have the highest shares, up to 7.2% of days, followed by sites in southern Oregon, far-northern California and western Montana, while most eastern sites have almost none. Average level and frequency of unhealthy days are related but not the same; several mid-level western sites have more unhealthy days than higher-mean sites in the South.

![Figure 11. Spearman rank correlations between same-day PM2.5, yesterday's PM2.5 and the covariates (all site-days with both values).](figs/eda_spearman.png){height=3.7in}


![Figure 12. STL decomposition (period 365 days) of PM2.5 at the most complete panel site, 191530030 (Upper Midwest).](figs/eda_stl.png){height=3.2in}

Figure 11 shows that yesterday's PM2.5 is by far the strongest correlate of today's (ρ = 0.68). Among same-day covariates, CO (ρ = 0.39) and NO₂ (0.35) track PM2.5, consistent with shared combustion sources. Temperature is weakly positive (0.25), the east–west wind component weakly negative (-0.16), and ozone uncorrelated (0.00). These are same-day correlations; the models only see the previous day's covariates, which carry less information. In Figure 12, the trend at this Upper Midwest site carries only 3% of the variance, against 58% for the residual and 34% for the seasonal part, which absorbs the recurring summer spikes including the June 2023 smoke. Most day-to-day variation is irregular, which limits how much any model built on calendar and seasonal structure can explain.

![Figure 13. Observed vs predicted PM2.5 for the champion on the test set (hexbin, log color scale). Axes stop at the 99.9th percentile; 69 of the 80 hidden site-days are under-predicted.](eval_obs_vs_pred.png){height=3.0in}


![Figure 14. Permutation importance on the champion (increase in test RMSE when a feature is shuffled; 20,000 test rows, 5 repeats). The top bar shuffles all 15 PM2.5 history features together (7 lags and 8 rolling statistics); the legend's “14” is a labelling error in the figure.](eval_feature_importance.png){height=3.7in}

Figure 13 shows that the champion's forecasts fit the dense cloud of ordinary days well, but for higher observed values the cloud falls increasingly below the diagonal: high days are under-predicted, as in the extreme-day results of Section 14. Figure 14 shows that shuffling yesterday's PM2.5 raises RMSE by 1.78 µg/m³, and shuffling all 15 PM2.5 history features together raises it by 1.91. Everything else is an order of magnitude smaller; latitude, the 7-day and 3-day maxima, ozone, day of year and humidity follow. The large error bar on latitude means its importance varies between repeats, likely because it partly stands in for a site's region.

## 17. Optimization Techniques Used, if Applicable

**Hyperparameter search.** Each regression model was tuned by grid search on the validation year, keeping the configuration with the lowest validation RMSE (Table 15).

| Model                |   Configs | Grid searched                                                                 | Chosen (final fit)                                               |   Best val RMSE |   Worst val RMSE |
|:---------------------|----------:|:------------------------------------------------------------------------------|:-----------------------------------------------------------------|----------------:|-----------------:|
| Ridge                |         4 | alpha ∈ {0.1, 1, 10, 100}                                                     | alpha=100                                                        |          4.1112 |           4.1115 |
| Random forest        |         6 | max_depth ∈ {12, 20, None}; min_samples_leaf ∈ {1, 5}                         | max_depth=20, min_samples_leaf=5, n_estimators=200               |          4.1380 |           4.2297 |
| HistGradientBoosting |         8 | learning_rate ∈ {0.05, 0.1}; max_iter ∈ {300, 600}; max_leaf_nodes ∈ {31, 63} | learning_rate=0.05, max_iter=600, max_leaf_nodes=31              |          4.0948 |           4.2181 |
| XGBoost              |         4 | learning_rate ∈ {0.05, 0.1}; max_depth ∈ {6, 8}                               | learning_rate=0.05, max_depth=6, n_estimators=130, subsample=0.8 |          4.0857 |           4.1289 |

: Table 15. Regression grids searched on validation (only the varied hyperparameters; the seasonal baseline and linear regression have one configuration each), the configuration chosen for the final fit (XGBoost's tree count is the early-stopping best iteration + 1), and the best and worst validation RMSE.

The grids made small differences. Across ridge's four α values, validation RMSE changed only in the fourth decimal (4.1115 to 4.1112): with 61 features and 214,897 training rows, regularization has almost nothing to correct. For random forest, larger leaves (`min_samples_leaf` = 5) helped at every depth. For HistGB and XGBoost, the smaller learning rate won.

**Early stopping.** XGBoost trained up to 1,000 trees and stopped once validation error had not improved for a fixed number of rounds. The best configuration stopped at iteration 129, and the final model was refit with 130 trees. HistGB's built-in early stopping was turned off because it holds out a random subset of rows, which would mix dates and break the chronological design; its iteration count was tuned in the grid instead.

**Class imbalance.** Logistic regression and random forest used balanced class weights; XGBoost weighted positives by the train ratio of negatives to positives (146.5). Each classifier was tuned on validation PR-AUC over at most four configurations (13 in total), and its threshold was set to maximize validation F1 and kept fixed for test.

**Subsetting.** Using 248 of the 635 eligible sites kept the largest grid (random forest) to 5.9 minutes. No feature selection or dimensionality reduction was applied.

## 18. Constraints, Standards, and Limitations

- **Compute and time.** Everything ran on one desktop computer, hence the site subset, the 18-site panel for SARIMA and Prophet, and small grids (which, given how close the validation scores were, likely cost little).
- **AQI standard.** The Unhealthy label uses 35.5 µg/m³, the lower boundary of "Unhealthy for Sensitive Groups" in EPA's 2024 AQI revision (U.S. EPA, 2024), which lowered the Good/Moderate boundary to 9.0 µg/m³ but left 35.5 unchanged. We use daily means, so this is a 24-hour label, not EPA's NowCast.
- **Uneven coverage.** Monitors cluster in cities and a few states; rural areas, tribal lands and much of the interior West are thinly covered, and the ≥85% completeness rule removes intermittent sites, which are more often rural. The results describe where monitors are, not the whole population or land area.
- **Associations, not causes.** All results are associations measured at monitor locations. They are not causal effects, and they do not measure the exposure of the population living around or between monitors.
- **County fallback.** 15%–28% of site-days, by covariate, use another monitor in the same county, which can be far away in large western counties.
- **Wind and scope.** Wind direction is a daily mean of components, which only approximates transport on a day when the wind shifts. The study covers the contiguous United States only, one day ahead, 2021–2024.
- **No uncertainty estimates; one test period.** There are no confidence intervals or significance tests on model differences, so differences of a few hundredths of µg/m³ should not be read as real. One six-month test period is a single draw, and the validation-to-test drop for every model shows how much results move between periods.
- **Wildfire days not modeled separately.** They are kept in the data and dominate the largest errors; a different smoke season could rank the models differently.
- **Near-automatic significance and dependence.** With hundreds of thousands of rows, p < 0.05 says little; effect sizes (ε², permutation importance) are the meaningful numbers. Both the Kruskal–Wallis tests and the OLS p-values treat site-days as independent, but days at the same site are autocorrelated and sites share weather and smoke on the same day, so the effective sample size is far smaller and the p-values overstate certainty.

## 19. Challenges and How They Were Addressed

- **Duplicate rows per site-day.** One site-day could appear under several instruments, durations, standards and event flags. We fixed a deduplication order (Section 13) and verified it by recomputing 20 random site-days from the raw zips; all 20 matched exactly.
- **Sparse covariates.** Gas and weather coverage was low at the site level, so we added the county fallback, then train-median imputation with missing flags. The ozone files have no one-hour duration; following the rule written in advance (most common duration), we used the 8-hour running average and logged the deviation.
- **Tooling fallbacks.** The plotly/kaleido image export timed out, so the maps are Matplotlib longitude/latitude scatters; Graphviz was not installed, so the block diagram is drawn in Matplotlib. Both were decided at setup, before any results existed.
- **STL decomposition.** With only four yearly cycles, the default robust STL left almost no residual variance at the series ends, so the final figure uses a non-robust fit with a simpler seasonal smoother.
- **Evaluation notebook and criterion 4.** The first run stopped on a coding error in the segments cell; later runs fixed it and added the strict criterion-4 count, with no change to any metric computation. "Statistically significant features driving elevated pollution" can be read several ways, so the rule was written into the notebook and the verdict checked under a stricter variant too.
- **SARIMA convergence.** 1 of 18 chosen SARIMA fits raised a convergence warning; its predictions were finite and passed the one-step check, so it was kept.
- **A disclosed slip.** During setup, a smoke test of the evaluation helpers computed the seasonal baseline and persistence on the test split. Nothing was tuned on those numbers, and the reported baseline is the separately refit model; we record it because it touched the test set early.
- **Unexpected results.** The champion lost to ridge and to persistence on test RMSE. We ran no new experiments after seeing the test scores and explained the result from the saved predictions (Section 14).

## 20. Ethics and Bias

- **Environmental justice and monitoring gaps.** Monitors are sparse in rural, tribal and many low-income areas, so a model trained on this network is least reliable where people already have the least information. Our completeness filter and subset can widen that gap. Any operational use should report where a forecast has nearby monitoring behind it.
- **Rare extremes.** The days that matter most for health are the rarest and the worst predicted. A model judged only on average error can look acceptable while missing smoke events, which is why we report extreme-day errors and recall separately.
- **Cost of false negatives.** A missed Unhealthy day means a sensitive person may not get a warning. The XGBoost classifier missed 86 of 189 Unhealthy test days at its chosen threshold; for a public alert, a lower threshold with more false alarms would likely be the better trade-off.
- **Not a replacement for official forecasts.** These course-project models, evaluated on one test period, should not replace AirNow or agency forecasts, which use emissions inventories, smoke models and expert review.
- **Misuse.** Aggregate "low average PM2.5" results could be cited to argue against monitoring or regulation in a region, even though health risk is concentrated in local extremes. The results are associations at monitor locations, not causal effects or population exposure, and should not be presented as either.
- **Privacy.** The data are public measurements from fixed government monitors and contain no personal information.

## 21. Team Contributions

- **Itay Shemesh:** data acquisition, cleaning and the preprocessing pipeline.
- **Quinn McCarthy:** system design, data storage and integration (covariate joins, processed data store) and pipeline architecture.
- **Both members:** modeling, analysis, the report and the slides.

**AI-Use Disclosure.** Claude Code assisted with the pipeline code, the slides and the drafting of this report in Markdown, and was used to check that the report's descriptions match the saved code and outputs. The air-quality cleaning, model fitting, metric calculations, and plots were produced by running the project's Python pipeline, not generated by the AI tool. Team members remain responsible for verifying the report and submitted results.

## 22. Conclusion and Future Work

**How does PM2.5 vary across seasons and locations?** The differences are clear but modest compared with day-to-day variation. Median PM2.5 is highest in the South and lowest in the Northern Rockies and Plains. The highest site means and the most frequent unhealthy days are in California's San Joaquin Valley and in western areas exposed to wildfire smoke. Summer is the highest season in 7 of the 9 regions; the Northwest's median is highest in fall and winter, and the West's winter and fall days spread highest. Both Kruskal–Wallis tests are significant, but season and region explain only about 2.5% and 5.0% of the rank variance.

**Which factors are associated with high PM2.5?** For next-day prediction, the dominant factor is recent PM2.5 itself, especially yesterday's value and the recent 3- and 7-day maxima. Location (latitude), time of year, and the previous day's ozone, humidity, NO₂, temperature and wind also contribute, each with a small association that survives the scorecard rule; the p-values are optimistic because daily values are correlated, and only four of these factors have permutation importance clearly above its noise. Their contribution to accuracy is an order of magnitude smaller, and 7 of the 10 go with lower, not higher, PM2.5. On the same day, CO and NO₂ track PM2.5 most closely, consistent with shared combustion sources. We measured association with next-day PM2.5 levels, not with Unhealthy days specifically; the classifiers' inputs were not analysed separately.

**How accurately can PM2.5 be forecast?** One day ahead, at a site, the champion (XGBoost) reaches a test RMSE of 5.50 µg/m³, MAE 2.43 and R² 0.355. That is an RMSE reduction of 18.9% relative to the seasonal baseline (6.78). It misses the proposal's R² and relative-MAE targets. Ridge regression had the best test RMSE, and simple persistence was hard to beat. The models are useful on typical days and weak at the onset of episodes. The best classifiers rank risky days better than persistence (PR-AUC 0.42 vs 0.35), but at the chosen thresholds persistence has a slightly higher F1 (0.46 vs 0.44).

**Future work.**

- Add inputs that see episodes coming: smoke-plume or fire-detection data (for example NOAA HMS), and weather *forecasts* for day *t* rather than observations from day *t−1*.
- Model the tails directly. Quantile or distributional regression would give a probability of exceeding 35.5 µg/m³ rather than a mean, and a model can be blended with persistence for the largest values.
- Use neighboring sites' t−1 values as spatial features, since smoke and pollution episodes move between nearby monitors.
- Evaluate over several rolling test periods with confidence intervals, so that model rankings do not hinge on a few days.

## 23. References

::: refs
Breiman, L. (2001). Random forests. *Machine Learning, 45*(1), 5–32. https://doi.org/10.1023/A:1010933404324

Chen, T., & Guestrin, C. (2016). XGBoost: A scalable tree boosting system. In *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining* (pp. 785–794). https://doi.org/10.1145/2939672.2939785

Cleveland, R. B., Cleveland, W. S., McRae, J. E., & Terpenning, I. (1990). STL: A seasonal-trend decomposition procedure based on loess. *Journal of Official Statistics, 6*(1), 3–73.

Harris, C. R., Millman, K. J., van der Walt, S. J., et al. (2020). Array programming with NumPy. *Nature, 585*, 357–362. https://doi.org/10.1038/s41586-020-2649-2

Hunter, J. D. (2007). Matplotlib: A 2D graphics environment. *Computing in Science & Engineering, 9*(3), 90–95. https://doi.org/10.1109/MCSE.2007.55

Karl, T. R., & Koss, W. J. (1984). *Regional and national monthly, seasonal, and annual temperature weighted by area, 1895–1983* (Historical Climatology Series 4-3). National Climatic Data Center, NOAA.

Kruskal, W. H., & Wallis, W. A. (1952). Use of ranks in one-criterion variance analysis. *Journal of the American Statistical Association, 47*(260), 583–621. https://doi.org/10.1080/01621459.1952.10483441

MacFarlane, J. (2024). *Pandoc: A universal document converter* [Computer software]. https://pandoc.org

McKinney, W. (2010). Data structures for statistical computing in Python. In *Proceedings of the 9th Python in Science Conference* (pp. 56–61). https://doi.org/10.25080/Majora-92bf1922-00a

Pedregosa, F., Varoquaux, G., Gramfort, A., et al. (2011). Scikit-learn: Machine learning in Python. *Journal of Machine Learning Research, 12*, 2825–2830.

Seabold, S., & Perktold, J. (2010). Statsmodels: Econometric and statistical modeling with Python. In *Proceedings of the 9th Python in Science Conference* (pp. 92–96). https://doi.org/10.25080/Majora-92bf1922-011

Taylor, S. J., & Letham, B. (2018). Forecasting at scale. *The American Statistician, 72*(1), 37–45. https://doi.org/10.1080/00031305.2017.1380080

U.S. Environmental Protection Agency. (n.d.). *Pre-generated data files: Daily summary data* [Data set]. AirData. Retrieved December 16, 2026, from https://aqs.epa.gov/aqsweb/airdata/download_files.html

U.S. Environmental Protection Agency. (2024). *Technical assistance document for the reporting of daily air quality – the Air Quality Index (AQI)* (EPA-454/B-24-002). Office of Air Quality Planning and Standards.

Virtanen, P., Gommers, R., Oliphant, T. E., et al. (2020). SciPy 1.0: Fundamental algorithms for scientific computing in Python. *Nature Methods, 17*, 261–272. https://doi.org/10.1038/s41592-019-0686-2

White, H. (1980). A heteroskedasticity-consistent covariance matrix estimator and a direct test for heteroskedasticity. *Econometrica, 48*(4), 817–838. https://doi.org/10.2307/1912934
:::
