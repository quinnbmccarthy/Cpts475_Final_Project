"""Validation gates 0-11 (spec §0.0). CLI: python -m src.checks <gate> [args]

Each gate prints PASS/FAIL per check, appends a JSON record to
<OUT>/logs/lane_<AA_LANE>.gates.jsonl, and raises GateFailed if any check failed.
Thresholds here are frozen at commit `fan-out-1`: checks may be added, never weakened [E20].
"""
from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path

from src import config as C
from src.io import append_line, write_json


class GateFailed(AssertionError):
    pass


class Gate:
    """Collects checks for one gate, then reports."""

    def __init__(self, name: str):
        self.name = name
        self.rows: list[tuple[str, bool, str]] = []

    def check(self, label: str, ok, detail="") -> bool:
        ok = bool(ok)
        self.rows.append((label, ok, str(detail)))
        return ok

    def note(self, label: str, detail=""):
        """A finding that is logged but is not a failure."""
        self.rows.append((label, None, str(detail)))

    def done(self):
        fails = [r for r in self.rows if r[1] is False]
        for label, ok, detail in self.rows:
            tag = "NOTE" if ok is None else ("PASS" if ok else "FAIL")
            print(f"[{self.name}] {tag}  {label}" + (f"  ({detail})" if detail else ""))
        verdict = "FAIL" if fails else "PASS"
        print(f"[{self.name}] ==> {verdict}")
        rec = {"gate": self.name, "verdict": verdict, "time": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
               "lane": C.LANE, "mode": C.RUN_MODE,
               "checks": [{"check": l, "ok": o, "detail": d} for l, o, d in self.rows]}
        try:
            append_line(C.LOGS / f"lane_{C.LANE}.gates.jsonl", json.dumps(rec, default=str))
        except Exception as e:  # logging must never mask the verdict
            print(f"(could not write gate log: {e})")
        if fails:
            raise GateFailed(f"{self.name} failed: " + "; ".join(f"{l} ({d})" for l, _, d in fails))
        return rec


# =========================================================================== Gate 0
def gate0(notebook: str = ""):
    """Preflight, first cell of every notebook [C1]."""
    from threadpoolctl import threadpool_info
    g = Gate(f"Gate 0 {notebook}".strip())
    cores = int(os.environ.get("AA_CORES", "0"))
    g.check("OUT is absolute", C.OUT.is_absolute(), C.OUT)
    if C.RUN_MODE == "rerun":
        outputs = (C.ROOT / "outputs").resolve()
        g.check("rerun OUT not under ROOT/outputs", outputs not in [C.OUT, *C.OUT.parents], C.OUT)
    g.check("AA_CORES set", cores >= 1, cores)
    for v in C.THREAD_VARS:
        g.check(f"{v} == AA_CORES", os.environ.get(v) == str(cores), os.environ.get(v))
    pools = threadpool_info()
    big = [(p.get("internal_api"), p.get("num_threads")) for p in pools if p.get("num_threads", 0) > cores]
    g.check("no threadpool larger than AA_CORES", not big, big or [(p.get("internal_api"), p.get("num_threads")) for p in pools])
    venv = (C.ROOT / ".venv").resolve()
    g.check("sys.executable inside .venv", venv in Path(sys.executable).resolve().parents, sys.executable)
    C.ensure_dirs()
    return g.done()


# =========================================================================== Gate 1
GATE1_IMPORTS = ["pandas", "numpy", "pyarrow", "matplotlib", "seaborn", "plotly", "kaleido", "sklearn",
                 "xgboost", "statsmodels", "prophet", "pptx", "nbconvert", "ipykernel", "tabulate",
                 "graphviz", "requests", "pypdf", "fitz", "pypandoc", "threadpoolctl", "joblib"]

KALEIDO_SNIPPET = r"""
import sys, plotly.graph_objects as go
fig = go.Figure(go.Scattergeo(lon=[-120, -80], lat=[45, 35], mode="markers"))
fig.update_layout(geo=dict(scope="usa"))
fig.write_image(sys.argv[1], scale=2)
"""


def gate1():
    """Environment: imports, prophet toy fit, kaleido, dot, PDF route, pymupdf render. Writes routes.json."""
    import importlib
    g = Gate("Gate 1")
    work = C.ROOT / "outputs" / "logs" / "gate1"
    work.mkdir(parents=True, exist_ok=True)
    versions = {}
    for m in GATE1_IMPORTS:
        try:
            mod = importlib.import_module(m)
            versions[m] = getattr(mod, "__version__", getattr(mod, "VersionBind", "?"))
            g.check(f"import {m}", True, versions[m])
        except Exception as e:
            g.check(f"import {m}", False, repr(e)[:200])

    # prophet toy fit (30 rows)
    try:
        import logging
        import pandas as pd
        import numpy as np
        logging.getLogger("prophet").setLevel(logging.WARNING)
        logging.getLogger("cmdstanpy").setLevel(logging.WARNING)
        from prophet import Prophet
        df = pd.DataFrame({"ds": pd.date_range("2024-01-01", periods=30, freq="D"),
                           "y": np.sin(np.arange(30) / 3) + 5})
        m = Prophet(weekly_seasonality=True, yearly_seasonality=False, daily_seasonality=False)
        m.fit(df)
        fc = m.predict(df[["ds"]])
        g.check("prophet fits 30-row toy series", np.isfinite(fc["yhat"]).all(), f"yhat[0]={fc['yhat'].iloc[0]:.3f}")
    except Exception as e:
        g.check("prophet fits 30-row toy series", False, repr(e)[:300])

    # kaleido (60 s cap, subprocess so a hang can be killed)
    kpng = work / "kaleido_test.png"
    if kpng.exists():
        kpng.unlink()
    map_route = "matplotlib"
    try:
        t = time.time()
        r = subprocess.run([sys.executable, "-c", KALEIDO_SNIPPET, str(kpng)], capture_output=True, text=True, timeout=60)
        ok = r.returncode == 0 and kpng.exists() and kpng.stat().st_size > 0
        map_route = "plotly" if ok else "matplotlib"
        g.note("kaleido test", f"{'PNG written' if ok else 'failed: ' + r.stderr[-200:]} in {time.time() - t:.1f}s -> map route {map_route}")
    except subprocess.TimeoutExpired:
        g.note("kaleido test", "timed out after 60 s -> map route matplotlib")

    # graphviz dot
    try:
        r = subprocess.run(["dot", "-V"], capture_output=True, text=True, timeout=20)
        dot_ok = r.returncode == 0
        dot_msg = (r.stderr or r.stdout).strip()
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        dot_ok, dot_msg = False, repr(e)[:120]
    diagram_route = "graphviz" if dot_ok else "matplotlib"
    g.note("dot -V checked", f"{dot_msg} -> block diagram route {diagram_route}")

    # PDF route 2 on a test markdown (µg/m³, R², one PNG, one 6-column table)
    pdf_route, browser = None, None
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from src.io import save_fig
        from src.pdfbuild import build_pdf
        fig, ax = plt.subplots(figsize=(4, 3))
        ax.plot([1, 2, 3], [3, 1, 2], label="test")
        ax.set_xlabel("Day")
        ax.set_ylabel("PM2.5 (µg/m³)")
        ax.legend()
        save_fig(fig, work / "test_fig.png")
        md = work / "test.md"
        md.write_text("# Route test\n\nPM2.5 in µg/m³ with R² = 0.91.\n\n![Figure 1. Test](test_fig.png)\n\n"
                      "| a | b | c | d | e | f |\n|---|---|---|---|---|---|\n| 1 | 2 | 3 | 4 | 5 | 6 |\n",
                      encoding="utf-8")
        start = time.time()
        pdf, browser = build_pdf(md, work / "test.pdf", lane="gate1")
        ok = pdf.exists() and pdf.stat().st_size > 0 and pdf.stat().st_mtime >= start - 1
        pdf_route = "route2" if ok else None
        g.check("PDF route 2 converts test markdown (fresh, >0 bytes)", ok, f"{browser}, {pdf.stat().st_size} bytes")
        import fitz
        d = fitz.open(pdf)
        pix = d[0].get_pixmap(dpi=80)
        pix.save(work / "test_p1.png")
        txt = d[0].get_text()
        g.check("pymupdf renders page 1", (work / "test_p1.png").stat().st_size > 0, f"{pix.width}x{pix.height}")
        g.check("PDF text keeps µg/m³ and R²", "µg/m³" in txt and "R²" in txt, txt[:80].replace("\n", " "))
    except Exception as e:
        g.check("PDF route 2 converts test markdown", False, repr(e)[:300])

    routes = {"python": sys.version.split()[0], "pdf_route": pdf_route, "pdf_browser": browser,
              "diagram_route": diagram_route, "map_route": map_route, "dot": dot_msg,
              "versions": {k: str(v) for k, v in versions.items()},
              "cpu_count": os.cpu_count(), "recorded": dt.datetime.now().astimezone().isoformat(timespec="seconds")}
    write_json(C.ROUTES_FILE, routes)
    g.note("routes.json written", {k: routes[k] for k in ("pdf_route", "pdf_browser", "diagram_route", "map_route")})
    return g.done()


# =========================================================================== Gate 1b
def gate1b():
    """All 32 zips present and valid (spec §4)."""
    import pandas as pd
    g = Gate("Gate 1b")
    g.check("no .part files remain", not list(C.RAW.glob("*.part")), [p.name for p in C.RAW.glob("*.part")])
    for name in C.ZIP_NAMES:
        p = C.RAW / name
        if not g.check(f"{name} exists and >0 bytes", p.exists() and p.stat().st_size > 0):
            continue
        year = int(name.rsplit("_", 1)[1][:4])
        prefix = name[len("daily_"):-len(f"_{year}.zip")]
        try:
            with zipfile.ZipFile(p) as z:
                g.check(f"{name} testzip", z.testzip() is None)
                csvs = [n for n in z.namelist() if n.lower().endswith(".csv")]
                g.check(f"{name} has exactly one CSV", len(csvs) == 1 and len(z.namelist()) == 1, z.namelist())
                with z.open(csvs[0]) as f:
                    df = pd.read_csv(f, usecols=["Parameter Code", "Date Local"], dtype=str)
        except Exception as e:
            g.check(f"{name} readable", False, repr(e)[:200])
            continue
        with zipfile.ZipFile(p) as z, z.open(csvs[0]) as f:
            header = pd.read_csv(f, nrows=0).columns.tolist()
        missing = [c for c in C.REQUIRED_COLUMNS if c not in header]
        g.check(f"{name} header has required columns", not missing, missing)
        dmin, dmax = df["Date Local"].min(), df["Date Local"].max()
        g.check(f"{name} dates within {year}", dmin >= f"{year}-01-01" and dmax <= f"{year}-12-31", f"{dmin}..{dmax}")
        codes = set(df["Parameter Code"].unique())
        expected = set(C.FILE_PARAMS[prefix])
        if prefix == "WIND" and not expected <= codes:
            g.note(f"{name} wind fallback codes", f"found {sorted(codes)}")
            expected = set(C.WIND_FALLBACK)
        g.check(f"{name} contains expected parameter code(s)", expected <= codes, f"expected {sorted(expected)}, found {sorted(codes)[:8]}")
    return g.done()


# =========================================================================== Gate 2
_RAW_CACHE: dict = {}


def _raw_year(year: int):
    """The raw 88101 CSV for one year, every column as text ("None" kept as a string)."""
    import pandas as pd
    if year not in _RAW_CACHE:
        with zipfile.ZipFile(C.RAW / f"daily_88101_{year}.zip") as z, z.open(f"daily_88101_{year}.csv") as f:
            df = pd.read_csv(f, dtype=str, keep_default_na=False)
        df["_sid"] = df["State Code"].str.zfill(2) + df["County Code"].str.zfill(3) + df["Site Num"].str.zfill(4)
        _RAW_CACHE[year] = df
    return _RAW_CACHE[year]


def _recompute_pm25_from_raw(site_id: str, date: str) -> float:
    """Independent re-implementation of Step 2 for one site-day, straight from the raw zip [D22].
    Deliberately written row-by-row in plain Python, not with the notebook's helpers."""
    raw = _raw_year(int(date[:4]))
    df = raw[(raw["_sid"] == site_id) & (raw["Date Local"] == date) & (raw["Parameter Code"].str.strip() == "88101")]
    prio_ev = {"Included": 0, "None": 1, "Excluded": 2}
    prio_dur = {"24 HOUR": 0, "24-HR BLK AVG": 1, "1 HOUR": 2}
    samples = {}  # (POC, duration) -> list of rows
    for r in df.to_dict("records"):
        samples.setdefault((r["POC"], r["Sample Duration"].strip()), []).append(r)
    values = {}  # (POC, duration) -> value after (a), (b)
    for key, rows in samples.items():
        best_ev = min(prio_ev[r["Event Type"].strip() or "None"] for r in rows)                   # (a)
        rows = [r for r in rows if prio_ev[r["Event Type"].strip() or "None"] == best_ev]
        rows.sort(key=lambda r: (r["Pollutant Standard"] == "", r["Pollutant Standard"]))          # (b)
        r = rows[0]
        if key[1] == "1 HOUR" and float(r["Observation Count"]) < C.MIN_OBS_1HOUR:                 # (c) partial day
            continue
        values[key] = float(r["Arithmetic Mean"])
    if not values:
        return float("nan")
    best_dur = min(prio_dur[k[1]] for k in values)                                                  # (c)
    v = [val for k, val in values.items() if prio_dur[k[1]] == best_dur]
    x = sum(v) / len(v)                                                                             # (d)
    return 0.0 if C.CLAMP_LOW <= x < 0 else x


def gate2(n_recompute: int = 20):
    import numpy as np
    import pandas as pd
    from src.io import read_json
    g = Gate("Gate 2")
    df = pd.read_parquet(C.PROCESSED / "cleaned.parquet")
    funnel = pd.read_csv(C.TABLES / "cleaning_funnel.csv")
    meta = read_json(C.METRICS / "metrics_data.json")
    n = len(df)
    g.check("(site, date) unique", not df.duplicated(["site_id", "date"]).any())
    eligible_rows_all = meta["subset"].get("rule", "").startswith("all eligible rows < 300k")
    lo = C.ROWS_FLOOR if eligible_rows_all else C.ROWS_MIN
    g.check(f"{lo:,} <= rows <= {C.ROWS_MAX:,}", lo <= n <= C.ROWS_MAX, f"{n:,}")
    share = df["date"].dt.year.value_counts(normalize=True)
    g.check("all 4 years present, each >= 20% of rows",
            set(share.index) == set(C.YEARS) and share.min() >= 0.20, share.round(3).to_dict())
    elig = meta["subset"]["eligible_per_region"]
    have = df.groupby("region")["site_id"].nunique().to_dict()
    bad = {r: (have.get(r, 0), min(5, e)) for r, e in elig.items() if have.get(r, 0) < min(5, e)}
    g.check("every region has min(5, eligible) sites", not bad, bad or have)
    empty = [r for r in C.REGIONS if have.get(r, 0) == 0]
    if empty:
        g.note("regions with 0 sites (failure condition 3)", empty)
    g.check("PM2.5 has no NaN and lies in [0, 1000]",
            df["pm25"].notna().all() and df["pm25"].between(0, C.MAX_PM25).all(),
            f"min {df['pm25'].min():.3f}, max {df['pm25'].max():.3f}")
    comp = df.groupby("site_id")["date"].nunique() / C.DAYS_TOTAL
    g.check("every site >= 85% complete", (comp >= C.COMPLETENESS).all(), f"min {comp.min():.3f}")
    g.check("no non-contiguous states", not df["state"].isin(C.NON_CONTIGUOUS).any())
    g.check("funnel rows never increase", (funnel["rows"].diff().dropna() <= 0).all(), funnel["rows"].tolist())
    rates = [v for c in meta["match_rates"].values() for v in c.values()]
    g.check("every match rate in [0, 1]", all(0 <= r <= 1 for r in rates), f"{len(rates)} rates")
    rng = np.random.default_rng(C.SEED)
    idx = rng.choice(n, size=n_recompute, replace=False)
    diffs = []
    for i in idx:
        row = df.iloc[int(i)]
        x = _recompute_pm25_from_raw(row["site_id"], row["date"].strftime("%Y-%m-%d"))
        diffs.append(abs(x - row["pm25"]))
    g.check(f"recompute {n_recompute} random rows from raw zip (atol 1e-9)",
            all(np.isfinite(d) and d <= 1e-9 for d in diffs), f"max abs diff {max(diffs):.2e}")
    return g.done()


# =========================================================================== Gate 4
def gate4(n_recompute: int = 200):
    import numpy as np
    import pandas as pd
    from src import features as F
    from src.io import read_json
    g = Gate("Gate 4")
    df = pd.read_parquet(C.PROCESSED / "features.parquet")
    meta = read_json(C.METRICS / "metrics_features.json")
    feats = meta["features"]
    flags = [f for f in feats if f.endswith("_missing")]
    expected = F.BASE_FEATURES + flags
    g.check("feature list is exactly BASE_FEATURES + missing flags", feats == expected and all(f[:-8] in F.BASE_FEATURES for f in flags),
            f"{len(feats)} features")
    g.check("no feature name contains 'aqi'", not [f for f in feats if "aqi" in f.lower()])
    g.check("same-day PM2.5 is not a feature", "pm25" not in feats and not [f for f in feats if f.startswith("pm25") and "lag" not in f])
    g.check("features.parquet has exactly these feature columns",
            [c for c in df.columns if c not in F.ID_COLS + ["split"]] == feats)

    # Recompute test (before imputation) by calendar date, straight from cleaned.parquet
    cl = pd.read_parquet(C.PROCESSED / "cleaned.parquet", columns=["site_id", "date", "pm25"])
    lookup = cl.set_index(["site_id", "date"])["pm25"]
    rng = np.random.default_rng(C.SEED)
    idx = rng.choice(len(df), size=n_recompute, replace=False)
    bad = []
    pre = {f: F.pre_imputation(df, f) for f in ("pm25_lag1", "pm25_lag7", "roll7_mean")}
    for i in idx:
        sid, d = df.at[i, "site_id"], df.at[i, "date"]
        past = [lookup.get((sid, d - pd.Timedelta(days=k)), np.nan) for k in range(1, 8)]
        vals = [v for v in past if pd.notna(v)]
        exp = {"pm25_lag1": past[0], "pm25_lag7": past[6], "roll7_mean": (np.mean(vals) if len(vals) >= 4 else np.nan)}
        for f, e in exp.items():
            got = pre[f].iat[i]
            if not ((pd.isna(e) and pd.isna(got)) or (pd.notna(e) and pd.notna(got) and abs(e - got) <= 1e-9)):
                bad.append((sid, str(d.date()), f, e, got))
    g.check(f"recompute pm25_lag1/lag7/roll7_mean on {n_recompute} rows (tol 1e-9, NaN==NaN)", not bad, bad[:3])

    # Future-perturbation test [D6]
    cl_full = pd.read_parquet(C.PROCESSED / "cleaned.parquet")
    sites = sorted(cl_full["site_id"].unique())
    pick = list(rng.choice(sites, size=5, replace=False))
    test_days = pd.date_range(C.TEST_START, C.TEST_END, freq="D")
    cutoff = test_days[int(rng.integers(0, len(test_days) - 1))]
    sub = cl_full[cl_full["site_id"].isin(pick)].copy()
    base = F.build_features(sub)
    pert = sub.copy()
    pert.loc[pert["date"] >= cutoff, "pm25"] += 1000.0  # no outlier filtering on rebuild
    rebuilt = F.build_features(pert)
    m = base["date"] <= cutoff
    a, b = base.loc[m, F.BASE_FEATURES].reset_index(drop=True), rebuilt.loc[m, F.BASE_FEATURES].reset_index(drop=True)
    same = ((a == b) | (a.isna() & b.isna())).all()
    g.check(f"future perturbation (+1000 from {cutoff.date()} at 5 sites) leaves features <= cutoff unchanged",
            same.all(), list(same[~same].index))
    later = base["date"] > cutoff
    g.check("perturbation does reach features after the cutoff (test is live)",
            (base.loc[later, F.LAG_FEATURES].fillna(-1).values != rebuilt.loc[later, F.LAG_FEATURES].fillna(-1).values).any())

    # Imputation medians from train only
    tr = df["split"] == "train"
    wrong = {}
    for f, med in meta["imputation_medians"].items():
        recomputed = float(F.pre_imputation(df, f)[tr].median())
        if not np.isclose(recomputed, med, rtol=0, atol=1e-12):
            wrong[f] = (med, recomputed)
    g.check("imputation medians equal train-only medians", not wrong, wrong)

    # Splits
    s = df["split"]
    mx = df.groupby("split")["date"].agg(["min", "max"])
    g.check("splits ordered and disjoint",
            mx.loc["train", "max"] < mx.loc["val", "min"] and mx.loc["val", "max"] < mx.loc["test", "min"]
            and mx.loc["train", "max"] <= pd.Timestamp(C.TRAIN_END) and mx.loc["test", "min"] >= pd.Timestamp(C.TEST_START),
            mx.astype(str).to_dict())
    counts = s.value_counts()
    g.check("split counts add up to total", int(counts.sum()) == len(df) and set(counts.index) == {"train", "val", "test"}, counts.to_dict())
    g.check(">= 250k modeling rows", len(df) >= C.ROWS_FLOOR, f"{len(df):,}")
    X = df[feats].to_numpy(dtype=float)
    g.check("no NaN or inf in any feature", np.isfinite(X).all())

    # Panel
    p = C.TABLES / "panel_sites.csv"
    ok = p.exists()
    if ok:
        panel = pd.read_csv(p, dtype={"site_id": str})
        per = panel.groupby("region").size()
        avail = df.groupby("region")["site_id"].nunique()
        ok = per.max() <= 2 and all(per.get(r, 0) == min(2, avail.get(r, 0)) for r in avail.index)
    g.check("panel_sites.csv exists with up to 2 sites per region", ok, per.to_dict() if p.exists() else "missing")
    return g.done()


# =========================================================================== helpers for lane gates
def png_dpi(path) -> float:
    from PIL import Image
    with Image.open(path) as im:
        d = im.info.get("dpi", (0, 0))
    return float(min(d)) if d else 0.0


def _flags_ok(g, lane, models, meta_models):
    from src.io import read_json
    for m in models:
        p = C.FLAGS / f"test_{lane}_{m}.json"
        if not g.check(f"flag test_{lane}_{m}.json exists", p.exists()):
            continue
        f = read_json(p)
        g.check(f"flag {m} hash matches final config", f["config_hash"] == meta_models[m].get("config_hash"),
                f"{f['config_hash']} vs {meta_models[m].get('config_hash')}")
        if f.get("reexec_count", 0):
            g.note(f"flag {m} re-scored after a crash", f"reexec_count={f['reexec_count']}")


# =========================================================================== Gate 3 (Lane C, EDA)
EDA_FIGURES = ["eda_national_daily.png", "eda_season_region.png", "eda_map_mean.png", "eda_map_unhealthy_share.png",
               "eda_spearman.png", "eda_stl.png", "eda_dow.png"]


def gate3():
    import math
    from src.io import read_json
    g = Gate("Gate 3")
    for f in EDA_FIGURES:
        p = C.FIGURES / f
        g.check(f"{f} exists at >=150 dpi", p.exists() and png_dpi(p) >= 149.5, f"{png_dpi(p):.0f} dpi" if p.exists() else "missing")
    m = read_json(C.METRICS / "metrics_eda.json")
    g.check("_meta.cores recorded", isinstance(m.get("_meta", {}).get("cores"), int))
    figs = m.get("figures", {})
    g.check("every plotted array is finite", all(figs.get(f, {}).get("finite") is True for f in EDA_FIGURES),
            {f: figs.get(f, {}).get("finite") for f in EDA_FIGURES})
    kw = m.get("kruskal", {})
    vals = [kw.get(k, {}).get(v) for k in ("season", "region") for v in ("H", "p", "epsilon2")]
    g.check("Kruskal-Wallis H, p, epsilon2 finite (season, region)",
            all(isinstance(v, (int, float)) and math.isfinite(v) for v in vals), vals)
    ns = m.get("national_series", {})
    g.check("national series runs 2021-01-01 to 2024-12-31", ns.get("start") == C.DATA_START and ns.get("end") == C.DATA_END, ns)
    if ns.get("max_gap_days", 0) > 3:
        g.note("national series has a gap > 3 days (finding, not failure)", ns.get("max_gap_days"))
    return g.done()


# =========================================================================== Gate 5 (Lane A)
def gate5():
    import numpy as np
    import pandas as pd
    from src.io import read_json
    from src.metrics import regression_metrics
    from src.models import REG_MODELS, load_features
    g = Gate("Gate 5")
    df, _ = load_features()
    test = df[df["split"] == "test"]
    pr = pd.read_parquet(C.TABLES / "preds_regression.parquet")
    meta = read_json(C.METRICS / "metrics_regression.json")
    g.check("_meta.cores recorded", isinstance(meta.get("_meta", {}).get("cores"), int))
    g.check("one prediction row per test row, same order",
            len(pr) == len(test) and (pr["site_id"].values == test["site_id"].values).all()
            and (pd.to_datetime(pr["date"]).values == test["date"].values).all(), f"{len(pr)} vs {len(test)}")
    g.check("y equals test pm25", np.allclose(pr["y"].values, test["pm25"].values, rtol=0, atol=1e-12))
    for m in REG_MODELS:
        g.check(f"{m}: finite prediction for every test row", m in pr and np.isfinite(pr[m].to_numpy(float)).all())
    rec = regression_metrics(pr["y"], pr["baseline"])["rmse"]
    rep = meta["models"]["baseline"]["test"]["rmse"]
    g.check("baseline RMSE recomputed from saved predictions matches", abs(rec - rep) <= 1e-9 * max(1, rep), f"{rec:.9f} vs {rep:.9f}")
    for m in REG_MODELS:
        rec = regression_metrics(pr["y"], pr[m])
        rep = meta["models"][m]["test"]
        g.check(f"{m}: reported test rmse/mae/r2 match predictions",
                all(abs(rec[k] - rep[k]) <= 1e-9 * max(1, abs(rep[k])) for k in ("rmse", "mae", "r2")))
    _flags_ok(g, "A", REG_MODELS, meta["models"])
    ft = pd.read_csv(C.TABLES / "regression_fit_times.csv")
    g.check("fit times recorded in training order",
            ft.sort_values("order")["model"].tolist() == REG_MODELS and ft["final_fit_seconds"].notna().all(),
            ft["model"].tolist())
    tun = pd.read_csv(C.TABLES / "regression_tuning.csv")
    g.check("tuning log covers every model", set(REG_MODELS) - {"baseline", "linear"} <= set(tun["model"]), sorted(set(tun["model"])))
    for m in REG_MODELS[1:]:
        r2 = meta["models"][m]["test"]["r2"]
        g.check(f"{m}: test R² >= 0 (pooled)", r2 >= 0, f"{r2:.4f}")
    best = min(REG_MODELS, key=lambda m: meta["models"][m]["val"]["rmse"])
    g.check("champion_candidate is the lowest validation RMSE", meta.get("champion_candidate") == best, f"{meta.get('champion_candidate')} vs {best}")
    return g.done()


# =========================================================================== Gate 6 (Lane B)
def gate6():
    import numpy as np
    import pandas as pd
    from src.io import read_json
    from src.models import load_features, load_panel
    g = Gate("Gate 6")
    pr = pd.read_parquet(C.TABLES / "preds_ts.parquet")
    pr["site_id"] = pr["site_id"].astype(str)
    meta = read_json(C.METRICS / "metrics_ts.json")
    excl = pd.read_csv(C.TABLES / "ts_excluded_sites.csv", dtype={"site_id": str})
    panel = load_panel()
    df, _ = load_features()
    obs = df[(df["split"] == "test") & df["site_id"].isin(panel["site_id"])][["site_id", "date"]]
    keep = sorted(set(panel["site_id"]) - set(excl["site_id"]))
    exp = obs[obs["site_id"].isin(keep)]
    got = pr.merge(exp, on=["site_id", "date"], how="right")
    g.check("_meta.cores recorded", isinstance(meta.get("_meta", {}).get("cores"), int))
    g.check("every non-excluded site has both predictions for every observed test date",
            got[["sarima", "prophet"]].notna().all().all() and len(pr) == len(exp), f"{len(pr)} rows vs {len(exp)} expected")
    g.check(">= 15 panel sites remain", len(keep) >= 15, f"{len(keep)} of {len(panel)}")
    g.check("every prediction finite", np.isfinite(pr[["sarima", "prophet"]].to_numpy(float)).all())
    osc = meta.get("one_step_check", {})
    d1, d2 = osc.get("max_abs_diff_sarima"), osc.get("max_abs_diff_prophet")
    g.check("one-step check: 5 dates, later values NaN, prediction unchanged (tol 1e-6)",
            len(osc.get("dates", [])) == 5 and d1 is not None and d2 is not None and d1 <= 1e-6 and d2 <= 1e-6,
            f"sarima {d1}, prophet {d2}")
    for m in ("sarima", "prophet"):
        g.check(f"{m}: test metrics reported", "rmse" in meta["models"][m]["test"])
    return g.done()


# =========================================================================== Gate 7 (Lane C, classification)
def gate7():
    import numpy as np
    import pandas as pd
    from src.io import read_json
    from src.metrics import best_f1_threshold
    from src.models import CLF_MODELS, load_features
    g = Gate("Gate 7")
    meta = read_json(C.METRICS / "metrics_clf.json")
    pr = pd.read_parquet(C.TABLES / "clf_preds.parquet")
    df, _ = load_features()
    g.check("_meta.cores recorded", isinstance(meta.get("_meta", {}).get("cores"), int))
    for s in ("train", "val", "test"):
        pos = int((df.loc[df["split"] == s, "pm25"] >= C.UNHEALTHY).sum())
        g.check(f"{s} has >= 1 positive", pos >= 1, f"{pos} positives")
        if s == "val" and pos < 30:
            g.note("validation has < 30 positives: threshold unstable", pos)
    n_test = int((df["split"] == "test").sum())
    g.check("clf_preds covers every val and test row",
            (pr["split"] == "test").sum() == n_test and (pr["split"] == "val").sum() == int((df["split"] == "val").sum()))
    y_ok = (pr["y"].astype(int).values == (pd.concat([df[df.split == "val"], df[df.split == "test"]])["pm25"] >= C.UNHEALTHY).astype(int).values).all() \
        if len(pr) == int(df["split"].isin(["val", "test"]).sum()) else False
    g.check("labels are pm25 >= 35.5 (val then test order)", y_ok)
    for m in CLF_MODELS:
        s = pr[f"score_{m}"].to_numpy(float)
        if m != "persistence":
            g.check(f"{m}: probabilities in [0, 1]", np.isfinite(s).all() and (s >= 0).all() and (s <= 1).all())
        mm = meta["models"][m]
        v = pr[pr["split"] == "val"]
        thr, _ = best_f1_threshold(v["y"], v[f"score_{m}"])
        g.check(f"{m}: threshold came from validation", mm.get("threshold_source") == "val" and abs(thr - mm["threshold"]) <= 1e-12,
                f"{mm['threshold']} vs recomputed {thr}")
        c = mm["test"]["confusion"]
        g.check(f"{m}: test confusion matrix sums to test rows", sum(c.values()) == n_test, f"{sum(c.values())} vs {n_test}")
        if mm["test"]["pr_auc"] < mm["test"]["positive_rate"]:
            g.note(f"{m}: test PR-AUC below positive rate (finding)", f"{mm['test']['pr_auc']:.4f} < {mm['test']['positive_rate']:.4f}")
    _flags_ok(g, "C", CLF_MODELS, meta["models"])
    return g.done()


# =========================================================================== Join gate (T19, before notebook 07)
# Added after fan-out-1 (adding checks is allowed [E20]).
LANE_OWNERSHIP = {
    "A": ["notebooks/04_*", "outputs/tables/regression_*", "outputs/tables/preds_regression.parquet",
          "outputs/metrics/metrics_regression.json", "outputs/figures/reg_*", "outputs/flags/test_A_*", "outputs/logs/lane_A*"],
    "B": ["notebooks/05_*", "outputs/tables/ts_*", "outputs/tables/preds_ts.parquet", "outputs/tables/preds_ts_partial.parquet",
          "outputs/metrics/metrics_ts.json", "outputs/figures/ts_*", "outputs/logs/lane_B*"],
    "C": ["notebooks/02_*", "notebooks/06_*", "outputs/tables/eda_*", "outputs/tables/clf_*", "outputs/metrics/metrics_eda.json",
          "outputs/metrics/metrics_clf.json", "outputs/figures/eda_*", "outputs/figures/clf_*", "outputs/flags/test_C_*",
          "outputs/logs/lane_C*"],
}
LANE_OUTPUTS = {
    "A": ["outputs/tables/preds_regression.parquet", "outputs/tables/regression_tuning.csv",
          "outputs/tables/regression_fit_times.csv", "outputs/metrics/metrics_regression.json",
          *[f"outputs/flags/test_A_{m}.json" for m in ("baseline", "linear", "ridge", "rf", "histgb", "xgb")],
          "notebooks/04_regression_models.ipynb"],
    "B": ["outputs/tables/preds_ts.parquet", "outputs/tables/ts_orders.csv", "outputs/tables/ts_excluded_sites.csv",
          "outputs/metrics/metrics_ts.json", "notebooks/05_time_series_models.ipynb"],
    "C": ["outputs/tables/clf_preds.parquet", "outputs/metrics/metrics_eda.json", "outputs/metrics/metrics_clf.json",
          *[f"outputs/figures/{f}" for f in EDA_FIGURES],
          *[f"outputs/flags/test_C_{m}.json" for m in ("persistence", "logistic", "rf", "xgb")],
          "notebooks/02_eda_and_visualization.ipynb", "notebooks/06_aqi_classification.ipynb"],
}


def _git_changed_paths():
    """Paths (relative to ROOT, posix) that git reports as changed or untracked under ROOT."""
    prefix = subprocess.run(["git", "rev-parse", "--show-prefix"], cwd=C.ROOT, capture_output=True, text=True).stdout.strip()
    r = subprocess.run(["git", "status", "--porcelain=v1", "--untracked-files=all", "--", "."], cwd=C.ROOT,
                       capture_output=True, text=True, encoding="utf-8")
    out = []
    for line in r.stdout.splitlines():
        p = line[3:].split(" -> ")[-1].strip().strip('"')
        out.append(p[len(prefix):] if p.startswith(prefix) else p)
    return out


def gate_join():
    import fnmatch
    from src.io import opens, read_json
    g = Gate("Join gate")
    for lane in ("A", "B", "C"):
        p = C.ROOT / "outputs" / "logs" / f"lane_{lane}.status.json"
        st = read_json(p) if p.exists() else {}
        g.check(f"lane {lane} status is pass", st.get("state") == "pass", f"{st.get('state')} ({st.get('notebook')})")
        for f in LANE_OUTPUTS[lane]:
            g.check(f"lane {lane} output opens: {f}", opens(C.ROOT / f))
    allowed = [pat for pats in LANE_OWNERSHIP.values() for pat in pats]
    stray = [p for p in _git_changed_paths() if not any(fnmatch.fnmatch(p, pat) for pat in allowed)]
    g.check("git status: no changed path outside lane ownership", not stray, stray[:10])
    return g.done()


# =========================================================================== Gate 8 (main, notebook 07)
EVAL_FIGURES = ["eval_obs_vs_pred.png", "eval_residuals_sites.png", "eval_rmse_mae_bar.png", "eval_error_by_season.png",
                "eval_error_by_region.png", "eval_feature_importance.png", "eval_roc_pr.png",
                "eval_window_peak_7day.png", "eval_window_ordinary_14day.png", "block_diagram.png"]
REQUIRED_KEYS = (
    ["_meta.cores", "_meta.lane_cores.A", "_meta.lane_cores.B", "_meta.lane_cores.C_eda", "_meta.lane_cores.C_clf",
     "lanes.regression._meta.cores", "lanes.ts._meta.cores", "lanes.eda._meta.cores", "lanes.clf._meta.cores",
     "data.raw_rows", "data.cleaned_rows", "data.modeling_rows", "data.sites", "data.regions",
     "champion.model", "champion.label", "champion.val.rmse", "champion.test.rmse", "champion.test.mae", "champion.test.r2",
     "champion.lowest_test_rmse_model", "segments.season", "segments.region", "segments.extreme",
     "drivers.permutation", "drivers.grouped_pm25_history.importance", "drivers.ols.coefficients", "drivers.spearman",
     "drivers.criterion4.count_all", "drivers.criterion4.count_excl_history",
     "classification.best_model", "classification.class_balance", "eda.kruskal.season.epsilon2", "eda.kruskal.region.epsilon2",
     "scorecard", "failure_conditions.no_model_beat_baseline.occurred", "failure_conditions.test_r2_below_0_50.occurred",
     "failure_conditions.region_excluded.occurred", "failure_conditions.no_coherent_driver_links.occurred",
     "test_windows.peak_7day.start", "test_windows.ordinary_14day.start", "test_mean_pm25", "figures",
     "display.cleaned_rows", "display.champion_name", "display.champion_test_r2", "display.champion_test_rmse",
     "display.champion_test_mae", "display.baseline_test_rmse", "display.verdicts", "panel.n_sites"]
    + [f"splits.{s}.{k}" for s in ("train", "val", "test") for k in ("rows", "mean_pm25", "unhealthy_rate")]
    + [f"full_test.{m}.{k}" for m in ("baseline", "linear", "ridge", "rf", "histgb", "xgb", "persistence")
       for k in ("mae", "rmse", "r2", "mape", "medae")]
    + [f"panel.models.{m}.rmse" for m in ("baseline", "linear", "ridge", "rf", "histgb", "xgb", "sarima", "prophet", "persistence")]
    + [f"classification.models.{m}.test.{k}" for m in ("persistence", "logistic", "rf", "xgb")
       for k in ("precision", "recall", "f1", "roc_auc", "pr_auc", "confusion")]
)


def _get(d, dotted):
    for k in dotted.split("."):
        if not isinstance(d, dict) or k not in d:
            raise KeyError(dotted)
        d = d[k]
    return d


def _verdict_from(value, target: str) -> str:
    op, thr = target.split()
    ok = {">=": value >= float(thr), "<": value < float(thr), ">": value > float(thr), "<=": value <= float(thr)}[op]
    return "Met" if ok else "Not met"


def gate8():
    import pandas as pd
    from src.io import read_json
    from src.metrics import regression_metrics
    g = Gate("Gate 8")
    m = read_json(C.METRICS / "metrics.json")
    missing = []
    for k in REQUIRED_KEYS:
        try:
            _get(m, k)
        except KeyError:
            missing.append(k)
    g.check(f"metrics.json has all {len(REQUIRED_KEYS)} REQUIRED_KEYS", not missing, missing[:10])
    lane_cores = {"A": "regression", "B": "ts", "C_eda": "eda", "C_clf": "clf"}
    g.check("each lane's _meta.cores is an int and matches the merged copy",
            all(isinstance(m["_meta"]["lane_cores"][k], int) and m["_meta"]["lane_cores"][k] == m["lanes"][v]["_meta"]["cores"]
                for k, v in lane_cores.items()), m["_meta"].get("lane_cores"))

    champ = m["champion"]["model"]
    reg = m["lanes"]["regression"]["models"]
    best_val = min(reg, key=lambda k: reg[k]["val"]["rmse"])
    g.check("champion = lowest validation RMSE among models 1-6", champ == best_val, f"{champ} vs {best_val}")
    pr = pd.read_parquet(C.TABLES / "preds_regression.parquet")
    rec = regression_metrics(pr["y"], pr[champ])
    rep = m["champion"]["test"]
    g.check("champion RMSE/MAE/R² recomputed from predictions match to 6 dp",
            all(round(rec[k], 6) == round(rep[k], 6) for k in ("rmse", "mae", "r2")),
            {k: (round(rec[k], 6), round(rep[k], 6)) for k in ("rmse", "mae", "r2")})
    base = regression_metrics(pr["y"], pr["baseline"])
    g.check("baseline test RMSE recomputed matches to 6 dp", round(base["rmse"], 6) == round(m["full_test"]["baseline"]["rmse"], 6))

    # Every verdict follows from its number, and every number follows from its source
    sc = {r["id"]: r for r in m["scorecard"]}
    g.check("scorecard has criteria 1-5", sorted(sc) == [1, 2, 3, 4, 5], sorted(sc))
    kw = m["eda"]["kruskal"]
    expect_val = {1: rec["r2"], 2: (base["rmse"] - rec["rmse"]) / base["rmse"], 3: rec["mae"] / float(pr["y"].mean()),
                  4: m["drivers"]["criterion4"]["count_excl_history"], 5: max(kw["season"]["p"], kw["region"]["p"])}
    for i, r in sc.items():
        g.check(f"criterion {i}: value recomputes", abs(r["value"] - expect_val[i]) <= 1e-9 * max(1, abs(expect_val[i])),
                f"{r['value']} vs {expect_val[i]}")
        g.check(f"criterion {i}: verdict follows from value ({r['value']:.4g} {r['target']} -> {r['verdict']})",
                r["verdict"] == _verdict_from(r["value"], r["target"]))
        g.check(f"criterion {i}: display verdict matches", m["display"]["verdicts"].get(r["label"]) == r["verdict"])
    fc = m["failure_conditions"]
    ft = m["full_test"]
    g.check("failure condition 'no model beat baseline' follows from full-test RMSE",
            fc["no_model_beat_baseline"]["occurred"] == (not any(ft[k]["rmse"] < ft["baseline"]["rmse"]
                                                                 for k in ("linear", "ridge", "rf", "histgb", "xgb"))))
    g.check("failure condition 'test R² < 0.50' follows from champion R²", fc["test_r2_below_0_50"]["occurred"] == (rec["r2"] < 0.50))
    g.check("failure condition 'no coherent driver links' follows from criterion 4 count",
            fc["no_coherent_driver_links"]["occurred"] == (m["drivers"]["criterion4"]["count_excl_history"] == 0))
    d = m["display"]
    g.check("display strings match the numbers",
            d["champion_test_r2"] == f"{rec['r2']:.3f}" and d["champion_test_rmse"] == f"{rec['rmse']:.2f}"
            and d["champion_test_mae"] == f"{rec['mae']:.2f}" and d["baseline_test_rmse"] == f"{base['rmse']:.2f}"
            and d["cleaned_rows"] == f"{m['data']['cleaned_rows']:,}", d)
    g.check("persistence reference is not the champion", champ != "persistence")

    # Figures
    for f in sorted(set(EVAL_FIGURES) | set(EDA_FIGURES) | set(m.get("figures", []))):
        p = C.FIGURES / f
        g.check(f"{f} exists at >=150 dpi", p.exists() and png_dpi(p) >= 149.5, f"{png_dpi(p):.0f} dpi" if p.exists() else "missing")
    others = [p.name for p in C.FIGURES.glob("*.png") if png_dpi(p) < 149.5]
    g.check("every PNG in figures/ is >= 150 dpi", not others, others)
    return g.done()


# =========================================================================== Gate 9 (Lane D draft, main final)
TEMPLATE_HEADINGS = ["Title", "Team Information", "Objective", "Motivation", "Dataset and Source", "Methodology",
                     "Block Diagram", "Tools and Techniques", "Evaluation Metrics", "Success Criteria", "Failure Criteria",
                     "Project Timeline", "Implementation Details", "Experimentation and Results",
                     "Validation and Test Cases", "Graphs, Plots, and Performance Figures",
                     "Optimization Techniques Used, if Applicable", "Constraints, Standards, and Limitations",
                     "Challenges and How They Were Addressed", "Ethics and Bias", "Team Contributions",
                     "Conclusion and Future Work", "References"]
REPORT_MD = C.ROOT / "report" / "final_report.md"
REPORT_PDF = C.ROOT / "report" / "Final_Report_Aggregation_Air.pdf"
NAMES = ["Quinn McCarthy", "Itay Shemesh"]
RERUN_TOKEN = "<<LANE_R_RESULT>>"


def _number_consistency(g, text: str, where: str):
    """Headline numbers and verdicts from metrics.json `display` must appear in the text as formatted there."""
    import re
    from src.io import read_json
    d = read_json(C.ROOT / "outputs" / "metrics" / "metrics.json")["display"]
    for k in ("cleaned_rows", "champion_name", "champion_test_r2", "champion_test_rmse", "champion_test_mae", "baseline_test_rmse"):
        g.check(f"{where}: {k} '{d[k]}' appears", d[k] in text)
    lines = text.splitlines()
    for label, verdict in d["verdicts"].items():
        # "Met" (capital M) never occurs inside "Not met", so the two verdicts can be told apart on one line
        if verdict == "Met":
            ok = any(label in l and re.search(r"\bMet\b", l) and "Not met" not in l for l in lines)
        else:
            ok = any(label in l and "Not met" in l and not re.search(r"\bMet\b", l) for l in lines)
        g.check(f"{where}: '{label}' shown with verdict '{verdict}' on one line", ok)


def gate9(mode: str = "draft"):
    import re
    import fitz
    g = Gate(f"Gate 9 ({mode})")
    assert mode in ("draft", "final"), mode
    md = REPORT_MD.read_text(encoding="utf-8")
    heads = re.findall(r"^(#{1,2}) (\d+)\. (.+?)\s*$", md, flags=re.M)
    nums = [int(n) for _, n, _ in heads]
    names = [t for _, _, t in heads]
    g.check("exactly 23 numbered top-level headings, numbered 1-23 in order", nums == list(range(1, 24)), nums)
    g.check("all numbered headings at the same level", len({h for h, _, _ in heads}) == 1, {h for h, _, _ in heads})
    bad = [(i + 1, a, b) for i, (a, b) in enumerate(zip(names, TEMPLATE_HEADINGS)) if a != b]
    g.check("heading names match the template exactly", len(names) == 23 and not bad, bad[:5])

    figs = [int(n) for n in re.findall(r"Figure (\d+)\.", md)]
    tabs = [int(n) for n in re.findall(r"Table (\d+)\.", md)]
    g.check("figure captions numbered 1..n with no gaps or repeats", figs == list(range(1, len(figs) + 1)) and figs, figs)
    g.check("table captions numbered 1..n with no gaps or repeats", tabs == list(range(1, len(tabs) + 1)) and tabs, tabs)
    unref = [n for n in figs if len(re.findall(rf"Figure {n}\b", md)) < 2]
    g.check("every figure is referenced in the text (besides its caption)", not unref, unref)
    unref_t = [n for n in tabs if len(re.findall(rf"Table {n}\b", md)) < 2]
    g.check("every table is referenced in the text (besides its caption)", not unref_t, unref_t)
    imgs = re.findall(r"!\[[^\]]*\]\(([^)\s]+)", md)
    dirs = [REPORT_MD.parent, C.ROOT / "outputs" / "figures"]
    missing = [p for p in imgs if not any((d / p).exists() for d in dirs)]
    g.check("every image link resolves", imgs and not missing, missing or f"{len(imgs)} images")

    _number_consistency(g, md, "report")

    banned = [t for t in ("TODO", "TBD", "[insert") if t in md] + (["lorem"] if "lorem" in md.lower() else []) \
        + (["XX"] if re.search(r"\bXX\b", md) else [])
    g.check("no TODO/TBD/XX/[insert/lorem", not banned, banned)
    tokens = set(re.findall(r"<<[^>]*>>", md))
    if mode == "draft":
        g.check("only allowed token is <<LANE_R_RESULT>>", tokens <= {RERUN_TOKEN}, tokens)
    else:
        g.check("no <<...>> token remains (final mode)", not tokens, tokens)
        import importlib.util
        spec = importlib.util.spec_from_file_location("fill_rerun", C.ROOT / "report" / "fill_rerun.py")
        fr = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fr)
        sent = fr.rerun_sentence()
        sec15 = md.split("15. Validation and Test Cases", 1)[-1].split("16. Graphs", 1)[0]
        g.check("§15 contains exactly what fill_rerun.py produces", sent and sent in sec15, sent[:120])

    if g.check("PDF exists", REPORT_PDF.exists()):
        doc = fitz.open(REPORT_PDF)
        n = len(doc)
        g.check("PDF has 10-20 pages", 10 <= n <= 20, n)
        p1 = doc[0].get_text()
        g.check("both names on page 1", all(nm in p1 for nm in NAMES))
        g.check("PDF text includes 'References'", any("References" in pg.get_text() for pg in doc))
        g.check("PDF is newer than final_report.md", REPORT_PDF.stat().st_mtime >= REPORT_MD.stat().st_mtime - 1,
                f"pdf {REPORT_PDF.stat().st_mtime:.0f} vs md {REPORT_MD.stat().st_mtime:.0f}")
        doc.close()
    return g.done()


# =========================================================================== Gate 10 (Lane E)
SLIDES_PPTX = C.ROOT / "slides" / "Aggregation_Air_Final_Presentation.pptx"
PRESENTATION_TOPICS = {  # requirement topic -> keywords, any one of which must appear in some slide title
    "problem or research question": ["question", "problem"],
    "motivation and significance": ["motivation", "why"],
    "dataset and source": ["dataset", "data source"],
    "data cleaning and preprocessing": ["cleaning", "preprocess"],
    "exploratory analysis": ["eda", "exploratory"],
    "feature engineering": ["feature"],
    "methods or models tested": ["model", "method"],
    "evaluation strategy": ["evaluation"],
    "results and comparisons": ["result"],
    "interpretation of findings": ["driver", "interpret", "finding", "scorecard"],
    "limitations": ["limitation"],
    "conclusions and future improvements": ["conclusion", "future"],
    "sources": ["source", "reference"],
}


def gate10():
    from pptx import Presentation
    from pptx.util import Emu
    g = Gate("Gate 10")
    if not g.check("pptx exists", SLIDES_PPTX.exists()):
        return g.done()
    prs = Presentation(str(SLIDES_PPTX))
    W, H = prs.slide_width, prs.slide_height
    g.check("16:9 at 13.333 x 7.5 in", abs(Emu(W).inches - 13.333) < 0.01 and abs(Emu(H).inches - 7.5) < 0.01,
            f"{Emu(W).inches:.3f} x {Emu(H).inches:.3f}")
    slides = list(prs.slides)
    g.check("15 slides", len(slides) == 15, len(slides))
    titles, texts, no_notes, outside, broken = [], [], [], [], []
    for i, s in enumerate(slides, 1):
        t = s.shapes.title.text if s.shapes.title is not None else ""
        titles.append(t)
        body = []
        for sh in s.shapes:
            if sh.has_text_frame:
                body.append(sh.text_frame.text)
            if getattr(sh, "has_table", False) and sh.has_table:
                body += [c.text for r in sh.table.rows for c in r.cells]
            if sh.shape_type == 13:  # picture
                try:
                    ok = len(sh.image.blob) > 0
                except Exception:
                    ok = False
                if not ok:
                    broken.append(i)
                if sh.left < 0 or sh.top < 0 or sh.left + sh.width > W or sh.top + sh.height > H:
                    outside.append((i, sh.name))
        notes = s.notes_slide.notes_text_frame.text.strip() if s.has_notes_slide else ""
        if len(notes.split()) < 20:
            no_notes.append(i)
        texts.append("\n".join([t, *body, notes]))
    g.check("every slide has speaker notes (>= 20 words)", not no_notes, no_notes)
    g.check("every picture has image data", not broken, broken)
    g.check("no picture extends past the slide edges", not outside, outside)
    low = [t.lower() for t in titles]
    uncovered = [topic for topic, kws in PRESENTATION_TOPICS.items() if not any(k in t for t in low for k in kws)]
    g.check("slide titles cover the required presentation topics", not uncovered, uncovered)
    _number_consistency(g, "\n".join(texts), "slides")
    g.check("both names on slide 1", all(nm in texts[0] for nm in NAMES) if texts else False)
    builders = list((C.ROOT / "slides").glob("*.py"))
    g.check("pptx is newer than its build script",
            all(SLIDES_PPTX.stat().st_mtime >= b.stat().st_mtime - 1 for b in builders), [b.name for b in builders])
    return g.done()


# =========================================================================== Gate 11 (Lane R)
NONDETERMINISTIC_KEYS = ("runtime_s", "fit_seconds", "final_fit_seconds", "tuning_seconds", "duration_s", "refit_s")


def _numeric_leaves(obj, path=""):
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(_numeric_leaves(v, f"{path}.{k}" if path else str(k)))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.update(_numeric_leaves(v, f"{path}[{i}]"))
    elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
        out[path] = float(obj)
    elif isinstance(obj, bool):
        out[path] = float(obj)
    return out


def gate11():
    """Compare every numeric leaf of outputs/metrics/metrics.json with outputs_rerun/metrics/metrics.json.
    Wall-clock timings are excluded (listed in NONDETERMINISTIC_KEYS). Writes outputs_rerun/metrics/gate11.json."""
    import math
    from src.io import read_json
    g = Gate("Gate 11")
    a_path = C.ROOT / "outputs" / "metrics" / "metrics.json"
    b_path = C.ROOT / "outputs_rerun" / "metrics" / "metrics.json"
    a, b = read_json(a_path), read_json(b_path)
    la, lb = _numeric_leaves(a), _numeric_leaves(b)
    skip = lambda k: any(seg.split("[")[0] in NONDETERMINISTIC_KEYS for seg in k.split("."))
    only_a = sorted(k for k in set(la) - set(lb) if not skip(k))
    only_b = sorted(k for k in set(lb) - set(la) if not skip(k))
    diffs = []
    for k in sorted(set(la) & set(lb)):
        if skip(k):
            continue
        x, y = la[k], lb[k]
        if x == y or (math.isnan(x) and math.isnan(y)):
            continue
        rel = abs(x - y) / max(abs(x), abs(y), 1e-12)
        diffs.append({"key": k, "normal": x, "rerun": y, "rel": rel})
    over6 = [d for d in diffs if d["rel"] > 1e-6]
    over3 = [d for d in diffs if d["rel"] > 1e-3]
    verdict = "FAIL" if (over3 or only_a or only_b) else ("PASS-with-notes" if over6 else "PASS")
    cores_a = {k: v for k, v in la.items() if k.endswith("_meta.cores") or "lane_cores" in k}
    cores_b = {k: v for k, v in lb.items() if k.endswith("_meta.cores") or "lane_cores" in k}
    gd = subprocess.run(["git", "diff", "--quiet", "metrics-frozen", "--", "outputs/metrics", "outputs/figures", "notebooks", "src"],
                        cwd=C.ROOT, capture_output=True)
    flags = sorted(p.name for p in (C.ROOT / "outputs_rerun" / "flags").glob("test_*.json"))
    exp_flags = sorted([f"test_A_{m}.json" for m in ("baseline", "linear", "ridge", "rf", "histgb", "xgb")]
                       + [f"test_C_{m}.json" for m in ("persistence", "logistic", "rf", "xgb")])
    rec = {"verdict": verdict, "compared_leaves": len(set(la) & set(lb)), "excluded_timing_keys": list(NONDETERMINISTIC_KEYS),
           "n_diff": len(diffs), "n_over_1e-6": len(over6), "n_over_1e-3": len(over3),
           "over_1e-6": over6, "only_in_normal": only_a, "only_in_rerun": only_b,
           "cores_match": cores_a == cores_b, "git_diff_clean": gd.returncode == 0, "rerun_flags": flags,
           "time": dt.datetime.now().astimezone().isoformat(timespec="seconds")}
    write_json(C.ROOT / "outputs_rerun" / "metrics" / "gate11.json", rec)
    g.check(f"metrics match (verdict {verdict}: {len(over6)} leaves > 1e-6, {len(over3)} > 1e-3, "
            f"{len(only_a) + len(only_b)} missing)", verdict != "FAIL", (over3 or over6)[:5] + only_a[:3] + only_b[:3])
    if verdict == "PASS-with-notes":
        g.note("values within 1e-3 but not 1e-6", [d["key"] for d in over6][:20])
    g.check("_meta.cores identical in both runs", cores_a == cores_b,
            {k: (cores_a.get(k), cores_b.get(k)) for k in set(cores_a) | set(cores_b) if cores_a.get(k) != cores_b.get(k)})
    g.check("git diff --quiet metrics-frozen -- outputs/metrics outputs/figures notebooks src", gd.returncode == 0)
    g.check("one rerun flag per model", flags == exp_flags, flags)
    return g.done()


GATES = {"0": gate0, "1": gate1, "1b": gate1b, "2": gate2, "3": gate3, "4": gate4, "5": gate5, "6": gate6, "7": gate7,
         "join": gate_join, "8": gate8, "9": gate9, "10": gate10, "11": gate11}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in GATES:
        print(f"usage: python -m src.checks <{'|'.join(GATES)}> [args]")
        return 2
    try:
        GATES[argv[0]](*argv[1:])
    except GateFailed as e:
        print(str(e))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
