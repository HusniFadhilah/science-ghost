"""Stage 6: database, web data files and research exports."""
from __future__ import annotations

import datetime as dt
import json
import platform
import shutil
import sqlite3
import statistics
from collections import Counter, defaultdict

import networkx as nx
import numpy as np
import pandas as pd
from scipy import stats

from . import analytics as an
from . import rw
from .common import PROCESSED, ROOT, SEED, VERSION, normalize_doi, read_json, today, write_json
from .sample import DOMAINS

WEB = ROOT / "web" / "public" / "data"
DB = PROCESSED / "science_ghost.db"
EXPORTS = PROCESSED / "exports"
STATUS_CODES = ["retracted", "retracted_republished", "reinstated", "expression_of_concern", "corrected",
                "partially_retracted", "withdrawn", "removed", "unknown"]


def merge_events(rec: dict) -> tuple[list[dict], str, list[str]]:
    """Retraction Watch events plus Crossref 'updated-by'. Returns events, status, disagreements."""
    events = [dict(e) for e in rec["rw"]["events"]]
    notes = []
    for u in rec["crossref"]["updates"]:
        events.append({"type": u["type"], "date": u["date"], "notice_doi": u["notice_doi"], "reasons": [],
                       "source": u["source"]})
    status = rec["rw"]["status"]
    types = {u["type"] for u in rec["crossref"]["updates"]}
    for special, label in (("partial_retraction", "partially_retracted"), ("withdrawal", "withdrawn"),
                           ("removal", "removed")):
        if special in types and "retraction" not in types:
            notes.append(f"Retraction Watch records '{status}'; Crossref records '{special}'.")
            status = label
    if rec["rw"]["status"] == "retracted" and rec["crossref"]["found"] and not types & {"retraction", "partial_retraction", "withdrawal", "removal"}:
        notes.append("Crossref metadata carries no retraction update for this DOI.")
    if not rec["seed"]["retracted"]:
        notes.append("OpenAlex does not flag this record as retracted.")
    events.sort(key=lambda e: e["date"] or "9999")
    ours = next((e["date"] for e in rec["rw"]["events"] if e["type"] == "retraction" and e["date"]), None)
    theirs = [u["date"] for u in rec["crossref"]["updates"] if u["type"] == "retraction" and u["date"]]
    if ours and any(abs((dt.date.fromisoformat(ours) - dt.date.fromisoformat(d)).days) > 31 for d in theirs):
        notes.append("Another source gives a retraction date more than a month away. Indicators use the Retraction Watch date.")
    return events, status, notes


def compact(node: dict, event: str | None, records: dict) -> list:
    rec = records.get(node["doi"]) if node["doi"] else None
    # Status of the citing record itself, with its date so views can apply it only from that day on.
    status = [rec["status"], next((e["date"] for e in reversed(rec["events"]) if e["type"] != "reinstatement"), None)] if rec else None
    return [node["id"], node["doi"], node["title"][:220], node["date"], node["type"], node["field"],
            (node["venue"] or "")[:80] or None, 1 if node["retracted"] else 0, node.get("flag"),
            an.relation(node["date"], event), status]


def build() -> None:
    collected = read_json(PROCESSED / "collected.json")
    contexts = read_json(PROCESSED / "contexts.json")
    controls = read_json(PROCESSED / "controls.json")
    by_doi, no_doi = rw.load()
    observed = max(r["retrieved"] for r in collected.values())

    shutil.rmtree(WEB, ignore_errors=True)
    (WEB / "papers").mkdir(parents=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    DB.unlink(missing_ok=True)
    con = sqlite3.connect(DB)
    con.executescript((ROOT / "backend" / "schema.sql").read_text())

    corpus, edge_rows, pub_rows, event_rows = [], [], {}, []
    graph = nx.DiGraph()

    def add_pub(n: dict, is_seed=False):
        row = pub_rows.get(n["id"])
        if row is None or is_seed:
            pub_rows[n["id"]] = {"id": n["id"], "doi": n["doi"], "title": n["title"], "published": n["date"],
                                 "type": n["type"], "field": n["field"], "venue": n["venue"],
                                 "open_access": int(n["oa"]), "flag_retracted_openalex": int(n["retracted"]),
                                 "is_seed": int(is_seed)}

    for doi, rec in sorted(collected.items()):
        seed, sid = rec["seed"], rec["seed"]["id"]
        events, status, notes = merge_events(rec)
        retraction = next((e["date"] for e in rec["rw"]["events"] if e["type"] == "retraction" and e["date"]), None)
        notice_dois = {e["notice_doi"] for e in events if e.get("notice_doi")} - {doi}
        published = rec["rw"]["published"] or seed["date"]
        citers = an.flag_citers(sid, notice_dois, rec["citers"], observed)
        m = an.metrics(published, retraction, citers, observed)
        counted_ids = {c["id"] for c in citers if not c["flag"]}

        second = rec.get("second")
        second_meta = None
        if second:
            extra = sorted((n for n in second["nodes"] if n["id"] not in counted_ids and n["id"] != sid),
                           key=lambda n: (n["date"] or "9999", n["id"]))
            second_meta = {"parents_expanded": second["parents_expanded"], "parents_total": second["parents_total"],
                           "count": len(extra), "cap": 800,
                           "cross_field": sum(1 for n in extra if n["field"] and n["field"] != seed["field"])}
        else:
            extra = []

        ctx = contexts["contexts"].get(doi, [])
        ctx_by_id = {c["citing_id"]: c for c in ctx}
        post_ctx = [c for c in citers if c["id"] in ctx_by_id and not c["flag"] and an.relation(c["date"], retraction) == "post"]
        ack = [c for c in post_ctx if ctx_by_id[c["id"]]["reference_entry_notes_retraction"]
               or any("retraction_ack" in p["labels"] for p in ctx_by_id[c["id"]]["passages"])]
        ack_in_text = [c for c in post_ctx if any("retraction_ack" in p["labels"] for p in ctx_by_id[c["id"]]["passages"])]
        m["contexts"] = {"articles": len(ctx), "post_articles": len(post_ctx), "post_ack_any": len(ack),
                         "post_ack_in_text": len(ack_in_text),
                         "ack_rate": len(ack_in_text) / len(post_ctx) if post_ctx else None}
        m["second_hop"] = second_meta

        reasons = sorted({r for e in rec["rw"]["events"] if e["type"] == "retraction" for r in e["reasons"]})
        summary = {
            "id": sid, "doi": doi, "title": rec["rw"]["title"], "authors": rec["rw"]["authors"][:8],
            "n_authors": len(rec["rw"]["authors"]), "journal": rec["rw"]["journal"], "publisher": rec["rw"]["publisher"],
            "published": published, "retraction": retraction, "status": status, "domain": DOMAINS[rec["stratum"]] if rec["stratum"] else None,
            "field": seed["field"], "showcase": rec["showcase"], "oa": seed["oa"], "type": rec["rw"]["article_types"],
            "reasons": reasons, "metrics": m, "yearly": an.yearly(citers, retraction),
        }
        corpus.append(summary)

        ids = [sid] + [c["id"] for c in citers] + [n["id"] for n in extra]
        index = {x: i for i, x in enumerate(ids)}
        edges = [[index[c["id"]], 0] for c in citers]
        edges += [[index[a], index[b]] for a, b in rec["intra"] if a in index and b in index]
        if second:
            edges += [[index[a], index[b]] for a, b in second["edges"] if a in index and b in index]
        write_json(WEB / "papers" / f"{sid}.json", {
            **summary, "observed": observed, "pmid": seed["pmid"], "events": events, "source_notes": notes,
            "europepmc": rec["europepmc"], "reported_total": rec["reported_total"],
            "n_direct": len(citers), "columns": ["id", "doi", "title", "date", "type", "field", "venue", "retracted", "flag", "relation", "status"],
            "nodes": [compact(c, retraction, by_doi) for c in citers], "second": [compact(n, retraction, by_doi) for n in extra],
            "edges": edges, "contexts": ctx,
        })

        add_pub(seed, True)
        for n in citers + extra:
            add_pub(n)
        for a, b in edges:
            edge_rows.append((ids[a], ids[b]))
        for e in events:
            event_rows.append((sid, e["type"], e["date"], e.get("notice_doi"), "; ".join(e.get("reasons") or []),
                               e["source"], observed))
        for c in ctx:
            for i, p in enumerate(c["passages"]):
                con.execute("INSERT OR IGNORE INTO citation_contexts VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                            (c["citing_id"], sid, i, p["sentence"], p["section"], ",".join(p["labels"]), p["method"],
                             "model_classified" if p["labels"] != ["unclear"] else "insufficient", c["pmcid"],
                             c["license"], c["retrieved"]))
        con.execute("INSERT INTO evidence_records (publication_id, source, detail, retrieved) VALUES (?,?,?,?)",
                    (sid, "europepmc", json.dumps(rec["europepmc"]), observed))
        con.execute("INSERT INTO evidence_records (publication_id, source, detail, retrieved) VALUES (?,?,?,?)",
                    (sid, "crossref", json.dumps(rec["crossref"]), observed))

    # database
    pd.DataFrame(pub_rows.values()).to_sql("publications", con, if_exists="append", index=False)
    con.executemany("INSERT OR IGNORE INTO publication_identifiers VALUES (?,?,?)",
                    [(p["id"], "doi", p["doi"]) for p in pub_rows.values() if p["doi"]]
                    + [(p["id"], "openalex", p["id"]) for p in pub_rows.values()])
    con.executemany("INSERT OR IGNORE INTO citation_edges (citing_id, cited_id, source, retrieved) VALUES (?,?,'openalex',?)",
                    [(a, b, observed) for a, b in edge_rows])
    con.executemany("INSERT INTO status_events (publication_id,type,event_date,notice_doi,reasons,source,observed_at) VALUES (?,?,?,?,?,?,?)", event_rows)
    con.executemany("INSERT OR IGNORE INTO rw_records VALUES (?,?,?,?,?,?)",
                    [(r["doi"], r["title"], r["title_key"], r["status"],
                      next((e["date"] for e in reversed(r["events"]) if e["type"] == "retraction"), r["events"][-1]["date"]),
                      next((e["notice_doi"] for e in reversed(r["events"]) if e["notice_doi"]), None))
                     for r in by_doi.values()])
    con.commit()
    con.close()

    # Full Retraction Watch lookup index for the reference checker (no authors or affiliations).
    def entry(r):
        ev = next((e for e in reversed(r["events"]) if e["type"] == "retraction"), r["events"][-1])
        return [r["doi"] or "", r["title"], STATUS_CODES.index(r["status"]), ev["date"], ev["notice_doi"],
                (r["published"] or "")[:4], (r["authors"][0].split()[-1] if r["authors"] else "")]

    write_json(WEB / "rw_index.json", {"statuses": STATUS_CODES, "retrieved": read_json(PROCESSED / "rw_meta.json")["retrieved"],
                                       "columns": ["doi", "title", "status", "date", "notice_doi", "year", "first_author_surname"],
                                       "records": [entry(r) for r in list(by_doi.values()) + no_doi]})

    seeds_by_doi = {s["doi"]: s for s in corpus}
    meta = {c["id"]: c for r in collected.values() for c in r["citers"]}
    write_json(WEB / "contexts.json", [
        {"seed": seeds_by_doi[doi]["id"], "citing": c["citing_id"], "doi": meta[c["citing_id"]]["doi"],
         "title": meta[c["citing_id"]]["title"][:220], "date": meta[c["citing_id"]]["date"], "pmcid": c["pmcid"],
         "license": c["license"], "retrieved": c["retrieved"], "matched_by": c["matched_by"],
         "relation": an.relation(meta[c["citing_id"]]["date"], seeds_by_doi[doi]["retraction"]),
         "entry_notes_retraction": c["reference_entry_notes_retraction"], "passages": c["passages"]}
        for doi, items in sorted(contexts["contexts"].items()) for c in items])
    write_json(WEB / "corpus.json", corpus)
    aggregate = aggregates(corpus, controls, observed)
    write_json(WEB / "aggregate.json", aggregate)

    # exports
    pubs = pd.DataFrame(pub_rows.values())
    edf = pd.DataFrame(sorted(set(edge_rows)), columns=["citing_id", "cited_id"])
    evs = pd.DataFrame(event_rows, columns=["publication_id", "type", "event_date", "notice_doi", "reasons", "source", "observed_at"])
    ind = pd.DataFrame([{"id": s["id"], "doi": s["doi"], "showcase": s["showcase"], "domain": s["domain"],
                         **{k: v for k, v in s["metrics"].items() if not isinstance(v, dict)}} for s in corpus])
    for name, frame in (("publications", pubs), ("citation_edges", edf), ("status_events", evs), ("indicators", ind)):
        frame.to_parquet(EXPORTS / f"{name}.parquet", index=False)
        frame.to_csv(EXPORTS / f"{name}.csv", index=False)
    seed_ids = {s["id"] for s in corpus}
    for p in pub_rows.values():
        graph.add_node(p["id"], doi=p["doi"] or "", published=p["published"] or "", seed=int(p["id"] in seed_ids))
    graph.add_edges_from(edf.itertuples(index=False, name=None))
    nx.write_graphml(graph, EXPORTS / "citation_graph.graphml")
    nx.write_gexf(graph, EXPORTS / "citation_graph.gexf")

    direct = sum(s["metrics"]["counted"] for s in corpus)
    disagreements = Counter()
    for doi, rec in collected.items():
        for n in merge_events(rec)[2]:
            disagreements["retraction_date_conflict" if "more than a month" in n else "crossref_missing" if "carries no" in n else "openalex_not_flagged" if "OpenAlex" in n else "type_conflict"] += 1
    manifest = {
        "version": VERSION, "built": today(), "observed": observed, "seed": SEED,
        "software": {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__, "networkx": nx.__version__},
        "counts": {
            "seeds": len(corpus), "seeds_random": sum(not s["showcase"] for s in corpus),
            "seeds_showcase": sum(s["showcase"] for s in corpus),
            "direct_citing_links_counted": direct,
            "excluded_links": dict(sum((Counter(s["metrics"]["excluded"]) for s in corpus), Counter())),
            "unique_publications": len(pub_rows), "unique_edges": len(edf),
            "seeds_with_second_hop": sum(1 for s in corpus if s["metrics"]["second_hop"]),
            "citing_articles_with_passages": sum(len(v) for v in contexts["contexts"].values()),
            "passages": sum(len(c["passages"]) for v in contexts["contexts"].values() for c in v),
            "seeds_with_passages": len(contexts["contexts"]),
            "rw_records": len(by_doi) + len(no_doi),
            "matched_pairs": sum(p["matched"] for p in controls["pairs"].values()),
        },
        "context_extraction": {"inspected": contexts["inspected"], "outcomes": contexts["outcomes"]},
        "source_disagreements": dict(disagreements),
        "sources": [
            {"name": "Retraction Watch (distributed by Crossref)", "url": rw.SOURCE_URL, "terms": "Made publicly available by Crossref; cite Retraction Watch / Crossref.", "used_for": "status, notice dates, reasons"},
            {"name": "OpenAlex", "url": "https://api.openalex.org", "terms": "CC0 metadata", "used_for": "publication metadata, citation links"},
            {"name": "Crossref REST API", "url": "https://api.crossref.org", "terms": "Open bibliographic metadata", "used_for": "cross-check of update notices"},
            {"name": "Europe PMC", "url": "https://europepmc.org", "terms": "Per-article licenses", "used_for": "publication types, license lookup"},
            {"name": "NCBI PMC E-utilities", "url": "https://www.ncbi.nlm.nih.gov/books/NBK25501/", "terms": "Passages only from CC BY and CC0 articles", "used_for": "citation passages"},
        ],
        "coverage_gaps": [
            "Citation links are those OpenAlex knows; missing reference lists mean undercounting.",
            "The random sample is limited to papers with 10-300 OpenAlex citations, retracted 2008-2021, with a DOI. It does not represent all retractions.",
            "Citation passages exist only for open-access CC BY/CC0 citing articles in PMC, so they lean biomedical.",
            "Second-hop links are collected for a subset of seeds, from the earliest 100 direct citers, capped at 800.",
            "Dates are publication dates, not the date a citation was written.",
            "Sources disagree on some retraction dates; indicators use the Retraction Watch date.",
        ],
    }
    write_json(WEB / "manifest.json", manifest)
    write_json(ROOT / "docs" / "data_manifest.json", manifest)
    print(json.dumps(manifest["counts"], indent=1), "\n", manifest["source_disagreements"])


def aggregates(corpus: list[dict], controls: dict, observed: str) -> dict:
    """Random-sample statistics only; hand-picked showcase cases are excluded."""
    rows = [s for s in corpus if not s["showcase"] and s["retraction"]]
    groups = defaultdict(list)
    for s in rows:
        groups["All"].append(s)
        groups[s["domain"]].append(s)

    def summarize(items):
        def med(key):
            v = [s["metrics"][key] for s in items if s["metrics"][key] is not None]
            return {"median": statistics.median(v) if v else None, "ci95": an.bootstrap_ci(v), "n": len(v)}
        with_post = sum(s["metrics"]["post"] > 0 for s in items)
        five = [s["metrics"]["windows"]["5y"] for s in items if s["metrics"]["windows"]["5y"] is not None]
        acks = sum(s["metrics"]["contexts"]["post_ack_in_text"] for s in items)
        ctx = sum(s["metrics"]["contexts"]["post_articles"] for s in items)
        return {"n": len(items), "with_post": with_post, "post_share": med("post_share"), "post_rate": med("post_rate"),
                "five_year": {"median": statistics.median(five) if five else None, "ci95": an.bootstrap_ci(five), "n": len(five)},
                "ack": {"acknowledged": acks, "articles": ctx, "rate": acks / ctx if ctx else None}}

    obs = an.date_of(observed)
    durations, events = [], []
    for s in rows:
        d = s["metrics"]["days_to_first_post"]
        durations.append(d if d is not None else (obs - an.date_of(s["retraction"])).days)
        events.append(d is not None)

    relative = defaultdict(list)
    for s in rows:
        ry, py = int(s["retraction"][:4]), int(s["published"][:4])
        for offset in range(-5, 11):
            year = ry + offset
            if py <= year <= obs.year - 1:  # only years that exist for this paper and are complete
                c = s["yearly"].get(str(year), {})
                relative[offset].append(sum(c.values()))

    pairs = [p for p in controls["pairs"].values() if p.get("matched")]
    case = np.array([p["case_post"] for p in pairs], float)
    ctrl = np.array([p["control_post"] for p in pairs], float)
    log_ratio = np.log((case + 1) / (ctrl + 1))
    w = stats.wilcoxon(case, ctrl)
    nonzero = (case - ctrl)[(case - ctrl) != 0]
    ranks = stats.rankdata(np.abs(nonzero))
    matched = {
        "n": len(pairs), "median_case_post": float(np.median(case)), "median_control_post": float(np.median(ctrl)),
        "median_case_pre": float(np.median([p["case_pre"] for p in pairs])),
        "median_control_pre": float(np.median([p["control_pre"] for p in pairs])),
        "geometric_mean_ratio": float(np.exp(log_ratio.mean())),
        "ratio_ci95": [float(np.exp(x)) for x in an.bootstrap_ci(list(log_ratio), np.mean)],
        "wilcoxon_p": float(w.pvalue),
        "rank_biserial": float((ranks[nonzero > 0].sum() - ranks[nonzero < 0].sum()) / ranks.sum()),
        "caliper": controls["caliper"], "retrieved": controls["retrieved"],
        "pairs": [{k: p[k] for k in ("control_id", "control_doi", "control_title", "event_date", "case_pre", "control_pre", "case_post", "control_post")} | {"doi": d}
                  for d, p in controls["pairs"].items() if p.get("matched")],
    }
    return {
        "observed": observed, "groups": {k: summarize(v) for k, v in groups.items()},
        "first_post_km": an.kaplan_meier(durations, events),
        "relative_years": [{"offset": k, "mean": float(np.mean(v)), "ci95": an.bootstrap_ci(v, np.mean), "n": len(v)} for k, v in sorted(relative.items())],
        "matched": matched,
    }


if __name__ == "__main__":
    build()
