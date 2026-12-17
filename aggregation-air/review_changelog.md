# Review changelog: spec v2 → v3

Three independent reviewers checked the plan:
- **C:** concurrency and race conditions (14 findings)
- **D:** data and ML correctness (22 findings)
- **E:** environment, recovery and grading (26 findings)

All 62 findings were accepted. In the spec, each fix is tagged with its finding ID, for example [C1].

## Decisions made with you
- **Year-long validation window [D8].** Train is 2021-01 → 2023-06, validation is 2023-07 → 2024-06, and test is H2 2024 (unchanged). Tuning and the Unhealthy-day threshold now see every season. The report discloses the change from the proposal.
- **Fresh deck [E24].** The team hasn't presented yet and will present from this deck. The speaker notes are written to be spoken aloud and sized to the time limit from kickoff.
- **Deadline is tonight [E26].** The checkpoints count from T0: Gate 4 by +2h, Gate 8 by +4h, report and slides by +6h, package by the earlier of +8h or 11 pm PT. A 7-step cut order says what to drop if you fall behind, plus a list of things that are never cut.

## High-severity fixes

### Concurrency
- **[C1] Lane R overwriting outputs/.** The re-run could have written into `outputs/` and then compared outputs/ against itself, so it would pass even if nothing reproduced. The output directory is now an absolute path, rerun mode refuses to write under `outputs/`, and the frozen folders are read-only.
- **[C2][E1] Lanes killed by shell timeouts.** Long runs would have been killed when the agent's shell call timed out, and main couldn't tell a finished lane from a crashed one. Every notebook now runs detached through `src/run_nb.py`, which writes a status file with a heartbeat.
  - A lane counts as **crashed** when its heartbeat goes stale or its PID disappears.
  - A lane counts as **overdue** at twice its time estimate.
- **[C3][E16] Test-once flags blocking crash recovery.** Flags now store a config hash. Re-scoring after a crash is allowed only when the hash matches, so a crash no longer forces anyone to delete flags.
- **[C4] Notebook 07 writing outside its folder.** It no longer writes to `report/`, `run_log.md` or `tasks.md`. The block diagram goes to `outputs/figures/`.
- **[C5] Too many threads.** BLAS and OpenMP threads now follow each lane's core budget. Lane B uses one thread per worker. Lane R uses the same core split as Phase 2 instead of N−1 cores per notebook.

### Data and ML
- **[D1] Deduplication order.** The fixed order is event type → pollutant standard → sample duration → POC mean. Wildfire "Included" and "Excluded" rows can no longer be averaged together.
- **[D2] Covariate files.** One sample duration is chosen per parameter, so 1-hour and 8-hour statistics are never mixed.
- **[D3] Wind direction.** Wind is averaged as u/v components, never as degrees (350° and 10° no longer average to 180°).
- **[D4] Site subset.** There's now a concrete allocation algorithm (K ≈ 350k rows), with fallbacks for sparse regions. DC is mapped to the Northeast region.
- **[D5] Missing lags.** `min_periods` is set on rolling windows, and leftover NaNs in the lag features are imputed with a flag, so Gate 4 can't deadlock.
- **[D6] Perturbation test.** The cutoff falls inside the test period and the comparison is made before imputation, so the test doesn't fail for the wrong reason.

### Environment, recovery and grading
- **[E2] Venv activation** doesn't carry between shell calls. Every command calls the `.venv` python directly, and the run registers a named Jupyter kernel (`aa475`).
- **[E3] Python 3.11 missing.** Fallback: `uv` installs it without admin rights.
- **[E4] plotly and kaleido** versions are pinned to a compatible pair, with a matplotlib fallback for the maps.
- **[E5] Graphviz.** If the `dot` binary isn't installed, the block diagram is drawn with matplotlib.
- **[E11] Truncated downloads.** Downloads go to a `.part` file, are tested, then renamed. A broken zip is allowed to be re-downloaded instead of deadlocking.
- **[E13] Laptop sleep.** The laptop stays plugged in with the lid open, and `caffeinate` keeps macOS awake.
- **[E14] Kickoff order.** T00a creates the project folder before the planning review reads from it.
- **[E15] Resume.** Lane status survives a resume, so a new main session doesn't relaunch lanes that are still running.
- **[E20] Gate loosening.** No check may be weakened after `fan-out-1`, and T30 diffs `checks.py` against that commit.
- **[E23] Submission zip.** New task T31 builds the zip: under 100 MB, no raw data.

## Medium and low fixes
- **[C6]** Lane R's run order is fixed, and the core count each run used is recorded so the two runs can be compared.
- **[C7]** The §15 placeholder token in the report now has draft and final modes, plus a `fill_rerun.py` script that main runs at T27b.
- **[C8]** All file writes are atomic.
- **[C9]** Memory caps on the random-forest grids, and estimators are freed after scoring.
- **[C10][E7]** Chrome and LibreOffice run with isolated profiles, and every output's modification time is checked.
- **[C11]** Explicit-path commits only. Any fix after the freeze re-triggers Gate 11.
- **[C12–C14]** Kernel-launch spacing, extra `.gitignore` entries, parquet hashes for resume, and handling for Windows file locks.
- **[D7]** The champion is chosen on validation RMSE, not test RMSE.
- **[D9]** The persistence classifier uses a continuous score.
- **[D10]** A persistence reference row is added to the regression results.
- **[D11]** Robust OLS, a criterion 4 count that excludes the lag features, and ε² effect sizes, since nearly everything is "significant" at this sample size.
- **[D12]** Permutation importance runs on a 20k-row sample, with grouped lag features.
- **[D13]** SARIMA: d fixed at 0, Fourier terms built from the calendar, and a definition of what counts as failure.
- **[D14]** Defined when failure condition 3 counts as occurred.
- **[D15]** Gate 11 has three tiers: PASS, PASS-with-notes, FAIL.
- **[D16]** Small negative PM2.5 values are clamped to 0.
- **[D17]** Partial-day hourly means are filtered out.
- **[D18]** The leakage notes are written out explicitly.
- **[D19]** The Gate 5 checks are made meaningful.
- **[D20]** STL handles data gaps.
- **[D21]** Row-count margin.
- **[D22]** Terms that were left undefined now have definitions.
- **[E6][E8]** pandoc from `pypandoc_binary`; the Chrome route is the default; pymupdf for page renders; honest wording if a visual check isn't actually done; `slides_text.md` for the reviewer.
- **[E9]** A lock file makes installs reproducible across resumes.
- **[E10]** Local git identity set for the project repo.
- **[E12]** Download speed is measured at kickoff.
- **[E17]** Tuning results and per-site fits are saved as they finish.
- **[E18]** Lane R's commands work as written, and raw data is never re-downloaded.
- **[E19]** A fresh main session starts at each join, via a written handoff.
- **[E21]** Every install is approved at kickoff, with a fallback for each. The agent never stops later to ask.
- **[E22]** Lanes preferably run in separate terminal sessions.
- **[E25]** The §21 contribution wording is confirmed at kickoff, with a reminder for Itay to confirm it.
- **[E26]** Deadline checkpoints and the cut order.
