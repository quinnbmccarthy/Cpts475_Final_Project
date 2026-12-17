# Lane E log (T24 slides)

STATUS: STARTED 2026-12-16T13:12:10-08:00 pid=1429 (T24 slides)
STATUS: GATE 10 PASS 2026-12-16T13:20:20-08:00
STATUS: DONE 2026-12-16T13:20:20-08:00

---

## Notes
- Build: `.venv\Scripts\python.exe slides\build_slides.py` (python-pptx 1.0.2, 13.333 x 7.5 in, "Title Only" layout so every slide has a real title placeholder). Writes through src.io.atomic_write (temp file in slides/, then os.replace). Runtime about 2 s.
- Every number on slides, notes and slides_text.md is computed from outputs/metrics/metrics.json (display strings used verbatim for Gate 10) or src/config.py (thresholds, split dates, seed, row floor). Library versions on the sources slide come from requirements.lock.txt.
- Figures used (outputs/figures/): eda_national_daily, eda_season_region, eda_map_mean, eda_spearman, block_diagram, eval_rmse_mae_bar, clf_pr_curves, eval_feature_importance. Native PowerPoint objects: site-funnel bar chart (slide 5), covariate match-rate table (slide 4), model table (slide 9).
- Speaker notes: 123-140 words per slide, 1,955 words total; about 14.0 min at 140 wpm (53-60 s per slide), inside the kickoff default of 45-60 s per slide.
- slides_text.md: titles, on-slide text, notes per slide (read back from the built pptx), suggested speaker split, and "Likely questions and answers" (10 Q&As), per spec 0.7.
- LibreOffice is not installed (declined at kickoff), so no soffice render. Visual check instead: a copy of the deck in the session scratchpad (outside the project) was exported to PNG through the installed PowerPoint (COM), and every slide was inspected. Fixed after the first render: slide 2 card header overlapping body, slide 5 value axis starting at -150, slide 8 split labels running off the right edge, slide 13 last scorecard row crowding the slide number, slide 14 empty card space, notes over 60 s on slides 3/8/9/10/14/15, mid-number line breaks on slides 8 and 14. Final render: no overflow, overlap or off-slide content seen.
- Content choices worth review: slide 11 states openly that ridge (test RMSE 5.02) and persistence (5.05) beat the champion XGBoost on test RMSE; slide 3 notes attribute the June 2023 spike to Canadian wildfire smoke (external context, not a pipeline result); slide 7 names California's San Joaquin Valley as the highest-mean area (from outputs/tables/eda_site_summary.csv, top four sites in Kern, Fresno, Kings counties); APA references on slide 15 should be matched against the report's §23 by main.
- Gate 10: PASS (all 20 checks). Not committed.
