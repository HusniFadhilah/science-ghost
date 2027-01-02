"""Module 03: temporal dynamics of post-retraction citations (survival and recurrent events)."""
from __future__ import annotations

import datetime as dt
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from lifelines import CoxPHFitter, KaplanMeierFitter, LogLogisticAFTFitter, LogNormalAFTFitter, WeibullAFTFitter
from lifelines.statistics import multivariate_logrank_test, proportional_hazard_test
from lifelines.utils import concordance_index
from statsmodels.duration.hazard_regression import PHReg

from pipeline.sg.analytics import relation
from research.shared import datasets, figures
from research.shared.common import CENSOR, SEED, cluster_bootstrap, experiment, table
from research.shared.features import DOMAINS, years

warnings.filterwarnings("ignore")
CONFIG = {"seed": SEED, "time_origin": "retraction notice date (Retraction Watch)", "censor": CENSOR,
          "train_retraction_years_up_to": 2016, "bin_years": [0, 0.5, 1, 2, 3, 5, 7, 10, 20],
          "covariates": ["log_pre_total", "log_pre_rate", "age_at_retraction", "retraction_year", "oa", "domain"],
          "same_day_and_1january_records": "excluded as ambiguous"}


def post_days(event: str, citers: list[dict]) -> list[int]:
    """Days from the event to each citing record that is unambiguously after it and before the censor date."""
    e = dt.date.fromisoformat(event)
    return sorted((dt.date.fromisoformat(c["date"]) - e).days for c in citers
                  if c["date"] <= CENSOR and relation(c["date"], event) == "post")


def paper_table() -> pd.DataFrame:
    rows = []
    for p in datasets.study_papers().values():
        d = post_days(p["retraction"], p["citers"])
        follow = (dt.date.fromisoformat(CENSOR) - dt.date.fromisoformat(p["retraction"])).days
        pre = sum(c["date"] < p["retraction"] for c in p["citers"])
        age = max(years(p["published"], p["retraction"]), 0.25)
        rows.append({"doi": p["doi"], "domain": p["domain"], "T": max(d[0] if d else follow, 1) / 365.25,
                     "E": int(bool(d)), "log_pre_total": np.log1p(pre), "log_pre_rate": np.log1p(pre / age),
                     "age_at_retraction": age, "retraction_year": int(p["retraction"][:4]), "oa": int(bool(p["oa"])),
                     "follow": follow / 365.25, "events": [x / 365.25 for x in d]})
    return pd.DataFrame(rows)


def design(frame: pd.DataFrame) -> pd.DataFrame:
    x = frame[["log_pre_total", "log_pre_rate", "age_at_retraction", "retraction_year", "oa"]].astype(float).copy()
    for d in DOMAINS:
        if d != "HSC" and (frame.domain == d).any():
            x[f"domain_{d}"] = (frame.domain == d).astype(float)
    return x


def brier_at(model, x: pd.DataFrame, frame: pd.DataFrame, horizons: list[float]) -> dict:
    """No censoring before these horizons (checked), so the Brier score is a plain mean."""
    assert ((frame.E == 1) | (frame.follow >= max(horizons))).all()
    surv = model.predict_survival_function(x, times=horizons).to_numpy().T
    out = {}
    for j, h in enumerate(horizons):
        alive = ((frame["T"] > h) | (frame.E == 0)).to_numpy(float)
        out[h] = (float(np.mean((surv[:, j] - alive) ** 2)), float(np.mean((alive.mean() - alive) ** 2)))
    return out


def person_period(arm_events: list[tuple[str, str, int, float, list[float]]]) -> pd.DataFrame:
    """Rows of (paper, arm, time-since-retraction bin) with exposure and event count."""
    bins = CONFIG["bin_years"]
    rows = []
    for pair, domain, arm, follow, events in arm_events:
        for lo, hi in zip(bins[:-1], bins[1:]):
            exposure = min(follow, hi) - lo
            if exposure <= 0:
                break
            rows.append({"pair": pair, "domain": domain, "arm": arm, "bin": lo, "exposure": exposure,
                         "n": sum(lo < e <= hi for e in events)})
    return pd.DataFrame(rows)


def intensity(pp: pd.DataFrame) -> list[dict]:
    """Citations per paper-year in each bin with paper-bootstrap intervals."""
    out = []
    for (arm, lo), g in pp.groupby(["arm", "bin"]):
        n, e = g.n.to_numpy(), g.exposure.to_numpy()
        ci = cluster_bootstrap(g.pair.to_numpy(), lambda i: n[i].sum() / e[i].sum(), 1000)
        out.append({"arm": int(arm), "bin": float(lo), "papers": int(g.pair.nunique()), "events": int(n.sum()),
                    "paper_years": float(e.sum()), "rate": float(n.sum() / e.sum()), "ci95": ci})
    return out


def main() -> None:
    frame = paper_table()
    with experiment("module_03", "survival", CONFIG) as run:
        km = KaplanMeierFitter().fit(frame["T"], frame.E)
        by_domain = {}
        for d, g in frame.groupby("domain"):
            f = KaplanMeierFitter().fit(g["T"], g.E)
            by_domain[d] = {"n": int(len(g)), "median_years": f.median_survival_time_,
                            "cited_within_1y": 1 - f.predict(1.0), "cited_within_2y": 1 - f.predict(2.0)}
        lr = multivariate_logrank_test(frame["T"], frame.domain, frame.E)
        curve = km.survival_function_.reset_index()
        band = km.confidence_interval_
        run.results["time_to_first"] = {
            "n": int(len(frame)), "events": int(frame.E.sum()), "median_years": km.median_survival_time_,
            "cited_within_0.5y": 1 - km.predict(0.5), "cited_within_1y": 1 - km.predict(1.0),
            "cited_within_2y": 1 - km.predict(2.0), "by_domain": by_domain,
            "logrank_domains": {"chi2": lr.test_statistic, "p": lr.p_value}}

        # Cox model, proportional-hazards check, parametric AFT alternatives (all papers, explanatory)
        x = design(frame)
        full = x.assign(T=frame["T"], E=frame.E)
        cox = CoxPHFitter().fit(full, "T", "E")
        ph = proportional_hazard_test(cox, full, time_transform="rank").summary
        coefs = cox.summary[["exp(coef)", "exp(coef) lower 95%", "exp(coef) upper 95%", "p"]]
        coefs.columns = ["hazard_ratio", "lower", "upper", "p"]
        coefs = coefs.assign(ph_test_p=ph["p"].reindex(coefs.index).values).reset_index(names="term")
        run.results["cox"] = {"concordance_in_sample": cox.concordance_index_, "terms": coefs.to_dict("records"),
                              "ph_violations_p<0.05": [t for t, p in zip(coefs.term, coefs.ph_test_p) if p < 0.05]}
        aft = {}
        for name, cls in (("weibull", WeibullAFTFitter), ("lognormal", LogNormalAFTFitter), ("loglogistic", LogLogisticAFTFitter)):
            m = cls(penalizer=0.001).fit(full, "T", "E")
            aft[name] = {"aic": m.AIC_, "concordance": m.concordance_index_}
        run.results["aft"] = aft

        # Chronological hold-out: fit on early retractions, evaluate on later ones
        cut = CONFIG["train_retraction_years_up_to"]
        tr, te = frame.retraction_year <= cut, frame.retraction_year > cut
        cols = [c for c in x.columns if c != "retraction_year"]   # cannot extrapolate a year never seen
        train = x.loc[tr, cols].assign(T=frame["T"][tr], E=frame.E[tr])
        holdout = {"train_n": int(tr.sum()), "test_n": int(te.sum())}
        for name, m in (("cox", CoxPHFitter(penalizer=0.01)), ("weibull_aft", WeibullAFTFitter(penalizer=0.001)),
                        ("lognormal_aft", LogNormalAFTFitter(penalizer=0.001))):
            m.fit(train, "T", "E")
            if name == "cox":
                risk = -m.predict_partial_hazard(x.loc[te, cols])
            else:
                risk = m.predict_median(x.loc[te, cols]).clip(upper=100)
            b = brier_at(m, x.loc[te, cols], frame[te], [0.25, 0.5, 1.0, 2.0])
            surv1 = 1 - m.predict_survival_function(x.loc[te, cols], times=[1.0]).iloc[0].to_numpy()
            obs1 = ((frame.E[te] == 1) & (frame["T"][te] <= 1.0)).to_numpy(float)
            order = np.argsort(surv1)
            holdout[name] = {
                "c_index": concordance_index(frame["T"][te], risk, frame.E[te]),
                "brier_by_year": {str(h): {"model": v[0], "no_covariate_reference": v[1]} for h, v in b.items()},
                "calibration_1y_quintiles": [{"predicted": float(surv1[i].mean()), "observed": float(obs1[i].mean()),
                                              "n": int(len(i))} for i in np.array_split(order, 5)]}
        run.results["chronological_holdout"] = holdout

        # Recurrent events: gap times, stratified by event order (PWP-GT), robust errors clustered by paper
        rec = []
        for r in frame.itertuples():
            previous = 0.0
            for k, t in enumerate(r.events):
                rec.append((r.Index, k, max(t - previous, 1 / 365.25), 1))
                previous = t
            rec.append((r.Index, len(r.events), max(r.follow - previous, 1 / 365.25), 0))
        rec = pd.DataFrame(rec, columns=["paper", "order", "gap", "status"])
        rx = x.loc[rec.paper].reset_index(drop=True)
        rx["log_previous"] = np.log1p(rec.order.to_numpy())
        fit = PHReg(rec.gap.to_numpy(), rx.to_numpy(float), status=rec.status.to_numpy(),
                    strata=np.minimum(rec.order.to_numpy(), 3), ties="efron").fit(groups=rec.paper.to_numpy())
        run.results["recurrent_pwp_gap_time"] = {
            "rows": int(len(rec)), "events": int(rec.status.sum()), "strata": "event order 1, 2, 3, 4+",
            "terms": [{"term": t, "hazard_ratio": float(np.exp(b)), "lower": float(np.exp(b - 1.96 * s)),
                       "upper": float(np.exp(b + 1.96 * s)), "p": float(p)}
                      for t, b, s, p in zip(rx.columns, fit.params, fit.bse, fit.pvalues)]}

        # Piecewise-constant intensity, retracted papers against matched controls
        arms = []
        for pair in datasets.control_pairs():
            follow = years(pair["event"], CENSOR)
            for arm, key in ((1, "case"), (0, "control")):
                arms.append((pair["doi"], pair["domain"], arm, follow, [d / 365.25 for d in post_days(pair["event"], pair[key])]))
        pp = person_period(arms)
        rates = intensity(pp)
        dummies = pd.get_dummies(pp.bin, prefix="bin", dtype=float)
        inter = dummies.mul(pp.arm, axis=0).add_prefix("retracted_x_")
        glm = sm.GEE(pp.n, pd.concat([dummies, inter], axis=1), groups=pp.pair, family=sm.families.Poisson(),
                     offset=np.log(pp.exposure)).fit()
        ratios = [{"bin": float(c.split("bin_")[1]), "rate_ratio": float(np.exp(glm.params[c])),
                   "lower": float(np.exp(glm.conf_int().loc[c, 0])), "upper": float(np.exp(glm.conf_int().loc[c, 1]))}
                  for c in inter.columns]
        run.results["intensity"] = {"pairs": int(pp.pair.nunique()), "rates": rates, "rate_ratio_case_vs_control": ratios,
                                    "note": "Poisson GEE with log exposure offset, clustered on the matched pair."}

        # sensitivity: drop 1 January dates altogether
        def no_jan(c):
            return [r for r in c if not r["date"].endswith("-01-01")]

        arms2 = [(p["doi"], p["domain"], arm, years(p["event"], CENSOR), [d / 365.25 for d in post_days(p["event"], no_jan(p[k]))])
                 for p in datasets.control_pairs() for arm, k in ((1, "case"), (0, "control"))]
        run.results["sensitivity_without_1january_records"] = intensity(person_period(arms2))

        run.save("km_curve.json", {"t": curve.iloc[:, 0].tolist()[::3], "survival": curve.iloc[:, 1].tolist()[::3]})
        run.save("intensity.json", run.results["intensity"])
        run.save("results.json", run.results)

        labels = curve.iloc[:, 0].to_numpy()
        run.artifacts += figures.lines("m03_km_first_citation", [("Retracted papers", labels, curve.iloc[:, 1], (band.iloc[:, 0], band.iloc[:, 1]))],
                                       "Years since retraction", "Share not yet cited again", "Time to first citation after retraction", step=True, ylim=(0, 1))
        mids = [(a + b) / 2 for a, b in zip(CONFIG["bin_years"][:-1], CONFIG["bin_years"][1:])]
        series = []
        for arm, name in ((1, "Retracted"), (0, "Matched non-retracted")):
            rows = [r for r in rates if r["arm"] == arm and r["bin"] < 10]
            series.append((name, mids[:len(rows)], [r["rate"] for r in rows], ([r["ci95"][0] for r in rows], [r["ci95"][1] for r in rows])))
        run.artifacts += figures.lines("m03_intensity_case_control", series, "Years since the (matched) retraction date",
                                       "Citations per paper-year", "Citation intensity after retraction", ylim=(0, None))
        run.artifacts.append(table("m03_cox_terms", coefs))
        run.artifacts.append(table("m03_rate_ratios", pd.DataFrame(ratios)))


if __name__ == "__main__":
    main()
    from research.shared.common import latest
    import json
    r = latest("module_03", "results.json")
    print(json.dumps({"ttf": {k: v for k, v in r["time_to_first"].items() if k != "by_domain"},
                      "ph_viol": r["cox"]["ph_violations_p<0.05"], "aft": r["aft"],
                      "holdout": {k: (v["c_index"], v["brier_by_year"]["1.0"]) if isinstance(v, dict) else v for k, v in r["chronological_holdout"].items()},
                      "rr": r["intensity"]["rate_ratio_case_vs_control"]}, default=str)[:3000])
