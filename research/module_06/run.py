"""Module 06: indirect (second- and third-order) citation pathways, retracted papers against matched controls."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from research.module_04.run import boot_mean, sign_flip_p
from research.module_06.graph import field_mixing, measures, time_respecting
from research.shared import datasets, figures
from research.shared.common import DATA, SEED, benjamini_hochberg, experiment, latest, table

CONFIG = {"seed": SEED, "direct_citation_range": [10, 30], "hops": 3, "null_draws": 200,
          "temporal_rule": "a path step is kept only when the citing record is dated no earlier than the cited one",
          "note": "Reachability through citations is exposure by proximity, not evidence that a claim was reused."}
METRICS = [("n1", "Direct citing records"), ("n2", "Records at two hops"), ("n3", "Records at three hops"),
           ("expansion_2_over_1", "Expansion, hop 2 / hop 1"), ("expansion_3_over_2", "Expansion, hop 3 / hop 2"),
           ("path_multiplicity_2", "Paths per second-hop record"), ("cross_field_share_1", "Outside the paper's field, hop 1"),
           ("cross_field_share_2", "Outside the paper's field, hop 2"), ("cross_field_share_3", "Outside the paper's field, hop 3"),
           ("share_direct_post_event", "Direct citations after retraction"), ("share_post2_via_post_citer", "Later second-hop reach via later citers"),
           ("largest_gateway_share", "Second-hop reach via the largest gateway"), ("communities", "Communities (hops 1-2)"),
           ("modularity", "Modularity (hops 1-2)")]


def main() -> None:
    rng = np.random.default_rng(SEED)
    data = json.loads((DATA / "hop_pairs.json").read_text())
    pairs = {p["doi"]: p for p in datasets.control_pairs()}
    rows, mixing = [], []
    for doi, arms in data["pairs"].items():
        if doi not in pairs:
            continue
        p = pairs[doi]
        for arm in ("case", "control"):
            a = arms[arm]
            # each paper is compared with its own field: matching used venue and year, not field
            own_field = p["field"] if arm == "case" else p["control_field"]
            m = measures(a["levels"], a["edges"], p["published"], p["event"], own_field, a["stopped_after"])
            rows.append({"doi": doi, "arm": arm, "domain": p["domain"], **m})
            mix = field_mixing(time_respecting(a["levels"], a["edges"], p["published"]), rng, CONFIG["null_draws"])
            if mix:
                mixing.append({"doi": doi, "arm": arm, **mix, "difference": mix["observed"] - mix["null_mean"]})
    frame = pd.DataFrame(rows)
    with experiment("module_06", "pathways", CONFIG) as run:
        compared, pvals = [], []
        for key, label in METRICS:
            wide = frame.pivot(index="doi", columns="arm", values=key).astype(float).dropna()
            d = (wide.case - wide.control).to_numpy()
            p = sign_flip_p(d, rng)
            pvals.append(p)
            compared.append({"metric": key, "label": label, "pairs": int(len(d)), "retracted_median": float(wide.case.median()),
                             "control_median": float(wide.control.median()), "mean_difference": float(d.mean()),
                             "ci95": boot_mean(d), "standardised_difference": float(d.mean() / d.std(ddof=1)) if d.std(ddof=1) else 0.0, "p": p})
        for row, q in zip(compared, benjamini_hochberg(pvals)):
            row["q_bh"] = float(q)
        mix = pd.DataFrame(mixing)
        run.results = run.results | {
            "pairs_drawn": len(data["pairs"]), "pairs_eligible": data["eligible"], "compared": compared,
            "field_mixing": {arm: {"networks": int(len(g)), "observed_cross_field_link_share": float(g.observed.mean()),
                                   "shuffled_label_share": float(g.null_mean.mean()), "mean_difference": float(g.difference.mean()),
                                   "ci95": boot_mean(g.difference.to_numpy())} for arm, g in mix.groupby("arm")},
            "totals": {arm: {k: int(g[k].fillna(0).sum()) for k in ("n1", "n2", "n3")} for arm, g in frame.groupby("arm")}}
        run.save("results.json", run.results)
        frame.to_csv(run.dir / "network_level.csv", index=False)

        show = [r for r in compared if r["metric"] not in ("n1", "n2", "n3", "communities")]
        run.artifacts += figures.dot_interval("m06_standardised_differences", [f"{r['label']} (n={r['pairs']})" for r in show],
                                              [r["standardised_difference"] for r in show],
                                              [[c / (r["mean_difference"] / r["standardised_difference"]) for c in r["ci95"]] if r["standardised_difference"] else None for r in show],
                                              "Paired difference, retracted minus control (in SD of differences, 95% CI)",
                                              "Downstream pathways compared with matched papers", reference=0.0)
        run.artifacts.append(table("m06_paired_comparison", pd.DataFrame(compared)))


if __name__ == "__main__":
    main()
    r = latest("module_06", "results.json")
    for c in r["compared"]:
        print(f"{c['metric']:28s} n={c['pairs']} case={c['retracted_median']:.3f} ctl={c['control_median']:.3f} d={c['mean_difference']:.3f} p={c['p']:.3f} q={c['q_bh']:.3f}")
    print(r["field_mixing"], r["totals"])
