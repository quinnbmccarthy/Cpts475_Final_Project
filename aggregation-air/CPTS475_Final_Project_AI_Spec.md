# Project Spec: CPTS 475 Final Project — PM2.5 Analysis and Forecasting

This spec is one of three files that work together:
- **`CPTS475_Final_Project_AI_Spec.md`** (this file): what to build, the rules, and the checks.
- **`tasks.md`**: the numbered tasks, which lane each belongs to, and their status. Resume from here.
- **`prompts.md`**: exact prompts for the main agent, the planning review, each parallel lane, and the grading review.

Version 3. This revision includes three independent reviews (concurrency, data/ML, and environment/recovery). The finding IDs in brackets, such as [C1], [D4] and [E11], show where each rule came from.

---

## 0. How to Run This Spec

### 0.0 Ground rules

- **Where it runs:** on the user's laptop (32 GB+ RAM), through its shell, inside the project folder (see T00a).
- **Deadline: tonight, Dec 16.** Priority is speed. Wherever there's a choice, take the faster option that still meets every requirement. Don't run experiments that aren't asked for.
- **Kickoff (T00a–T00b) is the only planned stop.** Create the folder, run the read-only planning review (P1), and get the user's approval for every install that might be needed and every open question. After that, run straight through.
- **Validation gates.** Every step ends with a gate: a function in `src/checks.py` that prints PASS or FAIL for each check and raises on any failure. If a gate fails:
  - Fix the cause within this spec.
  - If you can't, use the documented fallback if one exists.
  - Otherwise stop and report the gate, the check that failed, the values involved and what you tried.
- **Never invent results.** Every number, table and figure in the deliverables must come from code that actually ran. Never claim to have done a check you didn't do. For example, if you can't view images, write "visual check not performed" [E8].

### 0.1 Machine prep (confirm at T00b) [E13]

1. The laptop stays plugged in with the lid open all day.
2. On macOS, main runs `caffeinate -dimsu &` at T01 and records its PID. On Windows, the user sets sleep to "Never" by hand; the agent doesn't change system settings.
3. At least 10 GB of disk must be free: about 3 GB for the venv, about 1 GB for the raw data, plus parquet files and the re-run.
4. Don't open files in `report/` or `slides/` in another app until their lane passes. On Windows, an open file can't be overwritten [C14].

### 0.2 Boundaries

**Always**
- Set the random seed to 42.
- Read paths, dates, thresholds and cores from `src/config.py`.
- Call tools through the venv interpreter, `.venv/bin/python -m …` (Windows: `.venv\Scripts\python.exe -m …`). Never rely on `source`/`activate`; each shell call starts fresh [E2].
- Start every notebook run through `src/run_nb.py` (0.5). Never call nbconvert directly. Never run anything expected to take more than 5 minutes in the foreground [E1][C2].
- Write every parquet, JSON, CSV, PNG, PDF and PPTX through `src/io.atomic_write` (write to a temporary file, then `os.replace`). On Windows, retry 5× at 1 s intervals on `PermissionError`. "Skip if it exists" also requires that the file opens [C8].
- Run the gate before marking a task done, and write timings, row counts and deviations to your log.
- In sequential phases, commit after every gate that passes. Commit explicit paths only (`git add <paths>`), never `git add -A` while a lane is running [C11]. Use the message `T##: Gate N passed`.
- Generate results tables from CSVs with code.

**Ask the user, at kickoff only** [E21]
- Every system install the run might need: pandoc (if `pypandoc_binary` isn't enough), graphviz `dot`, `uv`/Python, LaTeX. P1 lists them and the user approves or declines each one up front.
- After kickoff, if something isn't approved, take its documented fallback. Never stop to ask.
- Changing any decision in 5.2 or any constraint in 5.1. This is a hard stop.
- Changing any threshold in `src/checks.py` after commit `fan-out-1`. This is a hard stop.

**Never**
- Never use AQI, or anything else derived from same-day PM2.5, as a model input.
- Never score the test set before tuning is finished, and never score it under a different configuration (see the test-once flags in 5.2).
- Never edit files in `data/raw/`. The only exceptions are `.part` files and zips that fail Gate 1b: delete those and download again [E11].
- Never type a number by hand that isn't in the metrics files.
- Never substitute another dataset, or quietly drop a required model, figure or section.
- Never run contingency experiments to rescue a missed target.
- Never weaken, skip or delete a check in `src/checks.py` after commit `fan-out-1`. Adding checks is fine [E20].
- Never write outside your lane's ownership row (0.4). In re-run mode, never write under `outputs/` [C1].

### 0.3 Deadline control (tonight) [E26]

Let **T0** be the time T01 finishes. Main records it in `run_log.md`. Hard checkpoints:

| Checkpoint | Deadline | If missed |
|---|---|---|
| Gate 4 passed | T0 + 2 h | Apply cuts 1–3 below |
| Gate 8 passed | T0 + 4 h | Apply cuts 1–6 |
| Gates 9 and 10 passed | T0 + 6 h | Apply cut 7 |
| Package (T31) | **earlier of T0 + 8 h or 11:00 pm PT** | Stop all lanes and package whatever has passed. Report every gap honestly |

**Cut order.** Cut from the top first. Log every cut, and name it in report §18 and §19.
1. Lane R's full re-run. Replace it with a re-run of notebooks 01 and 03 plus Gate 4 only, and say so in §15.
2. LibreOffice rendering and visual page checks. Keep the geometry and text checks.
3. The SARIMA order search. Use the fixed order (1,0,1)(1,0,1,7).
4. RF and XGBoost grids down to 4 configurations each; classifier grids down to 2.
5. The ordinary 14-day test-window figure.
6. The residual time-series figures. Keep observed vs. predicted.
7. The P6 review, cut down to accuracy and template compliance only.

**Never cut:** the 8 regression models, the classification task, the 23-section PDF, the 15-slide pptx, the executed notebooks, the README with the data link, the metrics-consistency checks, and T31 packaging.

### 0.4 Execution plan and parallel lanes

```
PHASE 0  Kickoff (main)          T00a folder+files → T00b plan review (P1) → user approves → T01 git
PHASE 1  Sequential (main)       T02–T11  env → download → clean → features → split → panel
                                 ── Gate 4 → commit "fan-out-1" → handoff → fresh main session (P0) ──
PHASE 2  Fan-out 1 (3 lanes)     Lane A: T12–T14 regression 1–6
                                 Lane B: T15–T16 SARIMA + Prophet (18-site panel)
                                 Lane C: T17–T18 EDA + classification
                                 ── join gate ──
PHASE 3  Join (main)             T19–T21 merge → evaluation → scorecard → block diagram
                                 ── Gate 8 → commit "metrics-frozen" → freeze → handoff → fresh main session ──
PHASE 4  Fan-out 2 (3 lanes)     Lane D: T22–T23 report + PDF (draft mode)
                                 Lane E: T24 slides
                                 Lane R: T25 reproducibility re-run (background)
PHASE 5  Finish (main)           T26 review → T27 fixes → T27b fill §15 → T28 README → T29 trace → T30 self-check → T31 package
```

**Launching lanes** [E22]. Separate terminal sessions in the project folder are the preferred setup: one agent session per lane, started with that lane's prompt from `prompts.md`. Subagents are acceptable only if the tool can run detached processes. Main doesn't babysit lanes. It polls only the lane status files (0.5) every 5 minutes.

**Fresh main sessions** [E19]. Do this at `fan-out-1` and at `metrics-frozen`:
1. Main writes a handoff of up to 10 lines to `run_log.md`: what's done, what's running, the next task, and any deviations.
2. Main tells the user to start a new main session with P0.
3. The new session resumes from the status files.

**File ownership.** No two writers ever touch the same file. Here `<OUT>` means the absolute output directory from `config.py`: `outputs/` normally, `outputs_rerun/` for Lane R.

| Writer | Writes only to |
|---|---|
| Main | `src/`, `tasks.md`, `outputs/logs/run_log.md`, notebooks 01/03/07, `review/`, `README.md`, `requirements*.txt`, `submission/`, `.gitignore`, and git |
| A | `notebooks/04_*`, `<OUT>/tables/regression_*`, `<OUT>/tables/preds_regression.parquet`, `<OUT>/metrics/metrics_regression.json`, `<OUT>/figures/reg_*`, `<OUT>/flags/test_A_*`, `<OUT>/logs/lane_A*` |
| B | `notebooks/05_*`, `<OUT>/tables/ts_*`, `<OUT>/tables/preds_ts.parquet`, `<OUT>/metrics/metrics_ts.json`, `<OUT>/figures/ts_*`, `<OUT>/logs/lane_B*` |
| C | `notebooks/02_*`, `notebooks/06_*`, `<OUT>/tables/eda_*`, `<OUT>/tables/clf_*`, `<OUT>/metrics/metrics_eda.json`, `<OUT>/metrics/metrics_clf.json`, `<OUT>/figures/eda_*`, `<OUT>/figures/clf_*`, `<OUT>/flags/test_C_*`, `<OUT>/logs/lane_C*` |
| D | `report/*`, `outputs/logs/lane_D*` |
| E | `slides/*`, `outputs/logs/lane_E*` |
| R | `outputs_rerun/**` only, plus `outputs/logs/lane_R*` |

Rules while lanes run:
- Lanes treat `src/` as read-only, and never commit or edit `tasks.md`.
- Notebook 07 writes only under `<OUT>`. Merging logs into `run_log.md` and updating `tasks.md` are actions main takes after the notebook finishes, never cells inside it [C4].

**Sharing the CPU** [C5][C6][D15]. At T02, main records `N = os.cpu_count()` in `config.py`. `run_nb.py` sets `AA_CORES` plus `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS`, `VECLIB_MAXIMUM_THREADS` and `NUMEXPR_NUM_THREADS` to the lane's budget before the kernel starts.

| Notebook | Cores (used in Phase 2 **and** by Lane R) |
|---|---|
| 04 (Lane A) | `max(1, N // 2)`: `n_jobs`/`nthread` for RF and XGBoost |
| 05 (Lane B) | `max(1, (3*N) // 10)`: joblib workers, with `inner_max_num_threads=1` |
| 02 and 06 (Lane C) | `max(1, N - N//2 - (3*N)//10)`: `n_jobs` for RF and XGBoost |
| 01, 03, 07 | `N` (they run alone) |

Each notebook records the cores it used in its metrics JSON under `_meta.cores`.

**Memory** [C9]: keep only the best estimator found so far. Call `del` and `gc.collect()` after scoring each candidate.

**Time plan** (compute minutes; agent writing time comes on top):

| Phase | With lanes |
|---|---|
| 0–1 Kickoff, env, download, clean, features | ~60 |
| 2 Lanes A/B/C | ~50 |
| 3 Join + evaluation | ~20 |
| 4 Report and slides (writing), with the re-run in the background | ~60–90 |
| 5 Review, fixes, package | ~40 |

### 0.5 Launcher, status files, resume [C2][E15][C12][C13]

In T02, main writes `src/run_nb.py`. Usage:

```
.venv/bin/python -m src.run_nb <notebook.ipynb> --lane X --cores K [--rerun]
```

The launcher does the following:
1. Builds the environment explicitly: `AA_CORES`, the thread variables, an **absolute** `AA_OUTPUT_DIR`, `AA_RUN_MODE` (normal or rerun), and `IPYTHONDIR=<OUT>/.ipython_<lane>`. It passes these through `subprocess.run(env=...)`, with no shell syntax.
2. Runs `python -m nbconvert --to notebook --execute --ExecutePreprocessor.kernel_name=aa475 --ExecutePreprocessor.timeout=7200`. Normal mode uses `--inplace`. Rerun mode uses `--output-dir <OUT>/notebooks`, which it creates first.
3. Writes `<OUT>/logs/lane_X.status.json` atomically: `{state: running|pass|fail, task, notebook, pid, started, heartbeat, exit_code}`. A background thread refreshes `heartbeat` every 60 s.
4. Appends stdout and stderr to `<OUT>/logs/lane_X.<nb>.out`.
5. Waits 5 s between kernel launches. If a kernel fails to start, it retries once.

Agents start the launcher detached:
- macOS/Linux/Git Bash: `nohup … > /dev/null 2>&1 &`
- PowerShell: `Start-Process -NoNewWindow`

Then they poll the status file. A lane is:
- **pass** only when its status file says `pass`, whatever the lane agent says in chat.
- **crashed** if its state is `running` and the heartbeat is more than 5 min old, or its PID is gone.
- **overdue** at 2× its time-plan estimate.

If a lane crashes, main relaunches it once. If it crashes again, or is overdue, main applies the cut list or stops and reports.

Each lane also writes `STATUS:` lines at the top of its markdown log for people to read:
```
STATUS: STARTED <iso time> pid=<pid>
STATUS: GATE <n> PASS / FAIL
STATUS: DONE
```

**Resuming.** A new main session (P0) does this:
1. Read this spec, `tasks.md`, `run_log.md` and every `*.status.json`, and run `git log --oneline`.
2. Treat a lane as **done** if its status is `pass` and its gate re-runs PASS. Mark its tasks `[x]` and don't relaunch it.
3. Treat a lane as **running** if its PID is alive (`ps -p` / `tasklist`). Wait for it.
4. Otherwise, relaunch only that lane.
5. In sequential phases, continue from the first task in `tasks.md` that isn't `[x]`. Rerun any `[~]` notebook from the top.

Checkpointing keeps a crash from repeating finished work:
- At each gate commit, main writes `outputs/logs/hashes.json` (SHA-256 of every parquet under `outputs/`) and commits it. On resume, any parquet whose hash doesn't match is regenerated by the notebook that produces it.
- Long notebooks save progress as they go [E17]:
  - each tuning result is appended to `regression_tuning.csv`
  - each panel site's fit is appended to `ts_orders.csv` and `preds_ts_partial.parquet`

  On rerun they skip configurations and sites already recorded. This is safe because results are seeded.

**Gate 0 (preflight).** Every notebook's first cell runs this and writes the result to its log [C1]:
- `OUT` is absolute.
- In rerun mode, `OUT` isn't under `ROOT/outputs`.
- The thread environment variables equal `AA_CORES`.
- `threadpoolctl.threadpool_info()` shows no pool larger than `AA_CORES`.
- `sys.executable` is inside `.venv`.

### 0.6 Commands

Run from the project root. The examples are macOS/Linux; Windows uses `.venv\Scripts\python.exe` in place of `.venv/bin/python`.

```bash
# --- T01: git ---
git init
git config user.name "Aggregation Air"; git config user.email "<user email>"          # local to this repo [E10]
printf ".venv/\ndata/raw/\noutputs_rerun/\n*.parquet\n.ipynb_checkpoints/\n__pycache__/\n*.tmp-*\n*.part\n.~lock.*#\nsubmission/\n" > .gitignore

# --- T02: Python + venv [E3] ---
# find 3.12/3.11/3.10: `python3.11 --version` etc.; Windows: `py -0p`
python3.11 -m venv .venv
# fallback without admin (approved at kickoff): pip install --user uv && uv python install 3.11 && uv venv -p 3.11 .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install pandas numpy pyarrow matplotlib seaborn "plotly==5.24.1" "kaleido==0.2.1" \
  scikit-learn xgboost statsmodels prophet python-pptx jupyter nbconvert ipykernel tabulate graphviz \
  requests pypdf pymupdf pypandoc_binary threadpoolctl joblib          # [E4][E6][E8]
.venv/bin/python -m ipykernel install --user --name aa475
.venv/bin/python -m pip freeze > requirements.lock.txt                  # after Gate 1 passes; resumes install from this [E9]
.venv/bin/python -c "import os; print(os.cpu_count())"

# --- run a notebook (always detached, through the launcher) ---
nohup .venv/bin/python -m src.run_nb notebooks/04_regression_models.ipynb --lane A --cores 6 > /dev/null 2>&1 &
cat outputs/logs/lane_A.status.json                                      # poll

# --- run a gate alone ---
.venv/bin/python -m src.checks 2

# --- commit after a gate passes (explicit paths) ---
git add src notebooks/03_feature_engineering.ipynb outputs/logs tasks.md && git commit -m "T10: Gate 4 passed"

# --- report → PDF, route 2 (DEFAULT): HTML, then headless Chrome/Edge [E6][E7][C10] ---
PANDOC=$(.venv/bin/python -c "import pypandoc; print(pypandoc.get_pandoc_path())")
"$PANDOC" report/final_report.md -s --embed-resources --css report/style.css \
  --resource-path=report:outputs/figures -o report/final_report.html
"<chrome-or-edge-path>" --headless=new --disable-gpu --no-first-run --no-pdf-header-footer \
  --user-data-dir="<tmp>/aa_chrome_D" --print-to-pdf="<abs>/report/build.pdf" "file:///<abs>/report/final_report.html"
# then atomic_write-rename build.pdf → Final_Report_Aggregation_Air.pdf; check mtime > command start

# --- route 1 (only if xelatex exists AND the font is found by fc-list) ---
"$PANDOC" report/final_report.md -o report/build.pdf --pdf-engine=xelatex \
  --resource-path=report:outputs/figures -V geometry:margin=1in -V mainfont="Times New Roman"

# --- render PDF pages to PNG for the visual check [E8] ---
.venv/bin/python -c "import fitz,sys; d=fitz.open('report/Final_Report_Aggregation_Air.pdf'); [d[i].get_pixmap(dpi=80).save(f'report/check_p{i+1}.png') for i in (0, len(d)//2, len(d)-1)]"

# --- slides → PDF for a visual check (only if LibreOffice exists) [C10] ---
soffice -env:UserInstallation=file:///<tmp>/aa_lo_E --headless --convert-to pdf --outdir slides slides/Aggregation_Air_Final_Presentation.pptx

# --- freeze after Gate 8 [C1] ---
chmod -R a-w outputs/metrics outputs/figures            # Windows: attrib +R outputs\metrics\* /S & attrib +R outputs\figures\* /S
```

Chrome locations:
- macOS: `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome`
- Windows: `C:\Program Files\Google\Chrome\Application\chrome.exe` (Edge also works)

### 0.7 Changes from plan review (T00b, approved by Quinn 2026-12-16 ~12:10 PT)

These answers override anything earlier in this spec. Details are in `review/plan_review.md`.

**Machine and environment**
- Windows 11 desktop, 24 cores, 31 GB RAM. Sleep is already "Never", so §0.1 items 1–2 don't apply. Item 4 still applies.
- **Memory budget: ~16 GB free** for the whole run (checked at kickoff). Lanes A, B and C share it. Lane A must free each RF/XGBoost candidate before fitting the next one, and every lane keeps only its best estimator (§0.4 Memory).
- **Python 3.13** venv: `py -3.13 -m venv .venv`, then call `.venv\Scripts\python.exe`. Pin `pandas>=2.2,<3`. Other packages as in §0.6.
- Notebooks are launched detached with PowerShell `Start-Process -WindowStyle Hidden`. A smoke test at T02 confirms that the heartbeat survives the launching shell call.

**Install approvals**

| Install | Decision | Consequence |
|---|---|---|
| venv pip packages | Approved | — |
| `cmdstanpy.install_cmdstan()` | Approved | Used only if the prophet toy fit fails |
| Graphviz | Declined | Block diagram is drawn with matplotlib |
| LibreOffice | Declined | No slide render. Geometry and text checks only |
| TinyTeX/tlmgr packages | Declined | PDF uses route 2: Chrome, falling back to Edge |
| uv / other Python | Declined | Not needed |

**Git (T01)**
- The project folder is `aggregation-air/` inside an existing repo whose remote is on GitHub.
- Don't run `git init`, and don't run `git config`. Commit as the repo's existing user.
- `.gitignore` lives at `aggregation-air/.gitignore`.
- Commit explicit paths under `aggregation-air/` only.
- Don't push.

**Deadline.** Keep the internal deadline: package by the earlier of T0 + 8 h or 11:00 pm PT tonight (Dec 16). The official due date is Dec 18, 11:59 pm PT.

**§21 wording.** Use the spec default from Step 8.21 [E25]. Remind the user that Itay should confirm it.

**Presentation.** The time limit is unknown. Size the speaker notes at the default 45–60 s per slide, about 11–15 min in total.

**Lane E.** Also add a "Likely questions and answers" section to `slides/slides_text.md`. This prepares for the graded Q&A. It is not a slide.

**Report headings.** Use the template's exact wording, including "17. Optimization Techniques Used, if Applicable".

**Success criteria.** Quote each one with its bold proposal label, for example "Variance Explained Target: …".

**Extreme days.** Use ≥ 35.5 µg/m³. The proposal wrote "> 35.5". Note this in §9.

### 0.8 Spec update for Lanes D and E (Quinn, 2026-12-16 ~13:15 PT)

Lanes D and E were already running when this update arrived, so **main applies it at T27**. Lanes don't restart for it. It overrides Step 8, Step 9 and P6 where they differ.

1. **Wording.**
   - Outside verbatim quotes of the proposal's success criteria, describe features as "factors associated with" PM2.5. Never call them causes or "drivers".
   - §18, §20 and the limitations content of the slides must say that the results are associations at monitor locations, not causal effects or population exposure.
   - P6 checks this under Accuracy.
2. **Slides.**
   - Add a "System Design and Workflow" slide right after "Dataset". It shows `outputs/figures/block_diagram.png` and the parallel-lane pipeline design, with speaker notes for Quinn.
   - Merge "Limitations and ethics" into the conclusions slide, so the deck stays at 15. The new order is in Step 9.
3. **Gate 10 and `src/checks.py`.** The current Gate 10 already accepts the new deck: it checks topic keywords in titles, not slide order, and the merged title still has to contain "limitation", "conclusion" and "source"/"reference". **Don't edit `src/checks.py` for this update.** Gate 11 requires `git diff --quiet metrics-frozen -- … src`, so any edit to `src/` after the freeze makes Gate 11 fail. At T27 main checks the new slide by hand and logs the result:
   - a slide titled "System Design and Workflow" sits directly after "Dataset";
   - it shows the block diagram;
   - its notes name Quinn.

---

## 1. Role and Objective

Your job is to carry out the full final project for team **Aggregation Air** (Quinn McCarthy and Itay Shemesh). That means three things:
1. Build and run a reproducible Python pipeline on EPA AirData daily PM2.5 data for 2021–2024.
2. Write the final report in Markdown and convert it to PDF.
3. Build the presentation slides as a .pptx file. The team hasn't presented yet and will present from this deck.

The research question, from the approved proposal:

> How do PM2.5 concentrations vary across seasons and geographic locations in the United States, which environmental and temporal factors are most strongly associated with unhealthy conditions, and how accurately can future PM2.5 concentrations be predicted using historical air-quality and meteorological data?

- **Title:** Spatio-Temporal Analysis and Predictive Modeling of PM2.5 Concentrations Across the United States
- **Team:** Aggregation Air — Quinn McCarthy, Itay Shemesh
- **Proposal roles:**
  - Itay: backend and pipelining (dataset acquisition, cleaning, preprocessing, pipeline setup)
  - Quinn: database integration and system design (architecture, data storage, infrastructure)
  - Both members contribute to the analysis, code, documentation and presentation.

**Source documents** (copied into `docs/` at T00a):
- `Timeline_and_Requirements.pdf`: the rubric and deliverable rules
- `Final_Project_Report_Template.pdf`: the 23 report sections
- `CPTS475_Project_Proposal.pdf`: what the team promised
- `Sample_Projects.pdf`: where the topic came from (idea #13)

---

## 2. Deliverables

```
aggregation-air/
├── CPTS475_Final_Project_AI_Spec.md  tasks.md  prompts.md
├── README.md  requirements.txt  requirements.lock.txt
├── docs/                       # the four course PDFs
├── data/raw/                   # 32 EPA zips (git-ignored)
├── notebooks/  01_load_and_clean · 02_eda_and_visualization · 03_feature_engineering ·
│               04_regression_models · 05_time_series_models · 06_aqi_classification · 07_evaluation_and_figures
├── src/
│   ├── config.py               # ROOT, OUT (absolute), RAW (=ROOT/data/raw, never under OUT), seed, splits, thresholds, regions, N
│   ├── io.py                   # atomic_write, safe readers
│   ├── run_nb.py               # launcher + status/heartbeat
│   ├── data.py  features.py  models.py  metrics.py
│   └── checks.py               # gates 0–11, CLI: python -m src.checks <gate>
├── outputs/
│   ├── logs/                   # run_log.md, lane_*.md, lane_*.status.json, *.out, hashes.json
│   ├── metrics/                # metrics_regression/ts/eda/clf.json → metrics.json
│   ├── figures/                # PNG ≥150 dpi, incl. block_diagram.png
│   ├── tables/  processed/  flags/
├── outputs_rerun/              # Lane R only (git-ignored)
├── review/  plan_review.md  grading_review.md
├── report/  final_report.md  style.css  fill_rerun.py  Final_Report_Aggregation_Air.pdf
├── slides/  Aggregation_Air_Final_Presentation.pptx  slides_text.md
└── submission/ Aggregation_Air_Final_Submission.zip     # T31, git-ignored
```

1. **Code**
   - Seven notebooks, executed top to bottom with their outputs saved.
   - Shared logic lives in `src/`.
   - The first cell of each notebook runs Gate 0, and the last cell runs that notebook's gate.
   - Add comments wherever the reason for a step isn't obvious.
2. **README.md**, covering:
   - the folder layout
   - data access (the links, the download cell, and the size and SHA-256 of each file)
   - setup
   - the run order and which notebooks can run in parallel
   - measured runtimes
3. **requirements.txt**, derived from the lock file. Pin the direct dependencies only.
4. **Final report**: `Final_Report_Aggregation_Air.pdf`, 23 sections, about 12–15 pages.
5. **Slides**: `Aggregation_Air_Final_Presentation.pptx`, 15 slides in 16:9, with speaker notes written so the team can present from them.
6. **`outputs/metrics/metrics.json`**: the single source for every number that appears in the deliverables.
7. **Submission zip** (T31) [E23]. It contains:
   - the PDF and the pptx
   - the notebooks (with outputs) and `src/`
   - `README.md` and `requirements.txt`
   - `outputs/metrics/`, `outputs/figures/` and `outputs/tables/*.csv`

   It excludes `data/raw`, `.venv`, `outputs_rerun`, `*.parquet` and `docs/`. It must be under 100 MB. The agent never uploads it; one team member submits it.

---

## 3. Formatting Requirements

**Report**
- Use the template's headings in template order, numbered 1–23. "Conclusion and Future Work" is 22 and "References" is 23.
- Put the title and both members' full names on page 1.
- Number and title every figure (for example, "Figure 3. …"). Each needs labeled axes with units (µg/m³), a legend if it shows more than one series, and at least one sentence interpreting it.
- Number and title every table. Generate results tables with `DataFrame.to_markdown()`.
- Use APA style for references.
- Write in plain, natural prose. No filler or hype.

**Figures**
- At least 150 dpi.
- Axis labels at least 11 pt.
- Colorblind-safe palettes.
- File names start with the lane's prefix.

**Slides**
- Every chart has a title, labeled axes and a legend readable from the back of a room.
- Include a sources slide.
- Write speaker notes on every slide.

---

## 4. Data Inputs

Source: EPA AirData pre-generated daily files at https://aqs.epa.gov/aqsweb/airdata/download_files.html, downloaded from `https://aqs.epa.gov/aqsweb/airdata/<file>`. Filter on **Parameter Code**, never on Parameter Name.

| File (×4 years) | Parameter code(s) | Use |
|---|---|---|
| `daily_88101_YYYY.zip` | 88101 | Target, site IDs, coordinates, dates |
| `daily_44201_YYYY.zip` | 44201 (O3, ppm) | Co-pollutant |
| `daily_42101_YYYY.zip` | 42101 (CO, ppm) | Co-pollutant |
| `daily_42602_YYYY.zip` | 42602 (NO2, ppb) | Co-pollutant |
| `daily_42401_YYYY.zip` | 42401 (SO2, ppb) | Co-pollutant |
| `daily_TEMP_YYYY.zip` | 62101 (°F) | Weather |
| `daily_WIND_YYYY.zip` | 61103 speed (knots), 61104 direction (deg); fallback 61101/61102 scalar | Weather |
| `daily_RH_DP_YYYY.zip` | 62201 (RH %) | Weather |

**Download** [E11][E12]
1. Use `requests` with `stream=True`, `timeout=60` and a generic User-Agent.
2. Write to `<file>.part`, run `testzip()`, then rename to the final name.
3. On failure, retry 3 times with backoff of 10, 30 and 90 s.
4. Log the size, SHA-256 and download time of every file. EPA regenerates these files, so the hashes go in the README too.
5. The approved download speed is measured at kickoff.

**Covariate deduplication** [D2]: for each covariate file, do the following in order:
1. Log `value_counts()` of (`Sample Duration`, `Pollutant Standard`).
2. Keep one Sample Duration per parameter: "1 HOUR" if it's present, otherwise the most common one.
3. Apply dedup steps (a) and (b) from Step 2.
4. Average across POCs.
5. Log the duration you chose for each parameter.

**Wind** [D3]
1. Pivot 61103 and 61104 on (site, POC, date).
2. Compute u = −ws·sin(θ) and v = −ws·cos(θ), with θ in radians (θ is the direction the wind blows from).
3. Compute u and v at the site, then average **u and v** for the county fallback. Never average degrees.
4. If 61103/61104 are missing, use 61101/61102 and log that you did.

**Join**
- The key is (`State Code`, `County Code`, `Site Num`, `Date Local`). The code columns are zero-padded strings: state 2 digits, county 3, site 4.
- If there's no match at the site, use the county's daily mean.

**Gate 1b**
- All 32 zips exist, are larger than 0 bytes and pass `testzip()`.
- Each zip contains exactly one CSV.
- Each CSV header includes `State Code`, `County Code`, `Site Num`, `Parameter Code`, `Date Local`, `Arithmetic Mean`, `Latitude`, `Longitude`, `Sample Duration`, `Pollutant Standard`, `POC`, `Event Type` and `Observation Count`.
- In each file, the minimum and maximum `Date Local` fall within its year.
- Each file contains its expected parameter code.
- No `.part` files remain.

---

## 5. Instructions

### 5.1 Instructor constraints (dataset approval, Oct 15, 2026)

These override the proposal:
1. Use a manageable subset that covers all years and a range of locations, with **at least 250,000 observations after cleaning**. Report the final count.
2. Start with simpler models, and record their training times before moving to heavier ones.
3. Split the data chronologically.
4. Lags and rolling averages may use only past observations.
5. AQI is never an input.

### 5.2 Fixed design decisions

**Task**
- Predict the daily mean PM2.5 at a site on day *t*.
- Features may come only from day *t−1* or earlier, plus calendar features of day *t* and static site attributes.
- One-day-ahead forecasts only. Never use same-day pollutant or weather values.

**Splits.** These were changed at plan review so that validation covers every season [D8]:
- Train: 2021-01-01 → 2023-06-30
- Validation: 2023-07-01 → 2024-06-30
- Test: 2024-07-01 → 2024-12-31

The proposal gave train as 2021–2023 with validation in "mid 2024". Report §12 and §13 record this change and the reason for it. `metrics.json` stores the row count, mean PM2.5 and Unhealthy rate for each split.

**Tuning and test scoring**
- Tune on validation only.
- Retrain on train + validation, then score the test set.
- No cross-validation and no significance tests on model comparisons. Report point estimates.

**Test-once flags** [C3][E16]
- Each flag lives at `<OUT>/flags/test_<lane>_<model>.json`, containing `{config, config_hash, timestamp, n_test_rows, reexec_count}`.
- If a flag already exists when you go to score:
  - With the **same** `config_hash`, re-scoring is allowed (a deterministic re-run after a crash). Increment `reexec_count` and log it.
  - With a different hash, fail hard.

**Champion** [D7]
- The champion is the model among 1–6 with the lowest **validation** RMSE.
- Report its test metrics. If another model has a lower test RMSE, say so.

**Leakage notes** [D18]. These are allowed, and here's why:
- County-fallback covariates enter the model only at *t−1*.
- Fit the scaler on train for tuning, then refit it on train + validation for the final model.
- Imputation medians come from the train split and are kept unchanged at retrain.
- After retrain, the seasonal baseline uses train + validation monthly means.
- The IQR outlier flag is never a feature.

**Other fixed decisions**
- **Exceptional events:** keep them, with no special handling.
- **Classification label:** "Unhealthy" if PM2.5 on day *t* is ≥ 35.5 µg/m³, otherwise "Healthy".
- **Model 8 is Prophet, not LSTM.** This is a documented change from the proposal.
- **Missed success targets:** report them as "Not met" with an explanation. No contingency runs.
- **Geography:**
  - Contiguous US only, in NOAA's nine climate regions: Northwest, West, Southwest, Northern Rockies and Plains, Upper Midwest, Ohio Valley, South, Southeast, Northeast.
  - DC (11) maps to Northeast.
  - The state-to-region map lives in `config.py`.

### 5.3 Pipeline

#### Step 1: Environment (T02) and download (T03). Main.

1. **Environment.** Set it up with the commands in 0.6 and write `src/` (config, io, run_nb, checks skeleton).
2. **PDF route.** Route 2 (pandoc from `pypandoc_binary`, then Chrome or Edge) is the default. Use route 1 only if `xelatex` exists and the font check passes.
3. **Block-diagram route.** Use graphviz if `dot -V` works. Otherwise use matplotlib boxes and arrows [E5].
4. **Map route.** Use plotly + kaleido if the kaleido test passes. Otherwise use a matplotlib longitude/latitude scatter [E4].
5. **Download** the 32 zips (Section 4).

**Gate 1**
- Every package imports.
- `prophet` fits a 30-row toy series.
- The kaleido test writes a PNG within a 60 s timeout. If it doesn't, record the map fallback.
- `dot -V` is checked, and the result is recorded.
- The chosen PDF route converts a test Markdown file (µg/m³, R², one PNG, one 6-column table) into a PDF larger than 0 bytes whose modification time is newer than the command.
- `pymupdf` renders page 1 of that PDF.

Write `requirements.lock.txt` and commit.

**Gate 1b** (Section 4): commit.

#### Step 2: Load and clean (T04–T08). Main. Notebook 01.

1. **Load.** Load the `daily_88101` files, reading only the columns you need. Record the raw row and column counts. The proposal says 3,242,020 × 29; confirm or correct this. Log `value_counts()` of `Sample Duration`, `Pollutant Standard` and `Event Type`.
2. **Filter to the contiguous US.** Drop AK (02), HI (15), PR (72), VI (78), GU (66), MP (69), AS (60), and the Canada/Mexico codes (CC, 80).
3. **Deduplicate in this exact order** [D1]:
   - (a) For each (site, POC, date, Sample Duration), keep one Event Type, in this priority: Included > None > Excluded.
   - (b) Drop rows that differ only in `Pollutant Standard`, keeping the first after sorting by standard.
   - (c) For each (site, date), keep only the highest-priority Sample Duration present: "24 HOUR" > "24-HR BLK AVG" > "1 HOUR". For "1 HOUR" rows, require `Observation Count` ≥ 18 [D17].
   - (d) Average across POCs.

   If a Sample Duration value isn't on the priority list, stop and report it.
4. **Tidy.** Parse dates, drop duplicates, and sort by site, then date.
5. **Outliers** [D16]
   - Set values in [−5, 0) to 0.
   - Drop values below −5 or above 1,000.
   - Flag values more than 3×IQR outside each site's quartiles, but keep them.
   - Log the counts for each of these.
6. **Completeness and regions.** Keep sites with ≥85% valid days out of 1,461, then assign each site its region.
7. **Subset selection** [D4][D21]
   1. Let r̄ be the mean number of rows per eligible site, and K = round(350,000 / r̄).
   2. Give each region min(5, its number of eligible sites).
   3. Split the remaining K slots across regions in proportion to their eligible counts.
   4. Sort site IDs, then sample with `np.random.default_rng(42)`.
   5. If the total falls outside 300k–400k, add or remove sites in the largest region.
   6. If a region has only 1–4 eligible sites, keep all of them and log it.
   7. If a region has 0 eligible sites, continue with 8 regions, log it, and record failure condition 3 as having occurred.
   8. If all eligible rows together come to less than 300k, keep everything; it still has to be ≥250k.
8. **Covariates.** Deduplicate and compute wind per Section 4, then join with the county fallback. Record the site-level and county-level match rates for each covariate.
9. **Save.** Write `cleaned.parquet` and `<OUT>/tables/cleaning_funnel.csv`.

**Gate 2**
- (site, date) is unique.
- 300k ≤ rows ≤ 400k. The fallback in 7.8 allows down to 250k.
- All 4 years are present, each with ≥20% of rows.
- Every region present has min(5, eligible) sites. Any region with 0 sites is logged.
- PM2.5 has no NaN and lies in [0, 1000].
- Every site has ≥85% completeness.
- No non-contiguous states remain.
- The funnel row counts never increase from one step to the next.
- Every match rate is in [0, 1].
- **Recompute test:** recompute PM2.5 for 20 random rows directly from the raw zip with the same rules. Absolute tolerance 1e-9 [D22].

Commit.

#### Step 3: Features, split, panel (T09–T11). Main. Notebook 03.

1. **Features.** First reindex each site to daily frequency. Then build:
   - PM2.5 lags *t−1* through *t−7*.
   - Rolling mean, std, min and max over 3- and 7-day windows, computed after `shift(1)`. Use `min_periods=2` for the 3-day window and `min_periods=4` for the 7-day window [D5].
   - *t−1* values of O3, CO, NO2, SO2, temperature, u, v and RH.
   - Calendar features of day *t*: month, day of week, day-of-year sine/cosine, and a season index.
   - Latitude, longitude and region one-hot.
2. **Drop and impute.**
   - Drop rows that are missing the target or `pm25_lag1`.
   - Every remaining NaN, in covariates **and** in PM2.5 lags or rolling features, gets the **training-split** median plus a 0/1 flag [D5].
3. **Split** using the dates in 5.2, and save `features.parquet`.
4. **Panel.** Pick 2 sites per region, choosing the most complete and breaking ties with seed 42. Write them to `panel_sites.csv`. If a region has fewer than 2 sites, take what exists and log it.

**Gate 4**
- No feature name contains "aqi", and same-day PM2.5 isn't a feature. Check against an exact list of feature columns.
- **Recompute test:** for 200 random rows, recompute `pm25_lag1`, `pm25_lag7` and `roll7_mean` by calendar date with the same `min_periods`, comparing **before imputation**. Tolerance 1e-9, and NaN must match NaN.
- **Future-perturbation test** [D6]: pick 5 sites and a cutoff on or after 2024-07-01. Add +1000 to every value on or after the cutoff, rebuild the features **without** outlier filtering, and compare features dated on or before the cutoff **before imputation**. They must be unchanged.
- The imputation medians equal medians computed from train-split rows only.
- The splits are disjoint and in order, and their counts add up to the total.
- There are ≥250k modeling rows. Record the count.
- No inf, and no NaN in any feature.
- `panel_sites.csv` exists, with each region represented by up to 2 sites.

Write `hashes.json`, then commit `fan-out-1`, then hand off (0.4), then launch Lanes A, B and C.

#### Step 4: Regression 1–6 (T12–T14). Lane A. Notebook 04.

1. **Train in this order, logging each fit time:**
   1. Seasonal baseline: each site's monthly mean from train, falling back to the region's monthly mean.
   2. Linear regression on standardized features.
   3. Ridge, with alpha ∈ {0.1, 1, 10, 100}.
   4. Random forest: `n_estimators=200`, `max_depth` ∈ {12, 20, None}, `min_samples_leaf` ∈ {1, 5}, `n_jobs=AA_CORES`.
   5. HistGradientBoostingRegressor: `learning_rate` ∈ {0.05, 0.1}, `max_leaf_nodes` ∈ {31, 63}, `max_iter` ∈ {300, 600}, `early_stopping=False`.
   6. XGBoost: `tree_method="hist"`, `nthread=AA_CORES`, `max_depth` ∈ {6, 8}, `learning_rate` ∈ {0.05, 0.1}, `n_estimators=1000`, `subsample=0.8`, `early_stopping_rounds=50` on validation.
2. **Save as you go.** Append each configuration's validation result to `regression_tuning.csv` as soon as it's scored, and skip configurations already recorded [E17]. Keep only the best estimator, using `del` and `gc.collect()` [C9].
3. **Select and score.** Choose each model's configuration by validation RMSE. Retrain on train + validation (for XGBoost, `n_estimators` = best iteration + 1). Score the test set through the test-once flag.
4. **Save:**
   - `preds_regression.parquet`
   - `regression_fit_times.csv`
   - `metrics_regression.json` (validation and test metrics, `_meta.cores`)

**Gate 5**
- Every model has a finite prediction for every test row.
- The baseline RMSE, recomputed from the saved predictions, matches the reported value.
- There is one flag per model, and its hash matches the final configuration.
- Fit times are recorded in the order the models were trained.
- Any model other than the baseline with a negative test R² must be investigated. If it can't be fixed, fail. R² is `r2_score` pooled over all test rows [D19].

#### Step 5: SARIMA and Prophet (T15–T16). Lane B. Notebook 05.

1. **Setup.**
   - Load `panel_sites.csv`.
   - Run the sites with `joblib.Parallel(n_jobs=AA_CORES)` inside `parallel_config(backend="loky", inner_max_num_threads=1)`.
   - Append each site's result as it finishes, and skip sites already done.
2. **SARIMA (model 7)** [D13]
   - The series gets a daily `DatetimeIndex` with `freq='D'`, with gaps left as NaN.
   - Build the Fourier exogenous terms (annual, K=2) from the calendar for **every** date. Don't take them from `features.parquet`.
   - Fix d=0 and search p, q ∈ {0,1,2} by AIC, with seasonal order (1,0,1,7). Set `enforce_stationarity=False` and `enforce_invertibility=False`.
   - Fit on train + validation.
   - Produce one-step-ahead test predictions with `res.apply(full_endog, exog=full_exog, refit=False).predict(start=test_start, end=test_end)`, keeping `dynamic=False`.
   - A **failure** is an exception or non-finite parameters or predictions. Warnings aren't failures. On failure, retry with order (1,0,1). If that also fails, add the site to `ts_excluded_sites.csv`.
3. **Prophet (model 8).**
   - Use weekly and yearly seasonality, plus a `pm25_lag1` regressor.
   - The regressor gets no NaN in history: forward-fill from past values only, and fill the first day from the training median [D18].
   - One fit per site, on train + validation. Predict the test dates using the actual *t−1* values.
4. **Save:**
   - `preds_ts.parquet`
   - `ts_orders.csv`
   - `metrics_ts.json` (`_meta.cores`)

**Gate 6**
- Every site that wasn't excluded has both predictions for every observed test date.
- At least 15 sites remain.
- **One-step check:** at 5 random test dates, set all later values to NaN. The prediction for that date must stay the same, within tolerance 1e-6.
- Every prediction is finite.

#### Step 6: EDA (T17) and classification (T18). Lane C. Notebooks 02 and 06.

**EDA (notebook 02, Gate 3)**

1. **Figures**
   1. The national daily mean with a 30-day rolling mean.
   2. Seasonal box or violin plots by region.
   3. Two maps, using the Step 1 map route: site mean PM2.5, and each site's share of days ≥ 35.5.
   4. A Spearman correlation heatmap.
   5. An STL decomposition of the most complete panel site. Interpolate the gaps for this figure only, with `period=365` [D20].
   6. PM2.5 by day of week.
2. **Kruskal–Wallis tests** across seasons and across regions. Save H, p and the effect size ε² to `metrics_eda.json` [D11].
3. **Interpretation.** Write a 2–3 sentence plain-language interpretation under each figure.

**Gate 3**
- All 7 PNGs exist at ≥150 dpi.
- Every plotted array is finite.
- The Kruskal–Wallis values are finite.
- The national series runs 2021-01-01 to 2024-12-31. If it has a gap longer than 3 days, log it as a finding, not a failure.

**Classification (notebook 06, Gate 7)**

1. **Models**
   - Persistence: the **score** is `pm25_lag1`, and its threshold is tuned on validation [D9].
   - Logistic regression (balanced, standardized).
   - Random forest (`balanced_subsample`, `max_depth` ∈ {12, 20}, `min_samples_leaf` ≥ 5, `n_jobs=AA_CORES`) [C9].
   - XGBoost (`scale_pos_weight` = negatives/positives in train, `nthread=AA_CORES`).
2. **Tuning.** Tune on validation PR-AUC, with at most 4 configurations per model.
3. **Threshold.** Choose the threshold that maximizes F1 on validation, and apply it to test unchanged. Score test through the test-once flag. If validation has fewer than 30 positives, log that the threshold is unstable.
4. **Report**
   - The class balance for each split.
   - Precision, recall and F1 for the Unhealthy class.
   - ROC-AUC and PR-AUC.
   - The confusion matrix.
5. **Save** `clf_preds.parquet` and `metrics_clf.json` (`_meta.cores`).

**Gate 7**
- Every split has ≥1 positive. Log the counts.
- All probabilities are in [0, 1].
- The confusion matrix sums to the number of test rows.
- The threshold came from validation.
- There is one flag per model, and its hash matches.
- If a model's PR-AUC is below the positive rate, record it as a finding.

#### Step 7: Join and evaluation (T19–T21). Main. Notebook 07.

1. **Join gate** (run before starting) [C2]
   - The status of lanes A, B and C is `pass`.
   - Every owned output exists and opens.
   - `git status --porcelain` shows no changed path outside the union of lane ownership patterns.
2. **Merge** the four lane metrics into `<OUT>/metrics/metrics.json`. Main merges the logs into `run_log.md` and updates `tasks.md` **after** the notebook runs [C4].
3. **Metrics.**
   - Compute MAE, RMSE, R², MAPE (on observations ≥ 1 µg/m³ only, ×100) and MedAE. Do this on the full test set (models 1–6) and on the panel (all 8 models, using the sites that weren't excluded).
   - Add a **persistence reference row** (`pm25_lag1` as the prediction, with no fitting) on both. It isn't a model and doesn't affect the champion [D10].
4. **Segments.** Break the results down by season, by region, and for extreme days (≥ 35.5).
5. **Drivers** [D11][D12]
   - **Permutation importance** on the champion: a 20,000-row test sample (seed 42), `n_repeats=5`, plus one grouped permutation of all PM2.5 lag and rolling features.
   - **OLS on train:** region dummies with `drop_first=True`, zero-variance columns dropped, HC-robust standard errors.
   - **Spearman correlations** with p-values.
6. **Figures**
   - Observed vs. predicted for the champion.
   - Residual time series for 2–3 sites.
   - An RMSE/MAE bar chart.
   - Error by season and by region.
   - Feature importance.
   - ROC and PR curves.
   - Two test-case windows:
     - The 7-day window with the highest mean of the national daily mean within the test period [D22].
     - An ordinary 14-day window in Nov–Dec.
7. **Scorecard.** Write `success_criteria.csv` and add the scorecard to `metrics.json`:

| # | Criterion (verbatim from proposal) | Computation |
|---|---|---|
| 1 | The top-performing predictive model achieves R² ≥ 0.85 on the unobserved chronological test set. | Champion test R² |
| 2 | The champion model demonstrates at least a 15% reduction in RMSE relative to the historical seasonal baseline model. | (RMSE_base − RMSE_champ) / RMSE_base |
| 3 | MAE remains below 20% of the test set's mean PM2.5 concentration. | MAE_champ / mean(test PM2.5) |
| 4 | The analysis successfully isolates at least three statistically significant environmental/temporal features driving elevated pollution levels. | Count features with robust OLS p < 0.05 that are also in the champion's top 10 permutation importance. Compute it twice: once on all features, and once **excluding PM2.5 lag/rolling features**. The verdict uses the second count [D11]. |
| 5 | Demonstrates statistically significant seasonal and geographic variance across target U.S. regions. | Both Kruskal–Wallis p < 0.05, reported with ε² |

8. **Failure conditions.** Record whether each one occurred:
   - No model beat the baseline.
   - Test R² < 0.50.
   - **A region had to be excluded.** This counts as having occurred if any region has 0 sites in `cleaned.parquet`, or 0 panel sites after Gate 6 exclusions [D14].
   - No coherent driver links were found.
9. **Block diagram** (T21). Write `<OUT>/figures/block_diagram.png` showing the pipeline **as implemented**, using the route recorded in Gate 1. Never write it to `report/` [C4].

**Gate 8**
- `metrics.json` has every key in `REQUIRED_KEYS`, including the per-split stats and `_meta.cores` from each lane.
- The champion's RMSE, MAE and R², recomputed from its predictions, match to 6 decimal places.
- Every verdict follows from its number.
- Every figure, including the block diagram, exists at ≥150 dpi.

Then:
1. Write `hashes.json`.
2. Commit `metrics-frozen`.
3. Make `outputs/metrics` and `outputs/figures` read-only (0.6).
4. Hand off.
5. Launch lanes D, E and R.

#### Step 8: Report (T22–T23). Lane D.

1. **Write all 23 sections** from `metrics.json`, `outputs/tables/` and the logs. Aim for 12–15 pages.
   1. **Title.**
   2. **Team Information:** Aggregation Air; Quinn McCarthy; Itay Shemesh.
   3. **Objective:** the question plus the proposal's five goals.
   4. **Motivation:** public-health stakes and who benefits.
   5. **Dataset and Source:** the files and links; the variables and format; raw and final size; the instructor-approved subset; match rates; quality issues.
   6. **Methodology:** as actually carried out.
   7. **Block Diagram:** the image from `outputs/figures/block_diagram.png`.
   8. **Tools and Techniques:** Python and library versions; feature methods; all 8 models and the classifiers; LSTM → Prophet.
   9. **Evaluation Metrics:** what each metric measures and why, including PR-AUC for the imbalanced class, the persistence reference, and why R² is pooled.
   10. **Success Criteria:** all five quoted verbatim, then the scorecard. For criteria 4 and 5, say that statistical significance is close to automatic at this sample size, and report the effect sizes.
   11. **Failure Criteria:** unmet criteria; failure conditions that occurred; what didn't work and what was learned; that no contingency runs were made.
   12. **Project Timeline:** use only these real dates: proposal Oct 7, approval Oct 15, midpoint Nov 4, presentations the weeks of Dec 7/14. List the scope changes: the instructor's subset and no-AQI rules, Prophet replacing LSTM, the 18-site panel, the one-day horizon, the year-long validation window, and any cuts.
   13. **Implementation Details:** dedup order, outliers, completeness, the subset algorithm, joins and wind handling, calendar-correct lags and `min_periods`, imputation, the leakage tests, final configurations, and the parallel execution design.
   14. **Experimentation and Results:** full-test and panel tables (including the persistence reference), fit times, segments, classification, and an interpretation of each.
   15. **Validation and Test Cases:** the split and the shift between splits (from `metrics.json`); validation-only tuning and test-once flags; one-step forecasting for SARIMA and Prophet; a summary of every gate; the token `<<LANE_R_RESULT>>`; baselines; the two test windows.
   16. **Graphs, Plots, and Performance Figures:** 8–10 figures, numbered and interpreted.
   17. **Optimization Techniques Used, if Applicable:** grids and best values; regularization; early stopping; class weights and threshold selection; subsetting.
   18. **Constraints, Standards, and Limitations:** compute and time; AQI breakpoints (2024 revision); uneven coverage; the county fallback; daily-mean wind direction is approximate; contiguous US only; one-day horizon; no confidence intervals or significance tests; wildfire days not modeled separately; near-automatic significance; generalization.
   19. **Challenges and How They Were Addressed:** from the logs, including fallbacks, cuts and convergence issues.
   20. **Ethics and Bias:** sparse rural and low-income monitoring (environmental justice); rare wildfire extremes; not an AirNow replacement; no personal data; the cost of false negatives.
   21. **Team Contributions:** use the wording the user confirmed at kickoff. If they didn't confirm any, write: Itay: acquisition, cleaning, preprocessing pipeline. Quinn: system design, data storage and integration (covariate joins, processed data store), pipeline architecture. Both: modeling, analysis, report, slides [E25].
   22. **Conclusion and Future Work:** answer each part of the research question; name the best model; give realistic extensions.
   23. **References (APA):** EPA AirData, EPA AQI technical documentation (2024), NOAA climate regions, and every library used.
2. **Write `report/fill_rerun.py`** [C7]. It reads `outputs/logs/lane_R.status.json` and `outputs_rerun/metrics/gate11.json`, then replaces the token with a generated sentence that covers pass, pass-with-notes and fail (listing the keys that didn't match).
3. **Build the PDF** with the route from Gate 1. Write to a temporary name, then rename atomically.
4. **Render three pages** (first, middle, last) with pymupdf, open them, and record one observation per page in `lane_D.md`. If you can't view images, write "visual check not performed" [E8].

**Gate 9** runs in `draft` mode (Lane D) and in `final` mode (main, at T27b).
- Exactly 23 numbered top-level headings match the template names (regex).
- Figure and table numbers have no gaps, and every figure is referenced in the text.
- Every image link resolves.
- **Number consistency:** the final row count, the champion name, the champion R², RMSE and MAE, the baseline RMSE, and all 5 verdicts appear in the text, formatted the way the report formats them.
- Both names appear on page 1.
- None of `TODO`, `TBD`, `XX`, `[insert` or `lorem` appear. In draft mode, `<<LANE_R_RESULT>>` is the only allowed token. In final mode it must be absent, and §15 must match what `fill_rerun.py` produces.
- The PDF opens, has 10–20 pages, its text includes "References", and its modification time is newer than the build command.

#### Step 9: Slides (T24). Lane E.

**Build 15 slides** in 16:9 (13.333 × 7.5 in):
1. Title, team, both members
2. Question
3. Motivation
4. Dataset
5. System Design and Workflow (block diagram, parallel lanes; notes for Quinn) [§0.8]
6. Cleaning and subset funnel
7. EDA: seasons and regions
8. EDA: map and correlations
9. Features and leakage-safe design
10. Models tested
11. Evaluation strategy
12. Regression results
13. Classification results
14. Associated factors and scorecard
15. Limitations, ethics, conclusions, future work, sources

**Content**
- 3–5 bullets per slide.
- Speaker notes on every slide, written for live delivery: about 45–60 seconds per slide unless kickoff set a time limit.
- Figures come from `outputs/figures/`.

**Also write `slides/slides_text.md`**: the titles, bullets and notes of every slide, dumped with python-pptx, for the reviewer [E8].

**Gate 10**
- 15 slides, every one with speaker notes.
- The titles cover the requirements' list of presentation topics.
- Every image reference exists, and no picture extends past the slide edges.
- The numbers on the slides match `metrics.json`, using the same check as Gate 9.
- Both names appear on slide 1.
- The file's modification time is newer than the build.
- Optional: a LibreOffice render plus a visual check, using the isolated profile.

#### Step 10: Reproducibility re-run (T25). Lane R.

1. **Run the notebooks** with `run_nb --rerun`, so `OUT=<ROOT>/outputs_rerun` (absolute), using the **same cores per notebook** as Phase 2 [C5][C6]:
   - First 01, then 03.
   - Then 04, 05 and (02 followed by 06), started together and polled.
   - Then 07.

   `RAW` is always `data/raw`, so the data is never downloaded again [E18].
2. **Compare** every numeric leaf in the two `metrics.json` files, and write `outputs_rerun/metrics/gate11.json`.

**Gate 11** [D15]
- **PASS:** every value matches within relative 1e-6.
- **PASS-with-notes:** every value is within relative 1e-3. List them all.
- **FAIL:** anything else. List the keys and both values. Don't change the tolerance or fix the notebooks; main decides.

Additional checks [C1][C6]:
- `git diff --quiet metrics-frozen -- outputs/metrics outputs/figures notebooks src` passes.
- `_meta.cores` is the same in both runs.
- There is one rerun flag per model.

#### Step 11: Finish (T26–T31). Main.

1. **(T26)** When D and E have `pass` status, run P6 in a **fresh** session. It writes `review/grading_review.md`.
2. **(T27)** Fix every High and Medium issue, then rerun Gates 9 (draft) and 10. If a fix changes `notebooks/`, `src/` or `outputs/metrics/`, rerun the affected notebooks in rerun mode and rerun Gate 11 before the final commit [C11].
3. **(T27b)** Wait for Lane R's final state. Run `fill_rerun.py`, rebuild the PDF, and run Gate 9 in **final** mode.
4. **(T28)** Write the README, and generate `requirements.txt` from the lock file.
5. **(T29)** Confirm the traceability matrix (Section 7).
6. **(T30)** Run the Self-Check (Section 8). Also run `git diff fan-out-1 -- src/checks.py`, and list every change in the summary [E20].
7. **(T31)** Build the submission zip (Section 2, item 7). Check that it's under 100 MB, list its contents, and make the final commit.

---

## 6. Known Pitfalls

**EPA data**
- A single site-day can have several rows: different POCs, Sample Durations, Pollutant Standards and Event Types. Deduplicate in the order in Step 2.3 before computing lags.
- Read code columns as strings. `State Code` includes "CC".
- Parameter names can have trailing spaces. Filter on the code.
- Units differ (O3 and CO in ppm, NO2 and SO2 in ppb, °F, knots). Show them on figure labels.
- The AQI column is often blank. It's never an input, so ignore it.
- Weather monitors are rarer than PM2.5 monitors. Expect low site-level match rates; that's why the county fallback and flags exist.
- Continuous monitors report small negative values. Clamp [−5, 0) to 0.
- Wind direction is circular. Average the u and v components, never the degrees.

**Features and statistics**
- `groupby().shift()` shifts by row, not by day. Reindex to daily first.
- `rolling()` without `shift(1)` leaks the target.
- With n of 200k–300k, almost everything comes out "significant". Report effect sizes and use the criterion 4 count that excludes lags.
- Validation and test cover different seasons in some setups. This spec's year-long validation window prevents that.

**Libraries**
- XGBoost ≥ 2: `early_stopping_rounds` goes in the constructor.
- HistGB's early stopping uses a random split, so it's disabled here. HistGB also uses every core unless `OMP_NUM_THREADS` is set, which `run_nb` does.
- `mean_absolute_percentage_error` returns a fraction, not a percentage.
- Prophet needs CmdStan. If it fails, run `cmdstanpy.install_cmdstan()`. Set the `prophet` and `cmdstanpy` loggers to WARNING.
- SARIMAX: keep d=0, `freq='D'`, and build exog from the calendar. Convergence warnings are common and aren't failures.
- plotly 6.x doesn't work with kaleido 0.2.1. Keep both pinned. kaleido can hang on Windows; the fallback is matplotlib.
- python-pptx defaults to 4:3, so set 16:9. It can't render slides; use LibreOffice for that, or check geometry instead.
- pypdf can't render pages; use pymupdf.
- The graphviz Python package needs the `dot` binary; the fallback is matplotlib.

**Tools and OS**
- Agent shell calls time out after minutes, so run long jobs detached through `run_nb` and poll.
- Venv activation doesn't carry over between shell calls. Use the `.venv` python path.
- Headless Chrome or soffice can hand the job to a copy that's already open and exit without output. Use isolated profiles and check file modification times.
- On Windows, a file that's open in another app can't be overwritten. Build to a temporary name, then rename.
- On macOS, `caffeinate` prevents sleep. On Windows, set sleep by hand.

**Parallel lanes**
- Only ever write inside your ownership row.
- Respect `AA_CORES` and the thread variables. Lane R uses the Phase 2 budgets, never N−1 per notebook.

---

## 7. Traceability Matrix

At T29, main confirms every row and marks it ✓.

| ID | Requirement | Source | Task | Checked by | Appears in |
|---|---|---|---|---|---|
| R01 | Clear, meaningful question | Expectations | T22 | P6 | §3, slide 2 |
| R02 | Appropriate, substantial dataset | Expectations | T07 | Gate 2 | §5 |
| R03 | Source, structure, variables, limitations explained | Expectations | T22 | Gate 9 + P6 | §5, §18 |
| R04 | Cleaning and preprocessing | Expectations | T04–T08 | Gate 2 | §6, §13, slide 5 |
| R05 | EDA and meaningful visualizations | Expectations | T17 | Gate 3 | §16, slides 6–7 |
| R06 | Feature engineering | Expectations | T09–T10 | Gate 4 | §13, slide 8 |
| R07 | Multiple methods tested and compared | Expectations | T12–T16, T19 | Gates 5, 6, 8 | §14, slide 11 |
| R08 | Appropriate evaluation measures | Expectations | T19 | Gate 8 | §9, slide 10 |
| R09 | Results interpreted | Expectations | T22 | P6 | §14, §16, §22 |
| R10 | Assumptions, limitations, bias | Expectations | T22 | Gate 9 + P6 | §18, slide 14 |
| R11 | Ethical, privacy, fairness, societal | Expectations | T22 | Gate 9 + P6 | §20, slide 14 |
| R12 | Conclusions supported | Expectations | T22 | P6 | §22, slide 15 |
| R13 | Organized, readable, reproducible code | Expectations | T25, T28 | Gate 11 | Notebooks, README |
| R14 | Report PDF follows template | Deliverables | T23, T27b | Gate 9 final | PDF |
| R15 | Numbered, labeled tables and figures | Deliverables | T22 | Gate 9 | Report |
| R16 | Individual contributions | Deliverables + Team | T22 | Gate 9 + kickoff confirmation | §21 |
| R17 | Code complete, commented, reproducible; data access and run instructions | Deliverables | T25, T28 | Gate 11 | Notebooks, README |
| R18 | Slides .pptx, readable labeled visuals, sources acknowledged | Deliverables | T24 | Gate 10 | Slides |
| R19 | Presentation covers the required topics | Presentation | T24 | Gate 10 | Slides |
| R20 | All team members listed | Deliverables | T22, T24 | Gates 9, 10 | Report p.1, slide 1 |
| R21 | Block diagram as implemented | Template §7 | T21 | Gate 8 + P6 | §7 |
| R22 | Success criteria restated with met/not met | Template §10 | T19 | Gate 8 | §10, slide 13 |
| R23 | Unmet criteria and failed approaches explained | Template §11 | T22 | P6 | §11 |
| R24 | Timeline changes noted | Template §12 | T22 | P6 | §12 |
| R25 | Validation/test cases, splits, baselines | Template §15 | T19, T22 | Gates 4, 8 | §15 |
| R26 | One complete submission with every file and a data link | Deliverables | T31 | Self-check | Submission zip |
| P01 | 8 regression approaches | Proposal §6.6 | T12–T16 | Gates 5, 6 | §14 |
| P02 | Secondary AQI classification | Proposal §3 | T18 | Gate 7 | §14, slide 12 |
| P03 | MAE, RMSE, R², MAPE, MedAE | Proposal §9 | T19 | Gate 8 | §9, §14 |
| P04 | Segment evaluation | Proposal §9 | T19 | Gate 8 | §14 |
| P05 | ≥85% completeness filter | Proposal §6.2 | T06 | Gate 2 | §13 |
| P06 | Failure conditions addressed | Proposal §11 | T19, T22 | Gate 8 + P6 | §11 |
| I01 | Subset ≥250k, final count reported | Instructor | T07, T10 | Gates 2, 4 | §5 |
| I02 | Simpler models first, timed | Instructor | T12 | Gate 5 | §14, §17 |
| I03 | Chronological split | Instructor | T10 | Gate 4 | §15 |
| I04 | Lags and rolling use only past data | Instructor | T09 | Gate 4 | §13 |
| I05 | AQI never an input | Instructor | T09 | Gate 4 | §13 |

---

## 8. Self-Check (T30)

- [ ] Gates 0–11 all passed, with PASS records in the logs. Gate 11 may be PASS-with-notes, or FAIL if that's honestly reported in §15.
- [ ] Every traceability row is ✓.
- [ ] Every High and Medium review issue is fixed, or has a written reason for being left.
- [ ] `git diff fan-out-1 -- src/checks.py` shows no weakened checks, and every change is listed in the summary.
- [ ] The data has ≥250k cleaned rows, 4 years, and the available regions, with the count stated in the report.
- [ ] No AQI or same-day PM2.5 in the features, and the leakage tests pass.
- [ ] Tuning used validation only, the champion was chosen on validation, and the test-once flags are consistent.
- [ ] All 8 models ran and were compared on the panel; models 1–6 were also run on the full test set; the persistence reference is reported.
- [ ] Classification is done: a validation threshold, PR-AUC, recall, and a confusion matrix.
- [ ] All five criteria are quoted verbatim with their numbers and verdicts, and every failure condition is addressed.
- [ ] The block diagram matches what was implemented.
- [ ] The report is in final mode, with 23 sections and 10–20 pages. The slides have 15 slides with notes and a sources slide. Their numbers match.
- [ ] README, `requirements.txt` and the lock file are complete. `tasks.md` is fully checked.
- [ ] The submission zip is built, is under 100 MB, and its contents are listed.
- [ ] No result was estimated or invented.

**Final summary to the user**
- Where each deliverable and the zip are.
- The champion and its test R², RMSE and MAE.
- The scorecard verdicts.
- The Gate 11 result.
- Every deviation and cut.
- Any changes to `checks.py`.
- Time per phase.
- Reminders:
  - Have Itay confirm §21.
  - Only one member submits.
  - The submission lists both names.
  - Rehearse with the speaker notes before presenting.
