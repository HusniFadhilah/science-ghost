"""Stage 7: baselines, evaluation, uncertainty and per-paper forecasts."""
from __future__ import annotations

import json
import platform
import sqlite3
import warnings

import lightgbm as lgb
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LogisticRegression, PoissonRegressor
from sklearn.metrics import (average_precision_score, brier_score_loss, f1_score, mean_absolute_error,
                             mean_poisson_deviance, precision_score, recall_score, roc_auc_score)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from statsmodels.duration.hazard_regression import PHReg

from . import analytics as an
from . import features as ft
from .common import PROCESSED, ROOT, read_json, today, write_json

CONFIG = read_json(ROOT / "configs" / "forecast_v1.json")
SEED = CONFIG["seed"]
warnings.filterwarnings("ignore")


def views() -> dict:
    collected = read_json(PROCESSED / "collected.json")
    observed = max(r["retrieved"] for r in collected.values())
    out = {}
    for doi, rec in sorted(collected.items()):
        sid = rec["seed"]["id"]
        notices = {e["notice_doi"] for e in rec["rw"]["events"] if e["notice_doi"]} - {doi}
        v = ft.paper_view(rec, an.flag_citers(sid, notices, rec["citers"], observed))
        v.update(doi=doi, id=sid, showcase=rec["showcase"], observed=observed)
        out[doi] = v
    return out


def panel(data: dict, lo: int, hi: int) -> pd.DataFrame:
    rows = []
    for v in data.values():
        if v["showcase"]:
            continue
        for c in range(max(lo, int(v["retraction"][:4])), hi + 1):
            rows.append({"doi": v["doi"], "cutoff": c, "domain": v["domain"], "y": ft.target(v, c), **ft.features(v, c)})
    return pd.DataFrame(rows)


def transform(X: pd.DataFrame) -> np.ndarray:
    """log1p for count-like columns (stateless; scaling is fitted on training data only)."""
    X = X.copy()
    for col in ("last1", "last2", "last3", "cumulative", "pre_total", "pre_rate", "recent_cited_within",
                "recent_distinct_fields", "recent_distinct_venues"):
        if col in X:
            X[col] = np.log1p(X[col])
    return X.to_numpy(float)


def count_models():
    p = CONFIG["models"]
    return {
        "poisson": make_pipeline(StandardScaler(), PoissonRegressor(alpha=p["poisson"]["alpha"], max_iter=2000)),
        "random_forest": RandomForestRegressor(random_state=SEED, n_jobs=1, **p["random_forest"]),
        "lightgbm": lgb.LGBMRegressor(objective="poisson", random_state=SEED, deterministic=True, force_row_wise=True,
                                      n_jobs=1, verbose=-1, **p["lightgbm"]),
    }


def class_models():
    p = CONFIG["models"]
    return {
        "logistic": make_pipeline(StandardScaler(), LogisticRegression(C=p["logistic"]["C"], max_iter=4000)),
        "random_forest": RandomForestClassifier(random_state=SEED, n_jobs=1, **p["random_forest"]),
        "lightgbm": lgb.LGBMClassifier(random_state=SEED, deterministic=True, force_row_wise=True, n_jobs=1,
                                       verbose=-1, **p["lightgbm"]),
    }


def ece(y, p, bins: int = 10) -> tuple[float, list[dict]]:
    idx = np.minimum((np.asarray(p) * bins).astype(int), bins - 1)
    total, curve = 0.0, []
    for b in range(bins):
        m = idx == b
        if m.any():
            pred, obs = float(np.mean(p[m])), float(np.mean(y[m]))
            total += m.mean() * abs(pred - obs)
            curve.append({"predicted": pred, "observed": obs, "n": int(m.sum())})
    return float(total), curve


def class_metrics(y, p) -> dict:
    hat = (p >= 0.5).astype(int)
    e, curve = ece(y, p)
    return {"roc_auc": float(roc_auc_score(y, p)), "pr_auc": float(average_precision_score(y, p)),
            "precision": float(precision_score(y, hat, zero_division=0)), "recall": float(recall_score(y, hat, zero_division=0)),
            "f1": float(f1_score(y, hat, zero_division=0)), "brier": float(brier_score_loss(y, p)), "ece": e, "calibration": curve}


def count_metrics(y, p) -> dict:
    p = np.clip(p, 1e-6, None)
    return {"mae": float(mean_absolute_error(y, p)), "rmse": float(np.sqrt(np.mean((y - p) ** 2))),
            "poisson_deviance": float(mean_poisson_deviance(y, p))}


def paper_bootstrap_diff(test: pd.DataFrame, a: np.ndarray, b: np.ndarray, n: int = 2000) -> dict:
    """MAE(a) - MAE(b), resampling whole papers so repeated years are not treated as independent."""
    err = pd.DataFrame({"doi": test.doi.values, "d": np.abs(test.y.values - a) - np.abs(test.y.values - b)})
    g = err.groupby("doi").d.agg(["sum", "count"]).to_numpy()
    rng = np.random.default_rng(SEED)
    boots = []
    for _ in range(n):
        s = g[rng.integers(0, len(g), len(g))].sum(axis=0)
        boots.append(s[0] / s[1])
    return {"difference": float(err.d.mean()), "ci95": [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]}


def conformal_q(y, pred, level: float) -> float:
    score = np.abs(np.sqrt(y) - np.sqrt(pred))
    k = min(int(np.ceil((len(score) + 1) * level)), len(score))
    return float(np.sort(score)[k - 1])


def interval(pred, q):
    root = np.sqrt(pred)
    return np.floor(np.clip(root - q, 0, None) ** 2), np.ceil((root + q) ** 2)


def coverage(y, lo, hi) -> dict:
    return {"coverage": float(np.mean((y >= lo) & (y <= hi))), "mean_width": float(np.mean(hi - lo)), "n": int(len(y))}


def concordance(t, event, risk) -> float:
    num = den = 0.0
    for i in np.where(event)[0]:
        later = t > t[i]
        den += later.sum()
        num += (risk[i] > risk[later]).sum() + 0.5 * (risk[i] == risk[later]).sum()
    return float(num / den) if den else float("nan")


def survival(data, train, test) -> dict:
    observed = next(iter(data.values()))["observed"]

    def durations(frame, censor):
        pairs = [ft.next_citation(data[r.doi], r.cutoff, censor) for r in frame.itertuples()]
        return np.array([max(p[0], 1) for p in pairs], float), np.array([p[1] for p in pairs])

    t_tr, e_tr = durations(train, f"{CONFIG['train_cutoffs'][1] + 1}-12-31")  # only what was known then
    t_te, e_te = durations(test, observed)
    cols = ["last1", "last2", "cumulative", "years_since_retraction", "publication_age"]
    Xtr, Xte = transform(train[cols]), transform(test[cols])
    mean, sd = Xtr.mean(0), Xtr.std(0) + 1e-9
    fit = PHReg(t_tr, (Xtr - mean) / sd, status=e_tr.astype(int), ties="efron").fit()
    risk = ((Xte - mean) / sd) @ fit.params
    return {"model": "Cox proportional hazards", "features": cols, "train_n": int(len(t_tr)), "train_events": int(e_tr.sum()),
            "test_n": int(len(t_te)), "test_events": int(e_te.sum()),
            "c_index": concordance(t_te, e_te, risk), "c_index_baseline_last_year_count": concordance(t_te, e_te, test.last1.to_numpy(float)),
            "note": "Proportional-hazards assumption not tested. Calibration of survival curves not evaluated."}


def main() -> None:
    np.random.seed(SEED)
    data = views()
    train = panel(data, *CONFIG["train_cutoffs"])
    val = panel(data, *CONFIG["validation_cutoffs"])
    test = panel(data, *CONFIG["test_cutoffs"])
    yb = {n: (f.y.values > 0).astype(int) for n, f in (("train", train), ("val", val), ("test", test))}

    results = {"tabular": {}, "tabular+graph": {}}
    preds_val, preds_test, fitted = {}, {}, {}
    for set_name, cols in (("tabular", ft.TABULAR), ("tabular+graph", ft.TABULAR + ft.GRAPH)):
        Xtr, Xva, Xte = (transform(f[cols]) for f in (train, val, test))
        counts, classes = {}, {}
        for name, model in count_models().items():
            model.fit(Xtr, train.y)
            key = (set_name, name)
            preds_val[key], preds_test[key] = model.predict(Xva), model.predict(Xte)
            fitted[key] = (model, cols)
            counts[name] = {"validation": count_metrics(val.y.values, preds_val[key]), "test": count_metrics(test.y.values, preds_test[key])}
        for name, model in class_models().items():
            model.fit(Xtr, yb["train"])
            classes[name] = {"validation": class_metrics(yb["val"], model.predict_proba(Xva)[:, 1]),
                             "test": class_metrics(yb["test"], model.predict_proba(Xte)[:, 1])}
            fitted[(set_name, "cls_" + name)] = (model, cols)
        results[set_name] = {"count": counts, "classification": classes}

    mean = float(train.y.mean())
    baselines = {"population_mean": (np.full(len(val), mean), np.full(len(test), mean)),
                 "last_year_count": (val.last1.to_numpy(float), test.last1.to_numpy(float)),
                 "three_year_average": (val[["last1", "last2", "last3"]].mean(axis=1).to_numpy(), test[["last1", "last2", "last3"]].mean(axis=1).to_numpy())}
    for name, (pv, pt) in baselines.items():
        preds_val[("baseline", name)], preds_test[("baseline", name)] = pv, pt
    results["baselines"] = {"count": {n: {"validation": count_metrics(val.y.values, p[0]), "test": count_metrics(test.y.values, p[1])} for n, p in baselines.items()}}
    base_rate = float(yb["train"].mean())
    results["baselines"]["classification"] = {
        "train_prevalence": {"test": class_metrics(yb["test"], np.full(len(test), base_rate))},
        "cited_last_year": {"test": class_metrics(yb["test"], np.where(test.last1 > 0, 0.99, 0.01))}}

    # model choice uses validation data only
    chosen = min(preds_val, key=lambda k: mean_absolute_error(val.y, preds_val[k]))
    level = CONFIG["interval_level"]
    q = conformal_q(val.y.values, preds_val[chosen], level)
    lo, hi = interval(preds_test[chosen], q)
    uncertainty = {
        "method": "split conformal on square-root residuals, calibrated on the validation period",
        "nominal": level, "q": q, "overall": coverage(test.y.values, lo, hi),
        "by_domain": {d: coverage(test.y.values[m], lo[m], hi[m]) for d in sorted(test.domain.unique()) for m in [(test.domain == d).values]},
        "by_cutoff": {str(c): coverage(test.y.values[m], lo[m], hi[m]) for c in sorted(test.cutoff.unique()) for m in [(test.cutoff == c).values]},
        "caveat": "Coverage guarantees need exchangeable data. Citation behaviour drifts over time and papers repeat across years, so no guarantee is claimed; the figures above are what was measured.",
    }
    # group holdout: whole papers removed from training, evaluated on their test-period rows
    papers = np.array(sorted(train.doi.unique().tolist() + [d for d in test.doi.unique() if d not in set(train.doi)]))
    held = set(np.random.default_rng(SEED).choice(papers, size=len(papers) // 5, replace=False))
    keep, out_rows = ~train.doi.isin(held), test.doi.isin(held)
    group_model = count_models()["lightgbm"].fit(transform(train[keep][ft.TABULAR]), train[keep].y)
    group = {"held_out_papers": len(held), "model": "tabular/lightgbm",
             **count_metrics(test[out_rows].y.values, group_model.predict(transform(test[out_rows][ft.TABULAR]))),
             "last_year_baseline_mae": float(mean_absolute_error(test[out_rows].y, test[out_rows].last1))}
    comparison = {
        "chosen_vs_last_year": paper_bootstrap_diff(test, preds_test[chosen], preds_test[("baseline", "last_year_count")]),
        "graph_ablation": {m: paper_bootstrap_diff(test, preds_test[("tabular+graph", m)], preds_test[("tabular", m)]) for m in count_models()},
        "unseen_paper_holdout": group,
    }

    # apply to every paper at the last complete cutoff
    cut = CONFIG["apply_cutoff"]
    predictions = {}
    limit = float(train.cumulative.max())
    cls_name = min(class_models(), key=lambda n: results["tabular"]["classification"][n]["validation"]["brier"])
    cls_model, cls_cols = fitted[("tabular", "cls_" + cls_name)]
    for v in data.values():
        f = ft.features(v, cut)
        row = pd.DataFrame([f])
        partial = sum(1 for c in v["citers"] if c["date"][:4] == str(cut + 1) and c["date"] <= v["observed"])
        base = {"cutoff": cut, "target_year": cut + 1, "observed_so_far": partial}
        if f["cumulative"] > limit:
            predictions[v["id"]] = base | {"abstained": True, "reason": "Citation volume is beyond anything in the training data."}
            continue
        if chosen[0] == "baseline":
            point = {"population_mean": mean, "last_year_count": f["last1"],
                     "three_year_average": (f["last1"] + f["last2"] + f["last3"]) / 3}[chosen[1]]
        else:
            model, cols = fitted[chosen]
            point = float(model.predict(transform(row[cols]))[0])
        a, b = interval(np.array([point]), q)
        predictions[v["id"]] = base | {"abstained": False, "count": float(point), "lower": float(a[0]), "upper": float(b[0]),
                                       "p_any": float(cls_model.predict_proba(transform(row[cls_cols]))[0, 1])}

    importances = fitted[("tabular+graph", "lightgbm")][0].feature_importances_
    out = {
        "config": CONFIG, "run": today(),
        "software": {"python": platform.python_version(), "scikit-learn": sklearn.__version__, "lightgbm": lgb.__version__},
        "rows": {n: {"n": len(f), "papers": int(f.doi.nunique()), "prevalence": float((f.y > 0).mean()), "mean_count": float(f.y.mean())}
                 for n, f in (("train", train), ("validation", val), ("test", test))},
        "results": results, "chosen_count_model": "/".join(chosen), "chosen_classifier": "tabular/" + cls_name,
        "comparison": comparison, "uncertainty": uncertainty, "survival": survival(data, train, test),
        "lightgbm_split_importance": sorted(zip(ft.TABULAR + ft.GRAPH, map(int, importances)), key=lambda x: -x[1]),
        "not_done": ["Task D (network expansion) is not modelled: second-hop data was collected for only a subset of papers."],
        "known_limits": ["Features are rebuilt from today's OpenAlex snapshot; records indexed late would not have been visible at the cutoff.",
                         "Field and venue labels are current metadata.", "Only retracted papers with 10-300 citations were sampled."],
        "predictions": predictions,
    }
    write_json(ROOT / "web" / "public" / "data" / "models.json", out)
    (ROOT / "configs" / "forecast_v1.results.json").write_text(json.dumps({k: v for k, v in out.items() if k != "predictions"}, indent=1))
    train.assign(split="train").pipe(lambda t: pd.concat([t, val.assign(split="validation"), test.assign(split="test")])).to_parquet(PROCESSED / "exports" / "forecast_panel.parquet", index=False)

    con = sqlite3.connect(PROCESSED / "science_ghost.db")
    con.execute("DELETE FROM model_predictions")
    con.executemany("INSERT INTO model_predictions (publication_id,model,model_version,cutoff,horizon,prediction,lower,upper,created) VALUES (?,?,?,?,?,?,?,?,?)",
                    [(k, out["chosen_count_model"], CONFIG["id"], f"{cut}-12-31", str(cut + 1), p["count"], p["lower"], p["upper"], today()) for k, p in predictions.items() if not p["abstained"]])
    con.execute("INSERT OR REPLACE INTO research_experiments VALUES (?,?,?,?)",
                (CONFIG["id"], json.dumps(CONFIG), json.dumps(out["results"]), today()))
    con.commit()

    for n, r in out["rows"].items():
        print(n, r)
    print("chosen", chosen, cls_name)
    for s in ("baselines", "tabular", "tabular+graph"):
        for m, r in results[s]["count"].items():
            print(f"{s:14} {m:20} val MAE {r['validation']['mae']:.3f}  test MAE {r['test']['mae']:.3f} RMSE {r['test']['rmse']:.3f} dev {r['test']['poisson_deviance']:.3f}")
        for m, r in results[s].get("classification", {}).items():
            t = r["test"]
            print(f"   cls {m:18} AUC {t['roc_auc']:.3f} PR {t['pr_auc']:.3f} Brier {t['brier']:.4f} ECE {t['ece']:.3f}")
    print(comparison, uncertainty["overall"], out["survival"])


if __name__ == "__main__":
    main()
