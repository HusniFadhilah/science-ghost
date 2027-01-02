"""Stage 1: datasets A-E (registry, temporal graph, passages, matched pairs, snapshots).

F (claim graph) and G (reference benchmark) are built by modules 08 and 07.
"""
from __future__ import annotations

import csv
import functools

import networkx as nx
import pandas as pd

from pipeline.sg import analytics as an
from pipeline.sg import rw
from pipeline.sg.common import PROCESSED, RAW, normalize_doi, parse_rw_date, read_json, sha256, today, write_json

from .common import CENSOR, DATA, DATASETS, HORIZONS, add_months

SOURCES = {
    "retraction_watch": (RAW / "retraction_watch.csv", "Retraction Watch data distributed by Crossref"),
    "collected": (PROCESSED / "collected.json", "OpenAlex (CC0), Crossref, Europe PMC"),
    "contexts": (PROCESSED / "contexts.json", "PMC open-access full text, CC BY / CC0 only"),
    "controls": (PROCESSED / "controls.json", "OpenAlex (CC0)"),
    "control_meta": (DATA / "control_meta.json", "OpenAlex (CC0)"),
    "control_citers": (DATA / "control_citers.json", "OpenAlex (CC0)"),
    "hop_pairs": (DATA / "hop_pairs.json", "OpenAlex (CC0)"),
}


@functools.lru_cache(maxsize=None)
def collected() -> dict:
    return read_json(PROCESSED / "collected.json")


def first_retraction(rec: dict) -> str:
    return min(e["date"] for e in rec["rw"]["events"] if e["type"] == "retraction" and e["date"])


def research_flags(citers: list[dict], published: str) -> list[dict]:
    """Add a flag for citing records dated more than one year before the cited paper (source date error)."""
    floor = int(published[:4]) - 1
    return [c if c["flag"] or not c["date"] or int(c["date"][:4]) >= floor else {**c, "flag": "impossible_date"}
            for c in citers]


@functools.lru_cache(maxsize=None)
def papers() -> dict:
    """doi -> paper with clean, dated, deduplicated citing records."""
    out = {}
    observed = max(r["retrieved"] for r in collected().values())
    for doi, rec in sorted(collected().items()):
        sid = rec["seed"]["id"]
        notices = {e["notice_doi"] for e in rec["rw"]["events"] if e["notice_doi"]} - {doi}
        flagged = research_flags(an.flag_citers(sid, notices, rec["citers"], observed), rec["rw"]["published"])
        clean = [c for c in flagged if not c["flag"] and c["date"]]
        ids = {c["id"] for c in clean}
        out[doi] = {
            "doi": doi, "id": sid, "domain": rec["stratum"], "field": rec["seed"]["field"] or "Unknown",
            "venue": rec["seed"]["venue"], "oa": rec["seed"]["oa"], "published": rec["rw"]["published"],
            "retraction": first_retraction(rec), "journal": rec["rw"]["journal"], "showcase": rec["showcase"],
            "title": rec["seed"]["title"], "citers": clean,
            "intra": [(a, b) for a, b in rec["intra"] if a in ids and b in ids],
            "excluded": {k: sum(1 for c in flagged if c["flag"] == k) for k in {c["flag"] for c in flagged if c["flag"]}},
        }
    return out


def study_papers() -> dict:
    """The random, stratified sample. Hand-picked showcase cases are never used for inference."""
    return {d: p for d, p in papers().items() if not p["showcase"]}


@functools.lru_cache(maxsize=None)
def control_pairs() -> list[dict]:
    """Matched pairs with clean citing records for both members; control gets the case's event date."""
    pairs = read_json(PROCESSED / "controls.json")["pairs"]
    full = read_json(DATA / "control_citers.json")["pairs"]
    observed = read_json(DATA / "control_citers.json")["retrieved"]
    meta = read_json(DATA / "control_meta.json")["controls"]
    out = []
    for doi, p in sorted(pairs.items()):
        if not p["matched"] or doi not in full or doi not in papers():
            continue
        case = papers()[doi]
        raw = research_flags(an.flag_citers(p["control_id"], set(), full[doi]["citers"], observed), case["published"])
        out.append({"doi": doi, "domain": case["domain"], "field": case["field"], "published": case["published"],
                    "event": case["retraction"], "case": case["citers"], "control_id": p["control_id"],
                    "control_field": meta.get(p["control_id"], {}).get("field"),
                    "control": [c for c in raw if not c["flag"] and c["date"]]})
    return out


def registry_table() -> pd.DataFrame:
    """Dataset A: every Retraction Watch record with a DOI."""
    rows = []
    with open(RAW / "retraction_watch.csv", encoding="utf-8", errors="replace", newline="") as fh:
        for r in csv.DictReader(fh):
            doi = normalize_doi(r.get("OriginalPaperDOI"))
            rows.append({
                "record_id": r["Record ID"], "doi": doi, "title": r["Title"], "journal": r["Journal"],
                "authors": r["Author"], "subjects": r["Subject"], "article_type": r["ArticleType"],
                "published": parse_rw_date(r.get("OriginalPaperDate")), "notice_date": parse_rw_date(r.get("RetractionDate")),
                "notice_doi": normalize_doi(r.get("RetractionDOI")), "nature": r["RetractionNature"],
                "reasons": r["Reason"], "source": "retraction-watch", "retrieved": today(),
            })
    return pd.DataFrame(rows)


def graph_tables() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Dataset B: nodes and timestamped citation edges (timestamp = citing record's publication date)."""
    nodes, edges = {}, []
    for p in papers().values():
        nodes[p["id"]] = {"id": p["id"], "kind": "retracted", "date": p["published"], "field": p["field"],
                          "type": None, "retraction": p["retraction"]}
    for p in papers().values():
        dates = {c["id"]: c["date"] for c in p["citers"]}
        for c in p["citers"]:
            nodes.setdefault(c["id"], {"id": c["id"], "kind": "citing", "date": c["date"], "field": c["field"],
                                       "type": c["type"], "retraction": None})
            edges.append((c["id"], p["id"], c["date"], p["doi"]))
        edges += [(a, b, dates[a], p["doi"]) for a, b in p["intra"]]
    frame = pd.DataFrame(edges, columns=["citing", "cited", "date", "seed_doi"]).drop_duplicates(["citing", "cited"])
    frame["observed"] = max(r["retrieved"] for r in collected().values())
    return pd.DataFrame(nodes.values()), frame


def passage_table() -> pd.DataFrame:
    """Dataset C: citation passages with machine (rule) labels. No human labels exist.

    Only dated research records citing a study-sample paper: retraction notices and other excluded records are not
    citations in the sense studied here, and hand-picked showcase papers are never used for inference.
    """
    ctx = read_json(PROCESSED / "contexts.json")["contexts"]
    rows = []
    study = study_papers()
    for doi, articles in sorted(ctx.items()):
        if doi not in study:
            continue
        dates = {c["id"]: c["date"] for c in study[doi]["citers"]}      # only clean, dated research citers
        for a in articles:
            if a["citing_id"] not in dates:
                continue
            for i, q in enumerate(a["passages"]):
                rows.append({
                    "passage_id": f"{a['pmcid']}:{papers()[doi]['id']}:{i}", "cited_doi": doi, "citing_id": a["citing_id"],
                    "pmcid": a["pmcid"], "license": a["license"], "citing_date": dates[a["citing_id"]],
                    "retraction_date": papers()[doi]["retraction"], "section": q["section"], "before": q["before"],
                    "sentence": q["sentence"], "after": q["after"], "rule_labels": "|".join(q["labels"]),
                    "label_source": "machine:" + q["method"], "human_reviewed": False,
                })
    return pd.DataFrame(rows).drop_duplicates("passage_id")


def pair_table() -> pd.DataFrame:
    """Dataset D."""
    rows = []
    for p in control_pairs():
        for arm in ("case", "control"):
            rows.append({"pair": p["doi"], "arm": arm, "domain": p["domain"], "field": p["field"], "event": p["event"],
                         "pre": sum(c["date"] < p["event"] for c in p[arm]),
                         "post": sum(p["event"] < c["date"] <= CENSOR for c in p[arm])})
    return pd.DataFrame(rows)


def cutoffs(first: str, horizon: int) -> list[str]:
    """Half-year-end cutoffs on or after `first` whose outcome window closes by CENSOR."""
    out, c = [], f"{first[:4]}-06-30" if first <= f"{first[:4]}-06-30" else f"{first[:4]}-12-31"
    while add_months(c, horizon) <= CENSOR:
        out.append(c)
        c = add_months(c, 6)
    return out


def outcome(paper: dict, cutoff: str, horizon: int) -> int:
    end = add_months(cutoff, horizon)
    return sum(cutoff < c["date"] <= end for c in paper["citers"])


def snapshot_table() -> pd.DataFrame:
    """Dataset E: one row per paper, cutoff and horizon. Censored windows are not emitted."""
    from .features import features
    rows = []
    for p in study_papers().values():
        for h in HORIZONS:
            for c in cutoffs(p["retraction"], h):
                rows.append({"doi": p["doi"], "cutoff": c, "horizon": h, "y": outcome(p, c, h),
                             "domain": p["domain"], **features(p, c)})
    return pd.DataFrame(rows)


def save(name: str, frame: pd.DataFrame, jsonl: bool = False) -> None:
    DATASETS.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(DATASETS / f"{name}.parquet", index=False)
    frame.to_csv(DATASETS / f"{name}.csv", index=False)
    if jsonl:
        frame.to_json(DATASETS / f"{name}.jsonl", orient="records", lines=True, force_ascii=False)


def main() -> None:
    import hashlib

    import duckdb

    manifest = {name: {"path": str(path.relative_to(path.parents[2])), "sha256": sha256(path),
                       "bytes": path.stat().st_size, "origin": origin} for name, (path, origin) in SOURCES.items()}
    version = "sgr-" + hashlib.sha256("".join(m["sha256"] for m in manifest.values()).encode()).hexdigest()[:12]
    write_json(DATASETS / "manifest.json", {"version": version, "built": today(), "censor": CENSOR, "sources": manifest})

    save("A_registry", registry_table())
    nodes, edges = graph_tables()
    save("B_nodes", nodes)
    save("B_edges", edges)
    g = nx.DiGraph()
    for r in nodes.itertuples(index=False):
        g.add_node(r.id, kind=r.kind, date=r.date or "", field=r.field or "")
    for r in edges.itertuples(index=False):
        g.add_edge(r.citing, r.cited, date=r.date)
    nx.write_graphml(g, DATASETS / "B_temporal_citation_graph.graphml")
    save("C_passages", passage_table(), jsonl=True)
    save("D_matched_pairs", pair_table())
    save("E_snapshots", snapshot_table())

    db = DATASETS / "science_ghost_research.duckdb"
    db.unlink(missing_ok=True)
    con = duckdb.connect(str(db))
    for name in ("A_registry", "B_nodes", "B_edges", "C_passages", "D_matched_pairs", "E_snapshots"):
        con.execute(f'CREATE TABLE "{name}" AS SELECT * FROM read_parquet(\'{DATASETS / name}.parquet\')')
        print(name, con.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0])
    con.close()
    print(version)


if __name__ == "__main__":
    main()
