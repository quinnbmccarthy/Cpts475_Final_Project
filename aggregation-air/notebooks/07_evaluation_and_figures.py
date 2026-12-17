# %% [markdown]
# # 07 · Join, evaluation, drivers, scorecard and figures
# **Aggregation Air** (Quinn McCarthy, Itay Shemesh)
#
# This notebook runs after Lanes A, B and C have passed Gates 5, 6, 3 and 7. It covers tasks T19–T21:
#
# 1. Merge the four lane metrics files into one `metrics.json`. Every number in the report and slides comes from that file.
# 2. Score models 1–6 on the full test set, and all 8 models on the 18-site panel. Both tables include a
#    **persistence reference** (tomorrow = today, i.e. `pm25_lag1`). The reference isn't a model and is never the champion.
# 3. Break the errors down by season, by region and for extreme days (PM2.5 ≥ 35.5 µg/m³).
# 4. Look for drivers: permutation importance on the champion, a robust OLS on train, and Spearman correlations.
# 5. Score the five success criteria from the proposal and record the four failure conditions.
# 6. Draw the evaluation figures and the block diagram of the pipeline as it was built.
#
# The champion is the model among 1–6 with the lowest **validation** RMSE. It was fixed before anyone looked at test scores.
# This notebook never scores a model on test under a new configuration. The champion is refit once with its
# recorded configuration so that permutation importance can be computed, and the refit is checked against the stored test predictions.
#
# The last cell runs **Gate 8**.

# %%
from src.checks import gate0
_ = gate0("07_evaluation_and_figures")

# %%
import json
import time

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from src import config as C
from src import features as F
from src.io import read_json, write_csv, write_json, save_fig
from src.metrics import regression_metrics
from src.models import REG_MODELS, TS_MODELS, CLF_MODELS, MODEL_LABELS, load_features, load_panel

T_START = time.time()
C.ensure_dirs()
pd.set_option("display.width", 160)

# Okabe-Ito: a colorblind-safe qualitative palette
OI = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#F0E442", "#000000", "#999999"]
MODEL_COLORS = {"baseline": "#999999", "linear": "#56B4E9", "ridge": "#0072B2", "rf": "#009E73",
                "histgb": "#CC79A7", "xgb": "#D55E00", "sarima": "#E69F00", "prophet": "#F0E442",
                "persistence": "#000000", "logistic": "#0072B2"}
LABELS = {**MODEL_LABELS, "persistence": "Persistence reference (t−1)"}
plt.rcParams.update({"font.size": 11, "axes.labelsize": 12, "axes.titlesize": 13, "legend.fontsize": 10,
                     "xtick.labelsize": 11, "ytick.labelsize": 11, "figure.dpi": 100})
UNIT = "µg/m³"

# %% [markdown]
# ## 1. Load every lane's outputs (T19)

# %%
df, FEATURES = load_features()
panel = load_panel()
m_data = read_json(C.METRICS / "metrics_data.json")
m_feat = read_json(C.METRICS / "metrics_features.json")
m_reg = read_json(C.METRICS / "metrics_regression.json")
m_ts = read_json(C.METRICS / "metrics_ts.json")
m_eda = read_json(C.METRICS / "metrics_eda.json")
m_clf = read_json(C.METRICS / "metrics_clf.json")

pr = pd.read_parquet(C.TABLES / "preds_regression.parquet")
pts = pd.read_parquet(C.TABLES / "preds_ts.parquet")
pts["site_id"] = pts["site_id"].astype(str)
clf = pd.read_parquet(C.TABLES / "clf_preds.parquet")
excluded = pd.read_csv(C.TABLES / "ts_excluded_sites.csv", dtype={"site_id": str})

test = df[df["split"] == "test"].reset_index(drop=True)
assert len(pr) == len(test) and (pr["site_id"].values == test["site_id"].values).all()
pr["date"] = pd.to_datetime(pr["date"])
pr["persistence"] = test["pm25_lag1"].to_numpy(float)   # never imputed: rows without pm25_lag1 were dropped in nb 03
pr["season"] = [C.SEASON_NAMES[s] for s in C.season_of_month(pr["date"].dt.month)]
print(f"test rows {len(pr):,}; panel prediction rows {len(pts):,}; classification rows {len(clf):,}")

# %% [markdown]
# ## 2. Champion and full-test metrics (models 1–6)
# The champion was chosen by Lane A on validation RMSE. This cell re-derives it from the validation scores
# and stops if the two disagree.

# %%
val_rmse = {m: m_reg["models"][m]["val"]["rmse"] for m in REG_MODELS}
champ = min(REG_MODELS, key=val_rmse.get)
assert champ == m_reg["champion_candidate"], (champ, m_reg["champion_candidate"])
REF = REG_MODELS + ["persistence"]
full_test = {m: regression_metrics(pr["y"], pr[m]) for m in REF}
lowest_test = min(REG_MODELS, key=lambda m: full_test[m]["rmse"])
full_tbl = pd.DataFrame(full_test).T.loc[REF, ["rmse", "mae", "r2", "mape", "medae", "n"]]
full_tbl.insert(0, "val_rmse", [val_rmse.get(m, np.nan) for m in REF])
full_tbl.index = [LABELS[m] for m in REF]
write_csv(C.TABLES / "eval_full_test.csv", full_tbl.reset_index(names="model"))
print(f"champion (lowest validation RMSE): {champ}; lowest test RMSE among 1–6: {lowest_test}")
full_tbl.round(4)

# %% [markdown]
# ## 3. Panel metrics (all 8 models)
# SARIMA and Prophet fit one model per site, so they only run on the panel: the 2 most complete sites per
# region, minus any site Lane B had to exclude. Models 1–6 and the persistence reference are scored on
# exactly the same site-days.

# %%
pan = pts.merge(pr[["site_id", "date", "y", *REF]].rename(columns={"y": "y_reg"}), on=["site_id", "date"], how="left")
assert pan[REF].notna().all().all(), "every panel row must have a full-test prediction"
assert np.allclose(pan["y"], pan["y_reg"], atol=1e-12)
PANEL_MODELS = REG_MODELS + TS_MODELS + ["persistence"]
panel_metrics = {m: regression_metrics(pan["y"], pan[m]) for m in PANEL_MODELS}
panel_tbl = pd.DataFrame(panel_metrics).T.loc[PANEL_MODELS, ["rmse", "mae", "r2", "mape", "medae", "n"]]
panel_tbl.index = [LABELS[m] for m in PANEL_MODELS]
write_csv(C.TABLES / "eval_panel.csv", panel_tbl.reset_index(names="model"))
panel_sites_used = sorted(pan["site_id"].unique())
print(f"panel: {len(panel_sites_used)} sites, {len(pan):,} site-days; excluded: {excluded['site_id'].tolist()}")
panel_tbl.round(4)

# %% [markdown]
# ## 4. Segments: season, region and extreme days (T19)
# The test period is July–December 2024, so it holds summer, fall and one winter month (December).

# %%
def seg_table(by):
    rows = []
    for key, g in pr.groupby(by, sort=True):
        for m in REF:
            r = regression_metrics(g["y"], g[m])
            rows.append({"segment": key, "model": m, "rmse": r["rmse"], "mae": r["mae"], "n": r["n"]})
    return pd.DataFrame(rows)


seg_season = seg_table("season")
seg_region = seg_table("region")
pr["extreme"] = np.where(pr["y"] >= C.UNHEALTHY, "extreme (≥ 35.5)", "not extreme")
seg_extreme = seg_table("extreme")
for name, t in (("season", seg_season), ("region", seg_region), ("extreme", seg_extreme)):
    write_csv(C.TABLES / f"eval_segments_{name}.csv", t)
segments = {name: {str(seg): {r.model: {"rmse": float(r.rmse), "mae": float(r.mae), "n": int(r.n)}
                              for r in g.itertuples()} for seg, g in t.groupby("segment")}
            for name, t in (("season", seg_season), ("region", seg_region), ("extreme", seg_extreme))}
seg_extreme.pivot(index="model", columns="segment", values="rmse").loc[REF].round(3)

# %% [markdown]
# ## 5. Drivers (T19)
# ### 5a. Permutation importance on the champion
# The champion is refit on train + validation with the configuration recorded in its test-once flag, using
# Lane A's core budget so the fit is the same. Its predictions on the test sample are compared with the
# stored ones before any importance is computed. Importance is the rise in RMSE when one feature is shuffled,
# averaged over 5 shuffles of a 20,000-row test sample (seed 42). Because the 14 PM2.5 lag and rolling
# features carry overlapping information, shuffling one at a time understates them, so they are also
# shuffled together as one group.

# %%
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

assert champ != "baseline", "permutation importance needs a feature-based champion"
cfg = m_reg["models"][champ]["config"]
flag = read_json(C.FLAGS / f"test_A_{champ}.json")
assert flag["config"] == cfg, "champion config differs from its test-once flag"
CORES_A = C.CORES["A"]


def build_final(model, cfg):
    """Same estimators as notebook 04 (final refit: no early stopping)."""
    if model == "linear":
        return make_pipeline(StandardScaler(), LinearRegression())
    if model == "ridge":
        return make_pipeline(StandardScaler(), Ridge(alpha=cfg["alpha"], random_state=C.SEED))
    if model == "rf":
        return RandomForestRegressor(n_estimators=cfg["n_estimators"], max_depth=cfg["max_depth"],
                                     min_samples_leaf=cfg["min_samples_leaf"], n_jobs=CORES_A, random_state=C.SEED)
    if model == "histgb":
        return HistGradientBoostingRegressor(learning_rate=cfg["learning_rate"], max_leaf_nodes=cfg["max_leaf_nodes"],
                                             max_iter=cfg["max_iter"], early_stopping=False, random_state=C.SEED)
    if model == "xgb":
        return XGBRegressor(tree_method="hist", nthread=CORES_A, max_depth=cfg["max_depth"],
                            learning_rate=cfg["learning_rate"], n_estimators=cfg["n_estimators"],
                            subsample=cfg["subsample"], random_state=C.SEED)
    raise ValueError(model)


dtype = np.float64 if champ in ("linear", "ridge") else np.float32
trval = df["split"].isin(["train", "val"]).to_numpy()
X_all = df[FEATURES].to_numpy(dtype)
y_all = df["pm25"].to_numpy(float)
t = time.time()
est = build_final(champ, cfg).fit(X_all[trval], y_all[trval])
refit_s = time.time() - t
X_test = test[FEATURES].to_numpy(dtype)
y_test = test["pm25"].to_numpy(float)
del X_all
rng = np.random.default_rng(C.SEED)
samp = np.sort(rng.choice(len(test), size=min(20_000, len(test)), replace=False))
Xs, ys = X_test[samp], y_test[samp]
refit_diff = float(np.max(np.abs(est.predict(Xs) - pr[champ].to_numpy(float)[samp])))
print(f"champion refit {refit_s:.1f}s; max |refit − stored prediction| on the sample = {refit_diff:.2e}")
assert refit_diff <= 1e-4, "refit does not reproduce the stored champion predictions"

t = time.time()
pi = permutation_importance(est, Xs, ys, scoring="neg_root_mean_squared_error", n_repeats=5,
                            random_state=C.SEED, n_jobs=1)
perm = (pd.DataFrame({"feature": FEATURES, "importance": pi.importances_mean, "std": pi.importances_std})
        .sort_values("importance", ascending=False).reset_index(drop=True))
perm["rank"] = np.arange(1, len(perm) + 1)

base_rmse = float(np.sqrt(np.mean((est.predict(Xs) - ys) ** 2)))
hist_idx = [FEATURES.index(f) for f in F.PM25_HISTORY]
grng = np.random.default_rng(C.SEED)
drops = []
for _ in range(5):
    Xp = Xs.copy()
    Xp[:, hist_idx] = Xs[grng.permutation(len(Xs))][:, hist_idx]  # one shared row order keeps the group intact
    drops.append(float(np.sqrt(np.mean((est.predict(Xp) - ys) ** 2))) - base_rmse)
grouped = {"features": F.PM25_HISTORY, "importance": float(np.mean(drops)), "std": float(np.std(drops)),
           "sample_rmse": base_rmse}
print(f"permutation importance {time.time()-t:.1f}s; grouped PM2.5 history: +{grouped['importance']:.3f} RMSE")
write_csv(C.TABLES / "eval_permutation_importance.csv", perm)
del est, Xs, X_test
import gc; gc.collect()
perm.head(15).round(4)

# %% [markdown]
# ### 5b. Robust OLS on the training rows
# PM2.5 is regressed on every feature, using train rows only. One region dummy is dropped (`drop_first`),
# and so are zero-variance columns and exact duplicate columns (some missing-value flags are identical by
# construction). Standard errors are heteroskedasticity-robust (HC1). With 215k rows almost any non-zero
# effect is "significant", so the coefficients and effect sizes matter more than the p-values.

# %%
import statsmodels.api as sm

tr = df[df["split"] == "train"]
Xo = tr[FEATURES].astype(float)
region_cols = [c for c in F.REGION_FEATURES if c in Xo]
dropped = {"drop_first_region": region_cols[0]}
Xo = Xo.drop(columns=region_cols[0])
zero_var = [c for c in Xo if Xo[c].std() == 0]
Xo = Xo.drop(columns=zero_var)
dup = Xo.T.duplicated()
dup_cols = Xo.columns[dup.values].tolist()
Xo = Xo.loc[:, ~dup.values]
dropped.update({"zero_variance": zero_var, "duplicate_columns": dup_cols})
t = time.time()
ols = sm.OLS(tr["pm25"].astype(float), sm.add_constant(Xo)).fit(cov_type="HC1")
ols_tbl = pd.DataFrame({"feature": ols.params.index, "coef": ols.params.values, "se_hc1": ols.bse.values,
                        "t": ols.tvalues.values, "p": ols.pvalues.values}).query("feature != 'const'")
write_csv(C.TABLES / "eval_ols.csv", ols_tbl)
print(f"OLS: {len(Xo.columns)} regressors, R² {ols.rsquared:.4f}, {time.time()-t:.1f}s; dropped {dropped}")
ols_p = dict(zip(ols_tbl["feature"], ols_tbl["p"]))

# %% [markdown]
# ### 5c. Spearman correlations (train rows)
# Each base feature against PM2.5 on day *t*. Rank correlation is used because PM2.5 is right-skewed.

# %%
from scipy.stats import spearmanr

sp_rows = []
for f in F.BASE_FEATURES:
    if f in F.REGION_FEATURES:
        continue
    v = F.pre_imputation(tr, f)
    ok = v.notna()
    rho, p = spearmanr(v[ok], tr.loc[ok, "pm25"])
    sp_rows.append({"feature": f, "rho": float(rho), "p": float(p), "n": int(ok.sum())})
spear = pd.DataFrame(sp_rows).sort_values("rho", key=np.abs, ascending=False)
write_csv(C.TABLES / "eval_spearman.csv", spear)
spear.round(4)

# %% [markdown]
# ### 5d. Criterion 4 count
# A feature counts as a driver if it is in the champion's top 10 by permutation importance, its importance is
# positive, and its robust OLS p-value is below 0.05. The count is made twice:
# - over all features;
# - over the features left after removing the PM2.5 lag and rolling features and their missing-value flags.
#   The top 10 is re-ranked within that set. **The verdict uses this second count**, because "PM2.5 yesterday
#   predicts PM2.5 today" is not an environmental or temporal driver.

# %%
HIST = set(F.PM25_HISTORY) | {f"{h}_missing" for h in F.PM25_HISTORY}


def driver_count(candidates):
    top = perm[perm["feature"].isin(candidates)].head(10)
    hits = [r.feature for r in top.itertuples() if r.importance > 0 and ols_p.get(r.feature, 1.0) < 0.05]
    return top["feature"].tolist(), hits


top_all, hits_all = driver_count(set(FEATURES))
top_env, hits_env = driver_count(set(FEATURES) - HIST)
# Stricter reading, for transparency: the top 10 over ALL features, with the history features then removed
strict_hits = [f for f in hits_all if f not in HIST]
print("strict reading (top 10 overall, history removed):", strict_hits)
print("all features      top 10:", top_all, "\n  counted:", hits_all)
print("excluding history top 10:", top_env, "\n  counted:", hits_env)

# %% [markdown]
# ## 6. Scorecard and failure conditions (T19)
# Each criterion is quoted word for word from the proposal, with its bold label.

# %%
base_t, ch_t = full_test["baseline"], full_test[champ]
test_mean = float(pr["y"].mean())
kw = m_eda["kruskal"]
CRITERIA = [
    (1, "Variance Explained Target",
     "The top-performing predictive model achieves R² ≥ 0.85 on the unobserved chronological test set.",
     "Champion test R²", ch_t["r2"], ">= 0.85", ch_t["r2"] >= 0.85),
    (2, "Error Reduction Target",
     "The champion model demonstrates at least a 15% reduction in RMSE relative to the historical seasonal baseline model.",
     "(RMSE_base − RMSE_champ) / RMSE_base", (base_t["rmse"] - ch_t["rmse"]) / base_t["rmse"], ">= 0.15",
     (base_t["rmse"] - ch_t["rmse"]) / base_t["rmse"] >= 0.15),
    (3, "Absolute Accuracy Target",
     "MAE remains below 20% of the test set's mean PM2.5 concentration.",
     "MAE_champ / mean(test PM2.5)", ch_t["mae"] / test_mean, "< 0.20", ch_t["mae"] / test_mean < 0.20),
    (4, "Pattern Identification",
     "The analysis successfully isolates at least three statistically significant environmental/temporal features driving elevated pollution levels.",
     "Features in the champion's top 10 permutation importance with robust OLS p < 0.05, excluding PM2.5 lag/rolling features",
     len(hits_env), ">= 3", len(hits_env) >= 3),
    (5, "Spatial-Temporal Insights",
     "Demonstrates statistically significant seasonal and geographic variance across target U.S. regions.",
     "max(Kruskal–Wallis p, season and region)", max(kw["season"]["p"], kw["region"]["p"]), "< 0.05",
     kw["season"]["p"] < 0.05 and kw["region"]["p"] < 0.05),
]
scorecard = [{"id": i, "label": lab, "criterion": crit, "computation": comp, "value": float(val), "target": tgt,
              "verdict": "Met" if ok else "Not met"} for i, lab, crit, comp, val, tgt, ok in CRITERIA]
sc = pd.DataFrame(scorecard)
write_csv(C.TABLES / "success_criteria.csv", sc)

empty_regions = m_data["region_failure"]["empty_regions"]
panel_kept = panel[~panel["site_id"].isin(excluded["site_id"])]
panel_empty = sorted(set(C.REGIONS) - set(panel_kept["region"]))
failure = {
    "no_model_beat_baseline": {"occurred": not any(full_test[m]["rmse"] < base_t["rmse"] for m in REG_MODELS[1:]),
                               "detail": {m: full_test[m]["rmse"] for m in REG_MODELS}},
    "test_r2_below_0_50": {"occurred": ch_t["r2"] < 0.50, "detail": {"champion_test_r2": ch_t["r2"]}},
    "region_excluded": {"occurred": bool(empty_regions or panel_empty),
                        "detail": {"cleaned_empty_regions": empty_regions, "panel_empty_regions": panel_empty}},
    "no_coherent_driver_links": {"occurred": len(hits_env) == 0,
                                 "detail": {"criterion4_count_excluding_history": len(hits_env)}},
}
write_csv(C.TABLES / "eval_failure_conditions.csv",
          pd.DataFrame([{"condition": k, "occurred": v["occurred"], "detail": json.dumps(v["detail"], default=float)}
                        for k, v in failure.items()]))
sc[["id", "label", "value", "target", "verdict"]]

# %% [markdown]
# ## 7. Test-case windows (T20)
# - **Peak week:** the 7-day window in the test period with the highest mean of the national daily mean.
# - **Ordinary fortnight:** among the 14-day windows that fall inside November–December 2024, the one whose mean
#   is closest to the median of all such windows. Ties go to the earliest window.

# %%
nat = pr.groupby("date")[["y", *REF]].mean()
roll7 = nat["y"].rolling(7).mean().dropna()
peak_end = roll7.idxmax()
peak = nat.loc[pd.Timestamp(peak_end) - pd.Timedelta(days=6): peak_end]
nd = nat.loc["2024-11-01":"2024-12-31", "y"]
r14 = nd.rolling(14).mean().dropna()
ord_end = (r14 - r14.median()).abs().idxmin()
ordinary = nat.loc[pd.Timestamp(ord_end) - pd.Timedelta(days=13): ord_end]
windows = {}
for name, w in (("peak_7day", peak), ("ordinary_14day", ordinary)):
    windows[name] = {"start": str(w.index.min().date()), "end": str(w.index.max().date()),
                     "mean_national_pm25": float(w["y"].mean()),
                     "rmse_national_mean": {m: float(np.sqrt(np.mean((w[m] - w["y"]) ** 2))) for m in REF}}
    sub = pr[(pr["date"] >= w.index.min()) & (pr["date"] <= w.index.max())]
    windows[name]["site_level"] = {m: regression_metrics(sub["y"], sub[m]) for m in REF}
print(json.dumps({k: (v["start"], v["end"], round(v["mean_national_pm25"], 2)) for k, v in windows.items()}))

# %% [markdown]
# ## 8. Figures (T20)

# %%
FIGS = []


def save(fig, name):
    save_fig(fig, C.FIGURES / name, dpi=C.FIG_DPI)
    FIGS.append(name)


# Observed vs predicted, champion (hexbin: 43k points overplot as a scatter)
fig, ax = plt.subplots(figsize=(7, 6.2))
lim = [0, float(np.percentile(np.r_[pr["y"], pr[champ]], 99.9))]
inside = (pr["y"] <= lim[1]) & (pr[champ] <= lim[1]) & (pr[champ] >= 0)
hb = ax.hexbin(pr.loc[inside, "y"], pr.loc[inside, champ], gridsize=60, extent=(0, lim[1], 0, lim[1]),
               bins="log", cmap="viridis", mincnt=1)
ax.text(0.98, 0.02, f"{int((~inside).sum())} of {len(pr):,} site-days beyond {lim[1]:.0f} {UNIT} not shown",
        transform=ax.transAxes, ha="right", va="bottom", fontsize=9)
ax.plot(lim, lim, color="#D55E00", lw=1.5, label="Perfect forecast (y = x)")
ax.set_xlim(lim); ax.set_ylim(lim)
ax.set_xlabel(f"Observed PM2.5 ({UNIT})"); ax.set_ylabel(f"Predicted PM2.5 ({UNIT})")
ax.set_title(f"Observed vs predicted, {LABELS[champ]} (test, Jul–Dec 2024)")
fig.colorbar(hb, ax=ax, label="Site-days per cell (log scale)")
ax.legend(loc="upper left")
save(fig, "eval_obs_vs_pred.png")

# %%
# Residual time series at 3 panel sites from different regions
picks = []
for reg in ("West", "Northeast", "Southeast"):
    s = panel_kept[panel_kept["region"] == reg]["site_id"]
    if len(s):
        picks.append((reg, s.iloc[0]))
fig, axes = plt.subplots(len(picks), 1, figsize=(11, 2.6 * len(picks)), sharex=True)
for ax, (reg, sid) in zip(np.atleast_1d(axes), picks):
    g = pr[pr["site_id"] == sid].sort_values("date")
    ax.axhline(0, color="#999999", lw=1)
    ax.plot(g["date"], g["y"] - g[champ], color=OI[0], lw=1.2, label=f"{LABELS[champ]} residual")
    ax.plot(g["date"], g["y"] - g["baseline"], color=OI[1], lw=1, alpha=0.8, label="Seasonal baseline residual")
    ax.set_ylabel(f"Obs − pred ({UNIT})")
    ax.set_title(f"Site {sid} ({reg})", fontsize=12)
np.atleast_1d(axes)[0].legend(loc="upper right", ncol=2)
np.atleast_1d(axes)[-1].set_xlabel("Date (2024)")
fig.suptitle("Residuals over the test period", y=1.0)
fig.tight_layout()
save(fig, "eval_residuals_sites.png")

# %%
# RMSE and MAE by model: full test (1–6) and panel (all 8)
fig, axes = plt.subplots(1, 2, figsize=(14, 5.2), gridspec_kw={"width_ratios": [7, 9]})
for ax, (title, tab, models) in zip(axes, ((f"Full test set ({pr['site_id'].nunique()} sites)", full_test, REF),
                                          (f"Panel ({len(panel_sites_used)} sites)", panel_metrics, PANEL_MODELS))):
    xs = np.arange(len(models))
    ax.bar(xs - 0.2, [tab[m]["rmse"] for m in models], 0.4, color=OI[0], label="RMSE")
    ax.bar(xs + 0.2, [tab[m]["mae"] for m in models], 0.4, color=OI[1], label="MAE")
    ax.set_xticks(xs, [LABELS[m].replace(" reference (t−1)", "\n(t−1, reference)") for m in models], rotation=35, ha="right")
    ax.set_ylabel(f"Error ({UNIT})"); ax.set_title(title); ax.legend()
fig.suptitle("Next-day PM2.5 forecast error by model (test, Jul–Dec 2024)")
fig.tight_layout()
save(fig, "eval_rmse_mae_bar.png")

# %%
# Error by season and by region
SHOW = ["baseline", "ridge", champ, "persistence"] if champ != "ridge" else ["baseline", "linear", "ridge", "persistence"]
for name, t, order in (("season", seg_season, [s for s in C.SEASON_NAMES if s in set(seg_season["segment"])]),
                       ("region", seg_region, sorted(set(seg_region["segment"])))):
    fig, ax = plt.subplots(figsize=(12 if name == "region" else 8, 5))
    w = 0.8 / len(SHOW)
    xs = np.arange(len(order))
    for i, m in enumerate(SHOW):
        vals = t[t["model"] == m].set_index("segment").loc[order, "rmse"]
        ax.bar(xs + (i - (len(SHOW) - 1) / 2) * w, vals, w, color=MODEL_COLORS[m], label=LABELS[m],
               edgecolor="black" if m == "persistence" else None, linewidth=0.6)
    ax.set_xticks(xs, order, rotation=25 if name == "region" else 0, ha="right" if name == "region" else "center")
    ax.set_ylabel(f"RMSE ({UNIT})"); ax.set_xlabel(name.capitalize())
    ax.set_title(f"Test RMSE by {name}")
    ax.legend()
    fig.tight_layout()
    save(fig, f"eval_error_by_{name}.png")

# %%
# Feature importance (top 15 + the grouped PM2.5 history)
top = perm.head(15).iloc[::-1]
fig, ax = plt.subplots(figsize=(9, 7))
ax.barh(top["feature"], top["importance"], xerr=top["std"], color=OI[0], label="Single feature shuffled")
ax.barh(["ALL PM2.5 lags + rolling (grouped)"], [grouped["importance"]], xerr=[grouped["std"]], color=OI[3],
        label="14 PM2.5 history features shuffled together")
ax.set_xlabel(f"Increase in RMSE when shuffled ({UNIT})")
ax.set_ylabel("Feature")
ax.set_title(f"Permutation importance, {LABELS[champ]} (20,000 test rows, 5 repeats)")
ax.legend(loc="lower right")
fig.tight_layout()
save(fig, "eval_feature_importance.png")

# %%
# ROC and PR curves for the Unhealthy class (test)
from sklearn.metrics import roc_curve, precision_recall_curve

ct = clf[clf["split"] == "test"]
fig, axes = plt.subplots(1, 2, figsize=(13, 5.5))
for m, col in zip(CLF_MODELS, (OI[7], OI[0], OI[2], OI[3])):
    s = ct[f"score_{m}"].to_numpy(float)
    fpr, tpr, _ = roc_curve(ct["y"], s)
    p, r, _ = precision_recall_curve(ct["y"], s)
    mt = m_clf["models"][m]["test"]
    lab = "Persistence (t−1 PM2.5)" if m == "persistence" else MODEL_LABELS.get(m, m)
    axes[0].plot(fpr, tpr, color=col, lw=1.6, label=f"{lab} (AUC {mt['roc_auc']:.3f})")
    axes[1].plot(r, p, color=col, lw=1.6, label=f"{lab} (AP {mt['pr_auc']:.3f})")
pos_rate = float(ct["y"].mean())
axes[0].plot([0, 1], [0, 1], ls="--", color="#999999", label="Chance")
axes[1].axhline(pos_rate, ls="--", color="#999999", label=f"Positive rate ({pos_rate:.4f})")
axes[0].set_xlabel("False positive rate"); axes[0].set_ylabel("True positive rate"); axes[0].set_title("ROC curve")
axes[1].set_xlabel("Recall (Unhealthy)"); axes[1].set_ylabel("Precision (Unhealthy)"); axes[1].set_title("Precision–recall curve")
for ax in axes:
    ax.legend(loc="lower right" if ax is axes[0] else "upper right", fontsize=9)
fig.suptitle("Unhealthy-day classification (PM2.5 ≥ 35.5 µg/m³), test Jul–Dec 2024")
fig.tight_layout()
save(fig, "eval_roc_pr.png")

# %%
# Test-case windows: national daily mean, observed vs forecasts
for name, w, title in (("peak_7day", peak, "Peak week"), ("ordinary_14day", ordinary, "Ordinary fortnight")):
    fig, ax = plt.subplots(figsize=(10, 4.8))
    ax.plot(w.index, w["y"], color="black", lw=2.4, marker="o", label="Observed")
    for m in ("baseline", champ, "persistence"):
        ax.plot(w.index, w[m], color=MODEL_COLORS[m] if m != "persistence" else OI[5], lw=1.6, marker=".",
                ls="--" if m == "persistence" else "-", label=LABELS[m])
    ax.set_xlabel("Date"); ax.set_ylabel(f"Mean PM2.5 across sites ({UNIT})")
    ax.set_title(f"{title}: {windows[name]['start']} to {windows[name]['end']} (national daily mean)")
    ax.legend()
    fig.autofmt_xdate()
    fig.tight_layout()
    save(fig, f"eval_window_{name}.png")

# %% [markdown]
# ## 9. Block diagram of the pipeline as implemented (T21)
# Drawn with matplotlib, the diagram route recorded at Gate 1 (Graphviz `dot` is not installed).

# %%
routes = read_json(C.ROUTES_FILE)
n_final = m_data["subset"]["rows_selected"]
boxes = [  # (x, y, w, h, text, color)
    (0.02, 0.78, 0.20, 0.16, "EPA AirData\n32 daily zips 2021–2024\nPM2.5, O3, CO, NO2, SO2,\ntemp, wind, RH", "#E8F1FA"),
    (0.27, 0.78, 0.21, 0.16, f"01 Load and clean\ncontiguous US, dedup a→d,\noutliers, ≥85% complete,\nsubset → {n_final:,} rows", "#E8F1FA"),
    (0.53, 0.78, 0.20, 0.16, "Covariates\nduration choice, wind u/v,\nsite → county fallback join", "#E8F1FA"),
    (0.78, 0.78, 0.20, 0.16, f"03 Features\nlags 1–7, rolling 3/7 (shift 1),\nt−1 covariates, calendar,\ntrain medians + flags ({len(FEATURES)})", "#E8F1FA"),
    (0.78, 0.53, 0.20, 0.15, "Chronological split\ntrain 2021-01 → 2023-06\nval 2023-07 → 2024-06\ntest 2024-07 → 2024-12", "#FFF4E0"),
    (0.53, 0.53, 0.20, 0.15, "Lane A · 04 Regression\nbaseline, linear, ridge,\nRF, HistGB, XGBoost\n(tune on val, test once)", "#E6F5EE"),
    (0.27, 0.53, 0.21, 0.15, "Lane B · 05 Time series\nSARIMA + Prophet\n18-site panel, one-step", "#E6F5EE"),
    (0.02, 0.53, 0.20, 0.15, "Lane C · 02 EDA + 06\nclassification ≥ 35.5\n(persistence, logistic,\nRF, XGBoost)", "#E6F5EE"),
    (0.27, 0.27, 0.46, 0.15, "07 Join + evaluation\nmetrics.json · full test + panel + persistence reference\nsegments · drivers (permutation, robust OLS, Spearman)\nscorecard · failure conditions · figures", "#F6E8F1"),
    (0.02, 0.03, 0.30, 0.14, "Report (PDF, 23 sections)\npandoc → HTML → headless Chrome", "#F0F0F0"),
    (0.36, 0.03, 0.28, 0.14, "Slides (.pptx, 15 slides)\npython-pptx", "#F0F0F0"),
    (0.68, 0.03, 0.30, 0.14, "Reproducibility re-run\nall notebooks → outputs_rerun/\nGate 11 compares metrics", "#F0F0F0"),
]
arrows = [((0.22, 0.86), (0.27, 0.86)), ((0.48, 0.86), (0.53, 0.86)), ((0.73, 0.86), (0.78, 0.86)),
          ((0.88, 0.78), (0.88, 0.68)), ((0.63, 0.725), (0.63, 0.68)), ((0.375, 0.725), (0.375, 0.68)),
          ((0.12, 0.725), (0.12, 0.68)), ((0.63, 0.53), (0.63, 0.42)), ((0.375, 0.53), (0.375, 0.42)),
          ((0.12, 0.53), (0.30, 0.42)), ((0.40, 0.27), (0.17, 0.17)), ((0.50, 0.27), (0.50, 0.17)),
          ((0.60, 0.27), (0.83, 0.17))]
fig, ax = plt.subplots(figsize=(14, 8.5))
ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
from matplotlib.patches import FancyBboxPatch
for x, y, w, h, text, col in boxes:
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.005,rounding_size=0.01", fc=col, ec="#333333", lw=1.2))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=10.5)
# the split feeds all three lanes through one bus line between the rows, so no arrow crosses a box
ax.plot([0.83, 0.83, 0.12], [0.68, 0.725, 0.725], color="#333333", lw=1.3)
for (x0, y0), (x1, y1) in arrows:
    ax.annotate("", xy=(x1, y1), xytext=(x0, y0), arrowprops=dict(arrowstyle="-|>", color="#333333", lw=1.3))
ax.text(0.5, 0.985, "Aggregation Air: pipeline as implemented (validation gates 0–11 at every step)",
        ha="center", va="top", fontsize=14, weight="bold")
ax.text(0.5, 0.235, "Gate 8 → metrics frozen", ha="center", fontsize=10, style="italic")
save(fig, "block_diagram.png")

# %% [markdown]
# ## 10. Merge everything into `metrics.json`
# `display` holds the exact strings the report and slides must use for the headline numbers. Gates 9 and 10
# search the documents for these strings.

# %%
fmt2 = lambda x: f"{x:.2f}"
fmt3 = lambda x: f"{x:.3f}"
display = {
    "cleaned_rows": f"{n_final:,}", "modeling_rows": f"{m_feat['modeling_rows']:,}",
    "champion_name": LABELS[champ],
    "champion_test_r2": fmt3(ch_t["r2"]), "champion_test_rmse": fmt2(ch_t["rmse"]),
    "champion_test_mae": fmt2(ch_t["mae"]), "baseline_test_rmse": fmt2(base_t["rmse"]),
    "verdicts": {r["label"]: r["verdict"] for r in scorecard},
}
metrics = {
    "_meta": {"cores": C.AA_CORES, "notebook": "07_evaluation_and_figures", "run_mode": C.RUN_MODE,
              "lane_cores": {"A": m_reg["_meta"]["cores"], "B": m_ts["_meta"]["cores"],
                             "C_eda": m_eda["_meta"]["cores"], "C_clf": m_clf["_meta"]["cores"]}},
    "data": {"raw_rows": m_data["raw"]["rows"], "raw_columns": m_data["raw"]["columns"],
             "cleaned_rows": n_final, "sites": int(df["site_id"].nunique()),
             "regions": sorted(df["region"].unique().tolist()), "modeling_rows": m_feat["modeling_rows"],
             "n_features": m_feat["n_features"], "cleaning": {k: m_data[k] for k in ("dedup", "outliers", "completeness", "subset")},
             "match_rates": m_data.get("match_rates")},
    "splits": m_feat["splits"],
    "split_dates": m_feat["split_dates"],
    "lanes": {"regression": m_reg, "ts": m_ts, "eda": m_eda, "clf": m_clf},
    "full_test": full_test,
    "panel": {"models": panel_metrics, "sites": panel_sites_used, "n_sites": len(panel_sites_used),
              "excluded": excluded.to_dict("records")},
    "champion": {"model": champ, "label": LABELS[champ], "chosen_by": "lowest validation RMSE among models 1–6",
                 "val": m_reg["models"][champ]["val"], "test": ch_t, "config": cfg,
                 "lowest_test_rmse_model": lowest_test,
                 "another_model_has_lower_test_rmse": lowest_test != champ,
                 "refit_max_abs_diff": refit_diff},
    "segments": segments,
    "drivers": {"permutation": perm.to_dict("records"), "grouped_pm25_history": grouped,
                "ols": {"r2": float(ols.rsquared), "n": int(ols.nobs), "cov_type": "HC1", "dropped": dropped,
                        "coefficients": ols_tbl.to_dict("records")},
                "spearman": spear.to_dict("records"),
                "criterion4": {"top10_all": top_all, "count_all": len(hits_all), "features_all": hits_all,
                               "top10_excl_history": top_env, "count_excl_history": len(hits_env),
                               "features_excl_history": hits_env,
                               "count_excl_history_strict": len(strict_hits), "features_excl_history_strict": strict_hits,
                               "rule": "top 10 by permutation importance within the candidate set, importance > 0, "
                                       "robust OLS p < 0.05; history = PM2.5 lag/rolling features and their flags"}},
    "classification": {"best_model": m_clf["best_model"], "class_balance": m_clf["class_balance"],
                       "models": m_clf["models"]},
    "eda": {"kruskal": kw},
    "scorecard": scorecard,
    "failure_conditions": failure,
    "test_windows": windows,
    "test_mean_pm25": test_mean,
    "figures": sorted(FIGS),
    "display": display,
    "routes": {k: routes[k] for k in ("pdf_route", "pdf_browser", "diagram_route", "map_route")},
    "runtime_s": round(time.time() - T_START, 1),
}
write_json(C.METRICS / "metrics.json", metrics)
print(json.dumps(display, indent=1, ensure_ascii=False))
print(f"runtime {metrics['runtime_s']} s")

# %% [markdown]
# ## Gate 8
# - `metrics.json` has every required key, including the per-split statistics and each lane's `_meta.cores`
# - the champion's RMSE, MAE and R², recomputed from its saved predictions, match to 6 decimal places
# - every verdict follows from its number
# - every figure, including the block diagram, exists at ≥150 dpi

# %%
from src.checks import gate8
_ = gate8()
