"""Per-alert records for the app: retrospective test-period alerts with their uncertainty.

  python3 -m research.module_09.alerts
The interval is a 90% range over refits on papers resampled from the training set. It reflects model
instability only, not all uncertainty about the outcome.
"""
from __future__ import annotations

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold

from research.module_09.run import SETS, TEST_START, TRAIN_END, build, models
from research.shared.common import SEED, experiment, registry
from research.shared.datasets import study_papers
from research.shared.features import matrix

CELLS = [("sustained", 0), ("elevated", 0), ("elevated", 6)]
REFITS = 100
SHOWN = ["pre_total", "n_total", "n_12m", "publication_age", "years_since_retraction"]


def main() -> None:
    frame = build()
    papers = study_papers()
    base = next(r for r in reversed(registry()) if r["module"] == "module_09" and r["name"] == "early_warning" and r["status"] == "completed")
    rng = np.random.default_rng(SEED)
    out = {}
    logit = lambda p: np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6))).reshape(-1, 1)
    for outcome, off in CELLS:
        cell = base["results"]["cells"][f"{outcome}@{off}"]
        chosen = cell["selected_set"]
        name = cell["sets"][chosen]["model"]
        data = frame[frame.offset == off]
        if outcome == "sustained":
            data = data[data.complete24]
        train, test = data[data.cutoff <= TRAIN_END], data[data.cutoff >= TEST_START]
        if outcome == "elevated":
            ytr, yte = ((d.count12 > cell["elevated_bar"]).astype(int).to_numpy() for d in (train, test))
        else:
            ytr, yte = (((d.count12 > 0) & (d.second_year > 0)).astype(int).to_numpy() for d in (train, test))
        x, xt = matrix(train, SETS[chosen]), matrix(test, SETS[chosen])
        groups = train.doi.to_numpy()
        oof = np.zeros(len(ytr))
        for tr, va in GroupKFold(5).split(x, ytr, groups):
            oof[va] = models()[name]().fit(x[tr], ytr[tr]).predict_proba(x[va])[:, 1]
        cal = LogisticRegression(C=1e6).fit(logit(oof), ytr)
        score = lambda m: cal.predict_proba(logit(m.predict_proba(xt)[:, 1]))[:, 1]
        point = score(models()[name]().fit(x, ytr))
        members = [np.flatnonzero(groups == g) for g in np.unique(groups)]
        draws = []
        for _ in range(REFITS):
            idx = np.concatenate([members[i] for i in rng.integers(0, len(members), len(members))])
            if len(np.unique(ytr[idx])) == 2:
                draws.append(score(models()[name]().fit(x[idx], ytr[idx])))
        low, high = np.quantile(np.stack(draws), [0.05, 0.95], axis=0)
        shown = [c for c in SHOWN if c in test.columns]
        alerts = [{"doi": r.doi, "title": papers[r.doi]["title"], "domain": r.domain, "cutoff": r.cutoff, "score": float(p),
                   "low": float(min(lo, p)), "high": float(max(hi, p)), "observed": int(y), "inputs": {c: float(getattr(r, c)) for c in shown}}
                  for r, p, lo, hi, y in zip(test.itertuples(), point, low, high, yte)]
        out[f"{outcome}@{off}"] = {"outcome": outcome, "offset_months": off, "horizon_months": 24 if outcome == "sustained" else 12,
                                   "model": name, "feature_set": chosen, "model_version": base["id"], "n_features": len(SETS[chosen]),
                                   "elevated_bar": cell["elevated_bar"], "refits": len(draws),
                                   "alerts": sorted(alerts, key=lambda a: a["cutoff"])}
        print(outcome, off, name, chosen, len(alerts))
    with experiment("module_09", "alerts", {"seed": SEED, "refits": REFITS, "cells": CELLS}) as run:
        run.results = {"cells": {k: len(v["alerts"]) for k, v in out.items()}}
        run.save("alerts.json", out)


if __name__ == "__main__":
    main()
