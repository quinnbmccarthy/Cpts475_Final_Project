# Aggregation Air — PM2.5 Analysis and Forecasting (CPTS 475 Final Project)

**Spatio-Temporal Analysis and Predictive Modeling of PM2.5 Concentrations Across the United States**
Team Aggregation Air: Quinn McCarthy, Itay Shemesh.

Deliverables:
- Report: `report/Final_Report_Aggregation_Air.pdf`
- Slides: `slides/Aggregation_Air_Final_Presentation.pptx` (speaker notes on every slide)
- Executed notebooks with outputs: `notebooks/*.ipynb`
- Every number in the report and slides: `outputs/metrics/metrics.json`

## Folder layout

```
aggregation-air/
├── README.md  requirements.txt  requirements.lock.txt
├── notebooks/    01_load_and_clean · 02_eda_and_visualization · 03_feature_engineering ·
│                 04_regression_models · 05_time_series_models · 06_aqi_classification ·
│                 07_evaluation_and_figures   (.ipynb executed; .py = the same cells as a script)
├── src/          config.py (paths, seed 42, split dates, thresholds, regions, cores)
│                 io.py (atomic writes) · data.py (download, cleaning) · features.py · models.py
│                 metrics.py · checks.py (validation gates 0–11) · run_nb.py (notebook launcher)
│                 nbbuild.py (script → notebook) · pdfbuild.py (report → PDF)
├── data/raw/     the 32 EPA zips (not included; downloaded by notebook 01)
├── outputs/      metrics/ (metrics.json) · figures/ · tables/ (CSV) · logs/ (run and gate logs)
├── report/       final_report.md → Final_Report_Aggregation_Air.pdf
└── slides/       build script, .pptx, slides_text.md
```

## Data access

Source: EPA AirData pre-generated daily summary files,
<https://aqs.epa.gov/aqsweb/airdata/download_files.html>. Each file is downloaded from
`https://aqs.epa.gov/aqsweb/airdata/<file>`.

You don't need to download anything by hand. The first code cell of `notebooks/01_load_and_clean.ipynb`
calls `src.data.download_all()`. It fetches any missing zip into `data/raw/` (streamed to a `.part` file,
checked with `testzip()`, then renamed; 3 retries with backoff) and logs each file's size and SHA-256 to
`outputs/tables/raw_files.csv`.

32 files: 8 parameter groups × 2021–2024, 129,404,273 bytes in total (~129 MB). EPA regenerates these files from
time to time, so later downloads may have different hashes. These are the files this run used:

| File                 |   Size (bytes) | SHA-256                                                          |
|:---------------------|---------------:|:-----------------------------------------------------------------|
| daily_88101_2021.zip |      9,003,762 | c3f876f8cd898c3bd921db45e1a2dd39c52ed7f5bb48e82a600066a434f6afd4 |
| daily_88101_2022.zip |      9,687,295 | 82f5035943a447f8edebf1f0b3f774e08b81a250a86295871a8574726d6b2f94 |
| daily_88101_2023.zip |      9,919,616 | 4b40502e8147419643a1120c666c4aa952633094f21f65475844172bcc78833b |
| daily_88101_2024.zip |      8,405,604 | 409c2d884935bd0a4099d640b7c526ecb0af1d3aac049697e34c2f9f69dbe91d |
| daily_44201_2021.zip |      4,724,567 | 080a9fec04cb2999e308bde2c6cea6fbc938155d520a2fef8a057ffd8aae1ecf |
| daily_44201_2022.zip |      4,619,186 | 0cb205661d626ecedffd35e51a70836e203b8f56ef540ff365d773dd1a3cfd8e |
| daily_44201_2023.zip |      4,665,012 | 511cff78de12318301399bb8614a774145cb0f95fb9c522bd405acd82e114bbd |
| daily_44201_2024.zip |      4,647,416 | bb60bb4fd676e94be686af1c2430fcd2fdb5644fce873419ccc752b0e389c12e |
| daily_42101_2021.zip |      1,848,630 | b91a07b32438a65c9797b6aae9061fb361f2db53f38b3f7e9430d07f2f7c36e8 |
| daily_42101_2022.zip |      1,766,438 | 0a6e5c0962043e8c6447ccc6e713e3ec49135dc0f70a7cbc2956152651350f41 |
| daily_42101_2023.zip |      1,703,909 | 7e0ae006f7d3dce5c54cb7fc39f76a602e5a3df4bdf310a2187fac75e15669c2 |
| daily_42101_2024.zip |      1,571,288 | 8cfe8a2636a9a4a6b8f01defde4d6e7b3246a1d872fe0eccd90761098bd98b15 |
| daily_42602_2021.zip |      2,255,169 | 2885d3a51f57ff789d63ae5247fd8ab1d63e81a65340c6646e0b26d5e8469b82 |
| daily_42602_2022.zip |      2,263,356 | b527bc9708474c43f885d0c6155d4fbf8349e42d4228bcc9bf32a9084e627862 |
| daily_42602_2023.zip |      2,242,531 | 878dd44d1517eff0510d8d017d0873949acf78f8d3669c619c8e2017082a3853 |
| daily_42602_2024.zip |      2,220,717 | b80bfa82cf379bc38c9cd9853ffd655b6c75332159bfc991c706a985d5b1800e |
| daily_42401_2021.zip |      3,120,634 | af053c7cfc6871440e33d2c3c4b23ee6f75959f4b2a363a1d0170a2542c90b55 |
| daily_42401_2022.zip |      3,037,521 | 7d3c9689d0905673038ad76458261a503715e758142b4f2b4667c17ed18f6faa |
| daily_42401_2023.zip |      2,904,194 | 3a0f1e03b41153ec5dbdabc6eb15fd0a267562385be89ce7b034a4f318047314 |
| daily_42401_2024.zip |      2,707,108 | b352a020f3e266789ce5a803089a74fb5613efabcb8aad05a71f0fc4a0155dae |
| daily_TEMP_2021.zip  |      3,936,872 | 4255a70211e471c6bc342185803c54262fefa92d2aa132e585518a60d6788ada |
| daily_TEMP_2022.zip  |      3,980,651 | ec8d1a8211203004ea0d0adfbf1f6f69298457e0b15f31e1d8b3a4f661f93480 |
| daily_TEMP_2023.zip  |      4,084,021 | 896da19d8307971e3292f2118e1c7819b934c117472c28138e00b05b0e84ea01 |
| daily_TEMP_2024.zip  |      3,678,268 | 80be1d0683f87e2fd7374635b83ec2d04abd5d174c1af6301b08540686aceaa5 |
| daily_WIND_2021.zip  |      6,165,351 | 11d55c2ee64b35c94117b96af13dbe474aeecc2df67714af534d3ccd3db462d2 |
| daily_WIND_2022.zip  |      5,809,916 | 5cc310a4d5e50929d07283ae7c0195cca856e3bb4e9884907edc75b7d64f46b1 |
| daily_WIND_2023.zip  |      5,572,913 | f78accd8a617ab5d9bc67bad3db67f81a0606f6bf415e8f66335adf38977f668 |
| daily_WIND_2024.zip  |      5,534,058 | 42a99dece4c25a4adcf348fcb71643965eeabca2864a4916a4cab2c6001dd38a |
| daily_RH_DP_2021.zip |      1,905,217 | b2792324f13087274bd199294f10d99d3389cb3da19a1fec29e043053855b43b |
| daily_RH_DP_2022.zip |      1,838,490 | 1b650fc72077b3e44688422c6c25ccc72c0716d3908e5ba977dc37b2e1afe274 |
| daily_RH_DP_2023.zip |      1,805,397 | 257f3ff0cc40df7d932c742b4b419f06c2c7cb6c304ada860a55293cea6a25a3 |
| daily_RH_DP_2024.zip |      1,779,166 | 9dc7bbf567a760b692c792ec8a7df59a780a9f108090f42a02a9080268592c69 |

## Setup (Windows; macOS/Linux use `.venv/bin/python`)

Requires Python 3.13 (tested on 3.13.7) and Chrome or Edge to build the report PDF.

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.lock.txt   # exact versions; requirements.txt = direct deps only
.venv\Scripts\python.exe -m ipykernel install --user --name aa475
.venv\Scripts\python.exe -m ipykernel install --sys-prefix --name aa475
```

Always call the venv interpreter directly; don't rely on activating it.

## Run order

Each notebook is executed through the launcher, which sets the core budget and thread variables, runs
nbconvert in place, and writes `outputs/logs/lane_<X>.status.json` with a heartbeat:

```powershell
.venv\Scripts\python.exe -m src.run_nb notebooks/<notebook>.ipynb --lane <X> --cores <K>
```

The first cell of each notebook runs Gate 0 (environment preflight) and the last cell runs that notebook's
validation gate. Any gate can also be run alone: `.venv\Scripts\python.exe -m src.checks <gate>`.

Runtimes are launcher wall time, including kernel start-up. Model compute times alone are in
`outputs/metrics/metrics.json` (`runtime_s`).

| Step | Notebook | Gate | Cores (24-core machine) | Measured runtime |
|---|---|---|---|---|
| 1 | 01_load_and_clean (download, dedup, outliers, subset, covariates) | 2 | 24 | ~65 s (plus ~4 min download on first run) |
| 2 | 03_feature_engineering (lags, rolling, imputation, splits, panel) | 4 | 24 | ~10 s |
| 3a | 04_regression_models (models 1–6) | 5 | 12 (N//2) | 477 s |
| 3b | 05_time_series_models (SARIMA, Prophet on 18 panel sites) | 6 | 7 (3N//10) | 59 s |
| 3c | 02_eda_and_visualization, then 06_aqi_classification | 3, 7 | 5 (the rest) | 02: 15 s; 06: 123 s |
| 4 | 07_evaluation_and_figures (metrics, drivers, scorecard, figures) | 8 | 24 | ~38 s |

**Parallel notes.** Steps 3a, 3b and 3c read only `outputs/processed/features.parquet` and
`outputs/tables/panel_sites.csv` and write disjoint files, so they run at the same time, splitting the
cores as shown. Notebook 02 must finish before 06 starts (same lane). Notebook 07 runs only after all three
have passed. Run end to end on a 24-core desktop: about 12 minutes of compute.

**Reproducibility.** Everything is seeded (42). A full re-run into a separate `outputs_rerun/` folder
(`--rerun`) was compared against the original `metrics.json` (Gate 11). The full re-run took 600.2 s. All 1,565 numeric values were compared and every model
result reproduced: the largest difference in a model metric was 4.4 × 10⁻¹⁶ relative. Gate 11 still
reports **FAIL**, because three wall-clock timing values aren't on its exclusion list and differ by 4–7%
between runs: `lanes.clf.runtime_seconds` (111.5 vs 116.0 s), `lanes.eda.runtime_seconds` (4.3 vs 4.6 s)
and `lanes.ts.fit_wall_seconds` (46.2 vs 48.2 s). Details are in `outputs_rerun/metrics/gate11.json`
(not included in the submission) and report §15.

## Rebuilding the report and slides

Both are generated from `outputs/metrics/metrics.json` and `outputs/tables/`; no number is typed by hand.

```powershell
.venv\Scripts\python.exe report\build_report.py          # final_report.md + PDF (pandoc -> HTML -> headless Chrome/Edge)
.venv\Scripts\python.exe report\fill_rerun.py --pdf      # insert the Gate 11 re-run result in §15, rebuild the PDF
.venv\Scripts\python.exe slides\build_slides.py          # 15-slide .pptx + slides/slides_text.md (notes, Q&A prep)
.venv\Scripts\python.exe -m src.checks 9 final            # report checks
.venv\Scripts\python.exe -m src.checks 10                 # slide checks
```

## Notes

- AQI is never a model input. Features use only day *t−1* or earlier, plus calendar and site attributes.
- Splits are chronological: train 2021-01-01 → 2023-06-30, validation 2023-07-01 → 2024-06-30,
  test 2024-07-01 → 2024-12-31. The test set was scored once per model (`outputs/flags/`).
