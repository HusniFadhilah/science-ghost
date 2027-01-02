"""Blind double-annotation sample and agreement / adjudication workflow for citation intent.

  python3 -m research.module_02.annotation sample
  python3 -m research.module_02.annotation agreement A.csv B.csv
"""
from __future__ import annotations

import json
import random
import sys

import pandas as pd

from research.module_02.metrics import label_agreement
from research.shared import datasets
from research.shared.common import DATA, SEED

LABELS = ["background", "methodological", "supportive", "critical", "neutral", "retraction_acknowledgment", "ambiguous", "unclassifiable"]
SAMPLE = 300
OUT = DATA / "annotation"


def sample(n: int = SAMPLE) -> None:
    """Stratified by rule label so rare categories appear; rule labels are kept out of the annotators' file."""
    frame = datasets.passage_table()
    rng = random.Random(SEED)
    pools = {}
    for row in frame.sort_values("passage_id").itertuples():
        pools.setdefault(row.rule_labels.split("|")[0], []).append(row.passage_id)
    chosen: list[str] = []
    for label in sorted(pools):
        rng.shuffle(pools[label])
    while len(chosen) < n and any(pools.values()):
        for label in sorted(pools):
            if pools[label] and len(chosen) < n:
                chosen.append(pools[label].pop())
    rng.shuffle(chosen)
    rows = frame.set_index("passage_id").loc[chosen].reset_index()
    OUT.mkdir(parents=True, exist_ok=True)
    if (OUT / "annotator_A.csv").exists():
        print("sample already drawn; annotator files and key are kept as they are")
        return
    blind = rows[["passage_id", "section", "before", "sentence", "after", "retraction_date", "citing_date", "license"]].copy()
    blind["labels"], blind["annotator_note"] = "", ""
    for name in ("annotator_A.csv", "annotator_B.csv"):
        if (OUT / name).exists():
            print("kept existing", name, "(never overwritten)")
            continue
        blind.to_csv(OUT / name, index=False)
    rows[["passage_id", "cited_doi", "rule_labels", "citing_id", "pmcid"]].to_csv(OUT / "key_do_not_show_annotators.csv", index=False)
    print("sample", len(blind))


def parse(cell) -> set:
    labels = {x.strip().lower() for x in str(cell).replace(";", "|").split("|") if x.strip() and str(cell) != "nan"}
    unknown = labels - set(LABELS)
    if unknown:
        raise ValueError(f"unknown label(s): {sorted(unknown)}; allowed: {LABELS}")
    return labels


def agreement(path_a: str, path_b: str) -> dict:
    a, b = pd.read_csv(path_a).set_index("passage_id"), pd.read_csv(path_b).set_index("passage_id")
    both = [i for i in a.index if i in b.index and parse(a.at[i, "labels"]) and parse(b.at[i, "labels"])]
    result = label_agreement([parse(a.at[i, "labels"]) for i in both], [parse(b.at[i, "labels"]) for i in both], LABELS)
    disagreements = [{"passage_id": i, "annotator_A": "|".join(sorted(parse(a.at[i, "labels"]))),
                      "annotator_B": "|".join(sorted(parse(b.at[i, "labels"]))), "adjudicated": "", "sentence": a.at[i, "sentence"]}
                     for i in both if parse(a.at[i, "labels"]) != parse(b.at[i, "labels"])]
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(disagreements).to_csv(OUT / "adjudication.csv", index=False)
    return result | {"to_adjudicate": len(disagreements)}


if __name__ == "__main__":
    if sys.argv[1:2] == ["agreement"]:
        print(json.dumps(agreement(*sys.argv[2:4]), indent=1))
    else:
        sample()
