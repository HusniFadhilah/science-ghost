"""Stage 5: matched non-retracted comparison papers (same venue and year, closest pre-event citations)."""
from __future__ import annotations

import datetime as dt
from concurrent.futures import ThreadPoolExecutor

from .common import PROCESSED, SEED, get, read_json, today, write_json
from .sample import OPENALEX

CANDIDATES = 40
TRY = 10          # candidates whose pre-event citations are counted
CALIPER = 0.25    # max |pre_control - pre_case| / max(pre_case, 4)


def count(work: str, **dates) -> int:
    flt = f"cites:{work}" + "".join(f",{k}:{v}" for k, v in dates.items())
    return get(OPENALEX, {"filter": flt, "per-page": 1, "select": "id"})["meta"]["count"]


def match(item) -> tuple[str, dict]:
    doi, rec = item
    seed = rec["seed"]
    event = next(e["date"] for e in rec["rw"]["events"] if e["type"] == "retraction")
    after = (dt.date.fromisoformat(event) + dt.timedelta(days=1)).isoformat()
    before = (dt.date.fromisoformat(event) - dt.timedelta(days=1)).isoformat()
    work = get(f"{OPENALEX}/{seed['id']}", {"select": "id,primary_location,publication_year,type"})
    source = ((work.get("primary_location") or {}).get("source") or {}).get("id")
    if not source:
        return doi, {"matched": False, "why": "no venue identifier"}
    pre = count(seed["id"], to_publication_date=before)
    total = rec["reported_total"]
    flt = (f"primary_location.source.id:{source.rsplit('/', 1)[-1]},publication_year:{work['publication_year']},"
           f"type:{work['type']},is_retracted:false,cited_by_count:{max(0, int(pre * 0.8) - 1)}-{max(20, int(total * 3))}")
    found = get(OPENALEX, {"filter": flt, "sample": CANDIDATES, "seed": SEED, "per-page": CANDIDATES,
                           "select": "id,doi,title,cited_by_count"})["results"]
    found = sorted((w for w in found if w["id"] != work["id"]),
                   key=lambda w: (abs(w["cited_by_count"] - total), w["id"]))[:TRY]
    best = None
    for w in found:
        wid = w["id"].rsplit("/", 1)[-1]
        n = count(wid, to_publication_date=before)
        gap = abs(n - pre) / max(pre, 4)
        if best is None or gap < best[0]:
            best = (gap, wid, n, w)
        if gap == 0:
            break
    if not best or best[0] > CALIPER:
        return doi, {"matched": False, "why": "no candidate within caliper"}
    gap, wid, n, w = best
    return doi, {"matched": True, "control_id": wid, "control_doi": w.get("doi"), "control_title": w.get("title"),
                 "event_date": event, "case_pre": pre, "control_pre": n,
                 "case_post": count(seed["id"], from_publication_date=after),
                 "control_post": count(wid, from_publication_date=after)}


def main() -> None:
    collected = read_json(PROCESSED / "collected.json")
    items = [(d, r) for d, r in sorted(collected.items()) if not r["showcase"]]
    with ThreadPoolExecutor(6) as pool:
        out = dict(pool.map(match, items))
    write_json(PROCESSED / "controls.json", {"retrieved": today(), "caliper": CALIPER, "pairs": out})
    print(sum(v["matched"] for v in out.values()), "matched of", len(out))


if __name__ == "__main__":
    main()
