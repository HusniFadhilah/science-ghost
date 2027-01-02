"""Dataset G: reference-resolution benchmark.

Index: every retracted Retraction Watch record with a DOI and a title.
Two query sets, both with known answers:
  synthetic - references rendered from records, then perturbed (positives: retracted; negatives: citing works)
  real      - reference entries deposited in Crossref by citing works; the deposited DOI is the answer and is
              then removed (or not) before matching
"""
from __future__ import annotations

import csv
import random
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

from pipeline.sg.common import RAW, SEED, get, normalize_doi, normalize_title, read_json, write_json
from research.shared import datasets
from research.shared.common import DATASETS

SYNTH_PER_CLASS = 2500
CITING_FOR_REAL = 450
PERTURBATIONS = ["clean", "no_doi", "wrong_doi", "typos", "truncated_title", "wrong_year", "initials_no_doi", "heavy"]


def build_index() -> list[dict]:
    seen, out = set(), []
    with open(RAW / "retraction_watch.csv", encoding="utf-8", errors="replace", newline="") as fh:
        for r in csv.DictReader(fh):
            doi = normalize_doi(r.get("OriginalPaperDOI"))
            key = normalize_title(r.get("Title"))
            if r["RetractionNature"] != "Retraction" or not doi or len(key) < 12 or doi in seen:
                continue
            seen.add(doi)
            year = (r.get("OriginalPaperDate") or "").split()[0].split("/")[-1]
            authors = [a.strip() for a in (r.get("Author") or "").split(";") if a.strip()]
            out.append({"doi": doi, "title": r["Title"], "key": key, "year": year,
                        "surname": authors[0].split()[-1] if authors else "", "authors": authors[:6]})
    return out


def typo(text: str, rng: random.Random, rate: float = 0.04) -> str:
    chars = list(text)
    for _ in range(max(1, int(len(chars) * rate))):
        i = rng.randrange(len(chars))
        op = rng.randrange(3)
        if op == 0:
            chars[i] = rng.choice("abcdefghijklmnopqrstuvwxyz")
        elif op == 1:
            chars[i] = ""
        elif i + 1 < len(chars):
            chars[i], chars[i + 1] = chars[i + 1], chars[i]
    return "".join(chars)


def render(rec: dict, kind: str, rng: random.Random) -> dict:
    q = {"doi": rec["doi"], "title": rec["title"], "year": rec["year"], "surname": rec["surname"]}
    if kind in ("no_doi", "initials_no_doi", "heavy"):
        q["doi"] = None
    if kind == "wrong_doi":
        q["doi"] = rec["doi"][:-2] + str(rng.randrange(10, 99))
        if q["doi"] == rec["doi"]:
            q["doi"] += "0"
    if kind in ("typos", "heavy"):
        q["title"] = typo(q["title"], rng)
    if kind in ("truncated_title", "heavy"):
        words = q["title"].split()
        q["title"] = " ".join(words[: max(4, int(len(words) * 0.65))])
    if kind in ("wrong_year", "heavy") and q["year"].isdigit():
        q["year"] = str(int(q["year"]) + rng.choice([-2, -1, 1, 2]))
    if kind == "initials_no_doi" and q["surname"]:
        q["surname"] = q["surname"][0]
    return q


def synthetic(index: list[dict]) -> list[dict]:
    rng = random.Random(SEED)
    known = {r["doi"] for r in index}
    keys = {r["key"] for r in index}
    positives = rng.sample(index, SYNTH_PER_CLASS)
    pool = {}
    for p in datasets.collected().values():
        for c in p["citers"]:
            if c["doi"] and c["doi"] not in known and c["date"] and len(normalize_title(c["title"])) >= 12 \
                    and normalize_title(c["title"]) not in keys and not c["retracted"]:
                pool[c["doi"]] = {"doi": c["doi"], "title": c["title"], "year": c["date"][:4], "surname": ""}
    negatives = rng.sample([pool[d] for d in sorted(pool)], SYNTH_PER_CLASS)
    # negatives need an author too, or "author present" would give the class away
    surnames = [r["surname"] for r in index if r["surname"]]
    for n in negatives:
        n["surname"] = rng.choice(surnames)
    out = []
    for label, rows in (("retracted", positives), ("not_retracted", negatives)):
        for i, rec in enumerate(rows):
            split = ("train", "train", "train", "val", "test", "test")[i % 6]
            kind = PERTURBATIONS[(i // 6) % len(PERTURBATIONS)]
            out.append({"set": "synthetic", "split": split, "kind": kind, "group": rec["doi"],
                        "answer": rec["doi"] if label == "retracted" else None, **render(rec, kind, rng)})
    return out


def real_references(index: list[dict]) -> list[dict]:
    """Crossref-deposited reference lists of citing works (a seeded sample)."""
    rng = random.Random(SEED)
    known = {r["doi"] for r in index}
    citing = sorted({c["doi"] for p in datasets.study_papers().values() for c in p["citers"] if c["doi"]})
    citing = rng.sample(citing, CITING_FOR_REAL)

    def fetch(doi):
        data = get("https://api.crossref.org/works/" + quote(doi, safe="/():;"), ok404=True)
        return doi, (data["message"].get("reference") or []) if data else []

    with ThreadPoolExecutor(1) as pool:   # Crossref public pool: one request at a time
        lists = list(pool.map(fetch, citing))
    positives, negatives = [], []
    for source, refs in lists:
        for r in refs:
            doi = normalize_doi(r.get("DOI"))
            title = r.get("article-title")
            unstructured = r.get("unstructured")
            if not doi or not (title and len(title) > 20 or unstructured and len(unstructured) > 40):
                continue
            q = {"set": "real", "split": "test", "group": source, "doi": None, "title": title, "raw": unstructured,
                 "year": (r.get("year") or "")[:4], "surname": (r.get("author") or "").split(",")[0].split(" ")[0],
                 "answer": doi if doi in known else None, "kind": "structured" if title else "unstructured"}
            (positives if doi in known else negatives).append(q)
    negatives = rng.sample(negatives, min(len(negatives), max(1500, len(positives) * 3)))
    return positives + negatives


def main() -> list[dict]:
    index = build_index()
    queries = synthetic(index) + real_references(index)
    write_json(DATASETS / "G_reference_benchmark.json", {"index_size": len(index), "queries": queries})
    return queries


if __name__ == "__main__":
    q = main()
    import collections
    print(collections.Counter((x["set"], x["split"], x["answer"] is not None) for x in q))
