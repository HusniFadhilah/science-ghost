"""Extra collection for the research laboratory (OpenAlex, public API, cached).

1. Full citing-record lists for the matched non-retracted controls.
2. Untruncated 3-hop citation neighbourhoods for a seeded sample of case/control pairs
   with a small first hop (so that no truncation is needed at hop 1 or 2).
"""
from __future__ import annotations

import random
from concurrent.futures import ThreadPoolExecutor

from pipeline.sg.collect import CITE_SELECT, paged, slim, wid
from pipeline.sg.common import PROCESSED, ROOT, SEED, get, read_json, today, write_json
from pipeline.sg.sample import OPENALEX

OUT = ROOT / "data" / "research"
HOP_SELECT = "id,doi,publication_date,type,primary_topic,referenced_works"
HOP_PAIRS = 40
DIRECT_RANGE = (10, 30)
HOP_CAP = 10_000   # per chunk of 40 parents; a hit is recorded, never hidden


def control_citers() -> None:
    pairs = {d: p for d, p in read_json(PROCESSED / "controls.json")["pairs"].items() if p["matched"]}

    def one(item):
        doi, p = item
        works, total = paged("cites:" + p["control_id"], CITE_SELECT, 8000)
        return doi, {"control_id": p["control_id"], "citers": [slim(w) for w in works], "reported_total": total}

    with ThreadPoolExecutor(5) as pool:
        out = dict(pool.map(one, sorted(pairs.items())))
    write_json(OUT / "control_citers.json", {"retrieved": today(), "pairs": out})
    print("controls", len(out), "citing records", sum(len(v["citers"]) for v in out.values()))


def control_meta() -> None:
    """Each control's own field: matching used venue and year, so the field can differ from the case's."""
    ids = sorted({p["control_id"] for p in read_json(PROCESSED / "controls.json")["pairs"].values() if p["matched"]})
    out = {}
    for i in range(0, len(ids), 50):
        works = get(OPENALEX, {"filter": "openalex_id:" + "|".join(ids[i:i + 50]), "per-page": 50,
                               "select": "id,primary_topic,publication_date"})["results"]
        for w in works:
            topic = w.get("primary_topic") or {}
            out[wid(w["id"])] = {"field": (topic.get("field") or {}).get("display_name"),
                                 "domain": (topic.get("domain") or {}).get("display_name"), "published": w.get("publication_date")}
    write_json(OUT / "control_meta.json", {"retrieved": today(), "controls": out})
    print("control metadata", len(out), "of", len(ids))


def slim_hop(w: dict) -> list:
    topic = w.get("primary_topic") or {}
    return [wid(w["id"]), w.get("publication_date"), (topic.get("field") or {}).get("display_name"), w.get("type")]


def expand(root: str) -> dict:
    """Levels 1..3 downstream of root. Each node keeps its shortest distance; edges point citing -> cited."""
    seen, levels, edges, truncated, frontier = {root}, {}, [], [], [root]
    for hop in (1, 2, 3):
        found: dict[str, list] = {}
        parents = set(frontier)
        for i in range(0, len(frontier), 40):
            chunk = frontier[i:i + 40]
            works, total = paged("cites:" + "|".join(chunk), HOP_SELECT, HOP_CAP)
            if total > len(works):
                truncated.append({"hop": hop, "total": total, "returned": len(works)})
            for w in works:
                node = wid(w["id"])
                edges += [[node, wid(t)] for t in w.get("referenced_works") or [] if wid(t) in parents and wid(t) != node]
                if node not in seen:
                    found[node] = slim_hop(w)
        seen |= set(found)
        levels[str(hop)] = list(found.values())
        frontier = sorted(found)
        if len(frontier) > 1500 and hop == 2:   # hop 3 would be tens of requests per paper
            return {"levels": levels, "edges": edges, "truncated": truncated, "stopped_after": 2}
        if not frontier:
            break
    return {"levels": levels, "edges": [list(e) for e in sorted(set(map(tuple, edges)))], "truncated": truncated, "stopped_after": 3}


def hop_pairs() -> None:
    collected = read_json(PROCESSED / "collected.json")
    controls = {d: p for d, p in read_json(PROCESSED / "controls.json")["pairs"].items() if p["matched"]}
    eligible = sorted(d for d, p in controls.items()
                      if DIRECT_RANGE[0] <= collected[d]["reported_total"] <= DIRECT_RANGE[1])
    chosen = sorted(random.Random(SEED).sample(eligible, min(HOP_PAIRS, len(eligible))))

    def one(doi):
        case = expand(collected[doi]["seed"]["id"])
        ctrl = expand(controls[doi]["control_id"])
        return doi, {"case": case, "control": ctrl}

    with ThreadPoolExecutor(4) as pool:
        out = dict(pool.map(one, chosen))
    write_json(OUT / "hop_pairs.json", {"retrieved": today(), "eligible": len(eligible), "direct_range": DIRECT_RANGE,
                                        "seed": SEED, "pairs": out})
    print("pairs", len(out), "eligible", len(eligible),
          "nodes", sum(len(v) for p in out.values() for s in p.values() for v in s["levels"].values()))


if __name__ == "__main__":
    control_citers()
    hop_pairs()
    control_meta()
