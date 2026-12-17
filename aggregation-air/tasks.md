# tasks.md — Aggregation Air final project

Status codes: `[ ]` not started · `[~]` in progress · `[x]` done (its gate passed)

**Who edits this file:** only the **main** agent.
- Lanes record their state in `outputs/logs/lane_<X>.status.json`, plus `STATUS:` lines in `lane_<X>.md`.
- At each join, and whenever a session resumes, main copies lane status into this file.

**To resume:** follow spec §0.5.
1. Read `tasks.md`, `run_log.md`, every `*.status.json`, and `git log --oneline`.
2. Lanes whose status is `pass` (and whose gate passes when re-run) are done. Don't relaunch them.
3. If a lane's PID is still alive, wait for it.
4. Relaunch only lanes that are dead and didn't pass.
5. Rerun any `[~]` notebook from the top.

**Deadline:** T0 = when T01 finishes.
- Gate 4 by T0+2h
- Gate 8 by T0+4h
- Gates 9 and 10 by T0+6h
- Package by the earlier of T0+8h or 11:00 pm PT

If a checkpoint is missed, apply the cut list in spec §0.3.

---

## Phase 0: Kickoff (main)

- [x] **T00a** Create the project folder at the path the user gave. Copy in the 3 plan files and the 4 course PDFs (PDFs go in `docs/`). From here on, work only from this folder. *(Done by hand; verified 2026-12-16 12:00 PT: 3 plan files + review_changelog.md present; 4 PDFs in docs/ open: Timeline 5 pp, Template 3 pp, Proposal 12 pp, Samples 2 pp.)*
- [x] **T00b** Planning review (prompt P1). Write `review/plan_review.md`. Get the user's approval of the install list, the open questions, the §21 wording and the presentation time limit. Apply their answers to the spec. **This is the only planned stop.**
- [x] **T01** Run `git init`, set the local git user, write `.gitignore`, and make the first commit. On macOS, start `caffeinate`. Record **T0** in `run_log.md`. *(Spec §0.7: existing repo, branch `final-project`, no git init or git config. T0 = 12:13 PT.)*

## Phase 1: Sequential (main)

- [x] **T02** Set up Python and the venv. Install the pinned packages, register the `aa475` kernel, and choose the PDF, block-diagram and map routes. Write `src/` (`config.py`, `io.py`, `run_nb.py`, a skeleton `checks.py`). **Gate 1** → `requirements.lock.txt` → commit
- [x] **T03** Download the 32 zips (using `.part` files, testzip, then rename; log sizes and SHA-256). **Gate 1b** → commit
- [x] **T04** Notebook 01: load `daily_88101`, record raw counts, and log `value_counts` of Sample Duration, Pollutant Standard and Event Type
- [x] **T05** Filter to the contiguous US, then dedupe in the spec's order: (a) event type → (b) pollutant standard → (c) duration (including the 1 HOUR Observation Count ≥18 rule) → (d) POC mean
- [x] **T06** Clamp/drop/flag outliers, apply the ≥85% completeness filter, and assign regions (DC goes to Northeast)
- [x] **T07** Subset sites with the K≈350k allocation algorithm and its fallbacks
- [x] **T08** Covariates: duration choice, wind u/v, joins with county fallback, match rates. Save `cleaned.parquet` and the funnel. **Gate 2** → `hashes.json` → commit
- [x] **T09** Notebook 03: reindex to daily, then build calendar-correct lags, rolling features (with `min_periods`), covariate, calendar and site features
- [x] **T10** Impute (train-split medians and flags for every NaN), apply the 3-way split (train → 2023-06-30, val → 2024-06-30, test H2 2024), save `features.parquet`
- [x] **T11** Choose the panel → `panel_sites.csv`. **Gate 4** → `hashes.json` → commit `fan-out-1` → write handoff → start a **fresh main session (P0)** → launch Lanes A, B, C (P2, P3, P4)

## Phase 2: Fan-out 1 (parallel; main polls status files every 5 min)

**Lane A** (P2, notebook 04, cores N//2)
- [x] **T12** Seasonal baseline, linear, ridge, run in that order and timed
- [x] **T13** RF, HistGB, XGBoost: tune on validation, appending each result as it finishes
- [x] **T14** Retrain on train+val, score test through the test-once flags, save outputs. **Gate 5**

**Lane B** (P3, notebook 05, cores 3N//10)
- [x] **T15** SARIMA on the panel (d=0, calendar-based Fourier terms, freq D, one-step `apply`), saving per site as each finishes
- [x] **T16** Prophet on the panel (lag-1 regressor with no NaN), save outputs. **Gate 6**

**Lane C** (P4, notebooks 02 then 06, cores = the rest)
- [x] **T17** EDA figures (using the map route), Kruskal–Wallis with ε², interpretations. **Gate 3**
- [x] **T18** Classification (persistence score = `pm25_lag1`, logistic, RF, XGBoost), threshold chosen on validation, test-once flags. **Gate 7**

## Phase 3: Join (main)

- [x] **T19** Join gate. Then notebook 07: merge metrics, compute full-test and panel metrics plus the persistence reference row, segments, drivers (robust OLS, grouped permutation), scorecard, failure conditions. After the notebook: merge logs and update this file
- [x] **T20** Evaluation figures, including the two test windows
- [x] **T21** Block diagram as implemented → `<OUT>/figures/`. **Gate 8** → `hashes.json` → commit `metrics-frozen` → make metrics and figures read-only → handoff → **fresh main session (P0)** → launch Lanes D, E, R (P5-D, P5-E, P5-R)

## Phase 4: Fan-out 2 (parallel)

**Lane D** (report)
- [x] **T22** Write `final_report.md` (all 23 sections, with the `<<LANE_R_RESULT>>` token in §15) and `fill_rerun.py`
- [x] **T23** Build the PDF through a temporary file, render 3 pages for the visual check. **Gate 9 (draft)**

**Lane E** (slides)
- [x] **T24** 15-slide deck with speakable notes, plus `slides_text.md`. **Gate 10**

**Lane R** (re-run, background)
- [x] **T25** Run `run_nb --rerun` for 01 → 03 → {04, 05, 02→06} → 07 with the Phase 2 core budgets, and compare. **Gate 11** *(Done 15:36: FAIL only on 3 wall-clock timing keys; every model value reproduces. Reported honestly in §15 per spec §8.)*

## Phase 5: Finish (main)

- [x] **T26** Once D and E are `pass`: run the grading review in a fresh session (P6) → `review/grading_review.md`
- [x] **T27** Apply spec §0.8 (associational wording; §18/§20/slides association-not-causation statement; slide 5 "System Design and Workflow" checked by hand and logged; limitations merged into slide 15). Fix High and Medium issues, then rerun Gates 9 (draft) and 10. If a fix touched notebooks, `src/` or metrics, rerun the affected notebooks in rerun mode and rerun Gate 11
- [x] **T27b** Wait for Lane R's final state → `fill_rerun.py` → rebuild the PDF → **Gate 9 (final)** → commit
- [x] **T28** README (layout, data links, sizes and hashes, setup, run order, parallel notes, runtimes) and `requirements.txt` generated from the lock file
- [x] **T29** Confirm every row of the traceability matrix (spec §7)
- [x] **T30** Self-check (spec §8), including `git diff fan-out-1 -- src/checks.py`
- [x] **T31** Build `submission/Aggregation_Air_Final_Submission.zip` (<100 MB, no raw data, `.venv` or parquet files), list its contents, final commit → summary and reminders to the user
