"""Module 01: will a retracted paper receive at least one new citation within 6, 12 or 24 months?

Chronological, purged train / validation / calibration / test. Graph networks for the same task are in module 10.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance
from sklearn.metrics import average_precision_score, brier_score_loss

from research.shared import figures, splits
from research.shared.common import DATASETS, HORIZONS, SEED, cluster_bootstrap, experiment, latest, table
from research.shared.evaluate import best_threshold, binary, platt, reliability
from research.shared.features import ALL, matrix
from research.shared.models import classifiers

CONFIG = {"seed": SEED, "target": "at least one new citing record in (cutoff, cutoff+h]", "horizons": list(HORIZONS),
          "features": ALL, "selection": "validation log loss", "calibration": "Platt scaling on the calibration period",
          "threshold": "maximum macro-F1 on the calibration period", "uncertainty": "paper-cluster bootstrap, 1000 resamples"}


def main() -> None:
    frame = pd.read_parquet(DATASETS / "E_snapshots.parquet")
    with experiment("module_01", "persistence_classification", CONFIG) as run:
        horizons, rows, calibration = {}, [], {}
        for h in HORIZONS:
            part = splits.split(frame, h)
            x = {k: matrix(v, ALL) for k, v in part.items()}
            y = {k: (v.y > 0).astype(int).to_numpy() for k, v in part.items()}
            raw, chosen, fitted = {}, {}, {}
            # rate baseline: Poisson probability from the last 12 months' count
            raw["rate"] = {k: 1 - np.exp(-(v.n_12m.to_numpy(float) + 0.25) * h / 12) for k, v in part.items()}
            chosen["rate"] = {}
            for name, grid in classifiers().items():
                best = None
                for params, make in grid:
                    model = make().fit(x["train"], y["train"])
                    p = model.predict_proba(x["val"])[:, 1]
                    loss = -np.mean(y["val"] * np.log(p.clip(1e-6)) + (1 - y["val"]) * np.log((1 - p).clip(1e-6)))
                    if best is None or loss < best[0]:
                        best = (loss, params, model)
                chosen[name] = best[1] | {"validation_log_loss": float(best[0])}
                fitted[name] = best[2]
                raw[name] = {k: best[2].predict_proba(x[k])[:, 1] for k in x}
            test = part["test"]
            seen = set(part["train"].doi)
            unseen = (~test.doi.isin(seen)).to_numpy()
            results, probs = {}, {}
            for name, p in raw.items():
                cal = platt(p["cal"], y["cal"])
                q = cal(p["test"])
                probs[name] = q
                t = best_threshold(y["cal"], cal(p["cal"]))
                results[name] = binary(y["test"], q, t) | {
                    "threshold": t, "uncalibrated_brier": float(brier_score_loss(y["test"], p["test"])),
                    "unseen_papers_only": binary(y["test"][unseen], q[unseen], t) if unseen.sum() > 30 else None,
                    "hyperparameters": chosen[name]}
                results[name]["brier_ci95"] = cluster_bootstrap(test.doi.to_numpy(), lambda i, q=q: brier_score_loss(y["test"][i], q[i]))
                results[name]["pr_auc_ci95"] = cluster_bootstrap(test.doi.to_numpy(), lambda i, q=q: average_precision_score(y["test"][i], q[i]))
                rows.append({"horizon": h, "model": name, **{k: results[name][k] for k in ("n", "prevalence", "pr_auc", "roc_auc", "macro_f1", "brier", "ece", "uncalibrated_brier")}})
            selected = min((n for n in results if n != "rate"), key=lambda n: results[n]["hyperparameters"]["validation_log_loss"])
            diff = {
                "brier_selected_minus_rate": float(results[selected]["brier"] - results["rate"]["brier"]),
                "ci95": cluster_bootstrap(test.doi.to_numpy(), lambda i: brier_score_loss(y["test"][i], probs[selected][i]) - brier_score_loss(y["test"][i], probs["rate"][i]))}
            by_domain = {d: binary(y["test"][(test.domain == d).to_numpy()], probs[selected][(test.domain == d).to_numpy()], results[selected]["threshold"])
                         | {"papers": int(test[test.domain == d].doi.nunique())} for d in sorted(test.domain.unique())}
            importance = permutation_importance(fitted[selected], x["test"], y["test"], scoring="neg_brier_score", n_repeats=5, random_state=SEED, n_jobs=1)
            top = sorted(zip(ALL, importance.importances_mean), key=lambda t: -t[1])[:8]
            horizons[str(h)] = {"sizes": {k: {"rows": int(len(v)), "papers": int(v.doi.nunique()), "cutoffs": [v.cutoff.min(), v.cutoff.max()]} for k, v in part.items()},
                                "models": results, "selected_on_validation": selected, "versus_rate_baseline": diff, "by_discipline": by_domain,
                                "permutation_importance_brier": [{"feature": f, "increase": float(v)} for f, v in top]}
            calibration[h] = reliability(y["test"], probs[selected])
            pd.DataFrame({"doi": test.doi, "cutoff": test.cutoff, "y": y["test"], **{n: p.round(5) for n, p in probs.items()}}).to_csv(run.dir / f"test_predictions_h{h}.csv", index=False)
            print(h, selected, {n: (round(r["pr_auc"], 3), round(r["brier"], 4)) for n, r in results.items()}, diff)
        run.results = run.results | {"horizons": horizons}
        run.save("results.json", run.results)
        run.artifacts.append(table("m01_model_comparison", pd.DataFrame(rows)))
        run.artifacts += figures.lines("m01_calibration", [(f"{h} months", [r["predicted"] for r in c], [r["observed"] for r in c], None) for h, c in calibration.items()],
                                       "Predicted probability", "Observed share", "Test-period calibration of the selected model", diagonal=True)
        names = list(horizons["12"]["models"])
        run.artifacts += figures.dot_interval("m01_brier_12m", names, [horizons["12"]["models"][n]["brier"] for n in names],
                                              [horizons["12"]["models"][n]["brier_ci95"] for n in names], "Test Brier score, 12-month horizon (lower is better)",
                                              "Persistence prediction, 12 months (95% paper-bootstrap CI)")


if __name__ == "__main__":
    main()
