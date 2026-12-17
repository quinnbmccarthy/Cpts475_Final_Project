STATUS: T27 FIXES DONE 2026-12-16T16:17:24-08:00
STATUS: DONE 2026-12-16T15:47:26-08:00
STATUS: GATE 9 PASS 2026-12-16T15:47:26-08:00
STATUS: STARTED 2026-12-16T13:13:14-08:00 pid=1050
STATUS: RELAUNCHED 2026-12-16T15:37:13-08:00

# Lane D log (T22 report, T23 PDF)


## Relaunch (2026-12-16T15:37:13-08:00)

First session died ~13:22 PT mid-edit of build_report.py. On disk: build_report.py runs cleanly (15 figures, 18 tables). Main's Gate 9 draft: all checks pass except PDF page count (28). Task: cut to 12-15 pages without dropping sections or required content.

### Result
- Gate 9 (draft): PASS, all 27 checks (`python -m src.checks 9 draft`, 2026-12-16T15:47:26-08:00). PDF: 15 pages (was 28). 14 figures, 15 tables, 23 sections.
- Simulated final mode (token replaced by the current `rerun_sentence()`, PDF built to the scratchpad): still 15 pages. Last page is ~65% full, so there is some slack for the §15 sentence and §0.8 edits.
- Built via `report/build_report.py --pdf` -> `src.pdfbuild.build_pdf` (Chrome, temp file then rename).

### What was cut or compacted to fit (no section or required item dropped)
- style.css: margins 0.8/0.85in -> 0.55/0.65in; body stays 10.5pt, line-height 1.32 -> 1.18; tables 8.8 -> 8.5pt; references 9pt; tighter heading/paragraph/list spacing.
- Figures: the previous build used `{.wNN}` classes with no CSS, so every figure printed full width. Each figure now has an explicit height cap (2.0-2.8in). Four side-by-side pairs with equal heights (widths proportional to aspect ratio): peak/ordinary windows, the two site maps, Spearman/STL, obs-vs-pred/permutation importance. Each figure keeps its own number and caption.
- Dropped one figure: champion/baseline residuals at three panel sites (eval_residuals_sites.png). §16 now has 9 figures (spec asks for 8-10). The point it made (episode-onset errors, no sustained bias) is still stated in §11 and §14 via the extreme-day table and obs-vs-pred figure.
- Tables merged: the post-hoc "without the 2 out-of-range days" RMSE and the fit/tuning times are now columns of the full-test table (was 3 tables; fit times are still reported, as spec 8.14 requires). The n column moved into the captions. The library/version table became a sentence in §8 (all versions still listed). The tuning-grid table drops the two untuned models (named in the caption) and lists only the varied hyperparameters.
- Narrow tables (Kruskal-Wallis, cleaning funnel, extreme-day RMSE) float right of their paragraph.
- Prose tightened in every section; bullets merged in §4, §6, §8, §12, §13, §18, §19; §9 now carries the "≥ 35.5 vs > 35.5" note (spec §0.7).
- Fixed: EDA title crop left glyph descenders at the top of the maps (crop now cuts at the first blank row).

### fill_rerun.py
- Covers PASS, PASS-with-notes (names keys), FAIL (keys with both values), missing, and unfinished/failed Lane R. Each branch was tested with mock files.
- Added: if every FAIL key is a wall-clock timing key (`*_seconds`, `runtime`, `wall`), the sentence says so and that no data, model or evaluation value differed by more than 1e-3.
- NOTE FOR MAIN: the current outputs_rerun/metrics/gate11.json has verdict FAIL only because of lanes.clf.runtime_seconds, lanes.eda.runtime_seconds and lanes.ts.fit_wall_seconds, which are not in NONDETERMINISTIC_KEYS. lane_R.status.json currently says state "fail". The sentence generated now reads as a timing-only FAIL.

### Visual check (pymupdf, rendered and viewed)
- Page 1: Title block with both names, §1-§4 and the start of §5. Research question in italics, goal list readable. No figures. Clean.
- Page 8 (middle): The panel table (Table 10) is full width and legible. The region RMSE bar chart (Figure 3) is readable at 2.0in. Table 11 floats right with the paragraph wrapping. About 20% blank at the bottom because the classification table moved to the next page.
- Page 15 (last): Future-work bullets and all 16 APA references with hanging indents. About 35% blank at the bottom.
- Also checked: page 7's full-test table (10 columns) fits the width. Numeric columns are now right-aligned.
- In draft, the token renders as "<>" in the PDF (pandoc reads <<...>> as an autolink-like span). The .md has the exact token, and fill_rerun replaces it before the final PDF.

## T27 grading-review fixes (2026-12-16T16:17:24-08:00)

Source: review/grading_review.md §4, §5, §6, §8 and spec §0.8. All numbers are computed in build_report.py from metrics.json, outputs/tables/ or saved predictions.

Applied:
- H1: §18 has a new bullet, "Associations, not causes" (associations at monitor locations; not causal effects; not population exposure). §20 "Misuse" has a short version.
- H2: all §4d report replacements are in. Grepped final_report.md for driv|caus|effect: 18 hits. The only "driving" hits are the verbatim criterion-4 quotes (§10 list, §19). "causal effects" appears only in the disclaimers. The rest are "because", statistical "effect size(s)" and "effective sample size". Also changed "RMSE drives model selection" to "is used to pick the champion".
- H3 (a): HC1 dependence caveat in §10. Robustness count computed in code: importance > 2×std gives 4 features (o3_lag1, rh_lag1, no2_lag1, co_lag1). Also reported: 5 of 10 have std ≥ importance.
- H3 (b): Table 4 has a Direction column (sign of the OLS coefficient). The sentence "7 of the 10 are negative associations" is computed from it.
- H3 (c): §18 bullet "Near-automatic significance and dependence" covers Kruskal–Wallis and OLS independence.
- H3 (d): the §22 wording is replaced. The prose label reads "**Pattern Identification: Met** (with caveats)". The scorecard verdict is unchanged, and Gate 9's label+verdict check still passes.
- "Robust OLS" is renamed to "OLS with HC1 errors" throughout. The Table 4 column is "p (HC1)".
- M1: the §16 West/Northwest claim is rewritten from eda_season_region.csv, with asserts that the claims hold. "Summer highest in 7 of 9 regions" is computed. §22 is updated to match.
- M2: §7 now says metrics.json is the source of every model metric, with supporting tables and the post-hoc check named. §12 says "the metrics, tables and figures".
- M5: §22 now says we measured association with next-day levels, not with Unhealthy days.
- M6: Table 4 caption gives units. §10 adds ozone per 0.01 ppm (0.13 µg/m³ lower) and the temperature sign flip (ρ 0.17 vs negative coefficient), with an assert.
- M10: new Table 11, season RMSE for XGBoost, ridge and persistence (from eval_segments_season.csv), floated right. §14 says the per-site residual figure was omitted to save space.
- M11: removed lanes, core budgets, atomic writes, preflight gates, launcher and tooling trivia (§6, §7, §8, §13, §18, §19). §13 "Parallel execution" becomes "Test discipline" (test-once flag kept). Table 14 (gates) is replaced by one sentence (count of all 33 data/model gate runs, all PASS, computed) and a pointer to outputs/logs/.
- Lows:
  - L1: Kruskal–Wallis table no longer floats, so it prints after Table 4.
  - L2: funnel table sits after the Cleaning paragraph.
  - L3: computed ratios, 2.0× validation and 1.8× test.
  - L4: Table 13 caption says training starts 2021-01-02 because the first day has no previous-day value.
  - L5: "Minor changes" bullet added to §12.
  - L6: Prophet reason is "time and compute", matching the slides Q&A.
  - L8: Figure caption gives the count of hidden site-days that are under-predicted (recomputed with the notebook's 99.9th-percentile clip).
  - L9: §22 now contrasts PR-AUC 0.42 vs 0.35 with F1 0.46 vs 0.44.
  - L10: "much cheaper to maintain" deleted.
  - L11: "Unhealthy (USG or worse, ≥ 35.5 µg/m³)" at first use (§3 goal 5).
  - L13: §6 items 1–3, 5, 14 and 20 applied ("an 18.9%" via a helper). Items 15–19 are slides only.
- L15: fill_rerun.py timing-only FAIL now reads "Gate 11 FAILED, but only on 3 wall-clock timing keys … (original, re-run) … All model metrics reproduced: every other value matched within a relative 1e-6." Gate 11 lists every diff above 1e-6 and stores no full diff list. If a full list ("diffs") appears, the sentence reports the largest non-timing relative difference instead.
- §5 interpretation extras: MAPE/MedAE read for the champion; classifier thresholds called uncalibrated scores; panel gap tied to §18; the STL "narrow range" wording removed.

Skipped:
- H5: §21 stays the spec default (kickoff §0.7; Itay confirms).
- M7: no invented dates.
- L7 (state outlines): needs a notebook rerun after the freeze.
- L12, L14, L16, H4, M3, M4, M8, M9, M12: slides, README or src/, which belong to main.
- §5 item 10 (STL trend numbers): not in metrics.json, so only the wording was softened.

Layout to stay at 15 pages:
- Moved the ROC/PR figure from §16 to §14 (classification). §16 now has 8 figures, within the 8–10 target.
- National and season-region figures shrunk slightly. The Spearman/STL and obs-pred/importance pairs are now 74% and 72% width.
- References 8.8pt.
- A few §14, §15, §17, §19 and §20 sentences shortened.
- Simulated final: token replaced with the current rerun_sentence() gives 15 pages.

Result: Gate 9 (draft) PASS, PDF 15 pages, 14 figures, 15 tables, 23 sections.

Visual check, rendered pages 1, 5, 8 and 15:
- p1: title and both names, the goal 5 USG wording.
- p5: Table 4 with the Direction column, then Table 5 (Kruskal–Wallis) in order, then §11.
- p8: the panel table and the season table floated beside the season paragraph.
- p15: conclusion and all references, with some space left at the bottom.
