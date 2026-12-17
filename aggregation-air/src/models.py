"""Shared modeling helpers: data loading, the seasonal baseline, the persistence reference."""
from __future__ import annotations

import pandas as pd

from src import config as C
from src.io import read_json

REG_MODELS = ["baseline", "linear", "ridge", "rf", "histgb", "xgb"]       # models 1-6, training order
TS_MODELS = ["sarima", "prophet"]                                         # models 7-8 (panel only)
CLF_MODELS = ["persistence", "logistic", "rf", "xgb"]
MODEL_LABELS = {"baseline": "Seasonal baseline", "linear": "Linear regression", "ridge": "Ridge",
                "rf": "Random forest", "histgb": "HistGradientBoosting", "xgb": "XGBoost",
                "sarima": "SARIMA", "prophet": "Prophet", "persistence": "Persistence (t-1)",
                "logistic": "Logistic regression"}


def load_features():
    """features.parquet plus the exact feature list from notebook 03. site_id stays a string."""
    df = pd.read_parquet(C.PROCESSED / "features.parquet")
    feats = read_json(C.METRICS / "metrics_features.json")["features"]
    return df, feats


def load_panel():
    return pd.read_csv(C.TABLES / "panel_sites.csv", dtype={"site_id": str})


class SeasonalBaseline:
    """Model 1: each site's monthly mean PM2.5 from the training rows, falling back to the
    region's monthly mean when a site has no rows for that month."""

    def fit(self, df: pd.DataFrame):
        m = df["date"].dt.month
        self.site_ = df.groupby([df["site_id"], m])["pm25"].mean()
        self.region_ = df.groupby([df["region"], m])["pm25"].mean()
        self.global_ = float(df["pm25"].mean())
        return self

    def predict(self, df: pd.DataFrame):
        m = df["date"].dt.month
        site = pd.Series(self.site_.reindex(pd.MultiIndex.from_arrays([df["site_id"], m])).values, index=df.index)
        region = pd.Series(self.region_.reindex(pd.MultiIndex.from_arrays([df["region"], m])).values, index=df.index)
        return site.fillna(region).fillna(self.global_).to_numpy()
