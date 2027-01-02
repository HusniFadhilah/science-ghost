"""Module 04: disciplinary heterogeneity of post-retraction citation."""
from __future__ import annotations

import json
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf

from research.shared import datasets, figures
from research.shared.common import CENSOR, SEED, add_months, benjamini_hochberg, cluster_bootstrap, experiment, latest, table
from research.shared.features import years

warnings.filterwarnings("ignore")
CONFIG = {"seed": SEED, "post_window_months": 48, "pre_window_months": 24, "bootstrap": 2000, "permutations": 20000,
          "outcome": "citing records dated after the retraction and within 48 months of it", "censor": CENSOR,
          "did": "log((post/4 + 0.25) / (pre/2 + 0.25)) for the retracted paper minus the same for its control"}
NAMES = {"HSC": "Health sciences", "BLS": "Biology and life sciences", "PHY": "Physical sciences",
         "SOC": "Social sciences", "B/T": "Business and technology", "ENV": "Environment", "HUM": "Humanities"}


def window_counts(citers: list[dict], event: str) -> tuple[int, int]:
    lo, hi = add_months(event, -CONFIG["pre_window_months"]), add_months(event, CONFIG["post_window_months"])
    return (sum(lo <= c["date"] < event for c in citers), sum(event < c["date"] <= hi for c in citers))


def paper_table() -> pd.DataFrame:
    rows = []
    for p in datasets.study_papers().values():
        event = p["retraction"]
        if add_months(event, CONFIG["post_window_months"]) > CENSOR:
            continue
        _, post = window_counts(p["citers"], event)
        rows.append({"doi": p["doi"], "domain": p["domain"], "field": p["field"] or "Unknown", "post4y": post,
                     "log_pre_total": np.log1p(sum(c["date"] < event for c in p["citers"])),
                     "publication_age": years(p["published"], event), "retraction_year": int(event[:4]), "oa": int(bool(p["oa"]))})
    return pd.DataFrame(rows)


def pair_table() -> pd.DataFrame:
    rows = []
    for p in datasets.control_pairs():
        if add_months(p["event"], CONFIG["post_window_months"]) > CENSOR:
            continue
        r = {"doi": p["doi"], "domain": p["domain"], "same_field": bool(p["field"] and p["field"] == p["control_field"])}
        for arm in ("case", "control"):
            pre, post = window_counts(p[arm], p["event"])
            r |= {f"{arm}_pre2y": pre, f"{arm}_post4y": post,
                  f"{arm}_logratio": float(np.log((post / 4 + 0.25) / (pre / 2 + 0.25)))}
        r["did"] = r["case_logratio"] - r["control_logratio"]
        rows.append(r)
    return pd.DataFrame(rows)


def sign_flip_p(x: np.ndarray, rng) -> float:
    observed = abs(x.mean())
    flips = rng.choice([-1.0, 1.0], size=(CONFIG["permutations"], len(x)))
    return float((1 + (np.abs((flips * x).mean(1)) >= observed - 1e-12).sum()) / (CONFIG["permutations"] + 1))


def boot_mean(x: np.ndarray, stat=np.mean) -> list:
    return cluster_bootstrap(np.arange(len(x)), lambda i: float(stat(x[i])), CONFIG["bootstrap"])


def main() -> None:
    rng = np.random.default_rng(SEED)
    papers, pairs = paper_table(), pair_table()
    with experiment("module_04", "heterogeneity", CONFIG) as run:
        desc = []
        for d, g in papers.groupby("domain"):
            y = g.post4y.to_numpy(float)
            desc.append({"domain": d, "name": NAMES.get(d, d), "papers": int(len(g)), "mean": float(y.mean()),
                         "mean_ci95": boot_mean(y), "median": float(np.median(y)), "share_cited": float((y > 0).mean())})
        run.results["descriptive"] = desc

        x = pd.get_dummies(papers.domain, dtype=float).drop(columns="HSC")
        x = pd.concat([x, papers[["log_pre_total", "publication_age", "retraction_year", "oa"]].astype(float)], axis=1)
        x["retraction_year"] -= papers.retraction_year.mean()
        nb = sm.NegativeBinomial(papers.post4y, sm.add_constant(x)).fit(disp=False, maxiter=500)
        ci = nb.conf_int()
        terms = [t for t in nb.params.index if t not in ("const", "alpha")]
        q = benjamini_hochberg([float(nb.pvalues[t]) for t in terms])
        run.results["negative_binomial"] = {
            "n": int(nb.nobs), "converged": bool(nb.mle_retvals["converged"]), "alpha": float(nb.params["alpha"]),
            "reference_domain": "HSC", "terms": [
                {"term": t, "rate_ratio": float(np.exp(nb.params[t])), "lower": float(np.exp(ci.loc[t, 0])),
                 "upper": float(np.exp(ci.loc[t, 1])), "p": float(nb.pvalues[t]), "q_bh": float(qq)} for t, qq in zip(terms, q)]}

        mixed = smf.mixedlm("np.log1p(post4y) ~ log_pre_total + publication_age + retraction_year + oa", papers, groups=papers.field).fit()
        between, within = float(mixed.cov_re.iloc[0, 0]), float(mixed.scale)
        run.results["multilevel"] = {"fields": int(papers.field.nunique()), "between_field_variance": between,
                                     "residual_variance": within, "icc": between / (between + within), "converged": bool(mixed.converged)}

        matched, pvals = [], []
        for d, g in [("ALL", pairs)] + list(pairs.groupby("domain")):
            v = g.did.to_numpy(float)
            row = {"domain": d, "name": NAMES.get(d, "All pairs"), "pairs": int(len(g)), "did_log_ratio": float(v.mean()),
                   "ci95": boot_mean(v) if len(v) >= 5 else None, "ratio_of_ratios": float(np.exp(v.mean())),
                   "p": sign_flip_p(v, rng), "standardised_effect": float(v.mean() / v.std(ddof=1)) if len(v) > 1 else None,
                   "case_mean_post4y": float(g.case_post4y.mean()), "control_mean_post4y": float(g.control_post4y.mean())}
            matched.append(row)
            if d != "ALL":
                pvals.append(row["p"])
        for row, qq in zip(matched[1:], benjamini_hochberg(pvals)):
            row["q_bh"] = float(qq)
        run.results["matched"] = matched
        same = pairs[pairs.same_field].did.to_numpy(float)
        run.results["matched_same_field_only"] = {"pairs": int(len(same)), "ratio_of_ratios": float(np.exp(same.mean())),
                                                  "ci95_log": boot_mean(same), "p": sign_flip_p(same, rng),
                                                  "note": "Controls were matched on venue, year, type and earlier citations, not on field."}
        run.results["papers"] = int(len(papers))
        run.save("results.json", run.results)
        papers.to_csv(run.dir / "paper_level.csv", index=False)
        pairs.to_csv(run.dir / "pair_level.csv", index=False)

        order = sorted(desc, key=lambda r: -r["mean"])
        run.artifacts += figures.dot_interval("m04_mean_post_citations", [f"{r['name']} (n={r['papers']})" for r in order],
                                              [r["mean"] for r in order], [r["mean_ci95"] for r in order],
                                              "Mean citing records in the 4 years after retraction (95% CI)", "Citations after retraction by discipline")
        rows = [r for r in matched if r["ci95"]]
        run.artifacts += figures.dot_interval("m04_matched_did", [f"{r['name']} (n={r['pairs']})" for r in rows],
                                              [r["ratio_of_ratios"] for r in rows], [[float(np.exp(a)), float(np.exp(b))] for a, b in [r["ci95"] for r in rows]],
                                              "Post/pre citation-rate ratio, retracted relative to control (95% CI)",
                                              "Change after retraction compared with matched papers", reference=1.0)
        run.artifacts.append(table("m04_descriptive", pd.DataFrame(desc)))
        run.artifacts.append(table("m04_negative_binomial", pd.DataFrame(run.results["negative_binomial"]["terms"])))
        run.artifacts.append(table("m04_matched", pd.DataFrame(matched)))


if __name__ == "__main__":
    main()
    r = latest("module_04", "results.json")
    for row in r["matched"]:
        print(row["domain"], row["pairs"], round(row["ratio_of_ratios"], 3), row["ci95"] and [round(float(np.exp(c)), 3) for c in row["ci95"]], round(row["p"], 4), round(row.get("q_bh", -1), 4))
    print([(d["domain"], d["papers"], round(d["mean"], 1), d["median"]) for d in r["descriptive"]])
    print(r["negative_binomial"]["converged"], [(t["term"], round(t["rate_ratio"], 2), round(t["q_bh"], 3)) for t in r["negative_binomial"]["terms"]])
    print(r["multilevel"])
