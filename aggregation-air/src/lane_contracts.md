# Lane output contracts (read with the spec; enforced by `src/checks.py`)

Main wrote this file before `fan-out-1`. Lanes treat `src/` as read-only.

**Reading inputs**
- Paths come from `src.config`: `C.OUT`, `C.TABLES`, `C.FIGURES`, `C.METRICS`, `C.FLAGS`, `C.LOGS`, `C.PROCESSED`.
- Inputs: `from src.models import load_features, load_panel`. `site_id` is a 9-character **string** (leading zeros matter). Read any CSV that has a `site_id` column with `dtype={"site_id": str}`.

**Writing outputs**
- Write every file through `src.io`: `write_parquet`, `write_csv`, `write_json`, `save_fig` (≥150 dpi).
- Every notebook's first cell is `_ = gate0("<notebook name>")`. Its last cell is the lane's gate, for example `_ = gate5()`.
- Every metrics JSON has `"_meta": {"cores": C.AA_CORES, "notebook": ..., "run_mode": C.RUN_MODE}`.

**Metrics and test-once flags**
- Use `src.metrics`:
  - `regression_metrics(y, yhat)` gives `mae, rmse, r2, mape, medae, n`.
  - `best_f1_threshold`
  - `classification_metrics`
  - `test_once(lane, model, config, n_test_rows)`. Call it **immediately before** scoring a model on test. `config` must be the final chosen configuration, as a JSON-able dict.
- Model keys (`src.models`):

  | Group | Keys |
  |---|---|
  | Regression | `baseline, linear, ridge, rf, histgb, xgb` |
  | Time series | `sarima, prophet` |
  | Classification | `persistence, logistic, rf, xgb` |

---

## Lane A: notebook `04_regression_models` → Gate 5 (`from src.checks import gate5`)

**`<OUT>/tables/preds_regression.parquet`**
- One row per **test** row of `features.parquet`, in the same order.
- Columns: `site_id, date, region, y`, plus one column per model key (`baseline … xgb`) holding that model's test prediction.

**`<OUT>/tables/regression_tuning.csv`**
- Columns: `model, config (JSON string), val_rmse, val_mae, val_r2, fit_seconds`.
- Append one row per configuration as soon as it's scored. Skip configurations already recorded.

**`<OUT>/tables/regression_fit_times.csv`**
- Columns: `order, model, final_fit_seconds, tuning_seconds`.
- `order` is 1..6, in the order the models were actually trained.

**`<OUT>/metrics/metrics_regression.json`**
```json
{"_meta": {...},
 "models": {"<key>": {"config": {...}, "config_hash": "<from flag>", "val": {regression_metrics},
                      "test": {regression_metrics}, "final_fit_seconds": 1.2}},
 "champion_candidate": "<key with lowest val rmse among the 6>"}
```

**Flags:** `<OUT>/flags/test_A_<key>.json`, one per model, written by `test_once("A", key, ...)`.

**Figures:** `<OUT>/figures/reg_*.png` (optional; notebook 07 draws the evaluation figures).

---

## Lane B: notebook `05_time_series_models` → Gate 6 (`gate6`)

**`<OUT>/tables/preds_ts.parquet`**
- Columns: `site_id, date, y, sarima, prophet`.
- One row per (panel site that isn't excluded) × (**observed** test date, i.e. `pm25` present in `features.parquet`, split == test).
- Predictions are one step ahead.

**`<OUT>/tables/ts_orders.csv`**
- Columns: `site_id, order, seasonal_order, aic, status, fit_seconds`.
- `status` is `ok`, `fallback_101`, or `excluded`.

**`<OUT>/tables/ts_excluded_sites.csv`**
- Columns: `site_id, reason`.
- The file may contain zero rows, but it must exist.

**`<OUT>/metrics/metrics_ts.json`**
```json
{"_meta": {...},
 "models": {"sarima": {"test": {regression_metrics on panel rows}}, "prophet": {"test": {...}}},
 "sites_completed": 18, "sites_excluded": [],
 "one_step_check": {"dates": ["2024-..", ... 5 dates], "site_id": "...",
                    "max_abs_diff_sarima": 0.0, "max_abs_diff_prophet": 0.0}}
```
- `one_step_check`: for 5 random test dates (seed 42) at one panel site, set every value **after** that date to NaN, then re-predict the date (SARIMA via `res.apply(..., refit=False)`; Prophet with the same fitted model and the actual *t−1* regressor). Record the maximum absolute difference from the stored prediction.

---

## Lane C: notebook `02_eda_and_visualization` → Gate 3 (`gate3`); notebook `06_aqi_classification` → Gate 7 (`gate7`)

### EDA

**Figures:** `<OUT>/figures/eda_*.png`, at least these 7:
- `eda_national_daily.png`
- `eda_season_region.png`
- `eda_map_mean.png`
- `eda_map_unhealthy_share.png`
- `eda_spearman.png`
- `eda_stl.png`
- `eda_dow.png`

**`<OUT>/metrics/metrics_eda.json`**
```json
{"_meta": {...},
 "kruskal": {"season": {"H": .., "p": .., "epsilon2": .., "k": 4, "n": ..},
             "region": {"H": .., "p": .., "epsilon2": .., "k": 9, "n": ..}},
 "figures": {"eda_national_daily.png": {"finite": true}, ...one entry per figure...},
 "national_series": {"start": "2021-01-01", "end": "2024-12-31", "max_gap_days": 0},
 "stl_site": "<site_id>"}
```
- ε² = H / ((n² − 1) / (n + 1)) = H / (n − 1).
- `finite` is `np.isfinite(...).all()` over every array the figure plots.

### Classification

**`<OUT>/tables/clf_preds.parquet`**
- Columns: `site_id, date, split, y`, plus `score_<key>` for each model key.
- Rows for **val and test**: all val rows first, then all test rows, each in `features.parquet` order. Validation scores are needed to verify the threshold.
- Persistence's score is `pm25_lag1`. Every other model's score is its probability in [0, 1].

**`<OUT>/metrics/metrics_clf.json`**
```json
{"_meta": {...},
 "class_balance": {"train": {"pos": .., "n": ..}, "val": {...}, "test": {...}},
 "models": {"<key>": {"config": {...}, "config_hash": "..", "threshold": .., "threshold_source": "val",
                      "val": {classification_metrics}, "test": {classification_metrics}}},
 "best_model": "<key with highest val PR-AUC>"}
```
- `threshold` = `best_f1_threshold(y_val, score_val)`, applied unchanged to test.

**Flags:** `<OUT>/flags/test_C_<key>.json`, one per classifier.

**Figures:** `<OUT>/figures/clf_*.png` (optional).

---

## Logs (every lane)

**`<OUT>/logs/lane_<X>.md`** has `STATUS:` lines at the top:
```
STATUS: STARTED <iso> pid=<pid>
STATUS: GATE <n> PASS
STATUS: DONE
```
Below them go timings, row counts and deviations.

---

# Phase 4 contracts (added by main before `metrics-frozen`)

**Numbers.** `outputs/metrics/metrics.json` is frozen and read-only. Its `display` block holds the exact strings that Gates 9 and 10 search for:
- `cleaned_rows`
- `champion_name`
- `champion_test_r2`
- `champion_test_rmse`
- `champion_test_mae`
- `baseline_test_rmse`
- `verdicts`: proposal label → "Met" or "Not met"

Use these strings verbatim in the text: R² has 3 decimals, RMSE and MAE have 2. Write each success criterion's bold label (for example "Variance Explained Target") on the same line as its verdict. Rendering `outputs/tables/success_criteria.csv` with `to_markdown()` does this.

Other useful tables: `eval_full_test.csv`, `eval_panel.csv`, `eval_segments_{season,region,extreme}.csv`, `eval_permutation_importance.csv`, `eval_ols.csv`, `eval_spearman.csv`, `eval_failure_conditions.csv`, `regression_summary.csv`, `regression_tuning.csv`, `regression_fit_times.csv`, `ts_orders.csv`, `clf_*`, `eda_*`, `cleaning_funnel.csv`.

Figures: `outputs/figures/` (`eda_*`, `eval_*`, `reg_*`, `ts_*`, `clf_*`, `block_diagram.png`).

## Lane D: report → Gate 9 (`python -m src.checks 9 draft`)
- `report/final_report.md`:
  - It has exactly 23 numbered headings, `## N. <template name>`, at one level. The names match the template exactly (see `TEMPLATE_HEADINGS` in `src/checks.py`). The document title can go above them as a `#` line with no number.
  - Captions read `Figure N. …` and `Table N. …`. Number them 1..n with no gaps. Refer to each one in the text at least once besides its caption.
  - Image links resolve relative to `report/` or `outputs/figures/`. Pass `--resource-path` to pandoc, or use the `resource_dirs` argument of `src.pdfbuild.build_pdf`.
  - Both names appear on page 1.
  - Draft mode allows only the token `<<LANE_R_RESULT>>`, and it goes in §15.
- `report/fill_rerun.py` must define `rerun_sentence() -> str`. The sentence comes from `outputs/logs/lane_R.status.json` and `outputs_rerun/metrics/gate11.json`. It handles:
  - `PASS`
  - `PASS-with-notes`: name the keys
  - `FAIL`: list the keys with both values
  - Lane R not finished or missing: say so honestly

  Running `python report/fill_rerun.py` replaces the token in `final_report.md` with that sentence. Final-mode Gate 9 checks that §15 contains `rerun_sentence()` verbatim.
- PDF: `src.pdfbuild.build_pdf(md, report/Final_Report_Aggregation_Air.pdf, css=report/style.css, resource_dirs=[outputs/figures], lane="D")`. It must have 10–20 pages and must be newer than the .md.

## Lane E: slides → Gate 10 (`python -m src.checks 10`)
- `slides/Aggregation_Air_Final_Presentation.pptx`: 15 slides at 13.333 × 7.5 in.
  - Each slide has speaker notes of ≥ 20 words.
  - No picture extends past the slide edges.
  - Both names are on slide 1.
- Slide titles must cover every topic in `PRESENTATION_TOPICS` (`src/checks.py`). That includes a title containing "Sources" or "References".
- The `display` strings and the five "label … verdict" lines must appear in the slide text, notes or tables.
- Keep the build script in `slides/*.py`. The pptx must be newer than the script.

## Lane R: re-run → Gate 11 (`AA_LANE=R python -m src.checks 11`)
- Compares every numeric leaf of `outputs/metrics/metrics.json` and `outputs_rerun/metrics/metrics.json`. Wall-clock timing keys are excluded (`NONDETERMINISTIC_KEYS`).
- Writes `outputs_rerun/metrics/gate11.json` with `verdict` ∈ {PASS, PASS-with-notes, FAIL} and the mismatches.
- Set `AA_LANE=R` when you run the gate by hand, so that its log goes to `outputs/logs/lane_R.gates.jsonl`.
