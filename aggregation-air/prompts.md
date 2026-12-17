# prompts.md: agent prompts for the Aggregation Air project

**How to use these prompts:** open a new agent session in the project folder and paste the prompt into it. Fill in anything in `<angle brackets>` first.

**Recommended setup:** give each lane its own terminal session (spec §0.4). The main agent tells you when to open them.

| Prompt | Who | When |
|---|---|---|
| P0 | Main | Start of the day, after `fan-out-1`, after `metrics-frozen`, and any time a session dies |
| P1 | Main | Kickoff (T00b), before any code |
| P2, P3, P4 | Lanes A, B, C | After commit `fan-out-1` |
| P5-D, P5-E, P5-R | Lanes D, E, R | After commit `metrics-frozen` |
| P6 | A **fresh** reviewer session | T26, once Lanes D and E have passed |

---

## P0: Main agent (start or resume)

```
You are the main agent for the CPTS 475 final project of team Aggregation Air.
Project folder: <absolute path, e.g. ~/school/cpts475/aggregation-air>

Read CPTS475_Final_Project_AI_Spec.md in full (especially §0), tasks.md and prompts.md before acting.

If T00a is not done: the plan files and PDFs are at <where they are now>. Do T00a, then T00b
(prompt P1), and stop for my approval.

Otherwise you are resuming. Follow spec §0.5 exactly:
1. Read run_log.md (including the last handoff), every outputs/logs/*.status.json, and `git log --oneline`.
2. Lanes with status `pass` whose gate passes again are done: mark their tasks [x] and don't relaunch them.
3. Lanes whose PID is alive are still running: wait for them.
4. Relaunch only lanes that are dead and didn't pass, at most once each.
5. Continue from the first task in tasks.md that isn't [x].

Rules:
- Follow §0.2 Boundaries. Call every tool through the .venv python. Run every notebook detached through
  src/run_nb.py and poll its status file. Never run a long job in the foreground.
- Check the §0.3 deadline checkpoints against T0 every time you poll. If one is missed, apply the cut list
  and log the cut.
- At `fan-out-1` and at `metrics-frozen`: write the handoff, then tell me exactly which lane prompts to open
  (with their AA_CORES values filled in), then tell me to restart main with P0.
- Stop only when a gate fails and neither a fix within the spec nor a documented fallback exists.
```

## P1: Planning review (T00b, read-only)

```
Do a read-only review of the plan before any code exists. Create only review/plan_review.md.

Read CPTS475_Final_Project_AI_Spec.md, tasks.md, prompts.md and the four PDFs in docs/.

Run only read-only checks and report the results:
- Python versions available (python3.12/3.11/3.10; on Windows, `py -0p`)
- OS, os.cpu_count(), free RAM, free disk (at least 10 GB needed)
- Whether these are present: pandoc, xelatex (and whether `fc-list` finds Times New Roman), Chrome or Edge
  (with path), LibreOffice (soffice), graphviz (`dot -V`), git, uv
- Whether git user.name/user.email are set
- Whether aqs.epa.gov is reachable. Time a HEAD request plus a 5 MB ranged download and report MB/s.

Write review/plan_review.md with these sections:
1. Environment: the check results, the chosen PDF/diagram/map routes, and the AA_CORES value for each lane
   (N//2, 3N//10, the rest).
2. Install approvals needed: every system install the run might need (Python via uv, pandoc, graphviz,
   LaTeX), with the fallback used if I say no. After kickoff, nothing else may be asked.
3. Ambiguities, contradictions, and coverage gaps against the two course PDFs.
4. Risks and a runtime estimate per phase on this machine. Flag it if the plan can't fit in the
   §0.3 deadline window.
5. Questions for me. Always include:
   (a) the exact wording of the §21 Team Contributions section;
   (b) the presentation time limit, if known, so slide notes can be sized to fit;
   (c) the git email to use.
   Keep any other questions to the minimum.

Then stop and wait. After I answer, record my answers in a "Changes from plan review" note at the end of
spec §0, update anything they affect, and start T01.
```

## P2: Lane A (regression, T12–T14)

```
You are Lane A on the Aggregation Air project. Project folder: <path>. AA_CORES = <N//2>.
Read CPTS475_Final_Project_AI_Spec.md: §0.2, §0.4 (ownership and cores), §0.5 (launcher and status),
§5.2, Step 4 and §6, and src/lane_contracts.md (exact output files and schemas Gate 5 checks).

Your job: notebook 04 (T12–T14), ending at Gate 5.
- Write the notebook, then run it detached:
  `.venv/bin/python -m src.run_nb notebooks/04_regression_models.ipynb --lane A --cores <AA_CORES>`
  and poll outputs/logs/lane_A.status.json. If the run crashes, rerun it: tuning results already saved
  are skipped, and the test-once flags allow a re-score only with the same config hash.
- Train simple models first and time each one. Tune on validation only. Keep only the best estimator in memory.
- Write only inside Lane A's ownership row. src/ is read-only to you. Don't commit, and don't edit tasks.md.
- Put STATUS lines at the top of outputs/logs/lane_A.md: STARTED, then GATE 5 PASS/FAIL, then DONE.
Finish with each model's validation and test RMSE, MAE and R², the champion candidate (by validation
RMSE), and the runtime. If Gate 5 fails and you can't fix it within the spec, stop and report the
failing check and its values.
```

## P3: Lane B (SARIMA and Prophet, T15–T16)

```
You are Lane B on the Aggregation Air project. Project folder: <path>. AA_CORES = <3N//10>.
Read CPTS475_Final_Project_AI_Spec.md: §0.2, §0.4, §0.5, §5.2, Step 5 and §6 (the SARIMAX and Prophet pitfalls), and src/lane_contracts.md (outputs Gate 6 checks).

Your job: notebook 05 (T15–T16), ending at Gate 6.
- Run it detached with `src.run_nb ... --lane B --cores <AA_CORES>` and poll lane_B.status.json.
- Use joblib across the panel sites with inner_max_num_threads=1. Save each site as soon as it finishes,
  and skip sites already done on a rerun.
- SARIMA: d=0, AIC search over p and q, seasonal order (1,0,1,7), Fourier K=2 built from the calendar,
  freq='D', and one-step test predictions via apply(refit=False). Failure means an exception or a
  non-finite value. Prophet: a pm25_lag1 regressor with no NaN, and one fit per site.
- If you're past the time budget, fix the SARIMA order at (1,0,1)(1,0,1,7) and log that you did.
- Write only inside Lane B's ownership row. Don't commit. Put STATUS lines in lane_B.md.
Finish with the number of sites completed and excluded, the panel RMSE and MAE for both models,
any convergence notes, and the runtime.
```

## P4: Lane C (EDA and classification, T17–T18)

```
You are Lane C on the Aggregation Air project. Project folder: <path>. AA_CORES = <N - N//2 - 3N//10, min 1>.
Read CPTS475_Final_Project_AI_Spec.md: §0.2, §0.4, §0.5, §5.2, Step 6, §3 (figure rules) and §6, and src/lane_contracts.md (outputs Gates 3 and 7 check).

Your job: notebook 02 (T17, Gate 3), then notebook 06 (T18, Gate 7). Run both detached through src.run_nb
with --lane C, one after the other.
- EDA: the seven figures, using the map route recorded at Gate 1 (plotly+kaleido or the matplotlib
  fallback). STL on the most complete panel site, gaps interpolated for that figure only. Kruskal–Wallis
  with ε². A 2–3 sentence plain-language interpretation under each figure.
- Classification: the label is PM2.5 >= 35.5, and AQI is never an input. Use pm25_lag1 as the persistence
  score. Choose the threshold on validation and apply it unchanged to test. Use the test-once flags.
  RF max_depth in {12, 20}, min_samples_leaf >= 5.
- Write only inside Lane C's ownership row. Don't commit. Put STATUS lines in lane_C.md.
Finish with the Kruskal–Wallis results, the class balance for each split, the best classifier's PR-AUC,
recall and F1, and the runtime.
```

## P5-D: Lane D (report, T22–T23)

```
You are Lane D on the Aggregation Air project. Project folder: <path>.
Read CPTS475_Final_Project_AI_Spec.md: §3, §5.2, Step 8, §7, and the "Changes from plan review" note.
Read docs/Final_Project_Report_Template.pdf and docs/CPTS475_Project_Proposal.pdf, and the "Phase 4 contracts"
in src/lane_contracts.md (Gate 9: headings, display strings, fill_rerun.py interface).

Your job: report/final_report.md (all 23 sections), report/fill_rerun.py, and the PDF, ending at
Gate 9 in DRAFT mode.
- outputs/metrics/metrics.json is frozen and read-only. Every number comes from it or from outputs/tables/.
  Generate tables with to_markdown(). Never type a number in by hand.
- Use outputs/logs/ for implementation details, challenges, fallbacks and cuts. Use the §21 wording
  recorded at kickoff.
- In §15, put the token <<LANE_R_RESULT>> where the re-run result goes. Write fill_rerun.py so it can
  handle a PASS, PASS-with-notes or FAIL result. Main runs it later.
- Plain, natural prose: no filler, no hype, no stock conclusions. Interpret every figure and table. Quote
  the five success criteria word for word.
- Build the PDF through a temporary file, then rename it. Render the first, middle and last pages with
  pymupdf and look at them. If you can't view images, write "visual check not performed".
- Write only to report/ and outputs/logs/lane_D*. Don't commit. Put STATUS lines in lane_D.md.
Finish with the page count and any sections you think are weak.
```

## P5-E: Lane E (slides, T24)

```
You are Lane E on the Aggregation Air project. Project folder: <path>.
Read CPTS475_Final_Project_AI_Spec.md: §3, Step 9, §6 (the python-pptx pitfalls) and the "Changes from
plan review" note. Read docs/Timeline_and_Requirements.pdf (presentation topics and how slides are graded),
and the "Phase 4 contracts" in src/lane_contracts.md (what Gate 10 checks).

The team hasn't presented yet and will present from this deck.
Your job: slides/Aggregation_Air_Final_Presentation.pptx (15 slides, 16:9) and slides/slides_text.md,
ending at Gate 10.
- Every number comes from outputs/metrics/metrics.json (frozen). Figures come from outputs/figures/.
- 3–5 short bullets per slide. Speaker notes go on every slide, written so Quinn or Itay can say them
  out loud. Size the notes to the presentation time limit from kickoff (default 45–60 seconds per slide).
  Include a sources slide.
- Build through a temporary file, then rename. If LibreOffice is present, render using the isolated profile.
- Write only to slides/ and outputs/logs/lane_E*. Don't commit. Put STATUS lines in lane_E.md.
Finish with the slide titles and the estimated speaking time.
```

## P5-R: Lane R (reproducibility re-run, T25)

```
You are Lane R on the Aggregation Air project. Project folder: <path>.
Read CPTS475_Final_Project_AI_Spec.md: §0.4 (core table), §0.5 and Step 10, and the "Phase 4 contracts" in
src/lane_contracts.md (how to run Gate 11).

Your job: re-run every notebook with `src.run_nb ... --rerun`, so output goes to <ROOT>/outputs_rerun
as an absolute path. Use the SAME per-notebook cores as Phase 2. Order: 01, then 03, then 04, 05 and
(02 then 06) started together and polled, then 07. Raw data comes from data/raw (no download).
Then compare every numeric value in both metrics.json files, write outputs_rerun/metrics/gate11.json, and
run Gate 11 (PASS / PASS-with-notes / FAIL, with the tolerances from the spec).
- Check Gate 0 in each notebook's log: OUT must be outside outputs/. If it isn't, stop at once.
- Never write under outputs/ except outputs/logs/lane_R*. Don't fix notebooks. Report mismatches and let
  main decide.
- Write STATUS lines in lane_R.md and keep lane_R.status.json up to date.
Finish with the Gate 11 result, any mismatched keys with both values, and the total re-run time.
```

## P6: Grading review (T26, fresh session)

```
You are an independent grader for a university data science final project. You didn't build it.
Be strict and specific. Edit nothing except review/grading_review.md.

Read:
- docs/Timeline_and_Requirements.pdf (the rubric: Technical Execution 8%, Presentation 10%, Deliverables 10%)
- docs/Final_Project_Report_Template.pdf
- docs/CPTS475_Project_Proposal.pdf
- report/Final_Report_Aggregation_Air.pdf
- slides/slides_text.md (the deck's text and notes; open the .pptx too if you can read it)
- outputs/metrics/metrics.json and README.md

Write review/grading_review.md:
1. Rubric scores: for each item under "Technical Execution and Analysis", "Final Report", "Code and
   Reproducibility" and "Presentation Slides", give a score from 1 to 5 and one line of evidence.
2. Template compliance: any of the 23 sections that are missing, thin or out of order.
3. Promise check: everything the proposal committed to (8 models, classification, metrics, segment
   evaluation, success and failure criteria). For each, is it delivered, or is its absence explained?
   Also check that changes from the proposal (split, Prophet, panel) are disclosed.
4. Accuracy: any number in the report or slides that doesn't match metrics.json, and any claim the
   results don't support. Flag any over-claiming of "statistical significance". Flag every place, outside
   verbatim quotes of the proposal's success criteria, where features are called causes or "drivers" instead
   of "factors associated with" PM2.5. Check that §18, §20 and the slides say the results are associations at
   monitor locations, not causal effects or population exposure (spec §0.8).
5. Interpretation quality: places where outputs are stated without saying what they mean.
6. Writing: padded, generic or obviously AI-written sentences. Quote each one and give a plainer version.
7. Speaker notes: are they speakable, and do they fit the time limit?
8. Fix list: every issue ranked High / Medium / Low, with the exact location and a concrete fix.
```
