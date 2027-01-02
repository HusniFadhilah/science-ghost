"""Binary-outcome evaluation shared by modules 01, 09 and 10. Thresholds are always chosen off the test set."""
from __future__ import annotations

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, f1_score, log_loss, roc_auc_score


def platt(p_cal, y_cal):
    logit = lambda p: np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6))).reshape(-1, 1)
    model = LogisticRegression(C=1e6, max_iter=1000).fit(logit(np.asarray(p_cal)), y_cal)
    return lambda p: model.predict_proba(logit(np.asarray(p)))[:, 1]


def ece_binary(y, p, bins: int = 10) -> float:
    idx = np.minimum((p * bins).astype(int), bins - 1)
    return float(sum((idx == b).mean() * abs(y[idx == b].mean() - p[idx == b].mean()) for b in range(bins) if (idx == b).any()))


def best_threshold(y, p) -> float:
    grid = np.unique(np.quantile(p, np.linspace(0.02, 0.98, 97)))
    return float(max(grid, key=lambda t: f1_score(y, p >= t, average="macro", zero_division=0)))


def binary(y, p, threshold: float) -> dict:
    y, p = np.asarray(y), np.asarray(p)
    both = len(np.unique(y)) == 2
    return {"n": int(len(y)), "prevalence": float(y.mean()),
            "pr_auc": float(average_precision_score(y, p)) if both else None,
            "roc_auc": float(roc_auc_score(y, p)) if both else None,
            "macro_f1": float(f1_score(y, p >= threshold, average="macro", zero_division=0)),
            "brier": float(brier_score_loss(y, p)), "log_loss": float(log_loss(y, p, labels=[0, 1])),
            "ece": ece_binary(y, p)}


def reliability(y, p, bins: int = 10) -> list[dict]:
    y, p = np.asarray(y), np.asarray(p)
    idx = np.minimum((p * bins).astype(int), bins - 1)
    return [{"predicted": float(p[idx == b].mean()), "observed": float(y[idx == b].mean()), "n": int((idx == b).sum())}
            for b in range(bins) if (idx == b).any()]
