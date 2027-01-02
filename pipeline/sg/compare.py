"""Stage: adjusted and per-discipline matched comparisons (descriptive, not causal).

Reads web/public/data/{aggregate,corpus}.json and adds `matched.by_domain` and
`matched.count_regression` to aggregate.json.  Run after sg.build.
"""
from __future__ import annotations

import numpy as np
import statsmodels.api as sm
import statsmodels.formula.api as smf
import pandas as pd
from scipy import stats

from . import analytics as an
from .common import ROOT, read_json, write_json

WEB = ROOT / "web" / "public" / "data"


def holm(p_values: list[float]) -> list[float]:
    order = np.argsort(p_values)
    adjusted = np.empty(len(p_values))
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(p_values) - rank) * p_values[i]))
        adjusted[i] = running
    return [float(x) for x in adjusted]


def main() -> None:
    aggregate = read_json(WEB / "aggregate.json")
    domain = {p["doi"]: p["domain"] for p in read_json(WEB / "corpus.json")}
    pairs = aggregate["matched"]["pairs"]

    groups: dict[str, list] = {}
    for pair in pairs:
        groups.setdefault(domain.get(pair["doi"]) or "Unknown", []).append(pair)
    rows = []
    for name, members in sorted(groups.items()):
        case = np.array([p["case_post"] for p in members], float)
        ctrl = np.array([p["control_post"] for p in members], float)
        log_ratio = np.log((case + 1) / (ctrl + 1))
        ci = an.bootstrap_ci(list(log_ratio), np.mean)
        p_value = float(stats.wilcoxon(case, ctrl).pvalue) if np.any(case != ctrl) else 1.0
        rows.append({"domain": name, "n": len(members), "ratio": float(np.exp(log_ratio.mean())),
                     "ci95": [float(np.exp(x)) for x in ci] if ci is not None else None, "p": p_value})
    for row, adjusted in zip(rows, holm([r["p"] for r in rows])):
        row["p_holm"] = adjusted
    aggregate["matched"]["by_domain"] = rows

    long = pd.DataFrame(
        [{"pair": i, "retracted": flag, "post": p[post], "log_pre": np.log1p(p[pre]), "domain": domain.get(p["doi"]) or "Unknown"}
         for i, p in enumerate(pairs)
         for flag, post, pre in ((1, "case_post", "case_pre"), (0, "control_post", "control_pre"))])
    # Negative binomial with estimated dispersion; standard errors clustered on the matched pair.
    formula = "post ~ retracted + log_pre + C(domain)"
    first = smf.negativebinomial(formula, long).fit(disp=0, maxiter=200)
    alpha = float(first.params["alpha"])
    fit = smf.glm(formula, long, family=sm.families.NegativeBinomial(alpha=alpha)).fit(
        cov_type="cluster", cov_kwds={"groups": long["pair"]})
    ci = fit.conf_int().loc["retracted"]
    aggregate["matched"]["count_regression"] = {
        "model": "negative binomial (log link), standard errors clustered by matched pair",
        "formula": formula, "dispersion_alpha": alpha, "n_rows": int(len(long)), "converged": bool(first.mle_retvals["converged"]),
        "rate_ratio_retracted": float(np.exp(fit.params["retracted"])),
        "ci95": [float(np.exp(ci[0])), float(np.exp(ci[1]))], "p": float(fit.pvalues["retracted"]),
    }
    write_json(WEB / "aggregate.json", aggregate)
    for row in rows:
        print(row)
    print(aggregate["matched"]["count_regression"])


if __name__ == "__main__":
    main()
