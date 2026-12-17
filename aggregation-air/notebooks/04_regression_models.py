# %% [markdown]
# # 04 · Regression models 1–6
# **Aggregation Air** (Quinn McCarthy, Itay Shemesh)
#
# This notebook covers tasks T12–T14 (Lane A). It forecasts the daily mean PM2.5 at a site one day ahead,
# using the features built in notebook 03. Models are trained in this order, simplest first, and each fit
# is timed:
#
# 1. Seasonal baseline: each site's monthly mean, falling back to the region's monthly mean
# 2. Linear regression on standardized features
# 3. Ridge, with alpha ∈ {0.1, 1, 10, 100}
# 4. Random forest: 200 trees, max_depth ∈ {12, 20, None}, min_samples_leaf ∈ {1, 5}
# 5. HistGradientBoosting: learning_rate ∈ {0.05, 0.1}, max_leaf_nodes ∈ {31, 63}, max_iter ∈ {300, 600}
# 6. XGBoost (hist): max_depth ∈ {6, 8}, learning_rate ∈ {0.05, 0.1}, up to 1,000 rounds,
#    early stopping (50 rounds) on validation
#
# **Protocol.** Every configuration is fit on train and scored on **validation only**. Each result is appended
# to `regression_tuning.csv` as soon as it's scored, and a re-run skips configurations already recorded.
# The notebook keeps no tuning estimators: each one is deleted once it's scored. When tuning is finished,
# each model's best configuration is refit on train + validation and scored once on the test set, through
# the test-once flag. The last cell runs **Gate 5**.

# %%
from src.checks import gate0
_ = gate0("04_regression_models")

# %%
import datetime as dt
import gc
import json
import os
import time

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

from src import config as C
from src.io import append_line, read_json, write_csv, write_json, write_parquet, write_text
from src.metrics import regression_metrics, test_once
from src.models import MODEL_LABELS, REG_MODELS, SeasonalBaseline, load_features

T_START = time.time()
LOG = C.LOGS / "lane_A.md"
TUNING = C.TABLES / "regression_tuning.csv"
CORES = C.AA_CORES
np.random.seed(C.SEED)


def set_status(line: str):
    """Keep the STATUS: lines at the top of the lane log, and the rest of the log below them.
    A new STARTED line moves the previous run's STATUS lines into the body as history."""
    old = LOG.read_text(encoding="utf-8").splitlines() if LOG.exists() else []
    status = [l for l in old if l.startswith("STATUS:")]
    rest = [l for l in old if not l.startswith("STATUS:")]
    if line.startswith("STATUS: STARTED") and status:
        rest += ["- previous run: " + "; ".join(s[len("STATUS: "):] for s in status)]
        status = []
    write_text(LOG, "\n".join(status + [line] + rest) + "\n")


def log(line: str):
    print(line)
    append_line(LOG, line)


now = lambda: dt.datetime.now().astimezone().isoformat(timespec="seconds")
set_status(f"STATUS: STARTED {now()} pid={os.getpid()}")
if not any(l.startswith("# Lane A") for l in LOG.read_text(encoding="utf-8").splitlines()):
    append_line(LOG, "\n# Lane A: notebook 04_regression_models (T12–T14)")
log(f"\n## Run started {now()} (cores={CORES}, run_mode={C.RUN_MODE})")

# %% [markdown]
# ## 1. Load the features and split them

# %%
df, FEATURES = load_features()
is_train = (df["split"] == "train").to_numpy()
is_val = (df["split"] == "val").to_numpy()
is_test = (df["split"] == "test").to_numpy()
is_trval = is_train | is_val

X64 = df[FEATURES].to_numpy(np.float64)
X32 = X64.astype(np.float32)
y = df["pm25"].to_numpy(np.float64)
assert np.isfinite(X64).all() and np.isfinite(y).all()

counts = {s: int(m.sum()) for s, m in (("train", is_train), ("val", is_val), ("test", is_test))}
log(f"- rows: {counts}, features: {len(FEATURES)}")
counts

# %% [markdown]
# ## 2. Model definitions
# Each model has a grid of configurations and a builder. The baseline and linear regression have one
# configuration each. They're logged to the tuning table anyway, so that every model's validation result
# comes from the same place.

# %%
GRIDS = {
    "baseline": [{"fallback": "region_month_mean"}],
    "linear": [{"standardize": True}],
    "ridge": [{"alpha": a} for a in (0.1, 1, 10, 100)],
    "rf": [{"n_estimators": 200, "max_depth": d, "min_samples_leaf": l} for d in (12, 20, None) for l in (1, 5)],
    "histgb": [{"learning_rate": lr, "max_leaf_nodes": n, "max_iter": it}
               for lr in (0.05, 0.1) for n in (31, 63) for it in (300, 600)],
    "xgb": [{"max_depth": d, "learning_rate": lr, "n_estimators": 1000, "subsample": 0.8}
            for d in (6, 8) for lr in (0.05, 0.1)],
}


def build(model: str, cfg: dict, early_stop: bool = True):
    if model == "linear":
        return make_pipeline(StandardScaler(), LinearRegression())
    if model == "ridge":
        return make_pipeline(StandardScaler(), Ridge(alpha=cfg["alpha"], random_state=C.SEED))
    if model == "rf":
        return RandomForestRegressor(n_estimators=cfg["n_estimators"], max_depth=cfg["max_depth"],
                                     min_samples_leaf=cfg["min_samples_leaf"], n_jobs=CORES, random_state=C.SEED)
    if model == "histgb":
        return HistGradientBoostingRegressor(learning_rate=cfg["learning_rate"], max_leaf_nodes=cfg["max_leaf_nodes"],
                                             max_iter=cfg["max_iter"], early_stopping=False, random_state=C.SEED)
    if model == "xgb":
        return XGBRegressor(tree_method="hist", nthread=CORES, max_depth=cfg["max_depth"],
                            learning_rate=cfg["learning_rate"], n_estimators=cfg["n_estimators"],
                            subsample=cfg["subsample"], random_state=C.SEED,
                            early_stopping_rounds=50 if early_stop else None)
    raise ValueError(model)


def X_for(model: str):
    """Linear models use float64; the tree models use float32 (what they convert to internally)."""
    return X64 if model in ("linear", "ridge") else X32


def cfg_key(cfg: dict) -> str:
    return json.dumps(cfg, sort_keys=True)

# %% [markdown]
# ## 3. Tune on validation (T12–T13)
# Each configuration is fit on the training rows and scored on validation. Its result is appended to
# `regression_tuning.csv` straight away. A configuration that's already in the file is skipped, so a re-run
# after a crash picks up where the last run stopped.

# %%
TUNING_COLS = ["model", "config", "val_rmse", "val_mae", "val_r2", "fit_seconds",
               "val_mape", "val_medae", "val_n", "best_iteration"]
tuning = pd.read_csv(TUNING) if TUNING.exists() else pd.DataFrame(columns=TUNING_COLS)
done = set(zip(tuning["model"], tuning["config"]))
if done:
    log(f"- resume: {len(done)} configurations already in regression_tuning.csv are skipped")

train_df = df.loc[is_train, ["site_id", "date", "region", "pm25"]]
val_df = df.loc[is_val, ["site_id", "date", "region", "pm25"]]

for model in REG_MODELS:
    for cfg in GRIDS[model]:
        key = cfg_key(cfg)
        if (model, key) in done:
            continue
        best_it = np.nan
        t = time.time()
        if model == "baseline":
            est = SeasonalBaseline().fit(train_df)
            fit_s = time.time() - t
            pred = est.predict(val_df)
        else:
            est = build(model, cfg)
            Xm = X_for(model)
            if model == "xgb":
                est.fit(Xm[is_train], y[is_train], eval_set=[(Xm[is_val], y[is_val])], verbose=False)
                best_it = int(est.best_iteration)
            else:
                est.fit(Xm[is_train], y[is_train])
            fit_s = time.time() - t
            pred = est.predict(Xm[is_val])
        m = regression_metrics(y[is_val], pred)
        row = {"model": model, "config": key, "val_rmse": m["rmse"], "val_mae": m["mae"], "val_r2": m["r2"],
               "fit_seconds": round(fit_s, 3), "val_mape": m["mape"], "val_medae": m["medae"], "val_n": m["n"],
               "best_iteration": best_it}
        tuning = pd.DataFrame(tuning.to_dict("records") + [row], columns=TUNING_COLS)
        write_csv(TUNING, tuning)
        log(f"- tune {model} {key}: val RMSE {m['rmse']:.4f}, MAE {m['mae']:.4f}, R² {m['r2']:.4f}  "
            f"[fit {fit_s:.1f}s" + (f", best_iteration {best_it}" if model == "xgb" else "") + "]")
        del est, pred
        gc.collect()

tuning = pd.read_csv(TUNING)
for c in ("val_rmse", "val_mae", "val_r2", "fit_seconds", "val_mape", "val_medae", "val_n", "best_iteration"):
    tuning[c] = pd.to_numeric(tuning[c])
log(f"- tuning finished: {len(tuning)} configurations")
tuning[["model", "config", "val_rmse", "val_mae", "val_r2", "fit_seconds"]]

# %% [markdown]
# ## 4. Choose each model's configuration
# Each model keeps the configuration with the lowest validation RMSE. For XGBoost the final number of
# trees is the early-stopping best iteration + 1, and the final model is refit without early stopping.

# %%
chosen = {}
for model in REG_MODELS:
    t_m = tuning[tuning["model"] == model]
    best = t_m.loc[t_m["val_rmse"].idxmin()]
    cfg = json.loads(best["config"])
    final_cfg = dict(cfg)
    if model == "xgb":
        final_cfg["n_estimators"] = int(best["best_iteration"]) + 1
        final_cfg["tuned_n_estimators_cap"] = cfg["n_estimators"]
    val = {"mae": float(best["val_mae"]), "rmse": float(best["val_rmse"]), "r2": float(best["val_r2"]),
           "mape": float(best["val_mape"]), "medae": float(best["val_medae"]), "n": int(best["val_n"])}
    chosen[model] = {"config": {"model": model, **final_cfg}, "tune_cfg": cfg, "val": val,
                     "tuning_seconds": float(t_m["fit_seconds"].sum())}
    log(f"- chosen {model}: {cfg_key(final_cfg)} (val RMSE {val['rmse']:.4f})")
pd.DataFrame({m: {"config": cfg_key(c["config"]), "val_rmse": c["val"]["rmse"]} for m, c in chosen.items()}).T

# %% [markdown]
# ## 5. Refit on train + validation and score the test set once (T14)
# Each final model is fit on train + validation: the scaler is refit there too, and the baseline uses
# train + validation monthly means. `test_once` is called immediately before the model touches the test
# set. A re-run after a crash may re-score only with the identical configuration hash.

# %%
test_df = df.loc[is_test, ["site_id", "date", "region", "pm25"]].reset_index(drop=True)
trval_df = df.loc[is_trval, ["site_id", "date", "region", "pm25"]]
preds = test_df.rename(columns={"pm25": "y"}).copy()
n_test = int(is_test.sum())
results, fit_rows = {}, []

for order, model in enumerate(REG_MODELS, start=1):
    c = chosen[model]
    t = time.time()
    if model == "baseline":
        est = SeasonalBaseline().fit(trval_df)
        fit_s = time.time() - t
        flag = test_once("A", model, c["config"], n_test)
        yhat = est.predict(test_df)
    else:
        cfg = dict(c["tune_cfg"])
        if model == "xgb":
            cfg["n_estimators"] = c["config"]["n_estimators"]
        est = build(model, cfg, early_stop=False)
        Xm = X_for(model)
        est.fit(Xm[is_trval], y[is_trval])
        fit_s = time.time() - t
        flag = test_once("A", model, c["config"], n_test)
        yhat = est.predict(Xm[is_test])
    preds[model] = np.asarray(yhat, float)
    tm = regression_metrics(preds["y"], preds[model])
    results[model] = {"config": c["config"], "config_hash": flag["config_hash"], "val": c["val"], "test": tm,
                      "final_fit_seconds": round(fit_s, 3)}
    fit_rows.append({"order": order, "model": model, "final_fit_seconds": round(fit_s, 3),
                     "tuning_seconds": round(c["tuning_seconds"], 3)})
    log(f"- final {model}: fit {fit_s:.1f}s; test RMSE {tm['rmse']:.4f}, MAE {tm['mae']:.4f}, R² {tm['r2']:.4f}"
        + (f" (test-once re-score, reexec_count={flag['reexec_count']})" if flag.get("reexec_count") else ""))
    del est, yhat
    gc.collect()

# %% [markdown]
# ## 6. Save predictions, fit times and metrics

# %%
write_parquet(C.TABLES / "preds_regression.parquet", preds[["site_id", "date", "region", "y", *REG_MODELS]])
write_csv(C.TABLES / "regression_fit_times.csv", pd.DataFrame(fit_rows))

champion = min(REG_MODELS, key=lambda m: results[m]["val"]["rmse"])
best_test = min(REG_MODELS, key=lambda m: results[m]["test"]["rmse"])
metrics = {"_meta": {"cores": C.AA_CORES, "notebook": "04_regression_models", "run_mode": C.RUN_MODE},
           "models": results, "champion_candidate": champion, "lowest_test_rmse": best_test,
           "n_rows": counts, "runtime_s": round(time.time() - T_START, 1)}
write_json(C.METRICS / "metrics_regression.json", metrics)

summary = pd.DataFrame({MODEL_LABELS[m]: {"val_rmse": r["val"]["rmse"], "val_mae": r["val"]["mae"], "val_r2": r["val"]["r2"],
                                          "test_rmse": r["test"]["rmse"], "test_mae": r["test"]["mae"],
                                          "test_r2": r["test"]["r2"], "final_fit_s": r["final_fit_seconds"]}
                        for m, r in results.items()}).T
write_csv(C.TABLES / "regression_summary.csv", summary.reset_index(names="model"))
log(f"- champion candidate (lowest validation RMSE): {champion}; lowest test RMSE: {best_test}")
log("\n" + summary.round(4).to_markdown())
summary.round(4)

# %% [markdown]
# ## 7. Validation vs test RMSE

# %%
import matplotlib.pyplot as plt
from src.io import save_fig

fig, ax = plt.subplots(figsize=(8, 4))
xs = np.arange(len(REG_MODELS))
ax.bar(xs - 0.2, [results[m]["val"]["rmse"] for m in REG_MODELS], 0.4, label="Validation (2023-07 → 2024-06)")
ax.bar(xs + 0.2, [results[m]["test"]["rmse"] for m in REG_MODELS], 0.4, label="Test (2024-07 → 2024-12)")
ax.set_xticks(xs, [MODEL_LABELS[m] for m in REG_MODELS], rotation=20, ha="right")
ax.set_ylabel("RMSE (µg/m³)")
ax.set_title("Next-day PM2.5: RMSE by model")
ax.legend()
save_fig(fig, C.FIGURES / "reg_rmse_val_test.png")

# %% [markdown]
# ## Gate 5
# - every model has a finite prediction for every test row
# - the baseline RMSE recomputed from the saved predictions matches the reported value
# - one test-once flag per model, with a hash that matches the final configuration
# - fit times recorded in training order
# - no model other than the baseline has a negative pooled test R²

# %%
from src.checks import GateFailed, gate5
log(f"- runtime before gate: {time.time() - T_START:.1f}s")
try:
    _ = gate5()
except GateFailed:
    set_status("STATUS: GATE 5 FAIL")
    raise
set_status("STATUS: GATE 5 PASS")
set_status("STATUS: DONE")
log(f"- done {now()}, total runtime {time.time() - T_START:.1f}s")
