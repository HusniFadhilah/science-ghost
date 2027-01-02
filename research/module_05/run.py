"""Module 05: forecasts of new-citation counts with prediction intervals, evaluated chronologically.

All conformal calibration uses the calibration period only. The adaptive method learns from a test
cutoff's error only after that cutoff's outcome window has closed.
"""
from __future__ import annotations

import lightgbm as lgb
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import PoissonRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from research.shared import figures, splits
from research.shared.common import DATASETS, HORIZONS, SEED, add_months, cluster_bootstrap, experiment, table
from research.shared.features import ALL, matrix

ALPHA = 0.10
ENSEMBLE = 40
ACI_STEP = 0.02
CONFIG = {"seed": SEED, "target": "number of new citing records in (cutoff, cutoff+h]", "horizons": list(HORIZONS), "features": ALL,
          "nominal_coverage": 1 - ALPHA, "bootstrap_ensemble_members": ENSEMBLE, "adaptive_step": ACI_STEP,
          "point_selection": "validation MAE", "conformal_scale": "log(1+count)",
          "note": "coverage is measured, not guaranteed: rows from one paper and successive periods are not exchangeable"}


def conformal_quantile(scores: np.ndarray, alpha: float) -> float:
    n = len(scores)
    level = min(1.0, np.ceil((n + 1) * (1 - alpha)) / n)
    return float(np.quantile(scores, level, method="higher"))


def interval_score(y, lo, hi) -> np.ndarray:
    return (hi - lo) + (2 / ALPHA) * ((lo - y) * (y < lo) + (y - hi) * (y > hi))


def gbm(objective="regression", **kw):
    return lgb.LGBMRegressor(objective=objective, n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=30,
                             subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=2.0, n_jobs=2, random_state=SEED, verbose=-1, **kw)


def adaptive(test: pd.DataFrame, h: int, pred: np.ndarray, truth: np.ndarray, cal_scores: np.ndarray):
    lo, hi = np.zeros(len(test)), np.zeros(len(test))
    alpha, pool, pending = ALPHA, list(cal_scores), []
    for cutoff in sorted(test.cutoff.unique()):
        still = []
        for done_cutoff, scores, misses in pending:   # outcomes that are observable by now
            if add_months(done_cutoff, h) <= cutoff:
                pool.extend(scores)
                alpha = float(np.clip(alpha + ACI_STEP * (ALPHA - misses), 0.01, 0.5))
            else:
                still.append((done_cutoff, scores, misses))
        pending = still
        idx = np.flatnonzero((test.cutoff == cutoff).to_numpy())
        q = conformal_quantile(np.asarray(pool), alpha)
        lo[idx], hi[idx] = np.expm1(pred[idx] - q).clip(0), np.expm1(pred[idx] + q)
        t = np.log1p(truth[idx])
        pending.append((cutoff, np.abs(t - pred[idx]).tolist(), float(np.mean((truth[idx] < lo[idx]) | (truth[idx] > hi[idx])))))
    return lo, hi


def main() -> None:
    frame = pd.read_parquet(DATASETS / "E_snapshots.parquet")
    rng = np.random.default_rng(SEED)
    with experiment("module_05", "count_intervals", CONFIG) as run:
        out, point_rows, interval_rows = {}, [], []
        for h in HORIZONS:
            part = splits.split(frame, h)
            x = {k: matrix(v, ALL) for k, v in part.items()}
            y = {k: v.y.to_numpy(float) for k, v in part.items()}
            ly = {k: np.log1p(v) for k, v in y.items()}
            test, truth = part["test"], y["test"]
            point = {"rate": {k: v.n_12m.to_numpy(float) * h / 12 for k, v in part.items()}}
            poisson = make_pipeline(StandardScaler(), PoissonRegressor(alpha=0.1, max_iter=2000)).fit(x["train"], y["train"])
            point["poisson"] = {k: np.minimum(poisson.predict(x[k]), y["train"].max() * 3) for k in x}
            scale = StandardScaler().fit(x["train"])
            design = {k: sm.add_constant(scale.transform(v), has_constant="add") for k, v in x.items()}
            nb = sm.NegativeBinomial(y["train"], design["train"]).fit(method="bfgs", maxiter=1000, disp=0)
            nb_mu = {k: np.minimum(np.exp(design[k] @ nb.params[:-1]), y["train"].max() * 3) for k in x}
            point["negative_binomial"] = nb_mu
            forest = RandomForestRegressor(300, min_samples_leaf=5, max_features=0.5, n_jobs=2, random_state=SEED).fit(x["train"], ly["train"])
            point["random_forest"] = {k: np.expm1(forest.predict(x[k])) for k in x}
            boost = gbm().fit(x["train"], ly["train"])
            point["gradient_boosting"] = {k: np.expm1(boost.predict(x[k])) for k in x}

            def scores_of(p):
                err = np.abs(truth - p)
                return {"mae": float(err.mean()), "rmse": float(np.sqrt(np.mean((truth - p) ** 2))),
                        "mae_log": float(np.abs(ly["test"] - np.log1p(p)).mean()),
                        "mae_ci95": cluster_bootstrap(test.doi.to_numpy(), lambda i: err[i].mean())}

            points = {n: scores_of(p["test"]) | {"validation_mae": float(np.abs(y["val"] - p["val"]).mean())} for n, p in point.items()}
            selected = min((n for n in points if n != "rate"), key=lambda n: points[n]["validation_mae"])
            lp = {k: np.log1p(point[selected][k]) for k in x}
            point_rows += [{"horizon": h, "model": n, **{k: v for k, v in m.items() if k != "mae_ci95"}} for n, m in points.items()]

            intervals = {}
            a = float(nb.params[-1])
            r, pr = 1 / a, 1 / (1 + a * nb_mu["test"])
            intervals["negative_binomial_parametric"] = (stats.nbinom.ppf(ALPHA / 2, r, pr), stats.nbinom.ppf(1 - ALPHA / 2, r, pr))
            qlo, qhi = gbm("quantile", alpha=ALPHA / 2).fit(x["train"], ly["train"]), gbm("quantile", alpha=1 - ALPHA / 2).fit(x["train"], ly["train"])
            low = {k: qlo.predict(x[k]) for k in ("cal", "test")}
            high = {k: np.maximum(qhi.predict(x[k]), low[k]) for k in ("cal", "test")}
            intervals["quantile_regression"] = (np.expm1(low["test"]).clip(0), np.expm1(high["test"]))
            papers = part["train"].doi.to_numpy()
            unique = np.unique(papers)
            members = {p: np.flatnonzero(papers == p) for p in unique}
            val_preds, test_preds = [], []
            for _ in range(ENSEMBLE):
                idx = np.concatenate([members[p] for p in rng.choice(unique, len(unique))])
                m = gbm().fit(x["train"][idx], ly["train"][idx])
                val_preds.append(m.predict(x["val"]))
                test_preds.append(m.predict(x["test"]))
            residual = ly["val"] - np.mean(val_preds, axis=0)
            draws = np.asarray(test_preds)[rng.integers(0, ENSEMBLE, 400)] + rng.choice(residual, (400, len(truth)))
            intervals["bootstrap_ensemble"] = (np.expm1(np.quantile(draws, ALPHA / 2, axis=0)).clip(0), np.expm1(np.quantile(draws, 1 - ALPHA / 2, axis=0)))
            cal_scores = np.abs(ly["cal"] - lp["cal"])
            q = conformal_quantile(cal_scores, ALPHA)
            intervals["split_conformal"] = (np.expm1(lp["test"] - q).clip(0), np.expm1(lp["test"] + q))
            e = np.maximum(low["cal"] - ly["cal"], ly["cal"] - high["cal"])
            q2 = conformal_quantile(e, ALPHA)
            intervals["conformalized_quantile"] = (np.expm1(low["test"] - q2).clip(0), np.expm1(np.maximum(high["test"] + q2, low["test"] - q2)))
            intervals["adaptive_conformal"] = adaptive(test, h, lp["test"], truth, cal_scores)

            year = test.cutoff.str[:4].to_numpy()
            heavy = truth >= np.quantile(y["cal"], 0.9)
            results = {}
            for name, (lo, hi) in intervals.items():
                covered = ((truth >= lo - 1e-9) & (truth <= hi + 1e-9))
                score = interval_score(truth, lo, hi)
                results[name] = {"coverage": float(covered.mean()), "coverage_ci95": cluster_bootstrap(test.doi.to_numpy(), lambda i: covered[i].mean()),
                                 "mean_width": float((hi - lo).mean()), "median_width": float(np.median(hi - lo)), "interval_score": float(score.mean()),
                                 "coverage_by_year": {yy: float(covered[year == yy].mean()) for yy in sorted(set(year))},
                                 "coverage_by_discipline": {d: {"coverage": float(covered[(test.domain == d).to_numpy()].mean()), "n": int((test.domain == d).sum())} for d in sorted(test.domain.unique())},
                                 "coverage_high_count_rows": float(covered[heavy].mean()), "high_count_rows": int(heavy.sum())}
                interval_rows.append({"horizon": h, "method": name, **{k: results[name][k] for k in ("coverage", "mean_width", "median_width", "interval_score", "coverage_high_count_rows")}})
            psi = {}
            for col in ("rate", "n_12m", "years_since_retraction", "publication_age"):
                edges = np.unique(np.quantile(part["train"][col], np.linspace(0, 1, 11)))
                edges[0], edges[-1] = -np.inf, np.inf
                a_, b_ = (np.histogram(part[k][col], edges)[0] / len(part[k]) + 1e-4 for k in ("train", "test"))
                psi[col] = float(np.sum((b_ - a_) * np.log(b_ / a_)))
            out[str(h)] = {"point": points, "selected_on_validation": selected, "negative_binomial_dispersion": a,
                           "negative_binomial_converged": bool(nb.mle_retvals.get("converged", False)), "intervals": results,
                           "shift": {"mean_count_by_split": {k: float(v.mean()) for k, v in y.items()}, "population_stability_index": psi}}
            pd.DataFrame({"doi": test.doi, "cutoff": test.cutoff, "y": truth, "point": point[selected]["test"].round(3),
                          **{f"{n}_{s}": v.round(3) for n, pair in intervals.items() for s, v in zip(("lo", "hi"), pair)}}).to_csv(run.dir / f"test_intervals_h{h}.csv", index=False)
            print(h, selected, {n: round(m["mae"], 3) for n, m in points.items()})
            print("  ", {n: (round(m["coverage"], 3), round(m["mean_width"], 2), round(m["interval_score"], 2)) for n, m in results.items()})
        run.results = run.results | {"horizons": out}
        run.save("results.json", run.results)
        run.artifacts.append(table("m05_point_forecasts", pd.DataFrame(point_rows)))
        run.artifacts.append(table("m05_intervals", pd.DataFrame(interval_rows)))
        res = out["12"]["intervals"]
        names = list(res)
        run.artifacts += figures.dot_interval("m05_coverage_12m", names, [res[n]["coverage"] for n in names], [res[n]["coverage_ci95"] for n in names],
                                              "Share of test outcomes inside the interval", "Coverage of nominal 90% intervals, 12 months", reference=0.9)


if __name__ == "__main__":
    main()
