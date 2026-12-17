# Lane C log (T17 EDA, T18 classification)

STATUS: STARTED 2026-12-16T12:42:46-08:00 pid=30976 (T17 notebook 02, draft run)
STATUS: STARTED 2026-12-16T12:44:50-08:00 pid=27780 (T17 notebook 02, final run)
STATUS: GATE 3 PASS 2026-12-16T12:45:04-08:00
STATUS: STARTED 2026-12-16T12:45:58-08:00 pid=32152 (T18 notebook 06)
STATUS: GATE 7 PASS 2026-12-16T12:48:01-08:00
STATUS: DONE 2026-12-16T12:50-08:00

---

## Notes
- Lane C agent session started 2026-12-16T12:41:16-08:00. AA_CORES=5 (config CORES["C"]=5).
- EDA source: outputs/processed/cleaned.parquet (measured values before feature imputation). Map route: matplotlib (routes.json).
- T17 notebook 02: 349,428 site-days, 248 sites; national series 2021-01-01..2024-12-31 max gap 0 d; STL site 191530030 (0 days interpolated); runtime 6.7s
- T17 notebook 02: 349,428 site-days, 248 sites; national series 2021-01-01..2024-12-31 max gap 0 d; STL site 191530030 (0 days interpolated); runtime 4.3s
- T18 tuning done in 82s: persistence {"score": "pm25_lag1"} valPR=0.2191, logistic {"C": 10.0} valPR=0.1840, rf {"max_depth": 20, "min_samples_leaf": 5, "n_estimators": 200} valPR=0.2768, xgb {"learning_rate": 0.05, "max_depth": 6, "min_child_weight": 10, "n_estimators": 400} valPR=0.2784
- T18 notebook 06: class balance train 1707/214897; val 342/87346; test 189/43574; best=xgb test PR-AUC 0.4216 recall 0.5450 F1 0.4421; runtime 112s
- Timings: nb02 draft 18.6 s, final 14.7 s (launcher duration); nb06 123.3 s (tuning 82 s, notebook runtime 112 s).
- Deviation (nb02, STL): the draft run used robust STL with the default seasonal smoother; with only 4 cycles of period 365 its residual was ~0 in 2021 and 2024. Final run uses STL(period=365, seasonal_deg=0, non-robust). Documented in the notebook.
- After the final nb02 run, one markdown interpretation cell (Figure 6) was reworded in the .py and copied into the executed .ipynb; every code cell and output is unchanged (verified cell by cell).
- nb02 rows: 349,428 site-days, 248 sites; national series has no gaps; STL site 191530030 (most complete panel site, tie broken by lowest site_id).
- nb06 rows: train 214,897 (1,707 pos), val 87,346 (342 pos), test 43,574 (189 pos). Validation has >= 30 positives, so the threshold is not flagged as unstable.
- nb06 finding: on test, persistence F1 (0.459) beats the best model, XGBoost (0.442); XGBoost leads on PR-AUC (0.422 vs 0.354). XGBoost was picked over RF by validation PR-AUC 0.2784 vs 0.2768; on test RF has the higher PR-AUC (0.432).
- nb06 caveat: the thresholds come from the train-only fit's validation scores and are applied unchanged to the train+val refit, as specified, so the refit's calibration can shift (for example, the logistic threshold is 0.9935).
- nb06 noise: sklearn 1.10 emits a FutureWarning that 'C' is deprecated in favour of alpha; results are identical.
- Extra outputs: tables eda_season_region.csv, eda_site_summary.csv, eda_spearman.csv, eda_dow.csv, eda_kruskal.csv, clf_class_balance.csv, clf_tuning.csv, clf_results.csv; figures clf_pr_curves.png, clf_confusion_best.png.
