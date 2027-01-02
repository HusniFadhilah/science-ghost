"""Classification metrics used by module 02."""
from __future__ import annotations

import numpy as np
from sklearn.metrics import cohen_kappa_score, confusion_matrix, f1_score, precision_recall_fscore_support


def ece(probability: np.ndarray, truth: np.ndarray, bins: int = 10) -> float:
    """Expected calibration error of the top-class confidence."""
    confidence, correct = probability.max(1), probability.argmax(1) == truth
    edges = np.linspace(0, 1, bins + 1)
    total = 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        inside = (confidence > lo) & (confidence <= hi)
        if inside.any():
            total += inside.mean() * abs(correct[inside].mean() - confidence[inside].mean())
    return float(total)


def report(truth: np.ndarray, probability: np.ndarray, classes: list[str]) -> dict:
    predicted = probability.argmax(1)
    p, r, f, n = precision_recall_fscore_support(truth, predicted, labels=range(len(classes)), zero_division=0)
    return {"macro_f1": float(f1_score(truth, predicted, average="macro")), "micro_f1": float(f1_score(truth, predicted, average="micro")),
            "ece": ece(probability, truth), "confusion": confusion_matrix(truth, predicted, labels=range(len(classes))).tolist(),
            "per_class": {c: {"precision": float(p[i]), "recall": float(r[i]), "f1": float(f[i]), "n": int(n[i])} for i, c in enumerate(classes)}}


def abstention(truth: np.ndarray, probability: np.ndarray, thresholds=(0.0, 0.5, 0.6, 0.7, 0.8, 0.9)) -> list[dict]:
    predicted, confidence = probability.argmax(1), probability.max(1)
    out = []
    for t in thresholds:
        keep = confidence >= t
        out.append({"threshold": t, "coverage": float(keep.mean()),
                    "accuracy": float((predicted[keep] == truth[keep]).mean()) if keep.any() else None})
    return out


def label_agreement(a: list[set], b: list[set], labels: list[str]) -> dict:
    """Per-label Cohen's kappa for multi-label annotations, plus exact-set agreement."""
    out = {"items": len(a), "exact_agreement": float(np.mean([x == y for x, y in zip(a, b)])) if a else None, "kappa": {}}
    for label in labels:
        va, vb = [label in x for x in a], [label in x for x in b]
        out["kappa"][label] = float(cohen_kappa_score(va, vb)) if len(set(va) | set(vb)) > 1 else None
    return out
