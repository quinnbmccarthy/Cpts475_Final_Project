# %% [markdown]
# # 06 · Unhealthy-day classification
# **Aggregation Air** (Quinn McCarthy, Itay Shemesh)
#
# Task T18. The question is whether we can flag, one day ahead, the days when a site's daily mean PM2.5 reaches
# the Unhealthy for Sensitive Groups breakpoint.
#
# - **Label:** "Unhealthy" (1) if PM2.5 on day *t* is ≥ 35.5 µg/m³, otherwise "Healthy" (0).
# - **Inputs:** the same leakage-checked feature list as the regression models: PM2.5 history up to *t−1*,
#   covariates at *t−1*, the calendar of day *t* and site attributes. AQI is **never** an input, and neither is
#   any same-day value. Despite the notebook's name, nothing here is computed from AQI.
# - **Models:**
#   - persistence, whose score is `pm25_lag1`
#   - logistic regression (class-balanced, standardized)
#   - random forest (`balanced_subsample`)
#   - XGBoost (`scale_pos_weight` = negatives / positives in the fitting data)
# - **Protocol:**
#   1. Each model is tuned on validation PR-AUC, with at most 4 configurations.
#   2. The decision threshold is the one that maximizes F1 on validation.
#   3. The chosen configuration is refit on train + validation and scored **once** on test, through the
#      test-once flag, with the validation threshold applied unchanged.
#
# The last cell runs **Gate 7**.

# %%
from src.checks import gate0
_ = gate0("06_aqi_classification")

# %%
import gc, json, time
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from IPython.display import Image, Markdown, display
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_recall_curve
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from src import config as C
from src.io import write_csv, write_json, write_parquet, save_fig, append_line
from src.metrics import best_f1_threshold, classification_metrics, test_once, config_hash
from src.models import CLF_MODELS, MODEL_LABELS, load_features

T_START = time.time()
np.random.seed(C.SEED)
LOG = C.LOGS / "lane_C.md"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600"]   # categorical slots 1-4, fixed model order
plt.rcParams.update({
    "savefig.dpi": C.FIG_DPI, "font.size": 11, "axes.labelsize": 12, "axes.titlesize": 13,
    "xtick.labelsize": 11, "ytick.labelsize": 11, "legend.fontsize": 11, "axes.edgecolor": AXIS,
    "axes.labelcolor": INK, "text.color": INK, "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True,
    "grid.color": GRID, "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True,
})

df, FEATS = load_features()
assert not any("aqi" in f.lower() for f in FEATS) and "pm25" not in FEATS, "leaky feature in list"
df["y"] = (df["pm25"] >= C.UNHEALTHY).astype(np.int8)
tr, va, te = (df["split"] == s for s in ("train", "val", "test"))
X = df[FEATS].to_numpy(np.float32)
y = df["y"].to_numpy()
X_tr, y_tr, X_va, y_va, X_te, y_te = X[tr], y[tr], X[va], y[va], X[te], y[te]
X_trva, y_trva = X[tr | va], y[tr | va]   # refit rows: train + validation
print(f"{len(df):,} rows, {len(FEATS)} features; cores = {C.AA_CORES}")

balance = {}
for s, m in (("train", tr), ("val", va), ("test", te)):
    pos, n = int(y[m].sum()), int(m.sum())
    balance[s] = {"pos": pos, "n": n, "rate": pos / n}
bal_tab = pd.DataFrame(balance).T.reset_index(names="split")
write_csv(C.TABLES / "clf_class_balance.csv", bal_tab)
print(bal_tab.to_string(index=False))
if balance["val"]["pos"] < 30:
    append_line(LOG, f"- WARNING: validation has only {balance['val']['pos']} positives; threshold unstable")

# %% [markdown]
# ## Tuning on validation
# Each configuration is fit on train and scored on validation by PR-AUC (average precision), the right summary
# when positives are well under 1% of rows. Only the best configuration's validation scores are kept. Each
# fitted model is deleted once it has been scored, to stay within the shared memory budget.

# %%
def make_model(key, cfg, y_fit):
    if key == "logistic":
        return make_pipeline(StandardScaler(),
                             LogisticRegression(C=cfg["C"], class_weight="balanced", max_iter=2000, random_state=C.SEED))
    if key == "rf":
        return RandomForestClassifier(n_estimators=cfg["n_estimators"], max_depth=cfg["max_depth"],
                                      min_samples_leaf=cfg["min_samples_leaf"], max_features="sqrt",
                                      class_weight="balanced_subsample", n_jobs=C.AA_CORES, random_state=C.SEED)
    if key == "xgb":
        spw = float((y_fit == 0).sum() / max((y_fit == 1).sum(), 1))
        return XGBClassifier(n_estimators=cfg["n_estimators"], max_depth=cfg["max_depth"],
                             learning_rate=cfg["learning_rate"], subsample=0.8, colsample_bytree=0.8,
                             min_child_weight=cfg["min_child_weight"], scale_pos_weight=spw, tree_method="hist",
                             eval_metric="aucpr", n_jobs=C.AA_CORES, random_state=C.SEED)
    raise KeyError(key)


GRID_CFG = {
    "persistence": [{"score": "pm25_lag1"}],
    "logistic": [{"C": c} for c in (0.01, 0.1, 1.0, 10.0)],
    "rf": [{"n_estimators": 200, "max_depth": md, "min_samples_leaf": msl} for md in (12, 20) for msl in (5, 20)],
    "xgb": [{"n_estimators": 400, "max_depth": 4, "learning_rate": 0.05, "min_child_weight": 1},
            {"n_estimators": 400, "max_depth": 6, "learning_rate": 0.05, "min_child_weight": 1},
            {"n_estimators": 400, "max_depth": 6, "learning_rate": 0.05, "min_child_weight": 10},
            {"n_estimators": 400, "max_depth": 8, "learning_rate": 0.05, "min_child_weight": 10}],
}
assert all(len(v) <= 4 for v in GRID_CFG.values())
assert all(c["max_depth"] in (12, 20) and c["min_samples_leaf"] >= 5 for c in GRID_CFG["rf"])
LAG1_VA = df.loc[va, "pm25_lag1"].to_numpy(float)   # persistence score, float64 as stored
LAG1_TE = df.loc[te, "pm25_lag1"].to_numpy(float)

tuning_rows, best = [], {}
for key in CLF_MODELS:
    for cfg in GRID_CFG[key]:
        t0 = time.time()
        if key == "persistence":
            s_va = LAG1_VA
        else:
            model = make_model(key, cfg, y_tr).fit(X_tr, y_tr)
            s_va = model.predict_proba(X_va)[:, 1]
            del model; gc.collect()
        ap = float(average_precision_score(y_va, s_va))
        secs = time.time() - t0
        tuning_rows.append({"model": key, "config": json.dumps(cfg, sort_keys=True), "val_pr_auc": ap, "fit_seconds": round(secs, 2)})
        write_csv(C.TABLES / "clf_tuning.csv", pd.DataFrame(tuning_rows))
        print(f"{key:12s} {json.dumps(cfg, sort_keys=True):90s} val PR-AUC {ap:.4f}  [{secs:.1f}s]")
        if key not in best or ap > best[key]["val_pr_auc"]:
            best[key] = {"config": cfg, "val_pr_auc": ap, "s_va": s_va}
        else:
            del s_va
        gc.collect()
append_line(LOG, f"- T18 tuning done in {time.time()-T_START:.0f}s: " +
            ", ".join(f"{k} {json.dumps(v['config'], sort_keys=True)} valPR={v['val_pr_auc']:.4f}" for k, v in best.items()))

# %% [markdown]
# ## Threshold on validation, refit on train + validation, score test once
# For each model:
# 1. The F1-maximizing threshold is taken from the validation scores of the model fit on train.
# 2. The model is refit on train + validation with the same configuration. For XGBoost, `scale_pos_weight` is
#    recomputed on the refit rows.
# 3. `test_once` writes or checks the flag **immediately before** the test set is scored, and the validation
#    threshold is applied to the test scores unchanged.

# %%
results, test_scores = {}, {}
for key in CLF_MODELS:
    cfg = best[key]["config"]
    s_va = best[key]["s_va"]
    thr, f1_va = best_f1_threshold(y_va, s_va)
    final_cfg = dict(cfg)
    if key == "xgb":
        final_cfg["scale_pos_weight"] = round(float((y_trva == 0).sum() / (y_trva == 1).sum()), 6)
    final_cfg["fit_rows"] = "train+val" if key != "persistence" else "none"
    final_cfg["threshold"] = thr
    t0 = time.time()
    if key == "persistence":
        flag = test_once("C", key, final_cfg, int(te.sum()))
        s_te = LAG1_TE
    else:
        model = make_model(key, cfg, y_trva).fit(X_trva, y_trva)
        flag = test_once("C", key, final_cfg, int(te.sum()))
        s_te = model.predict_proba(X_te)[:, 1]
        del model; gc.collect()
    test_scores[key] = s_te
    results[key] = {"config": final_cfg, "config_hash": flag["config_hash"], "threshold": thr, "threshold_source": "val",
                    "val": classification_metrics(y_va, s_va, thr), "test": classification_metrics(y_te, s_te, thr),
                    "final_fit_seconds": round(time.time() - t0, 2)}
    print(f"{key:12s} thr={thr:.4f} (val F1 {f1_va:.3f})  test: P={results[key]['test']['precision']:.3f} "
          f"R={results[key]['test']['recall']:.3f} F1={results[key]['test']['f1']:.3f} "
          f"PR-AUC={results[key]['test']['pr_auc']:.3f} ROC-AUC={results[key]['test']['roc_auc']:.3f}")

# %% [markdown]
# ## Results

# %%
rows = []
for key in CLF_MODELS:
    for split in ("val", "test"):
        r = results[key][split]
        rows.append({"model": MODEL_LABELS[key], "split": split, "threshold": results[key]["threshold"],
                     "precision": r["precision"], "recall": r["recall"], "f1": r["f1"], "roc_auc": r["roc_auc"],
                     "pr_auc": r["pr_auc"], "positive_rate": r["positive_rate"],
                     **{k: v for k, v in r["confusion"].items()}, "n": r["n"]})
res_tab = pd.DataFrame(rows)
write_csv(C.TABLES / "clf_results.csv", res_tab.round(6))
best_model = max(CLF_MODELS, key=lambda k: results[k]["val"]["pr_auc"])
print(f"best model by validation PR-AUC: {best_model}")
display(res_tab.round(4))

# %%
preds = pd.concat([df.loc[va, ["site_id", "date", "split", "y"]], df.loc[te, ["site_id", "date", "split", "y"]]],
                  ignore_index=True)
for key in CLF_MODELS:
    preds[f"score_{key}"] = np.concatenate([best[key]["s_va"], test_scores[key]]).astype(float)
write_parquet(C.TABLES / "clf_preds.parquet", preds)
print(preds.shape)

# %% [markdown]
# ### Figure: precision–recall curves on the test set
# Each curve shows the precision–recall trade-off as the threshold moves. The marker is the threshold chosen on
# validation. The dashed line is the test positive rate, which is what a random score would achieve.

# %%
fig, ax = plt.subplots(figsize=(8.5, 6.2))
for i, key in enumerate(CLF_MODELS):
    p, r, _ = precision_recall_curve(y_te, test_scores[key])
    ax.plot(r, p, color=SERIES[i], lw=2, label=f"{MODEL_LABELS[key]} (PR-AUC {results[key]['test']['pr_auc']:.3f})")
    t = results[key]["test"]
    ax.plot(t["recall"], t["precision"], "o", ms=9, color=SERIES[i], mec="white", mew=1.5)
ax.axhline(balance["test"]["rate"], color=INK2, ls="--", lw=1, label=f"Positive rate ({balance['test']['rate']:.3%})")
ax.set_xlim(0, 1); ax.set_ylim(0, 1.02)
ax.set_xlabel("Recall (share of Unhealthy days caught)")
ax.set_ylabel("Precision (share of alarms that were Unhealthy)")
ax.set_title("Precision–recall on the test set (Jul–Dec 2024), PM2.5 ≥ 35.5 µg/m³")
ax.legend(frameon=False, loc="upper right")
save_fig(fig, C.FIGURES / "clf_pr_curves.png", dpi=C.FIG_DPI)
display(Image(filename=str(C.FIGURES / "clf_pr_curves.png")))

# %% [markdown]
# ### Figure: test confusion matrix of the best model (by validation PR-AUC)

# %%
cm = results[best_model]["test"]["confusion"]
M = np.array([[cm["tn"], cm["fp"]], [cm["fn"], cm["tp"]]])
fig, ax = plt.subplots(figsize=(5.8, 5))
ax.imshow(M / M.sum(axis=1, keepdims=True), cmap="Blues", vmin=0, vmax=1)
for i in range(2):
    for j in range(2):
        frac = M[i, j] / M[i].sum()
        ax.text(j, i, f"{M[i, j]:,}\n({frac:.1%} of row)", ha="center", va="center", fontsize=12,
                color="white" if frac > 0.5 else INK)
ax.set_xticks([0, 1]); ax.set_xticklabels(["Healthy", "Unhealthy"])
ax.set_yticks([0, 1]); ax.set_yticklabels(["Healthy", "Unhealthy"])
ax.set_xlabel("Predicted class"); ax.set_ylabel("Observed class (PM2.5 ≥ 35.5 µg/m³)")
ax.grid(False)
ax.set_title(f"{MODEL_LABELS[best_model]}: test confusion matrix\n(threshold {results[best_model]['threshold']:.3f} from validation)")
save_fig(fig, C.FIGURES / "clf_confusion_best.png", dpi=C.FIG_DPI)
display(Image(filename=str(C.FIGURES / "clf_confusion_best.png")))

# %% [markdown]
# ### Summary
# The text below is generated from the computed metrics, so every number in it comes from this run.

# %%
b, pers = results[best_model]["test"], results["persistence"]["test"]
lines = [
    f"- Unhealthy days are rare: {balance['train']['rate']:.2%} of train rows, {balance['val']['rate']:.2%} of validation "
    f"rows and {balance['test']['rate']:.2%} of test rows ({balance['test']['pos']} of {balance['test']['n']:,}).",
    f"- The best model by validation PR-AUC is **{MODEL_LABELS[best_model]}**. On test it reaches PR-AUC {b['pr_auc']:.3f} "
    f"(a random score gets {b['positive_rate']:.3f}), recall {b['recall']:.3f}, precision {b['precision']:.3f} and F1 {b['f1']:.3f}.",
    f"- Persistence (yesterday's PM2.5 ≥ {results['persistence']['threshold']:.1f} µg/m³) gets PR-AUC {pers['pr_auc']:.3f}, "
    f"recall {pers['recall']:.3f} and F1 {pers['f1']:.3f} on test, so the best model "
    + ("improves on it." if b["f1"] > pers["f1"] and b["pr_auc"] > pers["pr_auc"] else "does not clearly beat it on every measure."),
    f"- At the validation threshold, the best model raises {b['confusion']['tp'] + b['confusion']['fp']:,} test alarms: "
    f"{b['confusion']['tp']} correct and {b['confusion']['fp']:,} false. It misses {b['confusion']['fn']} Unhealthy days.",
]
low = [k for k in CLF_MODELS if results[k]["test"]["pr_auc"] < results[k]["test"]["positive_rate"]]
if low:
    lines.append(f"- Finding: test PR-AUC below the positive rate for {', '.join(low)}.")
display(Markdown("\n".join(lines)))

# %%
runtime = time.time() - T_START
metrics = {
    "_meta": {"cores": C.AA_CORES, "notebook": "06_aqi_classification", "run_mode": C.RUN_MODE},
    "class_balance": {k: {"pos": v["pos"], "n": v["n"]} for k, v in balance.items()},
    "models": results,
    "best_model": best_model,
    "features": FEATS,
    "runtime_seconds": round(runtime, 1),
}
write_json(C.METRICS / "metrics_clf.json", metrics)
append_line(LOG, f"- T18 notebook 06: class balance " + "; ".join(f"{k} {v['pos']}/{v['n']}" for k, v in balance.items())
            + f"; best={best_model} test PR-AUC {b['pr_auc']:.4f} recall {b['recall']:.4f} F1 {b['f1']:.4f}; runtime {runtime:.0f}s")
print(f"runtime {runtime:.1f}s")

# %%
from src.checks import gate7
_ = gate7()
