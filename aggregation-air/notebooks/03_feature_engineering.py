# %% [markdown]
# # 03 · Feature engineering, chronological split, forecasting panel
# **Aggregation Air** (Quinn McCarthy, Itay Shemesh)
#
# The task is to predict the daily mean PM2.5 at a site on day *t*, one day ahead. Features may use
# only day *t−1* or earlier, plus the calendar of day *t* and static site attributes. AQI and same-day
# pollutant or weather values are never inputs. This notebook covers tasks T09–T11:
#
# 1. Reindex each site to a full daily calendar, then build lags, rolling statistics (computed after `shift(1)`),
#    covariates at *t−1*, calendar features and site features.
# 2. Drop rows that have no target or no `pm25_lag1`. Fill every remaining gap with the **training-split** median
#    and add a 0/1 flag.
# 3. Split by date:
#    - train: 2021-01 → 2023-06
#    - validation: 2023-07 → 2024-06 (a full year, so tuning sees every season)
#    - test: 2024-07 → 2024-12
# 4. Pick the 18-site panel used by SARIMA and Prophet (2 sites per region).
#
# The last cell runs **Gate 4**, including the leakage tests.

# %%
from src.checks import gate0
_ = gate0("03_feature_engineering")

# %%
import time, json
import numpy as np
import pandas as pd
from src import config as C
from src import features as F
from src.io import write_csv, write_parquet, write_json

T_START = time.time()
cleaned = pd.read_parquet(C.PROCESSED / "cleaned.parquet")
print(f"cleaned: {len(cleaned):,} rows, {cleaned['site_id'].nunique()} sites")

# %% [markdown]
# ## 1. Build the features (T09)

# %%
t = time.time()
raw_feats = F.build_features(cleaned)
print(f"calendar-complete frame: {len(raw_feats):,} site-days  [{time.time()-t:.1f}s]")
n_calendar = len(raw_feats)
keep = raw_feats["pm25"].notna() & raw_feats["pm25_lag1"].notna()
df = raw_feats[keep].reset_index(drop=True)
print(f"rows with target and pm25_lag1: {len(df):,}  (dropped {n_calendar - len(df):,} calendar days without them)")
print("share missing before imputation:")
print(df[F.BASE_FEATURES].isna().mean().loc[lambda s: s > 0].round(4).to_string())

# %% [markdown]
# ## 2. Split, then impute with training medians (T10)
# Missing covariates and gaps in the PM2.5 history are filled with the median of the **training** rows.
# A flag column records every fill, so the models can tell imputed values from measured ones. The medians
# are computed once, on train only, and are reused unchanged when the final models are retrained on
# train + validation.

# %%
df["split"] = F.assign_split(df["date"])
df, medians, flag_cols = F.impute(df)
FEATURES = F.BASE_FEATURES + flag_cols
print(f"{len(FEATURES)} features ({len(flag_cols)} missing-value flags)")
split_stats = (df.groupby("split").agg(rows=("pm25", "size"), mean_pm25=("pm25", "mean"),
               unhealthy_rate=("pm25", lambda s: float((s >= C.UNHEALTHY).mean())),
               start=("date", "min"), end=("date", "max"))
               .reindex(["train", "val", "test"]))
split_stats

# %%
write_parquet(C.PROCESSED / "features.parquet", df[F.ID_COLS + ["split"] + FEATURES])
write_csv(C.TABLES / "feature_split_stats.csv", split_stats.reset_index())
write_csv(C.TABLES / "feature_columns.csv", pd.DataFrame({"feature": FEATURES}))

# %% [markdown]
# ## 3. Forecasting panel (T11)
# SARIMA and Prophet fit one model per site, so they run on a panel: the 2 most complete sites in each
# region. Ties in completeness are broken with seed 42.

# %%
comp = (cleaned.groupby(["region", "site_id"]).size() / C.DAYS_TOTAL).rename("completeness").reset_index()
rng = np.random.default_rng(C.SEED)
comp["tiebreak"] = rng.permutation(len(comp))
comp = comp.sort_values(["region", "completeness", "tiebreak"], ascending=[True, False, True])
panel = comp.groupby("region").head(C.PANEL_PER_REGION).drop(columns="tiebreak").reset_index(drop=True)
short = {r: int(n) for r, n in panel.groupby("region").size().items() if n < C.PANEL_PER_REGION}
if short:
    print("regions with fewer than 2 panel sites:", short)
write_csv(C.TABLES / "panel_sites.csv", panel)
panel

# %%
meta = {"_meta": {"cores": C.AA_CORES, "notebook": "03_feature_engineering", "run_mode": C.RUN_MODE},
        "calendar_site_days": int(n_calendar), "modeling_rows": int(len(df)),
        "features": FEATURES, "n_features": len(FEATURES), "imputation_medians": medians,
        "split_dates": {"train": [C.DATA_START, C.TRAIN_END], "val": [C.VAL_START, C.VAL_END],
                        "test": [C.TEST_START, C.TEST_END]},
        "splits": {s: {"rows": int(r.rows), "mean_pm25": float(r.mean_pm25), "unhealthy_rate": float(r.unhealthy_rate)}
                   for s, r in split_stats.iterrows()},
        "panel_sites": panel["site_id"].tolist(), "panel_short_regions": short,
        "runtime_s": round(time.time() - T_START, 1)}
write_json(C.METRICS / "metrics_features.json", meta)
print(json.dumps({k: meta[k] for k in ("modeling_rows", "n_features", "splits")}, indent=1))

# %% [markdown]
# ## Gate 4
# The gate checks that the features don't leak:
# - no AQI and no same-day PM2.5 among the inputs;
# - lags recomputed by calendar date match;
# - changing the future (+1000 µg/m³ after a test-period cutoff) leaves every earlier feature unchanged;
# - the imputation medians come from training rows only.

# %%
from src.checks import gate4
_ = gate4()
