# Plan review (T00b, read-only): Aggregation Air

Reviewed 2026-12-16 12:00 PT. I read the spec (v3), tasks.md, prompts.md, review_changelog.md and all four PDFs in `docs/`. I ran only read-only checks. The package check was a `pip install --dry-run` resolution into the scratch directory: nothing was installed.

---

## 1. Environment

| Check | Result |
|---|---|
| OS | Windows 11 Pro 10.0.26300, desktop (sleep already "Never" on AC; no lid/battery/caffeinate steps) |
| `os.cpu_count()` | **24** |
| RAM | 31.1 GB total, 12.6 GB free at check time |
| Disk (C:) | 217 GB free (≥10 GB needed ✓) |
| Python (`py -0p`) | **3.14** (`C:\Python314`), **3.13** (`C:\Program Files\Python313`). **No 3.10/3.11/3.12.** |
| Package resolution (dry run, binary wheels only) | Every package in §0.6 resolves on **both 3.13 and 3.14**: 144 packages, all wheels. Key versions: pandas 3.1.2 (or 2.3.3 with `<3`), numpy 2.5.5, scikit-learn 1.10.0, xgboost 3.4.1, statsmodels 0.15.0, prophet 1.6.0, cmdstanpy 2.0.0, pymupdf 2.2, plotly 5.24.1, kaleido 0.2.1 |
| pandoc | system pandoc 3.11 at `%LOCALAPPDATA%\Pandoc` (plus `pypandoc_binary` after T02) |
| xelatex | present (TinyTeX, TeX Live 2026) |
| `fc-list` Times New Roman | found (4 faces) |
| Chrome | `C:\Program Files\Google\Chrome\Application\chrome.exe` |
| Edge | `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe` |
| LibreOffice (`soffice`) | **missing** |
| graphviz (`dot -V`) | **missing** |
| uv | missing (not needed, see §2) |
| winget | present |
| git | 2.51.0. Existing repo at `…\Cpt_s 475 data science` (remote `origin` on GitHub). `user.name` and `user.email` are already set in that repo. |
| aqs.epa.gov | reachable. HEAD 0.86 s. 5 MB ranged GET: 7.53 s → **0.70 MB/s** (0.66 MiB/s) |
| The 32 zips | All 32 return HTTP 200. Total **123.4 MB** (129,404,273 bytes). Last-Modified 2026-07-13. `daily_88101` ×4 = 37.0 MB (proposal said ~36.1 MB) |

**Chosen routes**
- **Python:** `py -3.13 -m venv .venv`. 3.13 is the most conservative version present, and every package resolves on it. Not 3.14: it's newer and riskier for prophet/cmdstanpy and kaleido.
- **pandas:** pin `pandas>=2.2,<3` (resolves to 2.3.3). pandas 3 changes copy-on-write and default string dtypes. That's an avoidable source of surprises tonight. All other packages stay unpinned, apart from plotly and kaleido as in the spec.
- **PDF:** route 2 (pypandoc_binary pandoc → HTML → headless Chrome, with an isolated profile). Route 1 (xelatex) is technically eligible, because xelatex exists and fc-list finds Times New Roman. I'm keeping it only as the fallback: TinyTeX may need on-demand package installs, and those would be unapproved system installs.
- **Block diagram:** matplotlib boxes and arrows (`dot` is missing), unless you approve graphviz in §2.
- **Map:** plotly 5.24.1 + kaleido 0.2.1 if the Gate 1 kaleido test writes a PNG within 60 s. Otherwise a matplotlib lon/lat scatter. kaleido 0.2.1 sometimes hangs on Windows, so the fallback is likely.
- **Slides render:** no LibreOffice, so the optional visual render is skipped. Geometry and text checks only.

**AA_CORES (N = 24)**

| Lane | Formula | AA_CORES |
|---|---|---|
| A (nb 04) | N // 2 | **12** |
| B (nb 05) | 3N // 10 | **7** |
| C (nb 02, 06) | N − N//2 − 3N//10 | **5** |
| 01, 03, 07 | N | 24 |

---

## 2. Install approvals needed

Nothing is strictly required: Python, pandoc, Chrome and xelatex are already present. Approve or decline each of these. After kickoff I won't ask again; I'll use the fallback.

| # | Install | Why | If declined (fallback) | My recommendation |
|---|---|---|---|---|
| I1 | **Python venv packages** (pip into `.venv` only: the §0.6 list + `pandas<3`) | Required to run anything | none: the run can't proceed | **Approve** (needed) |
| I2 | **cmdstan** via `cmdstanpy.install_cmdstan()` (into the user profile, only if the prophet toy fit fails) | §6 pitfall fix for Prophet | Prophet can't run, so model 8 would fail. That's a never-cut item, so I'd stop | **Approve** (only used if needed) |
| I3 | **Graphviz** (`winget install Graphviz.Graphviz`, plus its PATH) | Nicer block diagram | matplotlib block diagram | **Decline**: the fallback is fine and avoids PATH issues |
| I4 | **LibreOffice** (~350 MB) | Optional slide render for the visual check | geometry and text checks only (this is cut 2 anyway) | **Decline** |
| I5 | **TinyTeX packages** via `tlmgr` (only if route 2 fails and route 1 needs them) | Route-1 PDF fallback | If Chrome fails too, Edge is the second route-2 browser | **Decline** (Chrome + Edge are two independent route-2 options) |
| I6 | **uv / another Python** | Spec fallback when 3.10–3.12 is missing | not needed: 3.13 works | **Decline** |

---

## 3. Ambiguities, contradictions, coverage gaps

**Contradictions with the course PDFs or this machine**
1. **Due date.** The spec's deadline is "tonight, Dec 16, 11 pm PT". `Timeline_and_Requirements.pdf` and the template both say **all final deliverables are due Dec 18, 11:59 pm PT**. I'll keep the tighter internal deadline unless you say otherwise (Q-d). The §0.3 checkpoints are unaffected.
2. **Presentation timing.** The course PDF says presentations are held the weeks of Dec 7 and Dec 14, and that length is posted on Canvas. The spec says the team hasn't presented yet. If your slot is Dec 17 or 18, that's fine, but I need the time limit (Q-b).
3. **Python version.** The spec assumes 3.10–3.12 with a `uv` fallback. Only 3.13/3.14 exist, and both work (§1), so I'll use 3.13. Report §8 will list the actual versions.
4. **T01 vs. the existing repo.** As you instructed, I won't run `git init`. Further changes:
   - `.gitignore` goes in `aggregation-air/.gitignore`. Nested ignore files work.
   - Commits use explicit paths under `aggregation-air/`.
   - §0.6's `git config user.name "Aggregation Air"` would rewrite the identity for the **whole** existing repo, which already has an identity set. I propose to **leave git config untouched** and commit as the existing user (Q-c).
   - I won't push to GitHub unless you ask: the spec never says to push.
5. **Machine wording.** §0.0 and §0.1 say "laptop". This machine is a desktop with sleep already off, so I'll skip §0.1 items 1 and 2. Item 4 (don't open files in `report/` or `slides/` while their lane runs) still applies on Windows.

**Spec-internal issues (I'll handle them as stated unless you object)**

6. **Template heading for §17.** The template's heading is "17. Optimization Techniques Used, **if Applicable**", but spec Step 8 says "Optimization Techniques Used". Gate 9 checks headings against the template names, so the report uses the template's exact wording.
7. **Extreme-day threshold.** The proposal's segment says "> 35.5 µg/m³". The spec uses ≥ 35.5 for both the label and the segment. I'll keep ≥ 35.5, which matches the EPA "Unhealthy for Sensitive Groups" breakpoint, and note it in §9.
8. **Verbatim success criteria.** The proposal prefixes each criterion with a bold label, such as "Variance Explained Target:". The spec's table drops the labels. The report will quote label + sentence verbatim. The scorecard keys stay as in the spec.
9. **Detached runs on Windows.** In the agent's Git Bash, a `nohup … &` child may die when the shell call ends. I'll launch with PowerShell `Start-Process -WindowStyle Hidden` and verify detachment in a T02 smoke test (a 90-second dummy notebook whose heartbeat must survive the launching call) before relying on it.
10. **Date of the instructor's approval (Oct 15).** It comes from the spec only and isn't in any PDF. The course PDF implies approval came *before* the Oct 7 proposal. I'll use the spec's date as given; check it if it matters to you.
11. **Proposal tools not used.** Geopandas, Colab, tensorflow/keras (LSTM → Prophet) aren't used. Report §8/§12 will list these as changes.

**Coverage against the rubric (Timeline_and_Requirements) and the template.** Every "Project Expectations" bullet, every Technical Execution bullet, every presentation topic, and every deliverable item maps to a traceability row (§7). Two gaps, neither needing a spec change:
- **Q&A preparation.** "Responses during Q&A" is graded, and nothing in the plan prepares for it. **Proposal:** Lane E adds a short "likely questions" appendix to `slides_text.md` (not a slide). This adds a file Lane E already owns and changes nothing in 5.1/5.2.
- **"Consistent with the presentation delivered in class."** If you change the deck when you rehearse, re-submit the edited pptx. That's a reminder for the final summary.

---

## 4. Risks and runtime estimate

| Phase | Plan | Estimate on this machine | Notes |
|---|---|---|---|
| T01 git | – | 2 min | |
| T02 env + Gate 1 | | 10–15 min | ~144 wheels; prophet toy fit; kaleido test (60 s cap) |
| T03 download + Gate 1b | | 3–5 min | 123 MB at 0.7 MB/s ≈ 3 min sequential |
| T04–T08 nb 01 + Gate 2 | ~60 total for 0–1 | 15–25 min compute | Reads 32 CSVs (several hundred MB uncompressed); the covariate dedup is the slow step |
| T09–T11 nb 03 + Gate 4 | | 5–10 min | |
| **Gate 4** | **T0 + 2 h** | ~T0 + 1.5 h including agent writing time | tightest checkpoint, because I write notebooks 01/03 + src during this window |
| Phase 2 lanes | ~50 | A: 20–35 min (RF `max_depth=None` is the slowest); B: 15–30 min (≈162 SARIMA fits / 7 workers); C: 15–20 min | Lane agents also need writing time. Memory is fine at 12+7+5 cores with 31 GB |
| Phase 3 nb 07 + Gate 8 | ~20 | 15–25 min | permutation importance on 20k rows × 5 repeats |
| Phase 4 D/E/R | 60–90 | 60–90 min | Lane R repeats the full compute (~60 min) in the background |
| Phase 5 | ~40 | 40 min | |

**It fits.** If T01 finishes by ~12:45 PT, the package deadline is T0 + 8 h ≈ 20:45 PT, well before 23:00. The realistic total is 6–7 h.

**Main risks**
1. **Human handoffs.** You open the fresh main sessions and five lane sessions. Idle time between my handoff message and your opening the lane sessions counts against the checkpoints.
2. **kaleido hang** (likely) → matplotlib maps. Already a documented fallback.
3. **Newer library majors** (sklearn 1.10, xgboost 3.4, statsmodels 0.15, prophet 1.6/cmdstanpy 2.0) may have API changes beyond what §6 lists. Gate 1 and the first notebook runs will show them. I'll fix within the spec.
4. **Lane R** is the only compute-heavy job in Phase 4 (D and E are mostly writing), so it doesn't slow the report or slides.
5. **Free RAM** was 12.6 GB at check time. Close heavy apps during Phase 2.
6. **EPA files are regenerated** (Last-Modified 2026-07-13). The hashes go in the README as the spec says.

---

## 5. Questions for you

**(a) §21 Team Contributions wording.** Default from the spec [E25]:
> **Itay Shemesh:** acquisition, cleaning, preprocessing pipeline. **Quinn McCarthy:** system design, data storage and integration (covariate joins, processed data store), pipeline architecture. **Both:** modeling, analysis, report, slides.

Keep it, or give me your exact wording. Itay should confirm either way.

**(b) Presentation time limit.** How many minutes, and when do you present? Without an answer, the notes default to 45–60 s per slide (≈ 11–15 min for 15 slides).

**(c) Git identity.** I propose committing as the repo's existing user and **not** running `git config` (which would change the whole repo). OK? If you want a different email for these commits, tell me which.

**(d) Deadline.** Keep the internal 11 pm PT tonight (Dec 16) deadline, even though the official due date is Dec 18, 11:59 pm PT?

**(e) Installs.** Approve or decline I1–I6 (§2). The recommendation is: approve I1 and I2, decline I3–I6.

**(f) Q&A appendix.** OK for Lane E to add a "likely questions" section to `slides_text.md`?
