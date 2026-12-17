# %% [markdown]
# # 05 · Time-series models: SARIMA (model 7) and Prophet (model 8)
# **Aggregation Air** (Quinn McCarthy, Itay Shemesh)
#
# Tasks T15–T16, Lane B. Both models are fit **per site** on the 18-site forecasting panel
# (2 sites per NOAA climate region, chosen in notebook 03). They give one-day-ahead forecasts for the test
# period 2024-07-01 → 2024-12-31.
#
# - **SARIMA**:
#   - daily series with `freq='D'`, gaps left as NaN (the Kalman filter skips them)
#   - d = 0, with p, q ∈ {0, 1, 2} chosen by AIC
#   - seasonal order (1, 0, 1, 7)
#   - annual Fourier terms (K = 2) built from the calendar
#   - fit on train + validation, then one-step test predictions through `res.apply(..., refit=False)`
# - **Prophet**: weekly and yearly seasonality plus a `pm25_lag1` regressor. One fit per site on
#   train + validation. Test dates are predicted with the actual *t−1* value.
#
# Sites run in parallel with joblib (loky backend, one BLAS thread per worker). Each site's result is
# saved as soon as it finishes, and a rerun skips sites that are already done. The last cell runs **Gate 6**.

# %%
from src.checks import gate0
_ = gate0("05_time_series_models")

# %%
import os, time, json, warnings, logging, datetime as dt
import numpy as np
import pandas as pd
from joblib import Parallel, delayed, parallel_config
from src import config as C
from src.io import write_csv, write_parquet, write_json, write_text, read_json, opens, save_fig
from src.metrics import regression_metrics
from src.models import load_panel, MODEL_LABELS

T_START = time.time()
LOG = C.LOGS / "lane_B.md"
NB = "05_time_series_models"

# Time budget for the AIC search: the lane's time-plan estimate (spec §0.4, ~50 min). Any site that
# starts after the deadline is fitted at the fixed order (1,0,1)(1,0,1,7) instead, and the log says so.
SEARCH_BUDGET_S = 50 * 60
DEADLINE = T_START + SEARCH_BUDGET_S

def _now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")

def _read_log():
    if not LOG.exists():
        return [], []
    lines = LOG.read_text(encoding="utf-8").splitlines()
    status = [l for l in lines if l.startswith("STATUS:")]
    body = [l for l in lines if not l.startswith("STATUS:")]
    return status, body

def status(line):
    s, b = _read_log()
    write_text(LOG, "\n".join(s + [f"STATUS: {line}"] + b) + "\n")

def log(line=""):
    s, b = _read_log()
    write_text(LOG, "\n".join(s + b + [line]) + "\n")

status(f"STARTED {_now()} pid={os.getpid()}")
log(f"\n## Run {_now()} (notebook {NB}, AA_CORES={C.AA_CORES}, run_mode={C.RUN_MODE})")

# %% [markdown]
# ## 1. Inputs
# - The observed daily PM2.5 series of each panel site comes from `cleaned.parquet` and is reindexed to the
#   full 2021–2024 calendar.
# - The rows that get scored are the panel's **test** rows in `features.parquet`, the same rows models 1–6 are
#   scored on.

# %%
panel = load_panel()
SITES = panel["site_id"].tolist()
cleaned = pd.read_parquet(C.PROCESSED / "cleaned.parquet", columns=["site_id", "date", "pm25"])
cleaned = cleaned[cleaned["site_id"].isin(SITES)]
feat = pd.read_parquet(C.PROCESSED / "features.parquet", columns=["site_id", "region", "date", "split", "pm25", "pm25_lag1"])
IDX = pd.date_range(C.DATA_START, C.DATA_END, freq="D")
series = {s: g.set_index("date")["pm25"].reindex(IDX) for s, g in cleaned.groupby("site_id")}
# Fill value for the first day of the pm25_lag1 regressor: the training-split median of pm25_lag1 [D18].
LAG1_MEDIAN = float(feat.loc[feat["split"] == "train", "pm25_lag1"].median())

obs_test = feat[(feat["split"] == "test") & feat["site_id"].isin(SITES)][["site_id", "region", "date", "pm25"]]
print(f"panel: {len(SITES)} sites across {panel['region'].nunique()} regions")
print(f"observed test rows on the panel: {len(obs_test):,}")
print(f"pm25_lag1 training median (first-day fill): {LAG1_MEDIAN}")
print(panel.assign(observed_days=[int(series[s].notna().sum()) for s in SITES]).to_string(index=False))

# One-step check (contract): one panel site and 5 of its observed test dates, drawn with seed 42.
rng = np.random.default_rng(C.SEED)
CHECK_SITE = str(rng.choice(SITES))
cand = np.sort(obs_test.loc[obs_test["site_id"] == CHECK_SITE, "date"].unique())
CHECK_DATES = sorted(pd.Timestamp(d) for d in rng.choice(cand, size=5, replace=False))
print("one-step check site:", CHECK_SITE, [d.date().isoformat() for d in CHECK_DATES])

# %% [markdown]
# ## 2. The per-site worker
# What counts as a **failure**: an exception, or a non-finite AIC, parameter or prediction. Convergence
# warnings are not failures; they are counted and logged.
# - If the AIC search finds no usable order, or the chosen order fails at prediction time, the site is retried
#   at (1,0,1).
# - If the retry also fails, the site goes into `ts_excluded_sites.csv`. A Prophet failure also excludes the
#   site, because every remaining site must have both predictions.
#
# With d = 0 the series isn't differenced, so the SARIMA model includes a constant (`trend='c'`). Without
# one, the mean of the series would have to be carried by the AR terms.

# %%
SEASONAL = (1, 0, 1, 7)
GRID = [(p, 0, q) for p in (0, 1, 2) for q in (0, 1, 2)]
FALLBACK = (1, 0, 1)


def fourier(idx, K=2, period=365.25):
    """Annual Fourier terms built from the calendar (day of year) for every date in idx."""
    doy = idx.dayofyear.to_numpy(float)
    cols = {}
    for k in range(1, K + 1):
        cols[f"sin{k}"] = np.sin(2 * np.pi * k * doy / period)
        cols[f"cos{k}"] = np.cos(2 * np.pi * k * doy / period)
    return pd.DataFrame(cols, index=idx)


def lag1_regressor(s, median):
    """pm25 at t-1 on the daily calendar, gaps forward-filled from past values only, first day = train median."""
    return s.shift(1).ffill().fillna(median)


def fit_site(site_id, s, check_dates, lag_median, deadline):
    import warnings, logging, time
    import numpy as np
    import pandas as pd
    from statsmodels.tsa.statespace.sarimax import SARIMAX
    from statsmodels.tools.sm_exceptions import ConvergenceWarning
    for name in ("prophet", "cmdstanpy"):
        logging.getLogger(name).setLevel(logging.WARNING)
    from prophet import Prophet

    t_site = time.time()
    s = s.copy()
    s.index = pd.DatetimeIndex(s.index, freq="D")
    X = fourier(s.index)
    hist, Xh = s[:C.VAL_END], X[:C.VAL_END]
    test_idx = s[C.TEST_START:C.TEST_END].index
    out = {"site_id": site_id, "aic_table": [], "notes": [], "fixed_by_budget": False}

    def fit(order):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            m = SARIMAX(hist, exog=Xh, order=order, seasonal_order=SEASONAL, trend="c",
                        enforce_stationarity=False, enforce_invertibility=False)
            r = m.fit(disp=False, maxiter=200)
        nconv = sum(issubclass(x.category, ConvergenceWarning) for x in w)
        if not (np.isfinite(r.params).all() and np.isfinite(r.aic)):
            raise ValueError("non-finite parameters or AIC")
        return r, nconv

    def predict(r):
        r2 = r.apply(s, exog=X, refit=False)
        p = r2.predict(start=C.TEST_START, end=C.TEST_END, dynamic=False)
        if not np.isfinite(p.to_numpy(float)).all():
            raise ValueError("non-finite predictions")
        return r2, p

    # ---- SARIMA: AIC search over p, q (or the fixed order once past the time budget)
    t0 = time.time()
    grid = GRID
    if time.time() > deadline:
        grid = [FALLBACK]
        out["fixed_by_budget"] = True
    best = None
    for order in grid:
        try:
            r, nconv = fit(order)
            out["aic_table"].append({"site_id": site_id, "order": str(order), "aic": float(r.aic), "conv_warnings": nconv, "error": ""})
            if best is None or r.aic < best[1].aic:
                best = (order, r, nconv)
            else:
                del r
        except Exception as e:  # failure: exception or non-finite
            out["aic_table"].append({"site_id": site_id, "order": str(order), "aic": np.nan, "conv_warnings": 0, "error": repr(e)[:200]})
    status_, sar_pred, res_full, reason = None, None, None, ""
    if best is not None:
        try:
            res_full, sar_pred = predict(best[1])
            status_ = "ok"
        except Exception as e:
            out["notes"].append(f"chosen order {best[0]} failed at prediction: {e!r}"[:300])
    if status_ is None and not (best is not None and best[0] == FALLBACK):
        try:
            r, nconv = fit(FALLBACK)
            res_full, sar_pred = predict(r)
            best = (FALLBACK, r, nconv)
            status_ = "fallback_101"
        except Exception as e:
            reason = f"sarima failed at chosen order and at (1,0,1): {e!r}"[:300]
    elif status_ is None:
        reason = "sarima failed at (1,0,1)"
    sar_seconds = time.time() - t0

    # ---- Prophet: one fit on train + validation with the pm25_lag1 regressor
    t0 = time.time()
    pro_pred, pm = None, None
    lag = lag1_regressor(s, lag_median)
    if status_ is not None:
        try:
            h = pd.DataFrame({"ds": hist.index, "y": hist.to_numpy(), "pm25_lag1": lag[:C.VAL_END].to_numpy()}).dropna(subset=["y"])
            assert not h["pm25_lag1"].isna().any()
            pm = Prophet(weekly_seasonality=True, yearly_seasonality=True, daily_seasonality=False, uncertainty_samples=0)
            pm.add_regressor("pm25_lag1")
            pm.fit(h)
            fut = pd.DataFrame({"ds": test_idx, "pm25_lag1": lag[test_idx].to_numpy()})
            pro_pred = pd.Series(pm.predict(fut)["yhat"].to_numpy(), index=test_idx)
            if not np.isfinite(pro_pred.to_numpy()).all():
                raise ValueError("non-finite Prophet predictions")
        except Exception as e:
            reason = f"prophet failed: {e!r}"[:300]
            status_ = None
    pro_seconds = time.time() - t0

    if status_ is None:
        out.update(order="", seasonal_order=str(SEASONAL), aic=np.nan, status="excluded", reason=reason,
                   fit_seconds=time.time() - t_site, preds=None, conv_warnings=0, check=None)
        return out

    out.update(order=str(best[0]), seasonal_order=str(SEASONAL), aic=float(best[1].aic), status=status_,
               fit_seconds=time.time() - t_site, sarima_seconds=sar_seconds, prophet_seconds=pro_seconds,
               conv_warnings=int(best[2]),
               preds=pd.DataFrame({"site_id": site_id, "date": test_idx,
                                   "sarima": sar_pred.to_numpy(float), "prophet": pro_pred.to_numpy(float)}))

    # ---- one-step check: blank everything after each date, re-predict that date
    if check_dates:
        rows = []
        for d in check_dates:
            sm = s.copy()
            sm[sm.index > d] = np.nan
            p_s = float(best[1].apply(sm, exog=X, refit=False).predict(start=d, end=d, dynamic=False).iloc[0])
            lag_m = lag1_regressor(sm, lag_median)
            p_p = float(pm.predict(pd.DataFrame({"ds": [d], "pm25_lag1": [lag_m[d]]}))["yhat"].iloc[0])
            rows.append({"date": d.date().isoformat(),
                         "diff_sarima": abs(p_s - float(sar_pred[d])), "diff_prophet": abs(p_p - float(pro_pred[d]))})
        out["check"] = rows
    else:
        out["check"] = None
    return out

# %% [markdown]
# ## 3. Fit every site, saving as each one finishes
# Progress files, so a crash doesn't repeat finished work:
# - `ts_orders.csv` (one row per site)
# - `ts_aic_search.csv` (every order tried)
# - `preds_ts_partial.parquet`
# - `ts_one_step_check.json`
#
# A site counts as done when its row is in `ts_orders.csv` and, unless it was excluded, its predictions are in the
# partial parquet.

# %%
P_ORDERS = C.TABLES / "ts_orders.csv"
P_AIC = C.TABLES / "ts_aic_search.csv"
P_PART = C.TABLES / "preds_ts_partial.parquet"
P_CHECK = C.TABLES / "ts_one_step_check.json"
P_EXCL = C.TABLES / "ts_excluded_sites.csv"
P_EXTRA = C.TABLES / "ts_site_runinfo.csv"

orders = pd.read_csv(P_ORDERS, dtype={"site_id": str}) if opens(P_ORDERS) else pd.DataFrame(
    columns=["site_id", "order", "seasonal_order", "aic", "status", "fit_seconds"])
aic_tab = pd.read_csv(P_AIC, dtype={"site_id": str}) if opens(P_AIC) else pd.DataFrame()
part = pd.read_parquet(P_PART) if opens(P_PART) else None
check = read_json(P_CHECK) if opens(P_CHECK) else None
extra = pd.read_csv(P_EXTRA, dtype={"site_id": str}) if opens(P_EXTRA) else pd.DataFrame()

done = set()
for _, r in orders.iterrows():
    if r["status"] == "excluded" or (part is not None and r["site_id"] in set(part["site_id"])):
        done.add(r["site_id"])
if CHECK_SITE in done and (check is None or check.get("site_id") != CHECK_SITE):
    done.discard(CHECK_SITE)  # the check is computed inside the worker, so redo that site
# drop half-written leftovers of sites that will be refitted
todo = [s for s in SITES if s not in done]
orders = orders[orders["site_id"].isin(done)]
if part is not None:
    part = part[part["site_id"].isin(done)]
if len(aic_tab):
    aic_tab = aic_tab[aic_tab["site_id"].isin(done)]
if len(extra):
    extra = extra[extra["site_id"].isin(done)]
print(f"already done: {len(done)} sites; to fit: {len(todo)}")
log(f"- resume: {len(done)} sites already done, {len(todo)} to fit; workers = {C.AA_CORES} (loky, inner_max_num_threads=1)")

t_fit = time.time()
if todo:
    with parallel_config(backend="loky", inner_max_num_threads=1):
        results = Parallel(n_jobs=C.AA_CORES, return_as="generator_unordered")(
            delayed(fit_site)(s, series[s], CHECK_DATES if s == CHECK_SITE else None, LAG1_MEDIAN, DEADLINE)
            for s in todo)
        for res in results:
            sid = res["site_id"]
            orders = pd.concat([orders, pd.DataFrame([{k: res[k] for k in
                               ["site_id", "order", "seasonal_order", "aic", "status", "fit_seconds"]}])], ignore_index=True)
            aic_tab = pd.concat([aic_tab, pd.DataFrame(res["aic_table"])], ignore_index=True)
            extra = pd.concat([extra, pd.DataFrame([{
                "site_id": sid, "sarima_seconds": res.get("sarima_seconds", np.nan),
                "prophet_seconds": res.get("prophet_seconds", np.nan), "conv_warnings": res["conv_warnings"],
                "fixed_by_budget": res["fixed_by_budget"], "reason": res.get("reason", ""),
                "notes": " | ".join(res["notes"])}])], ignore_index=True)
            if res["preds"] is not None:
                write_parquet(P_PART, res["preds"] if part is None or part.empty else pd.concat([part, res["preds"]], ignore_index=True))
                part = pd.read_parquet(P_PART)
            if res["check"] is not None:
                check = {"site_id": sid, "rows": res["check"]}
                write_json(P_CHECK, check)
            write_csv(P_AIC, aic_tab)
            write_csv(P_EXTRA, extra)
            write_csv(P_ORDERS, orders)  # written last: the row marks the site as done
            msg = (f"- {sid}: {res['status']} order={res['order']}x{res['seasonal_order']} aic={res['aic']:.1f} "
                   f"fit={res['fit_seconds']:.1f}s conv_warnings={res['conv_warnings']}"
                   + (" FIXED ORDER (past time budget)" if res["fixed_by_budget"] else "")
                   + (f" reason={res.get('reason')}" if res["status"] == "excluded" else "")
                   + (f" notes={' | '.join(res['notes'])}" if res["notes"] else ""))
            print(msg)
            log(msg)
fit_wall = time.time() - t_fit
print(f"fitting wall time: {fit_wall:.1f}s")

# %%
excl = orders.loc[orders["status"] == "excluded", ["site_id"]].assign(
    reason=lambda d: d["site_id"].map(extra.set_index("site_id")["reason"]))
write_csv(P_EXCL, excl[["site_id", "reason"]])
orders = orders.set_index("site_id").loc[SITES].reset_index()  # panel order
write_csv(P_ORDERS, orders)
print(orders.to_string(index=False))
print("excluded:", excl.to_dict("records") or "none")
n_fixed = int(extra["fixed_by_budget"].astype(bool).sum())
if n_fixed:
    log(f"- DEVIATION: {n_fixed} site(s) fitted at the fixed order (1,0,1)(1,0,1,7) because the AIC search ran past the {SEARCH_BUDGET_S // 60}-min budget")

# %% [markdown]
# ## 4. Test predictions on the observed test rows
# Each model predicts every test calendar day. Only days with an observed PM2.5 in `features.parquet` are kept
# and scored.

# %%
keep = [s for s in SITES if s not in set(excl["site_id"])]
preds = (obs_test[obs_test["site_id"].isin(keep)]
         .merge(part, on=["site_id", "date"], how="left")
         .rename(columns={"pm25": "y"}))
preds["_o"] = preds["site_id"].map({s: i for i, s in enumerate(SITES)})
preds = preds.sort_values(["_o", "date"]).drop(columns="_o").reset_index(drop=True)
assert preds[["sarima", "prophet"]].notna().all().all(), "missing predictions"
write_parquet(C.TABLES / "preds_ts.parquet", preds[["site_id", "date", "y", "sarima", "prophet"]])
print(f"preds_ts.parquet: {len(preds):,} rows, {preds['site_id'].nunique()} sites")

M = {m: regression_metrics(preds["y"], preds[m]) for m in ("sarima", "prophet")}
# Reference only (not a model): persistence ŷ = pm25_lag1 on the same rows.
pers = preds.merge(feat[["site_id", "date", "pm25_lag1"]], on=["site_id", "date"], how="left")["pm25_lag1"]
M_pers = regression_metrics(preds["y"], pers)
site_rows = []
for (sid, reg), g in preds.groupby(["site_id", "region"], sort=False):
    for m in ("sarima", "prophet"):
        site_rows.append({"site_id": sid, "region": reg, "model": m, **regression_metrics(g["y"], g[m])})
site_metrics = pd.DataFrame(site_rows)
write_csv(C.TABLES / "ts_site_metrics.csv", site_metrics)
print(pd.DataFrame({**M, "persistence (reference)": M_pers}).T.round(3).to_string())

# %% [markdown]
# ## 5. Figures

# %%
import matplotlib.pyplot as plt
INK, INK2, GRID_C = "#191919", "#666666", "#e6e6e6"
COL = {"sarima": "#257de0", "prophet": "#f47230"}   # categorical slots 1-2 (validated default palette)

def _style(ax):
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color(INK2)
    ax.tick_params(colors=INK2, labelsize=9)
    ax.grid(axis="y", color=GRID_C, lw=0.8)
    ax.set_axisbelow(True)

# Example site: the check site, the last 92 test days
g = preds[preds["site_id"] == CHECK_SITE].tail(92)
fig, ax = plt.subplots(figsize=(10, 4))
ax.plot(g["date"], g["y"], color=INK2, lw=2, label="Observed")
for m in ("sarima", "prophet"):
    ax.plot(g["date"], g[m], color=COL[m], lw=2, label=MODEL_LABELS[m])
_style(ax)
ax.set_ylabel("PM2.5 (µg/m³)", color=INK)
reg = panel.set_index("site_id").loc[CHECK_SITE, "region"]
ax.set_title(f"One-day-ahead forecasts, site {CHECK_SITE} ({reg}), Oct–Dec 2024", color=INK, loc="left", fontsize=11)
ax.legend(frameon=False, ncol=3, loc="upper left", fontsize=9)
save_fig(fig, C.FIGURES / "ts_example_site.png")

# Test RMSE per site, both models
w = site_metrics.pivot(index="site_id", columns="model", values="rmse").loc[keep]
lab = [f"{s} · {panel.set_index('site_id').loc[s, 'region']}" for s in w.index]
y = np.arange(len(w))
fig, ax = plt.subplots(figsize=(8, 0.42 * len(w) + 1.2))
h = 0.38
for i, m in enumerate(("sarima", "prophet")):
    ax.barh(y + (i - 0.5) * (h + 0.04), w[m], height=h, color=COL[m], label=MODEL_LABELS[m])
ax.set_yticks(y, lab, fontsize=8, color=INK)
ax.invert_yaxis()
_style(ax)
ax.grid(axis="y", visible=False); ax.grid(axis="x", color=GRID_C, lw=0.8)
ax.set_xlabel("Test RMSE (µg/m³)", color=INK)
ax.set_title("Test RMSE by panel site", color=INK, loc="left", fontsize=11)
ax.legend(frameon=False, loc="lower right", fontsize=9)
save_fig(fig, C.FIGURES / "ts_site_rmse.png")

# %% [markdown]
# ## 6. Metrics file

# %%
osc = {"dates": [r["date"] for r in check["rows"]], "site_id": check["site_id"],
       "max_abs_diff_sarima": float(max(r["diff_sarima"] for r in check["rows"])),
       "max_abs_diff_prophet": float(max(r["diff_prophet"] for r in check["rows"]))}
conv_total = int(extra["conv_warnings"].sum())
meta = {
    "_meta": {"cores": int(C.AA_CORES), "notebook": NB, "run_mode": C.RUN_MODE},
    "models": {"sarima": {"test": M["sarima"],
                          "config": {"d": 0, "pq_grid": [0, 1, 2], "selection": "AIC on train+val",
                                     "seasonal_order": list(SEASONAL), "exog": "annual Fourier K=2 from calendar",
                                     "trend": "c", "enforce_stationarity": False, "enforce_invertibility": False,
                                     "fit": "train+val", "predict": "res.apply(refit=False), dynamic=False"}},
               "prophet": {"test": M["prophet"],
                           "config": {"weekly_seasonality": True, "yearly_seasonality": True,
                                      "regressors": ["pm25_lag1"], "lag1_first_day_fill": LAG1_MEDIAN,
                                      "fit": "train+val", "uncertainty_samples": 0}}},
    "persistence_reference": {"test": M_pers},
    "sites_completed": len(keep),
    "sites_excluded": excl["site_id"].tolist(),
    "fallback_sites": orders.loc[orders["status"] == "fallback_101", "site_id"].tolist(),
    "fixed_order_sites": extra.loc[extra["fixed_by_budget"].astype(bool), "site_id"].tolist(),
    "order_counts": orders.loc[orders["status"] != "excluded", "order"].value_counts().to_dict(),
    "convergence_warnings_chosen_fits": conv_total,
    "one_step_check": osc,
    "n_test_rows": int(len(preds)),
    "fit_wall_seconds": round(fit_wall, 1),
    "runtime_s": round(time.time() - T_START, 1),
}
write_json(C.METRICS / "metrics_ts.json", meta)
print(json.dumps({k: meta[k] for k in ("sites_completed", "sites_excluded", "fallback_sites", "order_counts",
                                       "convergence_warnings_chosen_fits", "one_step_check")}, indent=1))
log(f"- rows: {len(preds):,} test rows over {len(keep)} sites; excluded: {excl['site_id'].tolist() or 'none'}; "
    f"fallback_101: {meta['fallback_sites'] or 'none'}")
log(f"- SARIMA test RMSE {M['sarima']['rmse']:.3f} MAE {M['sarima']['mae']:.3f}; "
    f"Prophet test RMSE {M['prophet']['rmse']:.3f} MAE {M['prophet']['mae']:.3f} "
    f"(persistence reference RMSE {M_pers['rmse']:.3f})")
log(f"- orders chosen: {meta['order_counts']}; convergence warnings on chosen fits: {conv_total}")
log(f"- one-step check at {osc['site_id']}: max |diff| sarima {osc['max_abs_diff_sarima']:.2e}, prophet {osc['max_abs_diff_prophet']:.2e}")
log("- note: SARIMA includes a constant (trend='c') because d=0; the spec doesn't name a trend term.")
log("- note: Lane B writes no test-once flags (none in the lane contract or the ownership row); the order is picked by AIC on train+val before any test prediction is made.")
log(f"- timings: fitting wall {fit_wall:.1f}s, notebook {time.time() - T_START:.1f}s")

# %% [markdown]
# ## 7. Gate 6

# %%
from src.checks import gate6
try:
    _ = gate6()
except Exception:
    status("GATE 6 FAIL")
    log(f"- Gate 6 FAIL at {_now()}")
    raise
status("GATE 6 PASS")
log(f"- Gate 6 PASS at {_now()}; total runtime {time.time() - T_START:.1f}s")
status("DONE")
