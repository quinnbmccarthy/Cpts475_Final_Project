"""Leakage-safe features (spec Step 3).

Every feature for day t uses only day t-1 or earlier, plus calendar features of day t
and static site attributes. Each site is reindexed to a full daily calendar first,
because groupby().shift() shifts by row, not by day.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src import config as C

LAGS = list(range(1, 8))
ROLL = {3: 2, 7: 4}  # window -> min_periods [D5]
ROLL_STATS = ["mean", "std", "min", "max"]
COV = [*C.COVARIATES, "u", "v"]  # o3 co no2 so2 temp rh u v

LAG_FEATURES = [f"pm25_lag{k}" for k in LAGS]
ROLL_FEATURES = [f"roll{w}_{s}" for w in ROLL for s in ROLL_STATS]
COV_FEATURES = [f"{c}_lag1" for c in COV]
CAL_FEATURES = ["month", "dow", "doy_sin", "doy_cos", "season"]
REGION_FEATURES = ["region_" + r.replace(" ", "_") for r in C.REGIONS]
SITE_FEATURES = ["lat", "lon", *REGION_FEATURES]
BASE_FEATURES = LAG_FEATURES + ROLL_FEATURES + COV_FEATURES + CAL_FEATURES + SITE_FEATURES
PM25_HISTORY = LAG_FEATURES + ROLL_FEATURES  # grouped for permutation importance / criterion 4
ID_COLS = ["site_id", "region", "date", "pm25"]


def reindex_daily(cleaned: pd.DataFrame) -> pd.DataFrame:
    """One row per site per calendar day 2021-01-01..2024-12-31; missing days get NaN values."""
    days = pd.date_range(C.DATA_START, C.DATA_END, freq="D")
    static = cleaned.groupby("site_id")[["region", "lat", "lon"]].first()
    idx = pd.MultiIndex.from_product([static.index, days], names=["site_id", "date"])
    full = cleaned.set_index(["site_id", "date"])[["pm25", *COV]].reindex(idx).reset_index()
    return full.join(static, on="site_id")


def build_features(cleaned: pd.DataFrame) -> pd.DataFrame:
    """All features BEFORE imputation. Rows: every site-day of the full calendar."""
    df = reindex_daily(cleaned).sort_values(["site_id", "date"]).reset_index(drop=True)
    g = df.groupby("site_id", sort=False)
    feats = {}
    for k in LAGS:
        feats[f"pm25_lag{k}"] = g["pm25"].shift(k)
    past = g["pm25"].shift(1)  # rolling windows end at t-1: rolling() without shift(1) leaks the target
    for w, mp in ROLL.items():
        r = past.groupby(df["site_id"], sort=False).rolling(w, min_periods=mp)
        for s in ROLL_STATS:
            feats[f"roll{w}_{s}"] = getattr(r, s)().reset_index(level=0, drop=True)
    for c in COV:
        feats[f"{c}_lag1"] = g[c].shift(1)
    doy = df["date"].dt.dayofyear
    ndays = np.where(df["date"].dt.is_leap_year, 366, 365)
    feats["month"] = df["date"].dt.month
    feats["dow"] = df["date"].dt.dayofweek
    feats["doy_sin"] = np.sin(2 * np.pi * doy / ndays)
    feats["doy_cos"] = np.cos(2 * np.pi * doy / ndays)
    feats["season"] = C.season_of_month(df["date"].dt.month)
    for r, col in zip(C.REGIONS, REGION_FEATURES):
        feats[col] = (df["region"] == r).astype("int8")
    out = pd.concat([df[["site_id", "region", "date", "pm25", "lat", "lon"]], pd.DataFrame(feats, index=df.index)], axis=1)
    return out[ID_COLS + BASE_FEATURES]


def assign_split(dates: pd.Series) -> pd.Series:
    s = pd.Series("test", index=dates.index, dtype=object)
    s[dates <= C.TRAIN_END] = "train"
    s[(dates >= C.VAL_START) & (dates <= C.VAL_END)] = "val"
    return s


def impute(df: pd.DataFrame, features=BASE_FEATURES):
    """Every NaN in a feature gets the TRAIN-split median plus a 0/1 flag column [D5][D18].
    Medians are computed once on train rows and never refit."""
    df = df.copy()
    train = df["split"] == "train"
    medians, flags = {}, []
    for f in features:
        miss = df[f].isna()
        if miss.any():
            med = float(df.loc[train, f].median())
            medians[f] = med
            df[f"{f}_missing"] = miss.astype("int8")
            df[f] = df[f].fillna(med)
            flags.append(f"{f}_missing")
    return df, medians, flags


def pre_imputation(df: pd.DataFrame, f: str) -> pd.Series:
    """Recover a feature's pre-imputation values from its flag column (NaN where imputed)."""
    flag = f"{f}_missing"
    return df[f].where(df[flag] == 0) if flag in df else df[f]
