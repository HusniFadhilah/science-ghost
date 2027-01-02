"""Module 09: early warning at retraction and 1, 3 and 6 months later.

Train on alerts issued by the end of 2017 (all outcome windows closed by the end of 2019); test on
alerts issued from 2020 onwards. Hyper-parameters are fixed in advance; calibration uses grouped
cross-validation inside the training period. An alert is a statement about future citation counts,
never about the conduct of any citing author.
"""
from __future__ import annotations

import datetime as dt

import lightgbm as lgb
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from research.shared import figures
from research.shared.common import CENSOR, DATASETS, SEED, add_months, cluster_bootstrap, experiment, table
from research.shared.datasets import study_papers
from research.shared.evaluate import ece_binary
from research.shared.features import ALL, HISTORY, META, NETWORK, PRE, features, matrix

OFFSETS = (0, 1, 3, 6)
TRAIN_END, TEST_START = "2017-12-31", "2020-01-01"
SETS = {"metadata_only": META, "pre_retraction_history": META + PRE, "history_to_cutoff": META + HISTORY,
        "combined": META + PRE + HISTORY, "combined_plus_network": META + PRE + HISTORY + NETWORK}
OUTCOMES = {"occurrence": "at least one new citation in the following 12 months",
            "sustained": "new citations in months 1-12 and again in months 13-24",
            "elevated": "12-month count above the training set's 75th percentile"}
BUDGETS = (0.1, 0.2)
CONFIG = {"seed": SEED, "offsets_months_after_retraction": list(OFFSETS), "train_alerts_until": TRAIN_END, "test_alerts_from": TEST_START,
          "outcomes": OUTCOMES, "feature_sets": {k: len(v) for k, v in SETS.items()}, "calibration": "grouped 5-fold inside training",
          "hyperparameters": "fixed: LR C=0.1; RF 400 trees, leaf 10; XGB depth 2, 150 trees; LightGBM 7 leaves, 150 trees"}


def models():
    return {"logistic": lambda: make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=3000)),
            "random_forest": lambda: RandomForestClassifier(400, min_samples_leaf=10, n_jobs=2, random_state=SEED),
            "xgboost": lambda: xgb.XGBClassifier(max_depth=2, n_estimators=150, learning_rate=0.03, subsample=0.8, n_jobs=2, random_state=SEED, eval_metric="logloss"),
            "lightgbm": lambda: lgb.LGBMClassifier(num_leaves=7, n_estimators=150, learning_rate=0.03, min_child_samples=20, n_jobs=2, random_state=SEED, verbose=-1)}


def shift_months(date: str, months: int) -> str:
    return (pd.Timestamp(date) + pd.DateOffset(months=months)).date().isoformat()


def build() -> pd.DataFrame:
    rows = []
    for p in study_papers().values():
        for off in OFFSETS:
            cut = shift_months(p["retraction"], off)
            mid, end = shift_months(cut, 12), shift_months(cut, 24)
            if mid > CENSOR:
                continue
            first = [c["date"] for c in p["citers"] if cut < c["date"] <= mid]
            row = {"doi": p["doi"], "domain": p["domain"], "offset": off, "cutoff": cut, "count12": len(first),
                   "complete24": end <= CENSOR, "second_year": sum(mid < c["date"] <= end for c in p["citers"]) if end <= CENSOR else 0,
                   "lead_days": (dt.date.fromisoformat(min(first)) - dt.date.fromisoformat(cut)).days if first else None}
            rows.append(row | features(p, cut))
    return pd.DataFrame(rows)


def calibrated(make, x, y, groups, x_test):
    oof = np.zeros(len(y))
    for tr, va in GroupKFold(5).split(x, y, groups):
        oof[va] = make().fit(x[tr], y[tr]).predict_proba(x[va])[:, 1]
    logit = lambda p: np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6))).reshape(-1, 1)
    cal = LogisticRegression(C=1e6).fit(logit(oof), y)
    p = make().fit(x, y).predict_proba(x_test)[:, 1]
    return cal.predict_proba(logit(p))[:, 1], float(average_precision_score(y, oof))


def alert_metrics(y, p, budget) -> dict:
    k = max(1, int(round(budget * len(y))))
    top = np.argsort(-p, kind="stable")[:k]
    tp = int(y[top].sum())
    return {"alerts": k, "precision": tp / k, "recall": tp / max(1, int(y.sum())), "false_alert_rate": (k - tp) / max(1, int((y == 0).sum()))}


def net_benefit(y, p, thresholds=np.arange(0.1, 0.91, 0.05)) -> list[dict]:
    n, prev = len(y), y.mean()
    out = []
    for t in thresholds:
        flag = p >= t
        out.append({"threshold": float(round(t, 2)), "model": float((y[flag] == 1).sum() / n - (y[flag] == 0).sum() / n * t / (1 - t)),
                    "alert_all": float(prev - (1 - prev) * t / (1 - t)), "alert_none": 0.0})
    return out


def main() -> None:
    frame = build()
    frame.to_parquet(DATASETS / "H_early_warning.parquet", index=False)
    with experiment("module_09", "early_warning", CONFIG) as run:
        results, rows = {}, []
        for off in OFFSETS:
            part = frame[frame.offset == off]
            for outcome in OUTCOMES:
                data = part[part.complete24] if outcome == "sustained" else part
                train, test = data[data.cutoff <= TRAIN_END], data[data.cutoff >= TEST_START]
                if outcome == "elevated":
                    bar = float(np.quantile(train.count12, 0.75))
                    ytr, yte = (train.count12 > bar).astype(int).to_numpy(), (test.count12 > bar).astype(int).to_numpy()
                elif outcome == "sustained":
                    bar = None
                    ytr, yte = (((d.count12 > 0) & (d.second_year > 0)).astype(int).to_numpy() for d in (train, test))
                else:
                    bar = None
                    ytr, yte = (train.count12 > 0).astype(int).to_numpy(), (test.count12 > 0).astype(int).to_numpy()
                sets, preds = {}, {}
                for set_name, cols in SETS.items():
                    xtr, xte = matrix(train, cols), matrix(test, cols)
                    fits = {n: calibrated(make, xtr, ytr, train.doi.to_numpy(), xte) for n, make in models().items()}
                    best = max(fits, key=lambda n: fits[n][1])     # chosen on training cross-validation, never on test
                    p = fits[best][0]
                    preds[set_name] = p
                    sets[set_name] = {"model": best, "cv_pr_auc": fits[best][1], "pr_auc": float(average_precision_score(yte, p)),
                                      "pr_auc_ci95": cluster_bootstrap(test.doi.to_numpy(), lambda i, p=p: average_precision_score(yte[i], p[i])),
                                      "roc_auc": float(roc_auc_score(yte, p)), "brier": float(brier_score_loss(yte, p)), "ece": ece_binary(yte, p),
                                      **{f"budget_{int(b * 100)}": alert_metrics(yte, p, b) for b in BUDGETS},
                                      "test_pr_auc_all_models": {n: float(average_precision_score(yte, f[0])) for n, f in fits.items()}}
                    rows.append({"offset_months": off, "outcome": outcome, "features": set_name, "model": best, "test_n": len(yte), "prevalence": float(yte.mean()),
                                 "pr_auc": sets[set_name]["pr_auc"], "roc_auc": sets[set_name]["roc_auc"], "brier": sets[set_name]["brier"],
                                 "precision_top10": sets[set_name]["budget_10"]["precision"], "recall_top20": sets[set_name]["budget_20"]["recall"]})
                chosen = max(sets, key=lambda s: sets[s]["cv_pr_auc"])
                p = preds[chosen]
                k = max(1, int(round(0.2 * len(yte))))
                top = np.argsort(-p, kind="stable")[:k]
                lead = test.lead_days.to_numpy()[top][yte[top] == 1]
                gain = preds["combined"] - preds["metadata_only"]
                results[f"{outcome}@{off}"] = {
                    "train": int(len(train)), "test": int(len(test)), "train_prevalence": float(ytr.mean()), "test_prevalence": float(yte.mean()),
                    "elevated_bar": bar, "sets": sets, "selected_set": chosen,
                    "combined_minus_metadata_pr_auc": float(average_precision_score(yte, preds["combined"]) - average_precision_score(yte, preds["metadata_only"])),
                    "combined_minus_metadata_ci95": cluster_bootstrap(test.doi.to_numpy(), lambda i: average_precision_score(yte[i], preds["combined"][i]) - average_precision_score(yte[i], preds["metadata_only"][i])),
                    "median_days_to_first_citation_true_alerts": float(np.nanmedian(lead.astype(float))) if len(lead) else None,
                    "decision_curve": net_benefit(yte, p)}
                pd.DataFrame({"doi": test.doi, "cutoff": test.cutoff, "y": yte, **{s: v.round(5) for s, v in preds.items()}}).to_csv(run.dir / f"test_{outcome}_{off}m.csv", index=False)
                print(off, outcome, len(train), len(test), round(float(yte.mean()), 3), {s: round(v["pr_auc"], 3) for s, v in sets.items()}, chosen)
        run.results = run.results | {"cells": results}
        run.save("results.json", run.results)
        run.artifacts.append(table("m09_early_warning", pd.DataFrame(rows)))
        curve = results["sustained@0"]["decision_curve"]
        t = [c["threshold"] for c in curve]
        run.artifacts += figures.lines("m09_decision_curve_sustained", [("model", t, [c["model"] for c in curve], None), ("alert every paper", t, [c["alert_all"] for c in curve], None)],
                                       "Alert threshold (probability)", "Net benefit", "Decision curve at retraction, sustained citation", ylim=(-0.2, max(c["alert_all"] for c in curve) + 0.1))


if __name__ == "__main__":
    main()
