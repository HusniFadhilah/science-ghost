"""Machine pre-annotation by two independent language-model agents (NOT human annotation).

  python3 -m research.module_02.llm_labels DIR_ONE DIR_TWO
Each DIR holds batch_*.jsonl with passage_id, labels, note. The two agents use the same model family, so their
agreement overstates what two independent people would reach, and it says nothing about correctness.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

from research.module_02.annotation import LABELS, parse
from research.module_02.metrics import label_agreement
from research.shared.common import DATA, DATASETS, SEED, cluster_bootstrap, experiment, table
from research.shared.datasets import study_papers

OUT = DATA / "annotation" / "llm"          # kept apart from the human files, which stay blank
ANNOTATORS = ("two Claude Sonnet 5.6 sub-agents (same model), one pass each, 2027-01-01; the second was stopped by a model safeguard "
              "(reasoning_extraction) after writing its six batch files, so it returned no final report")


def read(folder: str) -> dict[str, dict]:
    rows = [json.loads(line) for f in sorted(Path(folder).glob("batch_*.jsonl")) for line in f.read_text(encoding="utf-8").splitlines() if line.strip()]
    out = {r["passage_id"]: r for r in rows}
    assert len(out) == len(rows), "duplicate ids"
    bad = [r["passage_id"] for r in rows if not parse(r["labels"]) or parse(r["labels"]) - set(LABELS)]
    assert not bad, f"invalid labels: {bad[:5]}"
    return out


def main(one: str, two: str) -> None:
    # the agents saw the first draw (kept as *_v1 after ineligible passages were removed from the human sample)
    first = lambda name: next(p for p in (DATA / "annotation" / f"{name}_v1.csv", DATA / "annotation" / f"{name}.csv") if p.exists())
    base = pd.read_csv(first("annotator_A")).fillna("")
    key = pd.read_csv(first("key_do_not_show_annotators")).set_index("passage_id")
    a, b = read(one), read(two)
    ids = base.passage_id.tolist()
    assert set(a) == set(ids) and set(b) == set(ids), "every passage must be labelled by both"
    OUT.mkdir(parents=True, exist_ok=True)
    for name, data in (("llm_annotator_1", a), ("llm_annotator_2", b)):
        frame = base.assign(labels=[data[i]["labels"] for i in ids], annotator_note=[data[i].get("note", "") for i in ids],
                            label_source=f"machine: {ANNOTATORS}")
        frame.to_csv(OUT / f"{name}.csv", index=False)
    sa, sb = [parse(a[i]["labels"]) for i in ids], [parse(b[i]["labels"]) for i in ids]
    agreement = label_agreement(sa, sb, LABELS)
    pd.DataFrame([{"passage_id": i, "agent_1": a[i]["labels"], "agent_2": b[i]["labels"], "human_adjudicated": "",
                   "sentence": base.sentence[n]} for n, i in enumerate(ids) if sa[n] != sb[n]]).to_csv(OUT / "disagreements_for_a_person.csv", index=False)

    # before/after shares use only dated research citers of study-sample papers: the passage set also holds hand-picked showcase
    # papers and records that the citer lists exclude (retraction notices among them)
    papers = study_papers()
    citers = {d: {c["id"] for c in v["citers"]} for d, v in papers.items()}
    corpus = pd.read_parquet(DATASETS / "C_passages.parquet").drop_duplicates("passage_id")
    citing = corpus.set_index("passage_id").citing_id
    doi = key.loc[ids, "cited_doi"].tolist()
    showcase = [d not in papers for d in doi]
    not_citer = [not s_ and citing.get(i) not in citers[d] for i, d, s_ in zip(ids, doi, showcase)]
    undated = (base.citing_date.astype(str) == "").tolist()
    used = pd.Series([not (x or y or z) for x, y, z in zip(showcase, not_citer, undated)]).to_numpy()
    left_out = {"showcase_paper": int(sum(showcase)), "not_a_research_citer": int(sum(not_citer)),
                "undated_among_the_rest": int(sum(z and not (x or y) for x, y, z in zip(showcase, not_citer, undated))), "used": int(used.sum())}
    after = (base.citing_date.astype(str) > base.retraction_date.astype(str)).to_numpy()
    # the sample takes the same number from every rule-label stratum, so shares are reweighted to the eligible corpus passages
    eligible = corpus[[d in papers and c in citers[d] and str(t) not in ("", "None", "nan")
                       for d, c, t in zip(corpus.cited_doi, corpus.citing_id, corpus.citing_date)]]
    stratum = lambda labels: str(labels).split("|")[0]
    population = Counter(stratum(x) for x in eligible.rule_labels)
    mine = [stratum(key.at[i, "rule_labels"]) for i in ids]
    sampled = Counter(h for h, u in zip(mine, used) if u)
    weight = pd.Series([population[h] / sampled[h] if u else 0.0 for h, u in zip(mine, used)]).to_numpy()
    assert (weight[used] > 0).all(), "a sampled passage has no eligible stratum"
    groups = key.loc[ids, "cited_doi"].to_numpy()
    # a label counts only when both agents gave it: conservative, and still unvalidated
    both = [x & y for x, y in zip(sa, sb)]
    shares = {}
    for label in LABELS:
        flag = pd.Series([label in s for s in both]).to_numpy()
        shares[label] = {}
        for period, mask in (("published_after_retraction", after & used), ("published_before_retraction", ~after & used)):
            f, w = flag[mask], weight[mask]
            shares[label][period] = {"n": int(mask.sum()), "share": float((f * w).sum() / w.sum()), "share_in_sample_unweighted": float(f.mean()),
                                     "ci95": cluster_bootstrap(groups[mask], lambda i, f=f, w=w: (f[i] * w[i]).sum() / w[i].sum(), 2000)}
    rules = [set(str(key.at[i, "rule_labels"]).split("|")) for i in ids]
    results = {"label_source": ANNOTATORS, "human_validated": False, "items": len(ids), "llm_llm_agreement": agreement,
               "disagreements": int(sum(x != y for x, y in zip(sa, sb))), "no_shared_label": int(sum(not s for s in both)),
               "count_agent_1": dict(Counter(l for s in sa for l in s)), "count_agent_2": dict(Counter(l for s in sb for l in s)),
               "share_where_both_agree": shares, "passages_in_shares": left_out, "eligible_corpus_passages": int(len(eligible)),
               "rule_classifier_shares_a_label_with_both_agents": float(pd.Series([bool(r & s) for r, s in zip(rules, both) if s]).mean())}
    with experiment("module_02", "llm_preannotation", {"seed": SEED, "annotators": ANNOTATORS, "guidelines_version": 1}) as run:
        run.results.update(results)
        run.save("results.json", results)
        table("m02_llm_preannotation", pd.DataFrame([
            {"label": l, "kappa_llm_llm": agreement["kappa"][l], "share_after": shares[l]["published_after_retraction"]["share"],
             "share_before": shares[l]["published_before_retraction"]["share"]} for l in LABELS]))
    print(json.dumps(results, indent=1, default=float))


if __name__ == "__main__":
    main(*sys.argv[1:3])
