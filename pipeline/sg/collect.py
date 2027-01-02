"""Stage 3: OpenAlex records and citing works; Crossref and Europe PMC status cross-checks."""
from __future__ import annotations

import collections
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

from . import rw
from .common import PROCESSED, get, normalize_doi, read_json, today, write_json
from .sample import OPENALEX, openalex_by_doi

SEED_SELECT = ("id,doi,title,publication_date,publication_year,type,is_retracted,cited_by_count,"
               "primary_topic,primary_location,open_access,ids,authorships,referenced_works")
CITE_SELECT = ("id,doi,title,publication_date,type,is_retracted,primary_topic,primary_location,"
               "open_access,ids,referenced_works")
MAX_CITERS = 8000
SECOND_HOP_PARENTS = 100     # earliest direct citers expanded per seed
SECOND_HOP_CAP = 800         # second-hop records kept per seed
SECOND_HOP_SEEDS = 60        # random-sample seeds expanded in addition to showcase cases


def wid(url: str) -> str:
    return url.rsplit("/", 1)[-1]


def slim(w: dict) -> dict:
    topic = w.get("primary_topic") or {}
    source = ((w.get("primary_location") or {}).get("source") or {})
    ids = w.get("ids") or {}
    return {
        "id": wid(w["id"]), "doi": normalize_doi(w.get("doi")), "title": w.get("title") or "[untitled]",
        "date": w.get("publication_date"), "type": w.get("type"), "retracted": bool(w.get("is_retracted")),
        "field": (topic.get("field") or {}).get("display_name"), "venue": source.get("display_name"),
        "oa": bool((w.get("open_access") or {}).get("is_oa")),
        "pmid": wid(ids["pmid"]) if ids.get("pmid") else None,
    }


def paged(filter_: str, select: str, limit: int) -> tuple[list[dict], int]:
    """Basic paging: keyless OpenAlex access reaches the first 10,000 results this way."""
    out, page_no, total = [], 1, 0
    limit = min(limit, 10_000)
    while len(out) < limit:
        page = get(OPENALEX, {"filter": filter_, "per-page": 200, "page": page_no, "select": select,
                              "sort": "publication_date"})
        total = page["meta"]["count"]
        out += page["results"]
        if not page["results"] or len(out) >= total:
            break
        page_no += 1
    return list({w["id"]: w for w in out[:limit]}.values()), total


def fetch_citers(seed: dict) -> dict:
    works, total = paged("cites:" + seed["id"], CITE_SELECT, MAX_CITERS)
    ids = {wid(w["id"]) for w in works}
    nodes, intra = [], []
    for w in works:
        nodes.append(slim(w))
        source = wid(w["id"])
        intra += [[source, wid(t)] for t in w.get("referenced_works") or [] if wid(t) in ids and wid(t) != source]
    return {"citers": nodes, "intra": intra, "reported_total": total}


def fetch_second_hop(seed: dict, direct: list[dict]) -> dict:
    parents = sorted((n for n in direct if n["date"]), key=lambda n: (n["date"], n["id"]))[:SECOND_HOP_PARENTS]
    parent_ids = {p["id"] for p in parents}
    exclude = {n["id"] for n in direct} | {seed["id"]}
    nodes, edges, reported = {}, [], 0
    for i in range(0, len(parents), 50):
        chunk = parents[i:i + 50]
        works, total = paged("cites:" + "|".join(p["id"] for p in chunk), CITE_SELECT, SECOND_HOP_CAP // 2)
        reported += total
        for w in works:
            node = wid(w["id"])
            if node in exclude:
                continue
            nodes[node] = slim(w)
            edges += [[node, wid(t)] for t in w.get("referenced_works") or [] if wid(t) in parent_ids]
    return {"nodes": list(nodes.values()), "edges": edges, "parents_expanded": len(parents),
            "parents_total": len(direct), "reported_total": reported}


def crossref_updates(doi: str) -> dict:
    data = get("https://api.crossref.org/works/" + quote(doi, safe="/():;"), ok404=True)
    if data is None:
        return {"found": False, "updates": []}
    msg = data["message"]
    updates = []
    for u in msg.get("updated-by") or []:
        parts = (u.get("updated") or {}).get("date-parts", [[None]])[0]
        date = "-".join(f"{p:02d}" for p in parts) if parts and parts[0] and len(parts) == 3 else None
        updates.append({"type": u.get("type"), "date": date, "notice_doi": normalize_doi(u.get("DOI")),
                        "source": "crossref:" + str(u.get("source") or "publisher")})
    return {"found": True, "updates": updates, "crossref_type": msg.get("type")}


def europepmc_status(dois: list[str]) -> dict:
    out = {}
    for i in range(0, len(dois), 40):
        query = " OR ".join(f'DOI:"{d}"' for d in dois[i:i + 40])
        data = get("https://www.ebi.ac.uk/europepmc/webservices/rest/search",
                   {"query": query, "format": "json", "pageSize": 100, "resultType": "core"})
        for r in data["resultList"]["result"]:
            d = normalize_doi(r.get("doi"))
            if d:
                types = (r.get("pubTypeList") or {}).get("pubType") or []
                out[d] = {"pmid": r.get("pmid"), "pmcid": r.get("pmcid"),
                          "retracted_publication_type": "Retracted Publication" in types}
    return out


def main() -> None:
    by_doi, _ = rw.load()
    sample = read_json(PROCESSED / "sample.json")["papers"]
    dois = sorted(sample)
    records = {normalize_doi(w["doi"]): w for w in openalex_by_doi(dois, SEED_SELECT)}
    print("OpenAlex matched", len(records), "of", len(dois))
    pmc = europepmc_status(dois)

    seeds = {}
    for doi in dois:
        w = records.get(doi)
        if not w:
            continue
        seed = slim(w)
        seed["cited_by_count_reported"] = w["cited_by_count"]
        seed["oa_authors"] = [a["author"]["display_name"] for a in (w.get("authorships") or [])[:30]]
        seeds[doi] = seed

    with ThreadPoolExecutor(5) as pool:
        citers = dict(zip(seeds, pool.map(fetch_citers, seeds.values())))
    print("direct citing records", sum(len(c["citers"]) for c in citers.values()))
    crossref = {d: crossref_updates(d) for d in seeds}  # sequential, per Crossref's concurrency limit

    showcase = [d for d in seeds if sample[d]["showcase"]]
    others = [d for d in sorted(seeds) if not sample[d]["showcase"]]
    step = max(1, len(others) // SECOND_HOP_SEEDS)
    expand = showcase + others[::step][:SECOND_HOP_SEEDS]
    with ThreadPoolExecutor(4) as pool:
        second = dict(zip(expand, pool.map(lambda d: fetch_second_hop(seeds[d], citers[d]["citers"]), expand)))
    print("second-hop records", sum(len(s["nodes"]) for s in second.values()), "for", len(second), "seeds")

    collected = {}
    for doi, seed in seeds.items():
        collected[doi] = {"seed": seed, "rw": by_doi[doi], **sample[doi], **citers[doi],
                          "second": second.get(doi), "crossref": crossref[doi], "europepmc": pmc.get(doi),
                          "retrieved": today()}
    write_json(PROCESSED / "collected.json", collected)


if __name__ == "__main__":
    main()
