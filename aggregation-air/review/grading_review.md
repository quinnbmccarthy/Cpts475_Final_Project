# Grading review: Aggregation Air final project (draft PDF)

Independent grader's review of the following files:
- `report/Final_Report_Aggregation_Air.pdf` (15 pages, draft)
- `slides/Aggregation_Air_Final_Presentation.pptx`, opened with python-pptx (15 slides; every slide has notes)
- `slides/slides_text.md`
- `outputs/metrics/metrics.json`
- `README.md`

I compared them with:
- the rubric: `docs/Timeline_and_Requirements.pdf`
- the template: `docs/Final_Project_Report_Template.pdf`
- the proposal: `docs/CPTS475_Project_Proposal.pdf`
- spec §0.8 and Step 9: `CPTS475_Final_Project_AI_Spec.md`

I rendered report pages 3, 5, 8, 10, 11 and 12 and looked at them, along with two slide figures. I did not render the slides themselves; slide layout was judged from shape geometry and font sizes. I did not run any code.

The following are known and are not reported as defects: the `<>` token in §15 (`<<LANE_R_RESULT>>`), and the fact that spec §0.8 has not yet been applied to the slide deck. The §0.8 gaps still go on the fix list.

---

## 1. Rubric scores (1 = poor, 5 = excellent)

### Technical Execution and Analysis (8%)

| Item | Score | Evidence |
|---|---|---|
| Quality of data cleaning and preprocessing | 5 | §13 and Table 7 give a fixed deduplication order, the clamp/drop/flag outlier rule with counts (4,199 / 7 / 18,280), the 85% completeness rule (635 of 1,078 sites) and a 20-row recompute from the raw zips. |
| Appropriate feature engineering | 4 | The lags, shifted rolling statistics, calendar reindexing and future-perturbation test are sound. There are no spatial-neighbour features. Covariates are about 50% imputed (Table 2), which limits what the weather features can show. |
| Suitability of the selected methods | 4 | The model families fit the task, and persistence is a good extra reference. SARIMA and Prophet were only run on 18 sites, LSTM was dropped, and HistGB stands in for "Gradient Boosting". All of these are disclosed. |
| Testing and comparison of multiple approaches | 4 | 8 regressors plus persistence, and 4 classifiers, across full-test, panel and segment views (Tables 9–12). There is only one 6-month test window and no intervals, so close rankings are not settled. The report says this in §18. |
| Correct use of evaluation measures | 4 | All five proposal metrics are used. MAPE is floored and pooled R² is explained. PR-AUC is used for the 0.43% class, with thresholds chosen on validation. |
| Technical accuracy | 3 | Model metrics match metrics.json. However, the significance claims rest on HC1 standard errors and Kruskal–Wallis tests that assume independent site-days, so the p-values are anti-conservative. The "West peaks in fall and winter" claim is not supported by the medians. The claim that every number comes from metrics.json is false (see §4). |
| Depth of analysis | 4 | The two out-of-range Essex County days, extreme-day RMSE, region segments and the peak and ordinary windows all go beyond the minimum. Season segments and per-site errors were computed but not shown. |
| Interpretation of results | 3 | §14 explains the ranking flip well. Table 4 (sign, units and the temperature sign flip) is not interpreted. The "drivers" for criterion 4 are mostly *negative* associations. The research question's "unhealthy conditions" is quietly answered with next-day PM2.5 levels instead. |
| Limitations, bias, ethics | 4 | §18 and §20 are specific: monitoring gaps, false negatives, misuse and near-automatic significance. The §0.8 association-not-causation statement is missing from both sections. |

### Final Report (5%)

| Item | Score | Evidence |
|---|---|---|
| Submitted as a PDF | 5 | 15-page PDF with selectable text. |
| Follows the template | 4 | All 23 template headings are present, in order and with the exact wording. §12 and §21 are thin, and Table 5 prints before Table 4. |
| Numbered, labelled tables and figures | 4 | There are 15 tables and 14 figures, all numbered and captioned with axis labels. The maps (Figs 8–9) have no state outlines, and Fig 12 clips 80 points above 49 µg/m³. |
| Explains and interprets all major results | 4 | Every figure has an interpretation paragraph. Tables 4, 12 (thresholds) and 14 are shown with little or no reading (see §5). |
| Includes individual contributions | 2 | §21 is three lines, and "Both members: modeling, analysis, the report and the slides" doesn't say who did what. The spec says Itay must confirm it. |

### Code and Reproducibility (3%)

| Item | Score | Evidence |
|---|---|---|
| Complete code | 4 | Seven notebooks plus `src/`. The post-hoc "excl. 2 days" analysis in Table 9 lives in `report/build_report.py`, not in a notebook. |
| Approved format | 5 | `.ipynb` (executed) plus matching `.py`. |
| Organized, readable, commented | 4 | Notebooks have markdown headers and comments (for example 66 of 319 lines in notebook 04). The headers expose agent-process jargon ("tasks T12–T14 (Lane A)"). The `src/` modules are lightly commented (for example `run_nb.py`: 2 of 133 lines). |
| Reproduces the report's results | 4 | README: the full re-run reproduced all model metrics, with a largest relative difference of 4.4e-16. Gate 11 still reports FAIL, but only on three wall-clock timing keys, and README discloses this. |
| Dataset, link or access instructions | 5 | Working EPA URL, an automatic download, and per-file sizes and SHA-256 hashes in README. |
| Run instructions | 4 | README gives setup, the launcher command, run order with core budgets, and gates. There is no single "run everything" command. The "Measured runtime" column (477 / 59 / 123 / 15 s) does not match `runtime_s` in metrics.json (467.6 / 48.1 / 111.5 / 4.3 s) and isn't explained. |

### Presentation Slides (2%)

| Item | Score | Evidence |
|---|---|---|
| Submitted as .pptx | 5 | 16:9, 15 slides, notes on every slide. |
| Consistent with the presentation delivered | 3 | The deck doesn't yet follow the required structure (no System Design slide; limitations not merged into slide 15). It uses causal "driver" wording, and the slide-11 explanation differs from the report's. |
| Readable, properly labelled visualizations | 4 | The figures are the report PNGs and the body text is 15–18 pt. The Sources block on slide 15 is 10 pt and will shrink further when limitations are merged in. Slide 7's figure shows same-day ρ while its bullet quotes day-before ρ. |
| Acknowledges external sources | 4 | Slide 15 cites EPA (data, AQI, PM basics), NOAA regions and the main libraries. The sources are readable on screen only at 10 pt. |

---

## 2. Template compliance (23 sections)

All 23 sections are present, in template order, with the template's exact headings (including "17. Optimization Techniques Used, if Applicable", "22. Conclusion and Future Work" and "23. References"). None are missing. Problems:

| Section | Problem |
|---|---|
| §12 Project Timeline | **Thin.** It gives four milestone dates and says the run "that produced every number" took place on December 16. The template asks for the major stages and any changes from the original timeline. There is no planned-vs-actual table of stages (cleaning, EDA, features, models, tuning) with dates. Read alone, a grader may take it to mean that all the work happened on one day. |
| §21 Team Contributions | **Thin.** It repeats the proposal's roles and adds "Both members: modeling, analysis, the report and the slides." It names no notebook, section or slide per person. The rubric requires an individual contribution statement and allows individual grade adjustment. |
| §10 / §11 (p. 5) | **Out of order.** Table 5 is printed above Table 4. Table 5 sits beside the "Spatial-Temporal Insights" paragraph while Table 4 is cited earlier. |
| §12 / §13 (pp. 5–6) | **Float placement.** The §12 heading "Scope changes from the proposal." ends page 5. Table 7, which belongs to §13, opens page 6 *before* the §12 list, so the list is split by a table from the next section. |
| §15 | Ends with the `<>` token (known). The final text must state plainly that Gate 11 failed on timing keys only (see L-items). |
| §16 | Complete. Figures 8–9 (maps) have no geographic reference: no state outlines or labels. The text names "San Joaquin Valley", "southern Oregon" and "western Montana", which the reader cannot find on the plot. |
| §17 | Adequate. |
| §7 | The diagram matches what was implemented and the text explains how it differs from the proposal. Its font is small but readable at 100%. |

---

## 3. Promise check (proposal against delivery)

| Proposal commitment | Status | Disclosed? |
|---|---|---|
| Model 1: historical/seasonal baseline | Delivered: site × month mean, with region fallback | n/a |
| Model 2: linear regression | Delivered | n/a |
| Model 3: ridge | Delivered (α = 100) | n/a |
| Model 4: random forest | Delivered | n/a |
| Model 5: Gradient Boosting Regression | **Substituted** with HistGradientBoosting | Only partly. §8 says it is "our 'gradient boosting' model", but it is missing from the §12 "Scope changes" list. |
| Model 6: XGBoost | Delivered | n/a |
| Model 7: SARIMA | Delivered **on an 18-site panel only** | Yes (§6, §12, §13, slide 9) |
| Model 8: Prophet / LSTM | Prophet delivered; LSTM dropped | Yes (§8, §12, slide 9). However, §8 says the proposal "listed model 8 as 'Prophet / LSTM'". That matches proposal §6.6, but the proposal's §8 "Candidate Models" list says **LSTM** only. The report's rationale (a small sequence problem) also differs from the Q&A's ("time and compute"). |
| Secondary classification (AQI risk categories, e.g. Healthy vs Unhealthy) | Delivered as a binary task with 4 classifiers | The threshold (≥ 35.5, which is the USG boundary, not the "Unhealthy" boundary) is explained in §4. A multiclass AQI version was not attempted, and this isn't mentioned. |
| Metrics: MAE, RMSE, R², MAPE, MedAE | All delivered (Tables 9, 10) | MAPE floor at 1 µg/m³ disclosed (§9) |
| Classification "category metrics" | Precision, recall, F1, ROC-AUC, PR-AUC, confusion counts | n/a |
| Segment: seasonal (Winter vs Summer) | Delivered **in prose only** (§14: 3.95 vs 3.97). `eval_error_by_season.png` was generated but is not in the report. | The test set has no spring and "Winter" means December only. This is disclosed. |
| Segment: geographic errors "across monitoring networks" | By region delivered (Fig 3). The per-site error figure `eval_residuals_sites.png` was generated but not used. | Not mentioned |
| Segment: extreme days (> 35.5) | Delivered with ≥ 35.5 (Table 11) | Yes, the ">" to "≥" change is noted in §9 |
| Success criteria 1–5 | All scored (Table 3): 3 met, 2 not met | Yes. Criterion 4's "Met" is weaker than presented (see §4 and H3). |
| Failure criteria (4) | All scored (Table 6); one occurred (R² < 0.50) | Yes |
| Contingency strategies | Not run | Yes, explained in §11 ("No contingency runs") |
| Chronological split (train 2021–2023, val mid-2024, test late 2024) | **Changed**: train ends 2023-06-30, validation runs 2023-07 to 2024-06, test is 2024-07 to 2024-12 | Yes (§12, with reason) |
| Panel instead of all sites for TS models | Changed | Yes (§12) |
| EDA: violin plots; weekly-cycle decomposition; geographic heatmaps | Box plots only. Weekly cycle computed (`eda_dow.png`, `dow_mean` in metrics) but **not reported**. Heatmaps replaced with scatter maps. | Heatmap change disclosed (§19); violin plots and weekly cycle not mentioned |
| Features: "secondary air quality ratios" | Not built | Not mentioned |
| Tools: seaborn, plotly, geopandas, TensorFlow/Keras, Colab | Not used | Only plotly is mentioned (§19) |
| "Filtering out invalidated observations marked by official EPA quality flags" | Event-type priority applied; validity flags not discussed | Not explicitly addressed |
| Hyperparameter tuning and feature selection | Tuning done; no feature selection | Yes (§17) |
| Weekly timeline (Oct 7 – Dec 15) | Replaced by one gated run on Dec 16 | Disclosed in one sentence (§12); thin (see §2) |

**Verdict:** every major promise is either delivered or its absence is explained. The undisclosed items are minor (HistGB in the scope list, weekly cycle, violin plots, ratios, unused tools, multiclass). One sentence in §12 would cover them all.

---

## 4. Accuracy

### 4a. Numbers checked against metrics.json

I checked every model metric in Tables 3, 4, 5, 6, 9, 10, 11, 12 and 13, every number on slides 1–15, and every number in the Q&A against `metrics.json`. **All match after rounding.** The exceptions:

| Location | Text | Problem |
|---|---|---|
| Report §15, "Splits" | "Unhealthy rate (0.79%) is about 2.0 times that of validation (0.39%) and test (0.43%)" | 0.794 / 0.434 = **1.83**, not 2.0. Only the validation ratio (2.03) is about 2. |
| Report §7 | "notebook 07, which writes the single metrics file that every number in this report comes from" | **False.** The Table 9 "excl. 2 days" column, R² 0.506, and 302.5 / 321.9 / 833.8 / 46.2 / 224.1 µg/m³ are computed in `report/build_report.py` and written to `report/tables/posthoc_out_of_range.csv`. The same-day ρ values in §16 (0.39, 0.35, 0.25, −0.16, 0.00) come from `outputs/tables/eda_spearman.csv`. The site means and shares (13.6–15.2, 2.29, 7.2%, 2.6%) come from `eda_site_summary.csv` and `eda_season_region.csv`. §12 repeats the claim ("produced every number, table and figure"). |
| Table 13 vs §12 and slide 8 notes | Train first date 2021-01-02 vs "trained on 2021-01-01" and "train from 2021-01-01" | Explainable (day 1 has no lag), but not explained. |
| Slide 7 bullet vs slide 7 figure | Bullet: "day-before CO and NO2 follow (ρ = 0.32, 0.31)". The figure on the same slide (`eda_spearman.png`) shows **same-day** CO 0.39 and NO₂ 0.35. | Both numbers are correct, but the audience sees one pair in the chart and another in the text. |
| README run-order table | 477 / 59 / 123 / 15 s | metrics.json `runtime_s`: 467.6 / 48.1 / 111.5 / 4.3 s. Probably wall time including start-up, but unlabelled. |

### 4b. Claims the results don't support

1. **"the West and Northwest are highest in fall and winter"** (§16, Fig 7 paragraph) and **"the West peaks in fall and winter"** (§22). From `eda_season_region.csv`, the West's medians are Fall 6.9, **Summer 6.8**, Winter 6.4 and Spring 5.2. Winter is *below* summer. The claim holds for the Northwest (6.7 / 6.7 vs 5.0) but not the West. Slide 6 ("spread out in winter and fall") is accurate because it is about spread (p75 12.45 / 11.5), not level.
2. **Slide 11 notes: "Why the gap? There were 189 extreme days … and RMSE squares those misses."** The report's own explanation (§14) is that **two out-of-range days** at one Essex County site flip the ranking. Ridge's extreme-day RMSE is also large (55.4). The slide explains the ridge–XGBoost gap with the wrong mechanism.
3. **§14: "Per-site time-series models gain nothing over one pooled model … and the pooled model is much cheaper to maintain."** This rests on 18 sites with no intervals. Maintenance cost was never measured.
4. **§11 "What we learned": "Next-day PM2.5 is mostly persistence plus noise."** This is reasonable, but stated as fact. It is backed by ρ = 0.68 and permutation importance, but persistence's pooled R² is only 0.456.
5. **Criterion 4, "features driving elevated pollution levels" (Table 3, §10, Table 6, slide 13).** 7 of the 10 counted features have **negative** OLS coefficients: lat, o3_lag1, doy_sin, rh_lag1, temp_lag1, v_lag1, u_lag1. Higher values go with *lower* next-day PM2.5. Only no2_lag1, co_lag1 and region_Ohio_Valley are positive. The report counts them as "driving elevated pollution" without discussing direction.
6. **§22: "For classification, the best models find Unhealthy days with PR-AUC around 0.42, still not much better than a persistence rule at a fixed threshold."** This mixes a ranking metric (PR-AUC) with an operating point (F1). Persistence's PR-AUC is 0.354, clearly worse. Its F1 at the chosen threshold is slightly better.
7. **Slide 15 conclusion: "XGBoost beats the seasonal baseline by 18.9% (R² 0.355); extremes stay hard."** True, but anyone reading only the slide misses that ridge and persistence both beat XGBoost on test RMSE. The notes say so; the slide should too.

### 4c. Over-claiming of statistical significance

| Location | Text | Problem |
|---|---|---|
| §22 | "each with a robust, statistically significant association" | The OLS uses **HC1** standard errors. These are robust to heteroskedasticity only, not to serial correlation within a site or to same-day correlation across sites (smoke episodes). With roughly 870 autocorrelated days per site, the effective sample size is far below 214,897, so p-values such as 1.6e-50 are badly anti-conservative. "Robust" overstates what HC1 gives. |
| Table 3 row 4, §10, Table 6, slide 13 ("10 non-history drivers with OLS p < 0.05") | The count of 10 | 5 of the 10 features have a permutation-importance **standard deviation ≥ its mean** across the 5 repeats: lat (0.051 ± 0.053), temp (0.014 ± 0.018), v (0.007 ± 0.011), u (0.005 ± 0.005) and region_Ohio_Valley (0.002 ± 0.004). Their importance cannot be told apart from zero. Only **o3_lag1, rh_lag1, no2_lag1 and co_lag1** have importance > 2 SD. That is still ≥ 3, so the verdict survives, but "10" overstates it. |
| Table 3 row 5, Table 5, §10 | "Kruskal–Wallis p = 0 … (below floating-point underflow)" | Kruskal–Wallis assumes independent observations. Site-days are autocorrelated and clustered by site, which is not disclosed. The report rightly turns to ε², but still presents underflow as the measured value. |
| Slides 6 and 13 | "Kruskal–Wallis p < 0.001 for both" | Same independence issue. The slide 6 notes do add "almost anything is significant", which is good. |
| Slide 6 notes; Q&A Kruskal–Wallis answer | "The patterns are real but small"; "The differences are real" | "Real" asserts more than a test with a violated assumption can show. |

§18 ("Near-automatic significance … effect sizes are the meaningful numbers") is a good start. It needs one more sentence on dependence (see H3).

### 4d. "Drivers" and causal wording (spec §0.8)

Allowed: the verbatim quotes of success criterion 4 in §10 and §19.

**Report:**

| Location | Current text | Replacement |
|---|---|---|
| §3, goal 2 | "identify the meteorological and temporal **drivers** linked to elevated PM2.5" | "identify the meteorological and temporal factors associated with elevated PM2.5" (this paraphrases a proposal goal; it is not a success-criteria quote) |
| §6, item 5 | "**drivers** measured by permutation importance, robust OLS and Spearman correlations" | "associated factors measured by …" |
| §10, Pattern Identification paragraph, last sentence | "The covariates are real but secondary **drivers** of next-day PM2.5." | "The covariates are associated with next-day PM2.5, far more weakly than recent PM2.5." |
| Table 6, row 4 Evidence | "10 qualifying non-history **drivers**" | "10 qualifying non-history associated factors" |
| §16, Fig 6 paragraph | "June 2023 Canadian wildfire smoke, which **drove** the national mean to its four-year high" | "… which coincides with the national mean's four-year high" |
| §22 | "but their **effects** are an order of magnitude smaller" | "but their contribution to accuracy is an order of magnitude smaller" |

**Slides:**

| Location | Current text | Replacement |
|---|---|---|
| Slide 2 card 2 title | "What **drives** bad days?" | "What goes with bad days?" |
| Slide 3 bullet 3 | "Wildfire smoke **causes** sudden spikes, like June 2023 in the chart" | "Sudden spikes, like June 2023, coincide with wildfire smoke" |
| Slide 7 notes | "where mountains **trap** smoke and traffic pollution" | Delete, or "a basin known for poor air" |
| Slide 13 title | "Interpretation: **Drivers** and Scorecard" | "Associated Factors and Scorecard" (spec Step 9 title) |
| Slide 13 card 4 | "10 non-history **drivers** with OLS p < 0.05" | "10 non-history associated factors (OLS p < 0.05)" |
| Slide 13 notes | "What **drives** the predictions?" | "Which inputs matter most to the model?" |
| Slide 15 bullet 2 | "Recent PM2.5 history is the strongest **driver**" | "Recent PM2.5 history is the factor most strongly associated with next-day PM2.5" |
| Slide 15 notes | "What **drives** bad days: …" | "Which factors go with bad days: …" |
| Slide 15 notes | "since smoke plumes are what **cause** the extremes" | "since the largest values occur during smoke episodes" |
| Q&A "What would you do with more time?" | (no causal wording) | OK |

### 4e. Do §18, §20 and the slides state "associations at monitor locations, not causal effects or population exposure"?

| Location | Status |
|---|---|
| §18 | **Partly.** "The results describe where monitors are, not the whole population or land area" covers the monitor-location and population points. There is **no statement that the results are associations, not causal effects.** |
| §20 | **No.** There is no association or causation statement and no population-exposure statement. ("Environmental justice and monitoring gaps" comes closest.) |
| Slides (slide 14 now; merged slide 15 later) | **No.** Neither slide nor its notes say this. |

---

## 5. Interpretation quality: outputs stated without their meaning

1. **Table 4 (OLS coefficients).** The coefficients are printed (o3_lag1 −13.49, co_lag1 0.96, …) with no sign, unit or scale reading. −13.49 is per **ppm** of ozone; a typical day-to-day ozone change of 0.01 ppm corresponds to about −0.13 µg/m³. Temperature's coefficient is negative (−0.020 per °F) while its Spearman ρ is +0.17. This sign flip after conditioning on PM2.5 lags needs a sentence. rh_lag1 is the 4th "factor" but has a marginal ρ of 0.012.
2. **Criterion 4 direction.** The report never says that 7 of 10 qualifying features are associated with *lower* PM2.5 (§4b item 5).
3. **Table 9 MAPE (~40%) and MedAE (~1.7).** These are listed but never read. For example: "a typical day is missed by about 40% of its own value; half of all forecasts are within 1.7 µg/m³".
4. **Table 12 thresholds.** Logistic 0.994 and XGBoost 0.914 look odd as "probabilities". Class weighting pushed the scores up, so they are not calibrated probabilities. One sentence would prevent a Q&A trap.
5. **Table 10 / §14 panel.** "within 0.12 µg/m³ of each other" with no statement of whether that gap is meaningful. §18 says hundredths shouldn't be read as real; tie the two together.
6. **Table 14 (gates).** A 13-row table of check counts ("No file written outside lane ownership", "PDF and map routes tested") with no reading for the grader. It describes process, not results.
7. **Slide 11 cards.** "0.355 test R²" without what it means. Add "≈ a third of day-to-day variation explained".
8. **Slide 12 cards.** "0.422 PR-AUC" with no chance level on the card. Add "chance = 0.004".
9. **Slide 9 table.** Fit times are listed but the bullet gives no takeaway. The notes give it ("up to about 79 seconds"); the slide should say "random forest: 75× slower than XGBoost, no more accurate".
10. **§16 Figure 11 (STL).** The trend panel visibly moves from about 5.5 down to about 3 and back to about 6 µg/m³. Calling that "a narrow range" without numbers undersells a near-halving.

What is done well: Fig 3, Table 11, the out-of-range diagnostic, Fig 14 (why PR-AUC), the pooled-R² caveat and the Table 2 imputation caveat are all interpreted, not just reported.

---

## 6. Writing: padded, generic or AI-sounding sentences

| # | Location | Quote | Plainer version |
|---|---|---|---|
| 1 | §4 ¶2 | "The problem is also hard as data science." | "The data also make this hard to model." |
| 2 | §4 ¶1 | "Knowing when and where high days occur helps public-health agencies that issue alerts, forecasters who need to know how much a statistical model adds over assuming tomorrow will look like today, regulators tracking regional differences, and people in sensitive groups deciding how much time to spend outdoors." | "Knowing when and where high days occur helps agencies that issue alerts and people in sensitive groups who plan time outdoors. Forecasters also need to know whether a model beats assuming tomorrow equals today." |
| 3 | §9 | "it is the honest benchmark for a one-day-ahead forecast; a model that cannot beat it adds little." | "It is the standard benchmark for a one-day-ahead forecast." |
| 4 | §10 | "The covariates are real but secondary drivers of next-day PM2.5." | See §4d. |
| 5 | §11 | "None was run after the test scores were seen; we report the misses as they are." | "We ran none of them after seeing the test scores." |
| 6 | §8 | "Each of the seven Jupyter notebooks was run top to bottom by a small launcher that fixes the thread count and logs progress, and shared code lives in a src/ package." | "The seven notebooks share code in a src/ package; README explains how to run them." |
| 7 | §8 | "pandoc and headless Chrome produced this PDF and python-pptx the slides." | Delete. |
| 8 | §13 | "All outputs were written atomically (temporary file, then rename), so a crash cannot leave a half-written file." | Delete (README material). |
| 9 | §13 | "Parallel execution. After features were built, three lanes ran at once with fixed core budgets: regression 12 cores, time series 7, and EDA plus classification 5. A preflight gate in every notebook confirmed that the thread-count variables matched the budget." | Delete, or "The three model notebooks ran in parallel." |
| 10 | §14 | "Per-site time-series models gain nothing over one pooled model that sees all sites, and the pooled model is much cheaper to maintain." | "On these 18 sites, fitting SARIMA or Prophet per site did not beat one pooled XGBoost model." |
| 11 | §18 | "The full pipeline had to run on one desktop within a fixed session" | "Everything ran on one desktop computer" ("fixed session" reads as an agent's constraint, not the team's). |
| 12 | §19 | "The headless notebook runner at first did not find the Jupyter kernel and one launch failed on a path outside the project folder; both were fixed in the launcher before any analysis notebook ran." | Delete. It is tooling trivia, not a project challenge. |
| 13 | §15 Table 14 | "No file written outside lane ownership", "Prophet toy fit, PDF and map routes tested" | Replace the table with: "Scripted checks after every step verified no leakage, no missing predictions, and that every reported metric recomputes from saved predictions." |
| 14 | §16 | "the top 4 sites are all in Fresno, Kern, Kings counties" | "the top 4 sites are in Fresno, Kern and Kings counties" |
| 15 | Slide 3 bullet 4 | "EPA's public monitor network makes a national-scale study possible" | "EPA's public monitors cover the whole contiguous U.S." |
| 16 | Slide 1 notes | "In the next few minutes we'll cover our question and why it matters, how we built and cleaned the dataset, what the exploratory analysis showed, the models we tested and how we evaluated them, and finally what worked, what didn't, and what we'd do next." | "We'll go from the question and data to the models, the results and their limits." |
| 17 | Slide 3 notes | "Those rare spikes are exactly the days people most need a warning for, and, as we'll show, they're also the hardest days to predict." | "People most need a warning on those spike days, and they're the hardest to predict." |
| 18 | Slide 10 notes | "Here's how we kept the evaluation honest." | "Here's how we evaluated the models." |
| 19 | Slide 6 notes; Q&A | "The patterns are real but small …" / "The differences are real but …" | "The differences are detectable but small …" |
| 20 | §10, slide 11 notes | "a 18.9% reduction" | "an 18.9% reduction" |
| 21 | Notebook headers (e.g. `notebooks/04_regression_models.py`) | "This notebook covers tasks T12–T14 (Lane A)." | "This notebook fits and evaluates regression models 1–6." (The grader reads these.) |

Taken together, items 6–13 and 21 make the report read like a pipeline log: lanes, gates, test-once flags, atomic writes, core budgets. A grader will notice. The leakage controls (Gate 4, test-once) are worth keeping; most of the rest belongs in README.

---

## 7. Speaker notes

**Can they be spoken aloud?** Mostly yes. They are conversational, use first person, and spell out "micrograms per cubic meter" and "R squared". Exceptions:
- **Slide 8:** "train from 2021-01-01 to 2023-06-30 … test from 2024-07-01 to 2024-12-31". ISO dates are awkward to say. Use "January 2021 to June 2023 … July to December 2024".
- **Slide 6:** "p < 0.001". Write "p below 0.001".
- **Slide 13:** the notes recite all five "Target: Met / Not met" lines that are already on the slide. This is robotic and costs about 15 s. Replace with "We met three of five; the two misses are the R² and relative-MAE targets."
- **Slide 11:** ten numbers in 55 s is too dense to absorb. Drop the panel numbers (they're in the Q&A).
- **Slide 12:** "just flagging a day as Unhealthy because yesterday was" is slightly wrong, because the rule's threshold is 34.0, not 35.5. Say "because yesterday was at least 34".

**Do they fit the time?** The time limit is unknown; the spec default is 11–15 minutes.
- Now: 1,955 words over 15 slides (123–140 per slide). That is 14.0 minutes at 140 wpm. Number-dense notes are usually read at 120–130 wpm, giving **15.0–16.3 minutes**, plus two speaker handoffs. That is at or over the top of the default range.
- After §0.8: the deck adds a System Design slide (about 120 words) and slide 15 has to absorb slide 14's limitations (131 words). Without cuts, the total grows by about 120 words and slide 15 would reach about 270 words (about 2 minutes on one slide).
- **Cut about 300 words in total:**
  - slide 1 notes to about 60 words (−70)
  - slide 13 scorecard recital (−40)
  - slide 11 panel numbers (−25)
  - slide 9: drop the per-model list that the table already shows (−40)
  - keep the merged slide 15 at ≤ 150 words by keeping only the "association, not causation" sentence, the extreme-day miss and the monitoring-gap point (saves about 120)

**Speaking balance.** The suggested split gives Itay slides 4–7 (505 words, about 3.6 minutes) and Quinn the other 11 (about 10.4 minutes). The rubric grades participation, and a 26/74 split invites a deduction. After §0.8, the new slide 5 (Quinn's) also interrupts Itay's block, adding a handoff. Recommendation, using the post-§0.8 numbering: Itay presents 4, 6, 7, 8, 9 and 13 (dataset, cleaning, both EDA slides, features, classification). That is about 770 words of current notes, roughly 5.5 minutes or 39% of the talk. Quinn presents 1–3, 5, 10–12, 14 and 15. Update the slide 1 notes ("Itay will take the data and cleaning part") to match.

---

## 8. Fix list

### High

| # | Location | Issue | Concrete fix |
|---|---|---|---|
| H1 | Report §18, §20; slide 14 (and the merged slide 15) | The spec §0.8 statement is missing: no "associations at monitor locations, not causal effects or population exposure" in §18 (partial), §20 (absent) or the slides (absent). | Add to §18 after "Uneven coverage": "All results are associations measured at monitor locations. They are not causal effects, and they do not measure the exposure of the population living around or between monitors." Add a shorter version to §20 under "Misuse". Put this as a bullet on the merged slide 15 ("Associations at monitors, not causes or population exposure") with one sentence in its notes. |
| H2 | Report §3 goal 2, §6 item 5, §10 last sentence of "Pattern Identification", Table 6 row 4, §16 Fig 6 ¶, §22; slides 2, 3, 7 (notes), 13 (title, card 4, notes), 15 (bullet 2, notes ×2) | "Drivers" and causal wording outside the verbatim success-criteria quotes. | Apply the replacements in the §4d tables word for word. |
| H3 | Report Table 3 row 4, §10 Pattern Identification ¶, Table 6 row 4, §18 "Near-automatic significance", §22 ¶2; slide 13 card 4 | Over-claimed significance. HC1 ignores within-site and same-day dependence, so p-values are anti-conservative. 5 of 10 counted features have importance SD ≥ mean. 7 of 10 are *negative* associations, presented as "driving elevated pollution". Kruskal–Wallis independence is not addressed. | No rerun needed; everything is in metrics.json. (a) In §10 add: "HC1 errors do not account for correlation between days at the same site or between sites on the same day, so these p-values overstate certainty. Requiring permutation importance above twice its standard deviation leaves four features (o3_lag1, rh_lag1, no2_lag1, co_lag1), still ≥ 3." (b) Add a "Direction" column (+/−) to Table 4, plus one sentence noting that 7 of 10 go with lower PM2.5. (c) In §18 add the same dependence caveat for Kruskal–Wallis. (d) In §22 replace "each with a robust, statistically significant association" with "each with a small association that survives the scorecard rule; the p-values are optimistic because daily values are correlated". (e) Slide 13 card: "10 non-history factors (OLS p < 0.05; 4 robust)". Keep the frozen verdict, but label it "Met (with caveats)" in the prose. |
| H4 | Slide deck structure | §0.8 and Step 9 are not applied. There is no "System Design and Workflow" slide after Dataset; slide 14 "Limitations and Ethics" has not been merged into slide 15; slide 13's title is not "Associated factors and scorecard". | Insert the new slide 5 with `block_diagram.png` (move it **off** slide 10 so it isn't shown twice; give slide 10 the split timeline, or widen its text). Write about 120 words of notes for Quinn. Delete slide 14 and fold 3 limitation bullets plus the H1 sentence into slide 15. Shorten the Sources there to author–year form at ≥ 12 pt. Keep the deck at 15 slides. Check by hand that the slide follows "Dataset" and its notes name Quinn. |
| H5 | Report §21 | The individual contributions statement is generic ("Both members: modeling, analysis, the report and the slides"). The rubric requires it, and individual grades may be adjusted on it. | List per person the notebooks, report sections and slides they owned or reviewed (for example "Itay: notebooks 01 and 03, §5 and §13, slides 4 and 6–9; Quinn: …"). Itay must confirm the wording before submission (spec §0.7). |

### Medium

| # | Location | Issue | Concrete fix |
|---|---|---|---|
| M1 | Report §16 Fig 7 ¶ ("the West and Northwest are highest in fall and winter"); §22 ¶1 ("the West peaks in fall and winter") | Not supported. The West's medians are Fall 6.9, Summer 6.8, Winter 6.4. | "The Northwest's median is highest in fall and winter. The West's fall, summer and winter medians are similar (6.4–6.9), but its winter and fall days spread much higher (75th percentile 12.5 and 11.5 µg/m³)." |
| M2 | Report §7 ¶1 and §12 ¶1 | Says every number comes from metrics.json; false (see §4a). | §7: "…writes metrics.json, the source of every model metric; supporting tables are in outputs/tables/, and the post-hoc check in Table 9 is computed in report/build_report.py (report/tables/posthoc_out_of_range.csv)." Make the same change in §12. |
| M3 | Slide 11 notes, sentences 6–8 ("Why the gap? …") | Wrong mechanism for the ridge–XGBoost gap (§4b item 2). | "Why the gap? Two days at one Massachusetts site went above anything in training, 322 and 834 µg/m³. Tree models can't predict above what they've seen; ridge can. Without those two days, XGBoost is best again." |
| M4 | Slide 7 bullet 2 vs the figure on the same slide | The bullet's day-before ρ (0.32, 0.31) differs from the figure's same-day ρ (0.39, 0.35). | Either quote the figure's values ("same-day CO 0.39, NO₂ 0.35"), or say "(day before: 0.32, 0.31; not shown)". |
| M5 | Report §3 / §22 ¶2 | The research question asks about factors associated with **unhealthy conditions**. The analysis measures association with next-day PM2.5 **level**, and the reframing isn't acknowledged. | Add to §22 ¶2: "We measured association with next-day PM2.5 levels, not with Unhealthy days specifically; the classifiers' inputs were not analysed separately." |
| M6 | Report Table 4 and §10 | The coefficients are not interpreted: units, the ozone scale, and the temperature sign flip against Spearman. | Two sentences: the ozone effect per 0.01 ppm (≈ −0.13 µg/m³); temperature is positive marginally (ρ 0.17) but negative once PM2.5 lags are held fixed. |
| M7 | Report §12 | Thin: no planned-vs-actual stage table; reads as "all work on Dec 16". | Add a short table of the proposal phases × actual dates, filled in by the team from its own records (do not invent dates), plus the midpoint deliverable. |
| M8 | slides_text.md, "Suggested split"; slide 1 notes | Speaking time is split 26% Itay / 74% Quinn, and participation is graded. | Reassign as in §7 (post-§0.8 numbering: Itay 4, 6–9 and 13). Update the slide 1 notes. |
| M9 | All speaker notes | 14.0 minutes at 140 wpm (≈ 15–16 minutes realistically). After §0.8 the merged slide 15 would be about 270 words. | Make the cuts listed in §7 (about −300 words) and re-run the word count. |
| M10 | Report §14 "Errors by season…" | The proposal's seasonal segment is shown only in prose; `eval_error_by_season.png` and `eval_residuals_sites.png` were made but not used. | Add the season figure (or a 3-row table of champion, ridge and persistence RMSE by season) to §14, and cite the per-site residual figure for "geographic error distributions across monitoring networks", or say in §12 that it was omitted to save space. |
| M11 | Report §6, §8 ¶1, §13 "Parallel execution" and atomic writes, §15 Table 14, §18 "fixed session", §19 tooling; notebook headers | Pipeline and agent jargon (lanes, gates, core budgets, lane ownership, test-once hashes, T-numbers) pads the report and makes it read as machine-written. | Make the cuts in §6 items 6–13 and 21. Reduce Table 14 to one sentence plus a pointer to `outputs/logs/`. |
| M12 | Slide 15 bullet 3 | "XGBoost beats the seasonal baseline by 18.9% (R² 0.355); extremes stay hard" leaves out that ridge and persistence beat XGBoost. | "XGBoost: 18.9% below the baseline, but ridge and persistence did as well or better on test; extremes stay hard." |

### Low

| # | Location | Issue | Concrete fix |
|---|---|---|---|
| L1 | Report p. 5 | Table 5 prints above Table 4. | Swap the floats, or renumber so Kruskal–Wallis is Table 4. |
| L2 | Report pp. 5–6 | Table 7 (§13) splits the §12 "Scope changes" list. | Anchor Table 7 after the "Cleaning" paragraph in §13. |
| L3 | Report §15 "Splits" | "about 2.0 times that of validation (0.39%) and test (0.43%)" | "about twice validation's rate and 1.8 times test's" |
| L4 | Report Table 13; §12; slide 8 notes | 2021-01-02 vs 2021-01-01. | Add a footnote to Table 13: "first day dropped: no previous-day value". |
| L5 | Report §12 "Scope changes" | Undisclosed minor changes: HistGB for "Gradient Boosting", the proposal's §8 listing LSTM alone, no violin plots, weekly cycle not reported, no "secondary air quality ratios", no multiclass AQI, unused tools (seaborn, geopandas, TensorFlow, Colab). | One bullet: "Minor changes: HistGradientBoosting for gradient boosting; box plots only; no pollutant-ratio features; binary rather than multiclass AQI; seaborn, geopandas, TensorFlow and Colab not needed." |
| L6 | Report §8 "LSTM → Prophet"; slides_text.md Q&A "Why Prophet" | The two give different rationales (small sequence problem vs time and compute). | Use the same reason in both. |
| L7 | Report Figs 8–9 | No state outlines; the place names in the text can't be checked on the plot. | Add state boundary lines, or label 4–5 reference cities. (This needs a notebook 02 rerun after the freeze. If that's not allowed, add "see site list in outputs/tables/eda_site_summary.csv" to the caption.) |
| L8 | Report Fig 12 | The axes clip at 49 µg/m³, hiding the 80 points that matter most for the under-prediction claim. | Use log-scaled axes, or add an inset for > 49. If the figure can't change, add "the 80 hidden points are all under-predicted (Table 11)" to the caption. |
| L9 | Report §22 ¶3, last sentence | Mixes PR-AUC with a threshold rule (§4b item 6). | "The best classifiers rank risky days better than persistence (PR-AUC 0.42 vs 0.35), but at the chosen thresholds persistence has a slightly higher F1 (0.46 vs 0.44)." |
| L10 | Report §14 panel ¶ | "much cheaper to maintain" is unsupported. | Delete that clause. |
| L11 | Report §5 Table 2, §9 and others; slides 2 and 12 | "Unhealthy" is used for ≥ 35.5, which is EPA's *Unhealthy for Sensitive Groups* boundary. | On first use on slides 2 and 12, write "Unhealthy (USG or worse, ≥ 35.5)". |
| L12 | Slides 6 and 8 notes; slide 12 notes; slide 13 notes | Hard-to-speak items ("p < 0.001", ISO dates), the persistence-threshold wording, and the scorecard recital. | Fix as in §7. |
| L13 | Writing items 1–3, 5, 14–20 in §6 | Padded or generic phrasing. | Apply the plainer versions. |
| L14 | README run-order table | The runtimes don't match metrics.json `runtime_s` and aren't labelled. | Add a header note: "wall time including kernel start-up; model compute times are in metrics.json". |
| L15 | Report §15 (when `<<LANE_R_RESULT>>` is filled) | The disclosure must match README's honesty. | Make sure the filled sentence says that Gate 11 **failed**, only on three wall-clock timing keys, names them, and says that all model metrics reproduced (largest relative difference 4.4e-16). |
| L16 | `src/` modules (`run_nb.py`, `nbbuild.py`, `pdfbuild.py`, `models.py`) | Very sparse comments (2–4 lines each). | Add module docstrings. Note that editing `src/` after the freeze will make Gate 11's `git diff` check fail. Either do this only if Gate 11 will be re-run, or leave it and accept the Low. |

### Counts

- **High: 5** (H1–H5)
- **Medium: 12** (M1–M12)
- **Low: 16** (L1–L16)
