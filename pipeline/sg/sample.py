"""Stage 2: seeded, discipline-stratified sample of eligible retracted publications."""
from __future__ import annotations

import collections
import random
from concurrent.futures import ThreadPoolExecutor

from . import rw
from .common import PROCESSED, SEED, get, normalize_doi, read_json, today, write_json

OPENALEX = "https://api.openalex.org/works"
DOMAINS = {"BLS": "Life sciences", "HSC": "Health sciences", "PHY": "Physical sciences",
           "SOC": "Social sciences", "B/T": "Business & technology", "ENV": "Environmental sciences",
           "HUM": "Humanities"}
PER_DOMAIN = 65
CANDIDATES_PER_DOMAIN = 700
CITES_RANGE = (10, 300)
RETRACTION_YEARS = (2008, 2021)
RESEARCH_TYPES = {"Research Article", "Clinical Study", "Review Article", "Case Report", "Meta-Analysis"}

# Widely documented cases, chosen by hand (not part of the random sample). Kept only if present in the data.
SHOWCASE = [
    "10.1016/s0140-6736(97)11096-0", "10.1016/s0140-6736(20)31180-6", "10.1056/nejmoa2007621",
    "10.1038/nature12968", "10.1016/j.fct.2012.08.005", "10.1126/science.1256151",
    "10.1126/science.1201068", "10.1056/nejmoa1200303", "10.1126/science.1112286",
    "10.1016/s0140-6736(08)61598-6", "10.1038/nature04533",
]


def domain_of(rec: dict) -> str | None:
    for subject in rec["subjects"]:
        code = subject[1:subject.find(")")] if subject.startswith("(") else None
        if code in DOMAINS:
            return code
    return None


def eligible(rec: dict) -> bool:
    if rec["status"] != "retracted" or not rec["published"] or not rec["title"]:
        return False
    retraction = next((e for e in rec["events"] if e["type"] == "retraction" and e["date"]), None)
    if not retraction or retraction["date"] < rec["published"]:
        return False
    year = int(retraction["date"][:4])
    if not RETRACTION_YEARS[0] <= year <= RETRACTION_YEARS[1]:
        return False
    return bool(RESEARCH_TYPES & set(rec["article_types"])) and not any(c in rec["doi"] for c in ",|<>")


def openalex_by_doi(dois: list[str], select: str) -> list[dict]:
    chunks = [dois[i:i + 50] for i in range(0, len(dois), 50)]

    def fetch(chunk):
        return get(OPENALEX, {"filter": "doi:" + "|".join(chunk), "per-page": 200, "select": select})["results"]

    with ThreadPoolExecutor(6) as pool:
        return [w for batch in pool.map(fetch, chunks) for w in batch]


def main() -> None:
    by_doi, _ = rw.load()
    rng = random.Random(SEED)
    pool = collections.defaultdict(list)
    for doi in sorted(by_doi):
        rec = by_doi[doi]
        if eligible(rec) and domain_of(rec):
            pool[domain_of(rec)].append(doi)
    pool_sizes = {k: len(v) for k, v in pool.items()}

    chosen: dict[str, dict] = {}
    screened = {}
    for code in DOMAINS:
        candidates = rng.sample(pool[code], min(CANDIDATES_PER_DOMAIN, len(pool[code])))
        works = openalex_by_doi(candidates, "id,doi,cited_by_count")
        counts = {normalize_doi(w["doi"]): w["cited_by_count"] for w in works}
        ok = [d for d in candidates if CITES_RANGE[0] <= counts.get(d, -1) <= CITES_RANGE[1] and d not in SHOWCASE]
        screened[code] = {"eligible_pool": pool_sizes.get(code, 0), "screened": len(candidates), "in_citation_range": len(ok)}
        for d in rng.sample(ok, min(PER_DOMAIN, len(ok))):
            chosen[d] = {"stratum": code, "showcase": False}
    for doi in SHOWCASE:
        if doi in by_doi:
            chosen[doi] = {"stratum": domain_of(by_doi[doi]), "showcase": True}
        else:
            print("showcase DOI not in Retraction Watch, skipped:", doi)

    write_json(PROCESSED / "sample.json", {
        "created": today(), "seed": SEED, "per_domain": PER_DOMAIN, "citation_range": CITES_RANGE,
        "retraction_years": RETRACTION_YEARS, "domains": DOMAINS, "screening": screened,
        "papers": chosen,
    })
    print(len(chosen), screened)


if __name__ == "__main__":
    main()
