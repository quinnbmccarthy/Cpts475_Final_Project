"""Build report/final_report.md from the frozen metrics, the output tables and the logs (Lane D, T22).

    .venv\\Scripts\\python.exe report/build_report.py           # write final_report.md (draft: keeps the §15 token)
    .venv\\Scripts\\python.exe report/build_report.py --pdf     # ... and build the PDF

Every number in the report is read from outputs/metrics/metrics.json, outputs/tables/*,
outputs/logs/* or src/config.py and formatted here; none is typed by hand. Tables are
rendered with DataFrame.to_markdown(). Figures and tables are numbered in order of their
captions, and in-text references are resolved after the whole document is assembled.

The eda_* PNGs carry the EDA notebook's own figure numbers in their titles. Copies with the
title strip cropped off are written to report/figs/ so the report's numbering is the only
one a reader sees; the frozen originals in outputs/figures/ are not touched.

After this script, report/fill_rerun.py replaces <<LANE_R_RESULT>> (main, T27b).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src import config as C  # noqa: E402
from src.io import write_text, write_csv  # noqa: E402

REPORT = ROOT / "report"
FIGS_OUT = ROOT / "outputs" / "figures"
TABLES = ROOT / "outputs" / "tables"
LOGS = ROOT / "outputs" / "logs"
MD = REPORT / "final_report.md"
TOKEN = "<<LANE_R_RESULT>>"

M = json.loads((ROOT / "outputs" / "metrics" / "metrics.json").read_text(encoding="utf-8"))
D = M["display"]
ROUTES = json.loads((LOGS / "routes.json").read_text(encoding="utf-8"))


def T(name, **kw):
    kw.setdefault("dtype", {"site_id": str})
    return pd.read_csv(TABLES / name, **kw)


# ---------------------------------------------------------------- formatting helpers
def f1(x): return f"{x:.1f}"
def f2(x): return f"{x:.2f}"
def f3(x): return f"{x:.3f}"
def f4(x): return f"{x:.4f}"
def n0(x): return f"{int(round(x)):,}"
def pct(x, d=1): return f"{100 * x:.{d}f}%"
def a_an(s: str) -> str:
    """'a' or 'an' before a number as spoken (an 18.9%, an 8.0%, an 11%)."""
    d = s.lstrip()
    return "an" if d[:1] == "8" or d[:2] in ("11", "18") else "a"


def sci(x): return "0 (underflow)" if x == 0 else f"{x:.1e}"


def md_table(df: pd.DataFrame, floatfmt=".3f", align=None) -> str:
    return df.to_markdown(index=False, floatfmt=floatfmt, colalign=align)



WORD = {0: "none", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five"}
STATE_NAMES = {"56": "Wyoming", "06": "California", "25": "Massachusetts"}
CA_COUNTIES = {"019": "Fresno", "029": "Kern", "031": "Kings", "099": "Stanislaus"}  # FIPS 06xxx


def _sorted_vals(vals):
    """Grid values from JSON, numbers in numeric order."""
    xs = [json.loads(v) for v in vals]
    try:
        xs = sorted(xs, key=lambda x: (x is None, x if x is not None else 0))
    except TypeError:
        xs = sorted(xs, key=str)
    return [str(x) for x in xs]

NICE = {"baseline": "Seasonal baseline", "linear": "Linear regression", "ridge": "Ridge", "rf": "Random forest",
        "histgb": "HistGradientBoosting", "xgb": "XGBoost", "sarima": "SARIMA", "prophet": "Prophet",
        "persistence": "Persistence reference (t−1)", "logistic": "Logistic regression"}

# ---------------------------------------------------------------- figure / table registry
FIG_CAP, TAB_CAP = [], []


def fig(key, path, caption, h=None):
    """A figure paragraph. `path` is relative to report/ or outputs/figures/. `h` caps the height in inches."""
    FIG_CAP.append(key)
    attr = f"{{height={h}in}}" if h else ""
    return f"\n![[[FIGNUM:{key}]] {caption}]({path}){attr}\n"


def _aspect(path: str) -> float:
    from PIL import Image
    for d in (REPORT, FIGS_OUT):
        if (d / path).exists():
            w, h = Image.open(d / path).size
            return w / h
    raise FileNotFoundError(path)


def pair(a: str, b: str, width: int = 100) -> str:
    """Two figures side by side, each with its own number and caption. Widths are proportional to the
    images' aspect ratios so both images get the same height."""
    paths = [re.search(r"\]\(([^)\s]+)\)", x).group(1) for x in (a, b)]
    ra, rb = (_aspect(p) for p in paths)
    style = f' style="width: {width}%; margin-left: auto; margin-right: auto"' if width < 100 else ""
    return (f"\n::::: {{.pair{style}}}\n::: {{style=\"flex: {ra:.3f} 1 0\"}}\n{a}\n:::\n"
            f"::: {{style=\"flex: {rb:.3f} 1 0\"}}\n{b}\n:::\n:::::\n")


def tab(key, df_md, caption, float_right=False):
    """A table with its caption. float_right=True floats a narrow table right of the paragraph that follows."""
    TAB_CAP.append(key)
    t = f"\n{df_md}\n\n: [[TABNUM:{key}]] {caption}\n"
    return f"\n::: floatr\n{t}\n:::\n" if float_right else t


def F(key): return f"[[FIG:{key}]]"
def TB(key): return f"[[TAB:{key}]]"


def resolve(text: str) -> str:
    fn = {k: i + 1 for i, k in enumerate(FIG_CAP)}
    tn = {k: i + 1 for i, k in enumerate(TAB_CAP)}
    text = re.sub(r"\[\[FIGNUM:(\w+)\]\]", lambda m: f"Figure {fn[m.group(1)]}.", text)
    text = re.sub(r"\[\[TABNUM:(\w+)\]\]", lambda m: f"Table {tn[m.group(1)]}.", text)
    text = re.sub(r"\[\[FIG:(\w+)\]\]", lambda m: f"Figure {fn[m.group(1)]}", text)
    text = re.sub(r"\[\[TAB:(\w+)\]\]", lambda m: f"Table {tn[m.group(1)]}", text)
    # Gate 9 treats every "Figure N." / "Table N." as a caption, so a reference must never end a sentence.
    for word, n in (("Figure", len(fn)), ("Table", len(tn))):
        for i in range(1, n + 1):
            c = len(re.findall(rf"{word} {i}\.", text))
            if c != 1:
                raise SystemExit(f"'{word} {i}.' occurs {c} times; rephrase the reference so no period follows it")
            if len(re.findall(rf"{word} {i}\b", text)) < 2:
                raise SystemExit(f"{word} {i} is never referenced in the text")
    return text


# ---------------------------------------------------------------- cropped EDA figures
def crop_title(name: str) -> str:
    """Copy outputs/figures/<name> to report/figs/<name> without its title strip; return the link path."""
    from PIL import Image
    src = FIGS_OUT / name
    im = Image.open(src)
    dpi = im.info.get("dpi", (C.FIG_DPI, C.FIG_DPI))
    a = np.asarray(im.convert("L"))
    ink = (a < 235).any(axis=1)
    r0 = int(np.argmax(ink))                      # first row with ink: the title
    gap = int(np.argmax(~ink[r0:])) + r0          # first blank row after the title
    if not ink.any() or gap - r0 > 0.1 * a.shape[0]:
        return name                               # unexpected layout: use the original
    top = gap                                     # cut at the blank row so no descenders remain
    out = REPORT / "figs" / name
    out.parent.mkdir(exist_ok=True)
    im.crop((0, top, im.width, im.height)).save(out, dpi=dpi)
    return f"figs/{name}"


# ================================================================ derived values
data = M["data"]
cl = data["cleaning"]
spl = M["splits"]
full = M["full_test"]
panel = M["panel"]["models"]
champ = M["champion"]
sc = {r["id"]: r for r in M["scorecard"]}
kw = M["eda"]["kruskal"]
eda = M["lanes"]["eda"]
ts = M["lanes"]["ts"]
clf = M["classification"]
drv = M["drivers"]
c4 = drv["criterion4"]
fc = M["failure_conditions"]
tw = M["test_windows"]
seg = M["segments"]
reg_models = M["lanes"]["regression"]["models"]

REG = ["baseline", "linear", "ridge", "rf", "histgb", "xgb"]
LEARNED = REG[1:]
val_rmse = {k: reg_models[k]["val"]["rmse"] for k in REG}
val_lo, val_hi = min(val_rmse[k] for k in LEARNED), max(val_rmse[k] for k in LEARNED)
best_test = min(LEARNED, key=lambda k: full[k]["rmse"])
best_test_r2 = full[best_test]["r2"]
persist = full["persistence"]
test_mean = M["test_mean_pm25"]

preds = pd.read_parquet(TABLES / "preds_regression.parquet")
n_test_sites = preds["site_id"].nunique()
feat = pd.read_parquet(ROOT / "outputs" / "processed" / "features.parquet", columns=["split", "pm25"])
trainval_max = float(feat.loc[feat["split"] != "test", "pm25"].max())
del feat

# Post-hoc diagnostic: test site-days above anything observed in train+val (no refit, no verdict change).
oor = preds["y"] > trainval_max
oor_rows = preds.loc[oor].sort_values("date")
sens = []
for k in REG:
    e = preds[k] - preds["y"]
    ek, yk = e[~oor], preds.loc[~oor, "y"]
    sens.append({"Model": NICE[k], "Test RMSE, all rows": float(np.sqrt((e ** 2).mean())),
                 "RMSE without out-of-range days": float(np.sqrt((ek ** 2).mean())),
                 "R² without out-of-range days": float(1 - (ek ** 2).sum() / ((yk - yk.mean()) ** 2).sum())})
sens = pd.DataFrame(sens)
write_csv(REPORT / "tables" / "posthoc_out_of_range.csv", sens)
sens_best = sens.loc[sens["RMSE without out-of-range days"].idxmin(), "Model"]
sens_xgb = sens.set_index("Model").loc["XGBoost"]
sens_ridge = sens.set_index("Model").loc["Ridge"]
oor_site = oor_rows["site_id"].iloc[0]
oor_vals = oor_rows["y"].tolist()
oor_dates = [d.strftime("%B %-d") if sys.platform != "win32" else d.strftime("%B %#d") for d in oor_rows["date"]]
oor_pred = oor_rows.set_index(oor_rows["date"].dt.strftime("%Y-%m-%d"))

n_met = sum(v_ == "Met" for v_ in D["verdicts"].values())
n_not = len(D["verdicts"]) - n_met
n_fc = sum(bool(v_["occurred"]) for v_ in fc.values())
panel_spread = max(panel[k]["rmse"] for k in LEARNED + ["sarima"]) - min(panel[k]["rmse"] for k in LEARNED + ["sarima"])
prophet_max = float(pd.read_csv(TABLES / "ts_site_runinfo.csv")["prophet_seconds"].max())
rf_tune_min = float(pd.read_csv(TABLES / "regression_fit_times.csv").set_index("model").loc["rf", "tuning_seconds"]) / 60

# EDA tables
dow = T("eda_dow.csv")
sr = T("eda_season_region.csv")
sr_top = sr.loc[sr["share_unhealthy"].idxmax()]
_med = sr.pivot(index="region", columns="season", values="median")
_p75 = sr.pivot(index="region", columns="season", values="p75")
n_summer_top = int((_med.idxmax(axis=1) == "Summer").sum())
nw, wst = _med.loc["Northwest"], _med.loc["West"]
assert min(nw["Fall"], nw["Winter"]) > nw["Summer"], "Northwest claim no longer holds"
wst3 = [wst[x] for x in ("Fall", "Summer", "Winter")]
assert max(wst3) - min(wst3) < 1, "West medians are not similar"
sites = T("eda_site_summary.csv")
top_sites = sites.nlargest(4, "mean_pm25")
low_site = sites.nsmallest(1, "mean_pm25").iloc[0]
assert all(sid[:2] == "06" for sid in top_sites["site_id"]), "top sites are not all in California"
_tc = [CA_COUNTIES[c] for c in sorted({sid[2:5] for sid in top_sites["site_id"]})]
top_counties = (", ".join(_tc[:-1]) + " and " + _tc[-1]) if len(_tc) > 1 else _tc[0]
assert oor_site[:5] == "25009", "out-of-range site is not in Essex County, MA"
spear_eda = T("eda_spearman.csv").set_index("variable")
med_season = kw["season"]["group_medians"]
med_region = kw["region"]["group_medians"]
stl = eda["stl"]["variance_share"]

# Classification
clf_res = T("clf_results.csv")
cm = clf["models"]
xgb_t = cm["xgb"]["test"]
pers_t = cm["persistence"]["test"]
rf_t = cm["rf"]["test"]
cbal = clf["class_balance"]

# Gates from the logs
gate_rows = []
for f in sorted(LOGS.glob("lane_*.gates.jsonl")):
    for line in f.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            gate_rows.append({"gate": r["gate"], "verdict": r["verdict"], "checks": len(r["checks"]), "time": r["time"]})
gates = pd.DataFrame(gate_rows)
gates["name"] = gates["gate"].str.replace(r"^Gate 0 .*", "Gate 0", regex=True)
n_gate0 = int((gates["name"] == "Gate 0").sum())

seg_season = T("eval_segments_season.csv")
seg_region = T("eval_segments_region.csv")
seg_ext = T("eval_segments_extreme.csv")
ext = seg_ext[seg_ext["segment"].str.startswith("extreme")].set_index("model")
notext = seg_ext[~seg_ext["segment"].str.startswith("extreme")].set_index("model")

# ================================================================ document
S = []
add = S.append

add(f"""# Spatio-Temporal Analysis and Predictive Modeling of PM2.5 Concentrations Across the United States

::: byline
Team Aggregation Air: Quinn McCarthy and Itay Shemesh
:::

::: byline-sub
CPTS 475 Final Project Report, December 2026
:::
""")

# ---------------------------------------------------------------- 1-2
add("""## 1. Title

Spatio-Temporal Analysis and Predictive Modeling of PM2.5 Concentrations Across the United States.

## 2. Team Information

**Team:** Aggregation Air. **Members:** Quinn McCarthy and Itay Shemesh. **Course:** CPTS 475, Data Science.
""")

# ---------------------------------------------------------------- 3
add(f"""## 3. Objective

The project answers the research question from our approved proposal:

> How do PM2.5 concentrations vary across seasons and geographic locations in the United States, which environmental and temporal factors are most strongly associated with unhealthy conditions, and how accurately can future PM2.5 concentrations be predicted using historical air-quality and meteorological data?

The proposal broke this into five goals:

1. **Seasonal and geographic variance:** quantify how PM2.5 levels differ across regions and seasons.
2. **Factor identification:** identify the meteorological and temporal factors associated with elevated PM2.5.
3. **Forecasting feasibility:** test whether several years of history support accurate short-term forecasts.
4. **Model comparison:** find which model family gives the most reliable forecasts.
5. **Secondary classification:** predict whether a day will be "Unhealthy" (USG or worse, ≥ {C.UNHEALTHY} µg/m³) rather than only predicting a concentration.

We made the forecasting task concrete as follows: predict the daily mean PM2.5 at a monitoring site on day *t* using only information available at the end of day *t−1*, plus the calendar and the site's fixed attributes.
""")

# ---------------------------------------------------------------- 4
add(f"""## 4. Motivation

Fine particulate matter (PM2.5) is small enough to reach deep into the lungs, and both long- and short-term exposure are associated with respiratory and cardiovascular illness. Exposure is uneven. It depends on where people live, the season, and short episodes such as wildfire smoke, which can push a city's air from clean to unhealthy within a day. Knowing when and where high days occur helps agencies that issue alerts and people in sensitive groups who plan time outdoors. Forecasters also need to know whether a model beats assuming tomorrow equals today.

The data also make this hard to model. The monitoring network is irregular, weather monitors are far sparser than PM2.5 monitors, and daily values are strongly autocorrelated and heavy-tailed. A forecast that looks good on average can still miss the few days that matter most for health. The classification label used throughout is PM2.5 ≥ {C.UNHEALTHY} µg/m³, the lower edge of the AQI category "Unhealthy for Sensitive Groups" (U.S. EPA, 2024).
""")

# ---------------------------------------------------------------- 5
raw = T("raw_files.csv")
raw["prefix"] = raw["file"].str.extract(r"daily_(.+)_\d{4}\.zip")
desc = {"88101": ("PM2.5 FRM/FEM mass (target)", "µg/m³"), "44201": ("Ozone", "ppm"), "42101": ("Carbon monoxide", "ppm"),
        "42602": ("Nitrogen dioxide", "ppb"), "42401": ("Sulfur dioxide", "ppb"), "TEMP": ("Temperature", "°F"),
        "WIND": ("Wind speed and direction", "knots, degrees"), "RH_DP": ("Relative humidity", "%")}
ft = (raw.groupby("prefix", sort=False).agg(files=("file", "size"), MB=("bytes", "sum")).reset_index())
ft["MB"] = ft["MB"] / 1e6
ft.insert(1, "Parameter code(s)", ft["prefix"].map(lambda p: ", ".join(C.FILE_PARAMS[p])))
ft.insert(2, "Variable", ft["prefix"].map(lambda p: desc[p][0]))
ft.insert(3, "Unit", ft["prefix"].map(lambda p: desc[p][1]))
ft = ft.rename(columns={"prefix": "File (daily_<x>_YYYY.zip)", "files": "Files", "MB": "Size (MB)"})
total_mb = raw["bytes"].sum() / 1e6

mr = T("cleaning_match_rates.csv")
mr_t = mr.rename(columns={"covariate": "Covariate", "site": "Same site", "county": "County fallback",
                          "total": "Total coverage", "duration_chosen": "Sample duration used"})
for c in ("Same site", "County fallback", "Total coverage"):
    mr_t[c] = mr_t[c].map(pct)
best_cov = mr.loc[mr["total"].idxmax()]
worst_cov = mr.loc[mr["total"].idxmin()]

add(f"""## 5. Dataset and Source

**Source.** All data come from the U.S. EPA's AirData pre-generated daily summary files (U.S. EPA, n.d.), downloaded from <{C.EPA_BASE}> (no login needed). We used {n0(len(raw))} zip files: eight file types for each of the four years {C.YEARS[0]}–{C.YEARS[-1]}, about {f1(total_mb)} MB in total ({TB("files")}). Each zip holds one CSV with one row per monitor, instrument (POC), day, sample duration and pollutant standard, carrying state, county and site codes, coordinates, the daily arithmetic mean, the observation count and the exceptional-event flag. Because EPA regenerates these files periodically, the size and SHA-256 hash of every file are recorded in `outputs/tables/raw_files.csv`.
{tab("files", md_table(ft, floatfmt=".1f"), "EPA AirData files used. Sizes are summed over the four yearly zips.")}
**Size.** The four PM2.5 files hold {n0(data["raw_rows"])} rows × {data["raw_columns"]} columns, which matches the figure in our proposal. After cleaning and the instructor-approved subset, the analysis table has **{D["cleaned_rows"]}** site-days from {data["sites"]} sites in all {len(data["regions"])} NOAA climate regions. The modeling table has {D["modeling_rows"]} rows once days without a previous-day value are dropped. The instructor's approval (October 15) required a manageable subset covering all years and a range of locations, with at least {n0(C.ROWS_FLOOR)} observations after cleaning; the subset meets both conditions (Section 13).

**Variables.** The target is the daily mean PM2.5 (parameter 88101, µg/m³). The covariates are ozone, CO, NO₂ and SO₂, temperature, wind (converted to east–west *u* and north–south *v* components) and relative humidity. Each enters the models only as its value on day *t−1*. AQI is never used as an input.

**Quality issues and coverage.** A site can report several rows for the same day, so rows were deduplicated in a fixed order (Section 13). Continuous monitors report small negative values. Weather and gas monitors are much rarer than PM2.5 monitors, so when a covariate was missing at the site we used the county's daily mean. Even with this fallback, coverage ranges from {pct(worst_cov["total"])} for {worst_cov["covariate"].upper()} to {pct(best_cov["total"])} for {best_cov["covariate"].upper()} ({TB("match")}). The remaining gaps are filled with training-split medians plus a 0/1 missing flag, so the covariate features are partly imputed for roughly half of all site-days. The ozone file has no one-hour duration, so the most common one ("{mr.set_index("covariate").loc["o3", "duration_chosen"]}") was used.
{tab("match", md_table(mr_t), "Share of the cleaned site-days that received each covariate from the same site or from the county fallback.")}""")

# ---------------------------------------------------------------- 6
add(f"""## 6. Methodology

The work followed one pipeline of seven notebooks, shown in {F("block")} (Section 7).

1. **Preparation.** Load the four PM2.5 files, keep the contiguous United States, deduplicate, handle outliers, apply the ≥{pct(C.COMPLETENESS, 0)} completeness rule, draw a region-stratified subset of sites, and join the t−1 covariates (county mean when the site has none).
2. **Exploratory analysis.** National series, seasonal and regional distributions, site maps, rank correlations, an STL decomposition, and Kruskal–Wallis tests of how strongly season and region separate the distributions.
3. **Features and splits.** Lag, rolling-window, calendar and location features from past values only; a chronological train/validation/test split.
4. **Modeling.** Six regression models (seasonal baseline, linear, ridge, random forest, histogram gradient boosting, XGBoost) tuned on validation and scored once on test; SARIMA and Prophet fit per site on an 18-site panel, because they model one series at a time; four classifiers for Unhealthy days.
5. **Evaluation.** All models compared on the full test set and the panel alongside a persistence reference; errors broken down by season, region and extreme days; associated factors measured by permutation importance, OLS with robust standard errors and Spearman correlations; each success criterion and failure condition scored from these numbers.

Each step ends with scripted checks that stop the pipeline when one fails (Section 15). The three model notebooks ran in parallel.
""")

# ---------------------------------------------------------------- 7
add(f"""## 7. Block Diagram
{fig("block", "block_diagram.png", "Pipeline as implemented, from the EPA files to the report, slides and reproducibility re-run.", 2.8)}
{F("block")} shows the pipeline we actually ran. The top row is the shared data path: download, cleaning and subset, covariate join, and features. The chronological split feeds three parallel branches: regression, SARIMA and Prophet on the panel, and EDA plus classification. They meet in notebook 07, which writes `metrics.json`, the source of every model metric; supporting tables are in `outputs/tables/`, and the post-hoc check in {TB("full")} is computed in `report/build_report.py` (`report/tables/posthoc_out_of_range.csv`). The metrics were frozen before the report, slides and independent re-run were produced. This differs from the proposal's diagram in three places: Prophet stands in for the LSTM, the time-series models run on a panel rather than every site, and a reproducibility re-run is added.
""")

# ---------------------------------------------------------------- 8
v = ROUTES["versions"]
libs = pd.DataFrame([
    ("Python", ROUTES["python"], "Language; notebooks executed headless with nbconvert"),
    ("pandas", v["pandas"], "Loading, cleaning, joins, reindexing, features"),
    ("NumPy", v["numpy"], "Numerical arrays"),
    ("pyarrow", v["pyarrow"], "Parquet storage of the processed tables"),
    ("scikit-learn", v["sklearn"], "Linear, ridge, random forest, HistGB, logistic; metrics; permutation importance"),
    ("XGBoost", v["xgboost"], "Gradient-boosted trees (regression and classification)"),
    ("statsmodels", v["statsmodels"], "SARIMA (SARIMAX), STL, robust OLS"),
    ("SciPy", __import__("scipy").__version__, "Kruskal–Wallis, Spearman correlations"),
    ("Prophet", v["prophet"], "Additive time-series model 8"),
    ("Matplotlib", v["matplotlib"], "All figures, maps and the block diagram"),
    ("joblib", v["joblib"], "Parallel per-site SARIMA and Prophet fits"),
    ("pypandoc / pandoc", v["pypandoc"], "Markdown → HTML for this report; Chrome prints the PDF"),
    ("python-pptx", v["pptx"], "Slide deck"),
], columns=["Tool", "Version", "Used for"])

_lv = [f"{t} {ver}" for t, ver, use in libs.itertuples(index=False)]
lib_sentence = ", ".join(_lv[:-1]) + " and " + _lv[-1]

add(f"""## 8. Tools and Techniques

**Platform and libraries.** The pipeline was written in Python and run on a Windows 11 desktop with {C.N_CORES} cores. The seven notebooks share code in a `src/` package; the README explains how to run them. The versions that produced the results were {lib_sentence}. Data work used pandas and NumPy; scikit-learn and XGBoost provided the regression and classification models, statsmodels SARIMA, STL and OLS with HC1 errors, SciPy the rank tests, Prophet model 8, joblib the parallel per-site fits, and Matplotlib every figure.

**Feature engineering.** PM2.5 lags 1–7; 3- and 7-day rolling mean, standard deviation, minimum and maximum, computed after a one-day shift; t−1 values of the eight covariates; month, day of week, a day-of-year sine/cosine pair and a season index; and latitude, longitude and nine region indicators. Each feature that needed imputation also gets a missing-value flag, for {data["n_features"]} inputs in total.

**Models.** The eight regression models are (1) a seasonal baseline (each site's monthly mean, falling back to the region's), (2) linear regression, (3) ridge regression, (4) random forest, (5) scikit-learn's histogram gradient boosting (HistGB, our "gradient boosting" model), (6) XGBoost, (7) SARIMA with annual Fourier terms and (8) Prophet with a t−1 PM2.5 regressor. The classifiers are a persistence score (yesterday's PM2.5), class-balanced logistic regression, a balanced random forest and XGBoost with positive-class weighting.

**LSTM → Prophet.** The proposal listed model 8 as "Prophet / LSTM". We used Prophet, for time and compute: an LSTM would have needed a deep-learning framework and its own tuning loop (sequence length, layers, epochs), while Prophet fits each panel site in at most {f2(prophet_max)} s on a CPU and is reproducible.

**Statistics.** Kruskal–Wallis tests with the ε² effect size, Spearman rank correlations, OLS with heteroskedasticity-robust (HC1) standard errors, permutation importance and STL decomposition.
""")

# ---------------------------------------------------------------- 9
add(f"""## 9. Evaluation Metrics

**Regression** (µg/m³ unless noted). The proposal named five metrics, and reporting them together shows when a model is better on typical days but worse on extremes.

- **MAE** is the typical absolute miss, in the units of the data and easy to explain to a non-specialist.
- **RMSE** squares errors before averaging, so the largest misses dominate it. Those are the pollution episodes that matter most for health, which is why RMSE is used to pick the champion.
- **R²** is the share of test-set variance explained. We pool it over all test rows (one `r2_score` call over {n0(full["xgb"]["n"])} site-days) rather than averaging per-site values, which are unstable at sites with little variation. Pooled R² includes differences between sites as well as day-to-day changes, so it is not a per-site skill score.
- **MAPE** is error relative to the observed value, computed only on observations ≥ 1 µg/m³ because near-zero days would make it explode. **MedAE**, the median absolute error, is barely affected by the few extreme days.

**References for comparison.** The seasonal baseline is the benchmark named in success criterion 2. We also report a **persistence reference**: tomorrow's forecast is today's value. It needs no fitting and is not a candidate for champion. It is the standard benchmark for a one-day-ahead forecast.

**Classification.** Unhealthy days are {pct(spl["test"]["unhealthy_rate"], 2)} of test rows, so accuracy is meaningless: predicting "Healthy" every day would score {pct(1 - spl["test"]["unhealthy_rate"])}. We report precision, recall and F1 for the Unhealthy class, plus ROC-AUC and PR-AUC. PR-AUC is the main ranking metric: its chance level equals the positive rate, and it falls sharply when a model raises false alarms among the many healthy days, which ROC-AUC hides. Each classifier's threshold maximizes F1 on validation and is applied unchanged to test.

**Segments.** Errors are also broken down by season, by region and for extreme days. We define an extreme day as PM2.5 ≥ {C.UNHEALTHY} µg/m³; the proposal wrote "> 35.5", and we use "≥" to match the AQI category boundary.
""")

# ---------------------------------------------------------------- 10
scd = pd.DataFrame(M["scorecard"])
val_str = {
    1: f"Champion ({D['champion_name']}) test R² = {D['champion_test_r2']}",
    2: f"RMSE {D['baseline_test_rmse']} → {D['champion_test_rmse']}: {pct(sc[2]['value'])} reduction",
    3: f"MAE {D['champion_test_mae']} / test mean {f2(test_mean)} = {pct(sc[3]['value'])}",
    4: f"{n0(sc[4]['value'])} non-history features ({c4['count_excl_history_strict']} under the strict reading)",
    5: ("Kruskal–Wallis p = 0 for season and region (below floating-point underflow)" if kw['season']['p'] == 0 == kw['region']['p']
        else f"Kruskal–Wallis p = {sci(kw['season']['p'])} (season), {sci(kw['region']['p'])} (region)"),
}
tgt_str = {1: "R² ≥ 0.85", 2: "≥ 15% reduction", 3: "< 20%", 4: "≥ 3 features", 5: "p < 0.05 for both"}
score_t = pd.DataFrame({"#": scd["id"], "Criterion": scd["label"], "Measured": scd["id"].map(val_str),
                        "Target": scd["id"].map(tgt_str), "Verdict": scd["verdict"]})
crit_lines = "\n".join(f"{r['id']}. **{r['label']}:** {r['criterion']}" for r in M["scorecard"])

ols = {c["feature"]: c for c in drv["ols"]["coefficients"]}
perm = {p["feature"]: p for p in drv["permutation"]}
c4t = pd.DataFrame([{"Feature": f, "Permutation importance (µg/m³)": perm[f]["importance"],
                     "Rank (all features)": perm[f]["rank"], "OLS coefficient": ols[f]["coef"],
                     "p (HC1)": ols[f]["p"]} for f in c4["features_excl_history"]])
c4t.insert(4, "Direction", c4t["OLS coefficient"].map(lambda b: "+" if b > 0 else "−"))
c4t["p (HC1)"] = c4t["p (HC1)"].map(lambda p: f"{p:.1e}")
c4_feats = c4["features_excl_history"]
c4_neg = int((c4t["Direction"] == "−").sum())
c4_robust = [f for f in c4_feats if perm[f]["importance"] > 2 * perm[f]["std"]]
c4_noisy = [f for f in c4_feats if perm[f]["std"] >= perm[f]["importance"]]
spear_t1 = {r["feature"]: r["rho"] for r in drv["spearman"]}
o3_per_001 = ols["o3_lag1"]["coef"] * 0.01
assert spear_t1["temp_lag1"] > 0 > ols["temp_lag1"]["coef"], "temperature sign-flip sentence no longer holds"
lag1_imp = perm["pm25_lag1"]["importance"]
top_nonhist = c4t["Permutation importance (µg/m³)"].max()

kt = pd.DataFrame([{"Factor": k.capitalize(), "Groups": kw[k]["k"], "n": n0(kw[k]["n"]), "H": f"{kw[k]['H']:,.0f}",
                    "p": sci(kw[k]["p"]), "ε²": f3(kw[k]["epsilon2"])} for k in ("season", "region")])
hi_reg = max(med_region, key=med_region.get)
lo_reg = min(med_region, key=med_region.get)
hi_sea = max(med_season, key=med_season.get)
lo_sea = min(med_season, key=med_season.get)

add(f"""## 10. Success Criteria

The proposal's five success criteria, quoted word for word:

{crit_lines}

{TB("score")} scores each one from the frozen metrics. {WORD[n_met].capitalize()} were met and {WORD[n_not]} were not.
{tab("score", md_table(score_t, align=("left", "left", "left", "left", "left")), "Success-criteria scorecard (test set, July–December 2024).")}
**Variance Explained Target: Not met.** The champion, {D["champion_name"]}, was chosen by the lowest validation RMSE. Its test R² is {D["champion_test_r2"]}, and the best test R² of any model is {f3(best_test_r2)} ({NICE[best_test]}), so the target would have been missed whichever model was chosen. For a one-day-ahead forecast of a noisy, heavy-tailed daily series, 0.85 was not realistic (Section 11).

**Error Reduction Target: Met.** Test RMSE fell from {D["baseline_test_rmse"]} (seasonal baseline) to {D["champion_test_rmse"]}, {a_an(pct(sc[2]["value"]))} {pct(sc[2]["value"])} reduction. A monthly climatology cannot see yesterday's value, so any model with lag features clears this bar easily.

**Absolute Accuracy Target: Not met.** The champion's MAE of {D["champion_test_mae"]} µg/m³ is {pct(sc[3]["value"])} of the test mean ({f2(test_mean)} µg/m³), against a target below 20%. Low concentrations make this hard: a 2–3 µg/m³ miss is small in absolute terms but large relative to a mean under 8.

**Pattern Identification: Met** (with caveats). Under the rule recorded in the evaluation notebook, a feature counts if it is in the champion's top 10 non-history features by permutation importance and has an OLS p < 0.05 with HC1 (heteroskedasticity-robust) errors. {n0(sc[4]["value"])} features qualify ({TB("c4")}); under a stricter reading (top 10 of *all* features), {c4["count_excl_history_strict"]} qualify, and the verdict is the same. Significance is close to automatic here: the OLS fit uses {n0(drv["ols"]["n"])} training rows, where even tiny associations have p far below 0.05. HC1 errors also do not account for correlation between days at the same site or between sites on the same day, so these p-values overstate certainty. Requiring permutation importance above twice its standard deviation leaves {WORD.get(len(c4_robust), len(c4_robust))} features ({", ".join(c4_robust)}), still ≥ 3; for {len(c4_noisy)} of the {len(c4_feats)}, the standard deviation is at least as large as the importance. Direction matters too: {c4_neg} of the {len(c4_feats)} are negative associations (higher values go with *lower* next-day PM2.5), so "elevated pollution" fits only the rest. The coefficients are per unit of each feature with the PM2.5 lags held fixed: ozone's is per ppm, so 0.01 ppm more ozone the day before goes with {f2(abs(o3_per_001))} µg/m³ {"lower" if o3_per_001 < 0 else "higher"} PM2.5 the next day. Temperature is positively correlated with next-day PM2.5 on its own (ρ = {f2(spear_t1["temp_lag1"])}) but its coefficient turns negative once recent PM2.5 and the other features are held fixed, so the positive correlation does not carry over to the conditional model. The magnitudes are modest. Shuffling yesterday's PM2.5 alone raises RMSE by {f2(lag1_imp)} µg/m³; the largest non-history feature raises it by {f3(top_nonhist)} µg/m³. The covariates are associated with next-day PM2.5, far more weakly than recent PM2.5.
{tab("c4", md_table(c4t, floatfmt=(None, ".4f", ".0f", ".4f", None, None)), "Non-history features counted for criterion 4: permutation importance on the champion (increase in test RMSE) and OLS with HC1 standard errors on the training split. Coefficients are per unit of each feature (ozone and CO in ppm, NO₂ in ppb, temperature °F, humidity %, wind knots), conditional on all other features, including the PM2.5 lags. Direction is the coefficient's sign.")}
{tab("kw", md_table(kt), "Kruskal–Wallis tests on all cleaned site-days. ε² = H/(n−1).")}
**Spatial-Temporal Insights: Met.** Both Kruskal–Wallis tests reject equal distributions ({TB("kw")}), but with {D["cleaned_rows"]} site-days any visible difference is significant, and the differences are small: season explains about {pct(kw["season"]["epsilon2"])} of the rank variance (ε² = {f3(kw["season"]["epsilon2"])}) and region about {pct(kw["region"]["epsilon2"])} (ε² = {f3(kw["region"]["epsilon2"])}). Median PM2.5 ranges from {med_region[lo_reg]:.2f} µg/m³ ({lo_reg}) to {med_region[hi_reg]:.2f} µg/m³ ({hi_reg}) across regions, and from {med_season[lo_sea]:.2f} ({lo_sea}) to {med_season[hi_sea]:.2f} ({hi_sea}) across seasons. Most variation is between days and sites within the same region and season.
""")

# ---------------------------------------------------------------- 11
fct = pd.DataFrame([
    ("Predictive models fail to outperform the historical baseline", fc["no_model_beat_baseline"]["occurred"],
     f"every learned model beat the baseline (RMSE {D['baseline_test_rmse']}); best {f2(full[best_test]['rmse'])}"),
    ("Test R² < 0.50", fc["test_r2_below_0_50"]["occurred"], f"champion test R² {D['champion_test_r2']}"),
    ("A key region had to be excluded", fc["region_excluded"]["occurred"],
     f"all {len(data['regions'])} regions present in the data and on the panel"),
    ("No coherent links between variables and PM2.5", fc["no_coherent_driver_links"]["occurred"],
     f"{fc['no_coherent_driver_links']['detail']['criterion4_count_excluding_history']} qualifying non-history associated factors"),
], columns=["Failure condition (proposal)", "Occurred", "Evidence"])
fct["Occurred"] = fct["Occurred"].map({True: "Yes", False: "No"})

add(f"""## 11. Failure Criteria

**Unmet criteria.** {WORD[n_not].capitalize()} success criteria were not met: variance explained (R² {D["champion_test_r2"]} against 0.85) and absolute accuracy (MAE {pct(sc[3]["value"])} of the mean against 20%). Of the proposal's {WORD[len(fc)]} failure conditions, {WORD[n_fc]} occurred: the champion's test R² is below 0.50 ({TB("fail")}).
{tab("fail", md_table(fct), "Failure conditions from the proposal and whether each occurred.")}
**What did not work.** *Model selection did not carry over to test.* The five learned models were nearly tied on validation (RMSE {f3(val_lo)} to {f3(val_hi)}); {D["champion_name"]} won that near-tie but ranked behind {NICE[best_test]} and linear regression on test. *The tuned models did not clearly beat persistence.* Persistence has a lower test RMSE ({f2(persist["rmse"])}) than the champion ({D["champion_test_rmse"]}), while the champion keeps a lower MAE ({D["champion_test_mae"]} against {f2(persist["mae"])}): the models are better on ordinary days and worse on the largest spikes. *Every model predicts extreme days badly.* On the {n0(ext.loc["xgb", "n"])} test site-days at or above {C.UNHEALTHY} µg/m³ the champion's RMSE is {f1(ext.loc["xgb", "rmse"])}, against {f2(notext.loc["xgb", "rmse"])} on other days (Section 14).

**What we learned.** In these data, next-day PM2.5 behaves mostly like persistence plus noise; the t−1 weather and co-pollutant values add a little information but cannot anticipate the onset of a smoke episode. Tree ensembles cannot predict beyond the range of values they were trained on, which cost them on test (Section 14). R² ≥ 0.85 for one-day-ahead site-level forecasts was too ambitious, and the proposal should have included a persistence benchmark from the start.

**No contingency runs.** The proposal listed contingency strategies (feature expansion, narrower scope, target reformulation). We ran none of them after seeing the test scores. The classification task, also listed as a contingency, was planned from the start as goal 5.
""")

# ---------------------------------------------------------------- 12
add(f"""## 12. Project Timeline

**Milestones.** Proposal submitted October 7; dataset approved by the instructor, with conditions, October 15; midpoint check-in November 4; presentations the weeks of December 7 and December 14. The final end-to-end run that produced the metrics, tables and figures in this report took place on December 16. It followed the proposal's order (extraction, cleaning, EDA, features, models, tuning, comparison, visualization, report), but as one scripted, gated run rather than separate weekly phases.

**Scope changes from the proposal.**

- **Instructor conditions (October 15):** a site subset with at least {n0(C.ROWS_FLOOR)} cleaned observations, simple models first with training times recorded, a chronological split, lags and rolling values from past data only, and no AQI as an input.
- **Prophet instead of LSTM** for model 8 (Section 8).
- **18-site panel:** SARIMA and Prophet were fit on {M["panel"]["n_sites"]} sites, two per region, rather than all {data["sites"]}, because both fit one series at a time.
- **One-day horizon** for every forecast.
- **Year-long validation window:** the proposal suggested training on 2021–2023 and validating in "mid 2024". We trained on {M["split_dates"]["train"][0]} to {M["split_dates"]["train"][1]} and validated on {M["split_dates"]["val"][0]} to {M["split_dates"]["val"][1]}, so validation covers every season once; the test set is {M["split_dates"]["test"][0]} to {M["split_dates"]["test"][1]}.
- **Minor changes:** HistGradientBoosting for gradient boosting; box plots only (no violin plots); no pollutant-ratio features; a binary Unhealthy label rather than multiclass AQI; seaborn, geopandas, TensorFlow and Colab were not needed.
- **Cuts:** none of the planned deadline cuts was needed. Every planned model, figure and check ran.
""")

# ---------------------------------------------------------------- 13
fun = T("cleaning_funnel.csv")
fun["rows"] = fun["rows"].map(n0)
fun.columns = ["Step", "Rows"]
sub = cl["subset"]
alloc = pd.DataFrame({"Region": list(sub["eligible_per_region"]),
                      "Eligible sites": list(sub["eligible_per_region"].values()),
                      "Sites selected": [sub["alloc"][r] for r in sub["eligible_per_region"]]})
alloc_wide = alloc.set_index("Region").T.reset_index().rename(columns={"index": ""})
cfg_rows = []
for k in REG:
    c = {kk: vv for kk, vv in reg_models[k]["config"].items() if kk not in ("model",)}
    cfg_rows.append({"Model": NICE[k], "Final configuration": ", ".join(f"{a}={b}" for a, b in c.items())})
cfgt = pd.DataFrame(cfg_rows)
oc = ts["order_counts"]
lc = M["_meta"]["lane_cores"]

add(f"""## 13. Implementation Details

**Cleaning.** Rows were deduplicated in a fixed order: (a) keep one exceptional-event type per sample, in the priority Included > None > Excluded; (b) drop rows that differ only in pollutant standard; (c) keep the best sample duration per site-day, in the priority 24-hour > 24-hour block average > 1-hour, where a 1-hour day needs at least {C.MIN_OBS_1HOUR} hourly observations (this dropped {n0(cl["dedup"]["partial_1hour_rows_dropped"])} partial days); (d) average across instruments. Values in [{C.CLAMP_LOW:g}, 0) were set to 0 ({n0(cl["outliers"]["clamped_to_zero"])} values); values below {C.CLAMP_LOW:g} or above {C.MAX_PM25:,.0f} were dropped ({n0(cl["outliers"]["dropped_below_-5"])} and {n0(cl["outliers"]["dropped_above_1000"])}). Values more than {C.IQR_K:g}×IQR outside their site's quartiles were flagged ({n0(cl["outliers"]["iqr_flagged"])}) but kept, and the flag is never a model input. Exceptional events such as smoke days were kept. A site qualified if it had valid data on at least {pct(C.COMPLETENESS, 0)} of the {n0(C.DAYS_TOTAL)} days; {n0(cl["completeness"]["sites_eligible"])} of {n0(cl["completeness"]["sites_before"])} sites did. {TB("funnel")} shows the row count after each step.
{tab("funnel", md_table(fun, align=("left", "right")), "Cleaning funnel. Step (c) is the large drop because most site-days were reported under several durations.", float_right=True)}
**Subset.** The eligible sites average r̄ = {f1(sub["rbar"])} rows each, so the target of {n0(C.SUBSET_TARGET)} rows needs K = round({n0(C.SUBSET_TARGET)}/r̄) = {sub["K"]} sites. Each region first received min({C.MIN_SITES_PER_REGION}, eligible) sites; the remaining slots were split in proportion to eligible counts, and sites were drawn with seed {C.SEED} ({TB("alloc")}). The result, {D["cleaned_rows"]} rows, fell inside the {n0(C.ROWS_MIN)}–{n0(C.ROWS_MAX)} target band, so no adjustment was needed.
{tab("alloc", md_table(alloc_wide), "Sites eligible and selected per NOAA climate region.")}
**Covariates and wind.** For each covariate file we kept one sample duration (1-hour if present) and averaged across instruments. Wind speed *ws* and direction *θ* became *u* = −*ws*·sin θ and *v* = −*ws*·cos θ at the site; the county fallback averages *u* and *v*, never degrees, because direction is circular. The join key is the zero-padded state, county and site code plus the date.

**Features and leakage control.** Each site was reindexed to a daily calendar before computing lags, so "lag 1" is always the previous calendar day, not the previous available row. Rolling statistics use `shift(1)` before the window, with minimum counts of 2 (3-day) and 4 (7-day). Rows missing the target or the t−1 value were dropped; other missing values were filled with the training-split median and flagged, and the medians stay fixed when the final models are refit on train plus validation. Scalers are fit on train for tuning and refit on train plus validation for the final model. Scripted checks verified all of this: a recompute of 200 random rows; a *future-perturbation test*, in which adding 1,000 µg/m³ to every value after a cutoff left every earlier feature unchanged; imputation medians equal to train-only medians; and an exact feature list with no AQI and no same-day value.

**Final configurations.** Section 17 lists the configuration chosen for each regression model by validation RMSE ({TB("grid")}). SARIMA searched *p*, *q* ∈ {{0, 1, 2}} by AIC with *d* = 0, a constant, seasonal order (1,0,1,7) and annual Fourier terms (*K* = 2). The chosen orders were {", ".join(f"{k} at {v_} site{"s" if v_ != 1 else ""}" for k, v_ in oc.items())}; no site needed the fallback order. Prophet used weekly and yearly seasonality with yesterday's PM2.5 as a regressor.

**Test discipline.** Before a model touched the test set, its final configuration and a hash of it were recorded (a *test-once flag*); scoring it again under a different configuration would stop the run. The three model notebooks ran in parallel after the features were built.
""")

# ---------------------------------------------------------------- 14
ft_t = T("eval_full_test.csv")
ft_t = ft_t.rename(columns={"model": "Model", "val_rmse": "Val RMSE", "rmse": "Test RMSE", "mae": "MAE", "r2": "R²",
                            "mape": "MAPE (%)", "medae": "MedAE", "n": "n"})
ft_n = int(ft_t["n"].iloc[0])
assert (ft_t["n"] == ft_n).all()
ft_t = ft_t.drop(columns="n")
ft_t["Val RMSE"] = ft_t["Val RMSE"].map(lambda x: "—" if pd.isna(x) else f3(x))
pn_t = T("eval_panel.csv").rename(columns={"model": "Model", "rmse": "RMSE", "mae": "MAE", "r2": "R²",
                                            "mape": "MAPE (%)", "medae": "MedAE", "n": "n"})
pn_t["n"] = pn_t["n"].map(n0)
best_panel = min([k for k in panel if k != "persistence"], key=lambda k: panel[k]["rmse"])
fit = T("regression_fit_times.csv").rename(columns={"order": "Order", "model": "Model", "final_fit_seconds": "Final fit (s)",
                                                    "tuning_seconds": "Tuning, all configs (s)"})
fit["Model"] = fit["Model"].map(NICE)
ts_secs = T("ts_site_runinfo.csv")
ct = clf_res[clf_res["split"] == "test"][["model", "threshold", "precision", "recall", "f1", "roc_auc", "pr_auc", "tp", "fp", "fn"]]
ct = ct.rename(columns={"model": "Classifier", "threshold": "Threshold (from val)", "precision": "Precision", "recall": "Recall",
                        "f1": "F1", "roc_auc": "ROC-AUC", "pr_auc": "PR-AUC", "tp": "TP", "fp": "FP", "fn": "FN"})
ext_t = seg_ext.pivot(index="model", columns="segment", values="rmse").reindex(REG + ["persistence"])
ext_t.index = [NICE[k] for k in ext_t.index]
ext_t = ext_t.reset_index().rename(columns={"index": "Model"})
ext_t.columns = ["Model"] + [f"RMSE, {c}" for c in ext_t.columns[1:]]
_fx = fit.set_index("Model")
_sx = sens.set_index("Model")
ft_t.insert(3, "Test RMSE excl. 2 days", ft_t["Model"].map(lambda m: f3(_sx.loc[m, "RMSE without out-of-range days"]) if m in _sx.index else "—"))
ft_t["Fit (s)"] = ft_t["Model"].map(lambda m: f2(_fx.loc[m, "Final fit (s)"]) if m in _fx.index else "—")
ft_t["Tuning (s)"] = ft_t["Model"].map(lambda m: f2(_fx.loc[m, "Tuning, all configs (s)"]) if m in _fx.index else "—")
fall = seg_season[seg_season["segment"] == "Fall"].set_index("model")
season_t = (seg_season[seg_season["model"].isin(["xgb", "ridge", "persistence"])]
            .pivot(index="segment", columns="model", values="rmse")
            .reindex([x for x in ("Spring", "Summer", "Fall", "Winter") if x in set(seg_season["segment"])])[["xgb", "ridge", "persistence"]])
season_t.columns = [NICE[k] if k != "persistence" else "Persistence" for k in season_t.columns]
season_t = season_t.reset_index().rename(columns={"segment": "Season"})
# Figure 12 (notebook 07) clips both axes at the 99.9th percentile; recompute which site-days it hides.
_clip = float(np.percentile(np.r_[preds["y"], preds["xgb"]], 99.9))
_hidden = preds[~((preds["y"] <= _clip) & (preds["xgb"] <= _clip) & (preds["xgb"] >= 0))]
n_hidden, n_hidden_under = len(_hidden), int((_hidden["xgb"] < _hidden["y"]).sum())
sum_xgb_rmse = seg_season.set_index(["segment", "model"]).loc[("Summer", "xgb"), "rmse"]
win_xgb_rmse = seg_season.set_index(["segment", "model"]).loc[("Winter", "xgb"), "rmse"]
ne = seg_region[seg_region["segment"] == "Northeast"].set_index("model")
xgb_reg = seg_region[seg_region["model"] == "xgb"].set_index("segment")["rmse"]
reg_hi, reg_lo = xgb_reg.idxmax(), xgb_reg.idxmin()
win_xgb_region = int((seg_region.pivot(index="segment", columns="model", values="rmse")[LEARNED].idxmin(axis=1) == "xgb").sum())

add(f"""## 14. Experimentation and Results

### Regression on the full test set

{TB("full")} compares the six regression models and the persistence reference on all {n0(full["xgb"]["n"])} test site-days from {n_test_sites} sites; {F("bars")} shows the same comparison as bars.
{tab("full", md_table(ft_t, floatfmt=".3f", align=("left",) + ("right",) * (ft_t.shape[1] - 1)), f"Full test set (n = {n0(ft_n)} site-days), models 1–6 and the persistence reference; µg/m³ except R² and MAPE. Val RMSE picked the champion. Test RMSE excl. 2 days is the post-hoc diagnostic described below. Fit is the final refit on train+validation; tuning is summed over the grid.")}
Every learned model clearly beats the seasonal baseline, whose R² of {f3(full["baseline"]["r2"])} shows that a monthly average explains almost none of the day-to-day variation. The learned models were almost tied on validation, so the choice of champion was close. On test, the two linear models have the lowest RMSE and the highest R² ({f3(full["ridge"]["r2"])}), while the three tree ensembles have the lowest MAE and MedAE: the linear models do better on the largest values and the trees on typical days. Persistence sits between the two groups on RMSE. For the champion, a typical forecast misses by about {f1(full["xgb"]["mape"])}% of the observed value (MAPE), and half of all forecasts are within {f2(full["xgb"]["medae"])} µg/m³ (MedAE). Every model's RMSE rises from validation to test, more for the trees than for the linear models, which reverses their order.
{fig("bars", "eval_rmse_mae_bar.png", "Test RMSE and MAE by model on the full test set (left) and the 18-site panel (right).", 2.0)}
In {F("bars")}, the gap between the baseline and everything else is the main feature; the learned models differ from each other by much less than they differ from the baseline. On the panel (right), SARIMA and Prophet fall in the same band as the regression models.

**Training times.** The instructor asked us to start with simple models and time them (last two columns of {TB("full")}). The linear models refit in under a second. Random forest took {f1(fit.set_index("Model").loc["Random forest", "Final fit (s)"])} s for the final fit and {f1(fit.set_index("Model").loc["Random forest", "Tuning, all configs (s)"])} s for its grid, with no accuracy gain over XGBoost, which refit in about a second. On the panel, SARIMA took a median {f1(ts_secs["sarima_seconds"].median())} s per site (including the order search) and Prophet {f2(ts_secs["prophet_seconds"].median())} s.

### Why the ranking flips: two out-of-range days

The largest PM2.5 value in the training and validation data is {f1(trainval_max)} µg/m³. Two test site-days exceeded it, both at site {oor_site} in Essex County, Massachusetts: {oor_dates[0]} ({f1(oor_vals[0])} µg/m³) and {oor_dates[1]} ({f1(oor_vals[1])} µg/m³). A tree ensemble's prediction is an average of training targets, so it cannot go above the range it has seen. On the second day {D["champion_name"]} predicted {f1(oor_pred.iloc[1]["xgb"])} µg/m³, while ridge, extrapolating linearly from yesterday's {f1(oor_vals[0])}, predicted {f1(oor_pred.iloc[1]["ridge"])}. Because RMSE squares errors, these two rows out of {n0(full["xgb"]["n"])} move the totals noticeably. The "excl. 2 days" column of {TB("full")} recomputes the saved test predictions without them. This is a post-hoc diagnostic only: nothing was refit, the scorecard uses the full test set, and no verdict changes. Without the two rows, {sens_best} has the lowest RMSE ({f3(sens_xgb["RMSE without out-of-range days"])}, R² {f3(sens_xgb["R² without out-of-range days"])}) and the validation ranking holds. So the model comparison on this test period depends on a few days, but the R² target was not missed because of them: even without them, no model comes near 0.85.

### Panel comparison with SARIMA and Prophet

{TB("panel")} compares all eight models on the {M["panel"]["n_sites"]}-site panel ({n0(panel["xgb"]["n"])} test site-days).
{tab("panel", md_table(pn_t.drop(columns="n"), floatfmt=".3f"), f"Panel test set (18 sites, two per region, n = {n0(panel['xgb']['n'])}): all eight models and the persistence reference.")}
On the panel, {NICE[best_panel]} has the lowest RMSE ({f3(panel[best_panel]["rmse"])}). The tree models, linear models and SARIMA ({f3(panel["sarima"]["rmse"])}) are within {f2(panel_spread)} µg/m³ of each other, a gap too small to read as a real difference without intervals (Section 18). Prophet ({f3(panel["prophet"]["rmse"])}) is clearly behind SARIMA but still ahead of persistence ({f3(panel["persistence"]["rmse"])}). The out-of-range site is not on the panel, which is why the trees lead here. On these 18 sites, fitting SARIMA or Prophet per site did not beat one pooled {NICE[best_panel]} model.

### Errors by season, region and extreme days

{tab("season", md_table(season_t, floatfmt=".2f"), "Test RMSE (µg/m³) by season for the champion, ridge and persistence (all models: `outputs/tables/eval_segments_season.csv`).", float_right=True)}
The test period covers only July–December, so "Winter" means December alone and there is no spring ({TB("season")}). Fall is the hardest season for every model (champion RMSE {f2(fall.loc["xgb", "rmse"])}, against {f2(sum_xgb_rmse)} in Summer and {f2(win_xgb_rmse)} in Winter). Fall contains the out-of-range November days, and it is the only season where persistence ({f2(fall.loc["persistence", "rmse"])}) beats both ridge ({f2(fall.loc["ridge", "rmse"])}) and {D["champion_name"]}.
By region ({F("region")}), {D["champion_name"]} has the lowest RMSE of the five learned models in {win_xgb_region} of the 9 regions, ranging from {f2(xgb_reg[reg_lo])} µg/m³ in the {reg_lo} to {f2(xgb_reg[reg_hi])} µg/m³ in the {reg_hi}. The {reg_hi} decides the overall ranking: the champion's RMSE there ({f2(ne.loc["xgb", "rmse"])}) is well above ridge ({f2(ne.loc["ridge", "rmse"])}) and persistence ({f2(ne.loc["persistence", "rmse"])}). Elsewhere its largest errors are in the Northern Rockies and Plains and the West, where summer smoke episodes are common. A per-site residual figure (`outputs/figures/eval_residuals_sites.png`) was made but is omitted here to save space.
{fig("region", "eval_error_by_region.png", "Test RMSE by NOAA climate region for the baseline, ridge, the champion and persistence.", 1.85)}
{tab("ext", md_table(ext_t, floatfmt=".2f"), f"Test RMSE (µg/m³) on extreme days (PM2.5 ≥ {C.UNHEALTHY}) and on all other days.", float_right=True)}
{TB("ext")} isolates the {n0(ext.loc["xgb", "n"])} extreme site-days. Every model's RMSE on them is an order of magnitude larger than on ordinary days. Persistence is the least bad on extremes ({f1(ext.loc["persistence", "rmse"])}), likely because a smoke episode usually lasts several days and yesterday's value already reflects it; the learned models pull predictions toward typical values.

### Classification of Unhealthy days

{TB("clf")} gives test results for the four classifiers. Each threshold was chosen on validation ({cbal["val"]["pos"]} Unhealthy days out of {n0(cbal["val"]["n"])}); the test set has {cbal["test"]["pos"]} out of {n0(cbal["test"]["n"])}.
{tab("clf", md_table(ct, floatfmt=".3f"), "Test results for the Unhealthy class. Logistic, RF and XGBoost thresholds are probabilities; persistence's is yesterday's PM2.5 in µg/m³.")}
XGBoost, chosen by validation PR-AUC, reaches a test PR-AUC of {f3(xgb_t["pr_auc"])}, about {round(xgb_t["pr_auc"] / spl["test"]["unhealthy_rate"]):d} times the {pct(spl["test"]["unhealthy_rate"], 2)} positive rate, and catches {pct(xgb_t["recall"], 0)} of Unhealthy days. Random forest has a slightly higher test PR-AUC ({f3(rf_t["pr_auc"])}). The learned classifiers' thresholds are high because class weighting pushes their scores up; the scores rank days but are not calibrated probabilities. Persistence, flagging a day whenever yesterday was at or above {f1(cm["persistence"]["threshold"])} µg/m³, has the best F1 ({f3(pers_t["f1"])} against {f3(xgb_t["f1"])}): the trained classifiers rank days better overall but do not beat the simple rule at its chosen operating point. XGBoost misses {n0(xgb_t["confusion"]["fn"])} Unhealthy days against {n0(xgb_t["confusion"]["fp"])} false alarms (Section 20 discusses that trade-off).
{fig("rocpr", "eval_roc_pr.png", "ROC (left) and precision–recall (right) curves of the four classifiers on the test set.", 1.75)}
{F("rocpr")} shows why we rank classifiers by PR-AUC. All four ROC curves look excellent (AUC {f3(ct["ROC-AUC"].min())}–{f3(ct["ROC-AUC"].max())}) because there are so many healthy days. The precision–recall panel separates them: at low recall the two tree models keep far higher precision than persistence, and at higher recall all three converge. Logistic regression has the best ROC-AUC but the worst PR curve.
""")

# ---------------------------------------------------------------- 15
sp_t = T("feature_split_stats.csv")
sp_t["rows"] = sp_t["rows"].map(n0)
sp_t["unhealthy_rate"] = sp_t["unhealthy_rate"].map(lambda x: pct(x, 2))
sp_t = sp_t.rename(columns={"split": "Split", "rows": "Rows", "mean_pm25": "Mean PM2.5 (µg/m³)",
                            "unhealthy_rate": "Unhealthy rate", "start": "First date", "end": "Last date"})
GATE_DESC = {
    "Gate 0": "Preflight in every notebook: absolute output path, thread variables equal the core budget",
    "Gate 1": "Packages import, Prophet toy fit, PDF and map routes tested",
    "Gate 1b": "All 32 zips present, valid, one CSV each, expected columns, years and parameter codes",
    "Gate 2": "Unique (site, date), row band, all years and regions, completeness, recompute of 20 rows from the raw zips",
    "Gate 3": "EDA figures exist at ≥150 dpi with finite data; finite Kruskal–Wallis results",
    "Gate 4": "No AQI or same-day input; lag recompute; future-perturbation test; train-only medians; disjoint splits",
    "Gate 5": "Finite predictions for every test row; baseline recompute; one test-once flag per model",
    "Gate 6": "Both TS predictions for every panel test date; ≥15 sites; one-step check",
    "Gate 7": "Positives in every split; probabilities in [0,1]; threshold from validation; flags match",
    "Join gate": "All three lanes passed; outputs open; no file written outside lane ownership",
    "Gate 8": "Every required metric present; champion metrics recomputed to 6 decimals; verdicts follow from numbers",
}
gsum = (gates.groupby("name", sort=False).agg(runs=("verdict", "size"), passed=("verdict", lambda s: int((s == "PASS").sum())),
                                              checks=("checks", "max")).reset_index())
order = list(GATE_DESC)
gsum = gsum.set_index("name").reindex(order).reset_index()
gsum["What it checks"] = gsum["name"].map(GATE_DESC)
gsum["Result"] = [f"PASS ({p}/{r} runs)" for p, r in zip(gsum["passed"], gsum["runs"])]
gsum = gsum.rename(columns={"name": "Gate", "checks": "Checks"})[["Gate", "What it checks", "Checks", "Result"]]
gsum["Checks"] = gsum["Checks"].map(n0)
osc = ts["one_step_check"]
_gpre = gates[gates["name"].isin(list(GATE_DESC))]   # data and model gates (0-8 and the join gate)
_gruns, _gpass = len(_gpre), int((_gpre["verdict"] == "PASS").sum())
gate_sentence = (f"All {_gruns} recorded check runs before this report passed." if _gruns == _gpass
                 else f"{_gpass} of {_gruns} recorded check runs before this report passed; the failed runs were fixed and re-run.")
pk, od = tw["peak_7day"], tw["ordinary_14day"]

add(f"""## 15. Validation and Test Cases

**Splits.** The data were split by date, never at random ({TB("splits")}). Validation covers one full year so that tuning sees every season, and the test set is the last six months of 2024. The splits differ: training contains the 2021 and 2023 smoke summers, so its Unhealthy rate ({pct(spl["train"]["unhealthy_rate"], 2)}) is {spl["train"]["unhealthy_rate"] / spl["val"]["unhealthy_rate"]:.1f} times validation's ({pct(spl["val"]["unhealthy_rate"], 2)}) and {spl["train"]["unhealthy_rate"] / spl["test"]["unhealthy_rate"]:.1f} times test's ({pct(spl["test"]["unhealthy_rate"], 2)}), and its mean is higher. The test set has no spring, so its season mix differs from both earlier splits.
{tab("splits", md_table(sp_t, floatfmt=".3f"), f"Chronological splits of the modeling table. Training starts {sp_t['First date'].iloc[0]}, not {C.DATA_START}: the first day has no previous-day value.")}
**Tuning and test discipline.** Hyperparameters, thresholds and the champion were chosen on validation alone, with no cross-validation (shuffled folds would leak future days into training). Final models were refit on train plus validation and scored on test once, under the configuration recorded by their test-once flags (Section 13). We report point estimates without significance tests on model differences.

**One-step forecasting for SARIMA and Prophet.** Both models predict each test day from observations up to the day before. A scripted check confirmed this: at site {osc["site_id"]}, on {len(osc["dates"])} random test dates, every later observation was set to missing and the date re-predicted. The largest change was {osc["max_abs_diff_sarima"]:g} for SARIMA and {osc["max_abs_diff_prophet"]:.1e} µg/m³ for Prophet, which is floating-point rounding, so neither model sees future values.

**Scripted checks.** Checks after every step verified, among other things, that no feature used future or same-day information, that every test row had a finite prediction, and that every reported metric recomputes from the saved predictions. {gate_sentence} The logs are in `outputs/logs/`.

{TOKEN}

**Baselines.** Every model is compared with two references, the seasonal baseline named in the proposal and the persistence forecast; both appear in every results table.

**Representative test cases.** We looked at two windows of the national daily mean over all test sites: the 7-day window with the highest national mean in the test period, {pk["start"]} to {pk["end"]} ({F("peak")}), and an ordinary fortnight in December, {od["start"]} to {od["end"]} ({F("ordinary")}).
{pair(fig("peak", "eval_window_peak_7day.png", f"Peak week, {pk['start']} to {pk['end']}: observed national mean PM2.5 and next-day forecasts."),
      fig("ordinary", "eval_window_ordinary_14day.png", f"Ordinary fortnight, {od['start']} to {od['end']}: observed national mean PM2.5 and next-day forecasts."), 90)}
In the peak week ({F("peak")}), the national mean stays within a narrow band ({f1(pk["mean_national_pm25"])} µg/m³ on average): averaging over {n_test_sites} sites smooths out local episodes, so national-scale peaks are mild. {D["champion_name"]} tracks the level and lags the jump on the 27th by one day, as persistence does, while the seasonal baseline stays flat. Site-level RMSE in this week is {f2(pk["site_level"]["xgb"]["rmse"])} for {D["champion_name"]} against {f2(pk["site_level"]["baseline"]["rmse"])} for the baseline. In the ordinary fortnight ({F("ordinary")}), {D["champion_name"]} follows the shape of the series but sits above it on most days. Its national-mean RMSE ({f2(od["rmse_national_mean"]["xgb"])}) is slightly worse than persistence ({f2(od["rmse_national_mean"]["persistence"])}); at site level it is {f2(od["site_level"]["xgb"]["rmse"])}, against {f2(od["site_level"]["persistence"]["rmse"])} for persistence and {f2(od["site_level"]["baseline"]["rmse"])} for the baseline.
""")

# ---------------------------------------------------------------- 16
eda_figs = {k: crop_title(f"eda_{k}.png") for k in ("national_daily", "season_region", "map_mean", "map_unhealthy_share", "spearman", "stl")}
sp = spear_eda.loc["pm25"]
perm_grp = drv["grouped_pm25_history"]["importance"]

add(f"""## 16. Graphs, Plots, and Performance Figures

Exploratory figures first, then performance figures; concentrations are daily means in µg/m³.
{fig("national", eda_figs["national_daily"], f"National daily mean PM2.5 across the {data['sites']} sites, {C.DATA_START[:4]}–{C.DATA_END[:4]}, with a 30-day rolling mean.", 1.8)}
{F("national")} shows a typical level near the overall mean of {f2(eda["data"]["mean_pm25"])} µg/m³ with a mild summer rise and no long-term trend. Two large episodes stand out: summer 2021, and the June 2023 Canadian wildfire smoke, which coincides with the national mean's four-year high. They are why the training split has the highest Unhealthy rate.
{fig("season_region", eda_figs["season_region"], "Daily PM2.5 by NOAA climate region and season (boxes: quartiles; whiskers: 1.5×IQR; outliers not drawn).", 1.95)}
{F("season_region")} breaks the data down by region and season. Summer has the highest median in {n_summer_top} of the 9 regions. The Northwest's median is highest in fall and winter ({nw["Fall"]:.1f} and {nw["Winter"]:.1f} µg/m³, against {nw["Summer"]:.1f} in summer). The West's fall, summer and winter medians are similar ({min(wst3):.1f}–{max(wst3):.1f}), but its winter and fall days spread much higher (75th percentile {_p75.loc["West", "Winter"]:.1f} and {_p75.loc["West", "Fall"]:.1f} µg/m³), consistent with winter inversions and residential wood smoke. The Northern Rockies and Plains have the lowest typical values but tall summer whiskers. The highest Unhealthy share for any region-season is {pct(sr_top["share_unhealthy"])} ({sr_top["region"]}, {sr_top["season"]}). The boxes overlap heavily, which matches the small ε² values in Section 10.
{pair(fig("map_mean", eda_figs["map_mean"], "Mean PM2.5 by monitoring site, 2021–2024 (longitude/latitude scatter)."),
      fig("map_unhealthy", eda_figs["map_unhealthy_share"], "Share of days at or above 35.5 µg/m³ by monitoring site."))}
{F("map_mean")} shows the spatial pattern. The highest site means are in California's San Joaquin Valley: the top {len(top_sites)} sites are in {top_counties} counties, with means of {f1(top_sites["mean_pm25"].min())}–{f1(top_sites["mean_pm25"].max())} µg/m³. The lowest is in {STATE_NAMES[low_site["site_id"][:2]]} ({f2(low_site["mean_pm25"])} µg/m³), and the East is moderately and evenly elevated. {F("map_unhealthy")} shows that Unhealthy days are concentrated in a few places: the same San Joaquin Valley sites have the highest shares, up to {pct(sites["share_unhealthy"].max())} of days, followed by sites in southern Oregon, far-northern California and western Montana, while most eastern sites have almost none. Average level and frequency of unhealthy days are related but not the same; several mid-level western sites have more unhealthy days than higher-mean sites in the South.
{fig("spearman", eda_figs["spearman"], "Spearman rank correlations between same-day PM2.5, yesterday's PM2.5 and the covariates (all site-days with both values).", 3.7)}
{fig("stl", eda_figs["stl"], f"STL decomposition (period 365 days) of PM2.5 at the most complete panel site, {eda['stl_site']} ({eda['stl']['region']}).", 3.2)}
{F("spearman")} shows that yesterday's PM2.5 is by far the strongest correlate of today's (ρ = {f2(sp["pm25_prev"])}). Among same-day covariates, CO (ρ = {f2(sp["co"])}) and NO₂ ({f2(sp["no2"])}) track PM2.5, consistent with shared combustion sources. Temperature is weakly positive ({f2(sp["temp"])}), the east–west wind component weakly negative ({f2(sp["u"])}), and ozone uncorrelated ({f2(sp["o3"])}). These are same-day correlations; the models only see the previous day's covariates, which carry less information. In {F("stl")}, the trend at this {eda["stl"]["region"]} site carries only {pct(stl["Trend"], 0)} of the variance, against {pct(stl["Residual"], 0)} for the residual and {pct(stl["Seasonal (period 365 d)"], 0)} for the seasonal part, which absorbs the recurring summer spikes including the June 2023 smoke. Most day-to-day variation is irregular, which limits how much any model built on calendar and seasonal structure can explain.
{fig("obs_pred", "eval_obs_vs_pred.png", f"Observed vs predicted PM2.5 for the champion on the test set (hexbin, log color scale). Axes stop at the 99.9th percentile; {n_hidden_under} of the {n_hidden} hidden site-days are under-predicted.", 3.0)}
{fig("perm", "eval_feature_importance.png", f"Permutation importance on the champion (increase in test RMSE when a feature is shuffled; 20,000 test rows, 5 repeats). The top bar shuffles all {len(drv['grouped_pm25_history']['features'])} PM2.5 history features together ({sum(f.startswith('pm25_lag') for f in drv['grouped_pm25_history']['features'])} lags and {sum(f.startswith('roll') for f in drv['grouped_pm25_history']['features'])} rolling statistics); the legend's “14” is a labelling error in the figure.", 3.7)}
{F("obs_pred")} shows that the champion's forecasts fit the dense cloud of ordinary days well, but for higher observed values the cloud falls increasingly below the diagonal: high days are under-predicted, as in the extreme-day results of Section 14. {F("perm")} shows that shuffling yesterday's PM2.5 raises RMSE by {f2(lag1_imp)} µg/m³, and shuffling all {len(drv["grouped_pm25_history"]["features"])} PM2.5 history features together raises it by {f2(perm_grp)}. Everything else is an order of magnitude smaller; latitude, the 7-day and 3-day maxima, ozone, day of year and humidity follow. The large error bar on latitude means its importance varies between repeats, likely because it partly stands in for a site's region.
""")

# ---------------------------------------------------------------- 17
tun = T("regression_tuning.csv")
grid_rows = []
for k in REG:
    t_ = tun[tun["model"] == k]
    if len(t_) == 1:
        continue                                   # baseline and linear have nothing to tune (named in the caption)
    keys = sorted({kk for c in t_["config"] for kk in json.loads(c)})
    vals = {kk: _sorted_vals({json.dumps(json.loads(c).get(kk)) for c in t_["config"]}) for kk in keys}
    grid = "; ".join(f"{kk} ∈ {{{', '.join(vv)}}}" for kk, vv in vals.items() if len(vv) > 1)  # fixed values: see Chosen
    b = t_.loc[t_["val_rmse"].idxmin()]
    chosen = {kk: vv for kk, vv in reg_models[k]["config"].items() if kk not in ("model", "tuned_n_estimators_cap")}
    grid_rows.append({"Model": NICE[k], "Configs": len(t_), "Grid searched": grid,
                      "Chosen (final fit)": ", ".join(f"{a}={b_}" for a, b_ in chosen.items()),
                      "Best val RMSE": b["val_rmse"], "Worst val RMSE": t_["val_rmse"].max()})
gt = pd.DataFrame(grid_rows)
ctun = T("clf_tuning.csv")
xgb_best_it = int(tun.loc[tun[tun["model"] == "xgb"]["val_rmse"].idxmin(), "best_iteration"])
ridge_t = tun[tun["model"] == "ridge"]

add(f"""## 17. Optimization Techniques Used, if Applicable

**Hyperparameter search.** Each regression model was tuned by grid search on the validation year, keeping the configuration with the lowest validation RMSE ({TB("grid")}).
{tab("grid", md_table(gt, floatfmt=".4f"), "Regression grids searched on validation (only the varied hyperparameters; the seasonal baseline and linear regression have one configuration each), the configuration chosen for the final fit (XGBoost's tree count is the early-stopping best iteration + 1), and the best and worst validation RMSE.")}
The grids made small differences. Across ridge's four α values, validation RMSE changed only in the fourth decimal ({f4(ridge_t["val_rmse"].max())} to {f4(ridge_t["val_rmse"].min())}): with {data["n_features"]} features and {n0(spl["train"]["rows"])} training rows, regularization has almost nothing to correct. For random forest, larger leaves (`min_samples_leaf` = 5) helped at every depth. For HistGB and XGBoost, the smaller learning rate won.

**Early stopping.** XGBoost trained up to {reg_models["xgb"]["config"]["tuned_n_estimators_cap"]:,} trees and stopped once validation error had not improved for a fixed number of rounds. The best configuration stopped at iteration {xgb_best_it}, and the final model was refit with {xgb_best_it + 1} trees. HistGB's built-in early stopping was turned off because it holds out a random subset of rows, which would mix dates and break the chronological design; its iteration count was tuned in the grid instead.

**Class imbalance.** Logistic regression and random forest used balanced class weights; XGBoost weighted positives by the train ratio of negatives to positives ({f1(cm["xgb"]["config"]["scale_pos_weight"])}). Each classifier was tuned on validation PR-AUC over at most four configurations ({len(ctun)} in total), and its threshold was set to maximize validation F1 and kept fixed for test.

**Subsetting.** Using {data["sites"]} of the {n0(cl["completeness"]["sites_eligible"])} eligible sites kept the largest grid (random forest) to {f1(rf_tune_min)} minutes. No feature selection or dimensionality reduction was applied.
""")

# ---------------------------------------------------------------- 18
add(f"""## 18. Constraints, Standards, and Limitations

- **Compute and time.** Everything ran on one desktop computer, hence the site subset, the 18-site panel for SARIMA and Prophet, and small grids (which, given how close the validation scores were, likely cost little).
- **AQI standard.** The Unhealthy label uses {C.UNHEALTHY} µg/m³, the lower boundary of "Unhealthy for Sensitive Groups" in EPA's 2024 AQI revision (U.S. EPA, 2024), which lowered the Good/Moderate boundary to 9.0 µg/m³ but left {C.UNHEALTHY} unchanged. We use daily means, so this is a 24-hour label, not EPA's NowCast.
- **Uneven coverage.** Monitors cluster in cities and a few states; rural areas, tribal lands and much of the interior West are thinly covered, and the ≥{pct(C.COMPLETENESS, 0)} completeness rule removes intermittent sites, which are more often rural. The results describe where monitors are, not the whole population or land area.
- **Associations, not causes.** All results are associations measured at monitor locations. They are not causal effects, and they do not measure the exposure of the population living around or between monitors.
- **County fallback.** {pct(mr["county"].min(), 0)}–{pct(mr["county"].max(), 0)} of site-days, by covariate, use another monitor in the same county, which can be far away in large western counties.
- **Wind and scope.** Wind direction is a daily mean of components, which only approximates transport on a day when the wind shifts. The study covers the contiguous United States only, one day ahead, 2021–2024.
- **No uncertainty estimates; one test period.** There are no confidence intervals or significance tests on model differences, so differences of a few hundredths of µg/m³ should not be read as real. One six-month test period is a single draw, and the validation-to-test drop for every model shows how much results move between periods.
- **Wildfire days not modeled separately.** They are kept in the data and dominate the largest errors; a different smoke season could rank the models differently.
- **Near-automatic significance and dependence.** With hundreds of thousands of rows, p < 0.05 says little; effect sizes (ε², permutation importance) are the meaningful numbers. Both the Kruskal–Wallis tests and the OLS p-values treat site-days as independent, but days at the same site are autocorrelated and sites share weather and smoke on the same day, so the effective sample size is far smaller and the p-values overstate certainty.
""")

# ---------------------------------------------------------------- 19
add(f"""## 19. Challenges and How They Were Addressed

- **Duplicate rows per site-day.** One site-day could appear under several instruments, durations, standards and event flags. We fixed a deduplication order (Section 13) and verified it by recomputing 20 random site-days from the raw zips; all 20 matched exactly.
- **Sparse covariates.** Gas and weather coverage was low at the site level, so we added the county fallback, then train-median imputation with missing flags. The ozone files have no one-hour duration; following the rule written in advance (most common duration), we used the 8-hour running average and logged the deviation.
- **Tooling fallbacks.** The plotly/kaleido image export timed out, so the maps are Matplotlib longitude/latitude scatters; Graphviz was not installed, so the block diagram is drawn in Matplotlib. Both were decided at setup, before any results existed.
- **STL decomposition.** With only four yearly cycles, the default robust STL left almost no residual variance at the series ends, so the final figure uses a non-robust fit with a simpler seasonal smoother.
- **Evaluation notebook and criterion 4.** The first run stopped on a coding error in the segments cell; later runs fixed it and added the strict criterion-4 count, with no change to any metric computation. "Statistically significant features driving elevated pollution" can be read several ways, so the rule was written into the notebook and the verdict checked under a stricter variant too.
- **SARIMA convergence.** {ts["convergence_warnings_chosen_fits"]} of {ts["sites_completed"]} chosen SARIMA fits raised a convergence warning; its predictions were finite and passed the one-step check, so it was kept.
- **A disclosed slip.** During setup, a smoke test of the evaluation helpers computed the seasonal baseline and persistence on the test split. Nothing was tuned on those numbers, and the reported baseline is the separately refit model; we record it because it touched the test set early.
- **Unexpected results.** The champion lost to ridge and to persistence on test RMSE. We ran no new experiments after seeing the test scores and explained the result from the saved predictions (Section 14).
""")

# ---------------------------------------------------------------- 20
add(f"""## 20. Ethics and Bias

- **Environmental justice and monitoring gaps.** Monitors are sparse in rural, tribal and many low-income areas, so a model trained on this network is least reliable where people already have the least information. Our completeness filter and subset can widen that gap. Any operational use should report where a forecast has nearby monitoring behind it.
- **Rare extremes.** The days that matter most for health are the rarest and the worst predicted. A model judged only on average error can look acceptable while missing smoke events, which is why we report extreme-day errors and recall separately.
- **Cost of false negatives.** A missed Unhealthy day means a sensitive person may not get a warning. The XGBoost classifier missed {n0(xgb_t["confusion"]["fn"])} of {n0(cbal["test"]["pos"])} Unhealthy test days at its chosen threshold; for a public alert, a lower threshold with more false alarms would likely be the better trade-off.
- **Not a replacement for official forecasts.** These course-project models, evaluated on one test period, should not replace AirNow or agency forecasts, which use emissions inventories, smoke models and expert review.
- **Misuse.** Aggregate "low average PM2.5" results could be cited to argue against monitoring or regulation in a region, even though health risk is concentrated in local extremes. The results are associations at monitor locations, not causal effects or population exposure, and should not be presented as either.
- **Privacy.** The data are public measurements from fixed government monitors and contain no personal information.
""")

# ---------------------------------------------------------------- 21
add("""## 21. Team Contributions

- **Itay Shemesh:** data acquisition, cleaning and the preprocessing pipeline.
- **Quinn McCarthy:** system design, data storage and integration (covariate joins, processed data store) and pipeline architecture.
- **Both members:** modeling, analysis, the report and the slides.

**AI-Use Disclosure.** Claude Code assisted with the pipeline code, the slides and the drafting of this report in Markdown, and was used to check that the report's descriptions match the saved code and outputs. The air-quality cleaning, model fitting, metric calculations, and plots were produced by running the project's Python pipeline, not generated by the AI tool. Team members remain responsible for verifying the report and submitted results.
""")

# ---------------------------------------------------------------- 22
add(f"""## 22. Conclusion and Future Work

**How does PM2.5 vary across seasons and locations?** The differences are clear but modest compared with day-to-day variation. Median PM2.5 is highest in the {hi_reg} and lowest in the {lo_reg}. The highest site means and the most frequent unhealthy days are in California's San Joaquin Valley and in western areas exposed to wildfire smoke. Summer is the highest season in {n_summer_top} of the 9 regions; the Northwest's median is highest in fall and winter, and the West's winter and fall days spread highest. Both Kruskal–Wallis tests are significant, but season and region explain only about {pct(kw["season"]["epsilon2"], 1)} and {pct(kw["region"]["epsilon2"], 1)} of the rank variance.

**Which factors are associated with high PM2.5?** For next-day prediction, the dominant factor is recent PM2.5 itself, especially yesterday's value and the recent 3- and 7-day maxima. Location (latitude), time of year, and the previous day's ozone, humidity, NO₂, temperature and wind also contribute, each with a small association that survives the scorecard rule; the p-values are optimistic because daily values are correlated, and only {WORD.get(len(c4_robust), len(c4_robust))} of these factors have permutation importance clearly above its noise. Their contribution to accuracy is an order of magnitude smaller, and {c4_neg} of the {len(c4_feats)} go with lower, not higher, PM2.5. On the same day, CO and NO₂ track PM2.5 most closely, consistent with shared combustion sources. We measured association with next-day PM2.5 levels, not with Unhealthy days specifically; the classifiers' inputs were not analysed separately.

**How accurately can PM2.5 be forecast?** One day ahead, at a site, the champion ({D["champion_name"]}) reaches a test RMSE of {D["champion_test_rmse"]} µg/m³, MAE {D["champion_test_mae"]} and R² {D["champion_test_r2"]}. That is an RMSE reduction of {pct(sc[2]["value"])} relative to the seasonal baseline ({D["baseline_test_rmse"]}). It misses the proposal's R² and relative-MAE targets. Ridge regression had the best test RMSE, and simple persistence was hard to beat. The models are useful on typical days and weak at the onset of episodes. The best classifiers rank risky days better than persistence (PR-AUC {f2(xgb_t["pr_auc"])} vs {f2(pers_t["pr_auc"])}), but at the chosen thresholds persistence has a slightly higher F1 ({f2(pers_t["f1"])} vs {f2(xgb_t["f1"])}).

**Future work.**

- Add inputs that see episodes coming: smoke-plume or fire-detection data (for example NOAA HMS), and weather *forecasts* for day *t* rather than observations from day *t−1*.
- Model the tails directly. Quantile or distributional regression would give a probability of exceeding {C.UNHEALTHY} µg/m³ rather than a mean, and a model can be blended with persistence for the largest values.
- Use neighboring sites' t−1 values as spatial features, since smoke and pollution episodes move between nearby monitors.
- Evaluate over several rolling test periods with confidence intervals, so that model rankings do not hinge on a few days.
""")

# ---------------------------------------------------------------- 23
refs = f"""## 23. References

::: refs
Breiman, L. (2001). Random forests. *Machine Learning, 45*(1), 5–32. https://doi.org/10.1023/A:1010933404324

Chen, T., & Guestrin, C. (2016). XGBoost: A scalable tree boosting system. In *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining* (pp. 785–794). https://doi.org/10.1145/2939672.2939785

Cleveland, R. B., Cleveland, W. S., McRae, J. E., & Terpenning, I. (1990). STL: A seasonal-trend decomposition procedure based on loess. *Journal of Official Statistics, 6*(1), 3–73.

Harris, C. R., Millman, K. J., van der Walt, S. J., et al. (2020). Array programming with NumPy. *Nature, 585*, 357–362. https://doi.org/10.1038/s41586-020-2649-2

Hunter, J. D. (2007). Matplotlib: A 2D graphics environment. *Computing in Science & Engineering, 9*(3), 90–95. https://doi.org/10.1109/MCSE.2007.55

Karl, T. R., & Koss, W. J. (1984). *Regional and national monthly, seasonal, and annual temperature weighted by area, 1895–1983* (Historical Climatology Series 4-3). National Climatic Data Center, NOAA.

Kruskal, W. H., & Wallis, W. A. (1952). Use of ranks in one-criterion variance analysis. *Journal of the American Statistical Association, 47*(260), 583–621. https://doi.org/10.1080/01621459.1952.10483441

MacFarlane, J. (2024). *Pandoc: A universal document converter* [Computer software]. https://pandoc.org

McKinney, W. (2010). Data structures for statistical computing in Python. In *Proceedings of the 9th Python in Science Conference* (pp. 56–61). https://doi.org/10.25080/Majora-92bf1922-00a

Pedregosa, F., Varoquaux, G., Gramfort, A., et al. (2011). Scikit-learn: Machine learning in Python. *Journal of Machine Learning Research, 12*, 2825–2830.

Seabold, S., & Perktold, J. (2010). Statsmodels: Econometric and statistical modeling with Python. In *Proceedings of the 9th Python in Science Conference* (pp. 92–96). https://doi.org/10.25080/Majora-92bf1922-011

Taylor, S. J., & Letham, B. (2018). Forecasting at scale. *The American Statistician, 72*(1), 37–45. https://doi.org/10.1080/00031305.2017.1380080

U.S. Environmental Protection Agency. (n.d.). *Pre-generated data files: Daily summary data* [Data set]. AirData. Retrieved December 16, 2026, from https://aqs.epa.gov/aqsweb/airdata/download_files.html

U.S. Environmental Protection Agency. (2024). *Technical assistance document for the reporting of daily air quality – the Air Quality Index (AQI)* (EPA-454/B-24-002). Office of Air Quality Planning and Standards.

Virtanen, P., Gommers, R., Oliphant, T. E., et al. (2020). SciPy 1.0: Fundamental algorithms for scientific computing in Python. *Nature Methods, 17*, 261–272. https://doi.org/10.1038/s41592-019-0686-2

White, H. (1980). A heteroskedasticity-consistent covariance matrix estimator and a direct test for heteroskedasticity. *Econometrica, 48*(4), 817–838. https://doi.org/10.2307/1912934
:::
"""
add(refs)

doc = resolve("\n".join(S))
write_text(MD, doc)
print(f"wrote {MD} ({len(doc.splitlines())} lines, {len(FIG_CAP)} figures, {len(TAB_CAP)} tables)")

if "--pdf" in sys.argv:
    from src.pdfbuild import build_pdf
    print(build_pdf(MD, REPORT / "Final_Report_Aggregation_Air.pdf", css=REPORT / "style.css",
                    resource_dirs=[FIGS_OUT], lane="D"))
