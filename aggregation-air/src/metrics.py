"""Metrics and test-once flags shared by every lane (spec §5.2, Step 7).

Regression: MAE, RMSE, R² (pooled r2_score over all rows [D19]), MAPE (only rows with
observed >= 1 µg/m³, x100, a percentage) and MedAE.
Classification: precision/recall/F1 of the Unhealthy class, ROC-AUC, PR-AUC, confusion matrix.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json

import numpy as np

from src import config as C
from src.io import read_json, write_json, append_line


# --------------------------------------------------------------------------- regression
def regression_metrics(y, yhat) -> dict:
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score, median_absolute_error
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    m = y >= 1.0
    return {"mae": float(mean_absolute_error(y, yhat)),
            "rmse": float(np.sqrt(mean_squared_error(y, yhat))),
            "r2": float(r2_score(y, yhat)),
            "mape": float(np.mean(np.abs((y[m] - yhat[m]) / y[m])) * 100),
            "medae": float(median_absolute_error(y, yhat)),
            "n": int(len(y))}


# --------------------------------------------------------------------------- classification
def best_f1_threshold(y, score):
    """Threshold that maximises F1 on (validation) data. Returns (threshold, f1)."""
    from sklearn.metrics import precision_recall_curve
    p, r, t = precision_recall_curve(np.asarray(y).astype(int), np.asarray(score, float))
    f1 = np.where(p[:-1] + r[:-1] > 0, 2 * p[:-1] * r[:-1] / np.maximum(p[:-1] + r[:-1], 1e-300), 0)
    i = int(np.argmax(f1))
    return float(t[i]), float(f1[i])


def classification_metrics(y, score, threshold, prob=None) -> dict:
    """score: continuous score used for the threshold; prob: probability in [0,1] (for ROC/PR AUC
    the score is used, which is rank-equivalent)."""
    from sklearn.metrics import (precision_score, recall_score, f1_score, roc_auc_score,
                                 average_precision_score, confusion_matrix)
    y = np.asarray(y).astype(int)
    s = np.asarray(score, float)
    pred = (s >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {"precision": float(precision_score(y, pred, zero_division=0)),
            "recall": float(recall_score(y, pred, zero_division=0)),
            "f1": float(f1_score(y, pred, zero_division=0)),
            "roc_auc": float(roc_auc_score(y, s)) if 0 < y.sum() < len(y) else float("nan"),
            "pr_auc": float(average_precision_score(y, s)) if y.sum() > 0 else float("nan"),
            "positive_rate": float(y.mean()), "threshold": float(threshold),
            "confusion": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)}, "n": int(len(y))}


# --------------------------------------------------------------------------- test-once flags [C3][E16]
def config_hash(config: dict) -> str:
    return hashlib.sha256(json.dumps(config, sort_keys=True, default=str).encode()).hexdigest()[:16]


def flag_path(lane: str, model: str):
    return C.FLAGS / f"test_{lane}_{model}.json"


def test_once(lane: str, model: str, config: dict, n_test_rows: int) -> dict:
    """Call immediately BEFORE scoring a model on the test set.

    - no flag yet: write {config, config_hash, timestamp, n_test_rows, reexec_count: 0}
    - flag with the same config_hash: deterministic re-run after a crash, so increment reexec_count
    - flag with a different hash: raise (the test set was already scored under another configuration)
    """
    h = config_hash(config)
    p = flag_path(lane, model)
    now = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    if p.exists():
        rec = read_json(p)
        if rec["config_hash"] != h:
            raise RuntimeError(f"TEST-ONCE VIOLATION for {lane}/{model}: flag hash {rec['config_hash']} != {h}")
        rec["reexec_count"] = int(rec.get("reexec_count", 0)) + 1
        rec["last_reexec"] = now
        append_line(C.LOGS / f"lane_{lane}.md", f"- test-once: re-scoring {model} with identical config hash {h} (reexec_count={rec['reexec_count']})")
    else:
        rec = {"config": config, "config_hash": h, "timestamp": now, "n_test_rows": int(n_test_rows), "reexec_count": 0}
    write_json(p, rec)
    return rec
