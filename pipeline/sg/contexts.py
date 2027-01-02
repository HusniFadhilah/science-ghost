"""Stage 4: citation passages from open-access (CC BY / CC0) Europe PMC full text."""
from __future__ import annotations

import re
import time
from concurrent.futures import ThreadPoolExecutor

from lxml import etree

from .common import PROCESSED, get, normalize_doi, normalize_title, read_json, today, write_json
from .intent import classify

SEARCH = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
# NCBI E-utilities (official PMC full-text access). Keyless limit: 3 requests/s.
EFETCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
BATCH = 15
LICENSES = {"cc by", "cc0"}
PER_SEED_POST, PER_SEED_PRE, SHOWCASE_FACTOR = 14, 4, 4
MARK = "\u2063CITE\u2063"


def open_access_index(pmids: list[str]) -> dict:
    chunks = [pmids[i:i + 60] for i in range(0, len(pmids), 60)]

    def fetch(chunk):
        query = "(" + " OR ".join(f"EXT_ID:{p}" for p in chunk) + ") AND SRC:MED AND OPEN_ACCESS:y"
        return get(SEARCH, {"query": query, "format": "json", "pageSize": 100, "resultType": "core"})["resultList"]["result"]

    out = {}
    with ThreadPoolExecutor(6) as pool:
        for result in pool.map(fetch, chunks):
            for r in result:
                lic = (r.get("license") or "").lower()
                if r.get("pmcid") and lic in LICENSES:
                    out[r["pmid"]] = {"pmcid": r["pmcid"], "license": lic}
    return out


def split_sentences(text: str) -> list[str]:
    protected = re.sub(r"\b(e\.g|i\.e|et al|vs|Fig|Figs|Dr|cf|approx|ref|refs)\.", lambda m: m.group(1) + "\u2024", text)
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\[(\u2063])", protected)
    return [p.replace("\u2024", ".") for p in parts if p.strip()]


def _text(el, target_ids: set, out: list) -> None:
    tag = etree.QName(el).localname if isinstance(el.tag, str) else ""
    if tag == "xref" and el.get("ref-type") == "bibr" and target_ids & set((el.get("rid") or "").split()):
        out.append("".join(el.itertext()) + MARK)
    elif tag not in ("table-wrap", "fig", "disp-formula"):
        if isinstance(el.tag, str) and el.text:
            out.append(el.text)
        for child in el:
            _text(child, target_ids, out)
            if child.tail:
                out.append(child.tail)


def extract(xml: bytes, seed_doi: str, seed_pmid: str | None, seed_title_key: str) -> dict | None:
    parser = etree.XMLParser(resolve_entities=False, no_network=True, recover=True)
    root = etree.fromstring(xml, parser)
    if root is None:
        return None
    target_ids, matched_by, entry_marks = set(), None, False
    for ref in root.iter("{*}ref"):
        ids = {p.get("pub-id-type"): (p.text or "").strip() for p in ref.iter("{*}pub-id")}
        whole = " ".join("".join(ref.itertext()).split())
        how = None
        if normalize_doi(ids.get("doi")) == seed_doi:
            how = "doi"
        elif seed_pmid and ids.get("pmid") == seed_pmid:
            how = "pmid"
        elif len(seed_title_key) > 30 and seed_title_key in normalize_title(whole):
            how = "title"
        if how and ref.get("id"):
            target_ids.add(ref.get("id"))
            matched_by = how
            entry_marks = entry_marks or bool(re.search(r"\bretract(ed|ion)\b", whole, re.I))
    if not target_ids:
        return None
    passages = []
    body = root.find(".//{*}body")
    for p in (body.iter("{*}p") if body is not None else []):
        if not any(target_ids & set((x.get("rid") or "").split()) for x in p.iter("{*}xref")):
            continue
        out: list[str] = []
        _text(p, target_ids, out)
        sentences = split_sentences(" ".join("".join(out).split()))
        section = next((t for a in p.iterancestors("{*}sec") if (t := a.findtext("{*}title"))), None)
        for i, sentence in enumerate(sentences):
            if MARK in sentence:
                clean = lambda s: s.replace(MARK, " [CITE]").replace("  ", " ").strip()
                passages.append({
                    "sentence": clean(sentence)[:700],
                    "before": clean(sentences[i - 1])[-350:] if i else "",
                    "after": clean(sentences[i + 1])[:350] if i + 1 < len(sentences) else "",
                    "section": " ".join(section.split())[:80] if section else None,
                    **classify(clean(sentence)),
                })
        if len(passages) >= 4:
            break
    return {"matched_by": matched_by, "reference_entry_notes_retraction": entry_marks, "passages": passages[:4]}


def spread(items: list, n: int) -> list:
    if len(items) <= n:
        return items
    return [items[int(i * len(items) / n)] for i in range(n)]


def fetch_articles(pmcids: list[str]) -> dict[str, bytes]:
    """Return {PMCID: article XML} for one batch."""
    text = get(EFETCH, {"db": "pmc", "id": ",".join(p.removeprefix("PMC") for p in pmcids),
                        "tool": "science-ghost"}, raw=True)
    parser = etree.XMLParser(resolve_entities=False, no_network=True, recover=True, huge_tree=True)
    root = etree.fromstring(text.encode("utf-8"), parser)
    out = {}
    for article in (root.iter("{*}article") if root is not None else []):
        for aid in article.iter("{*}article-id"):
            if aid.get("pub-id-type") in ("pmc", "pmcid", "pmcaid") and aid.text:
                out["PMC" + aid.text.removeprefix("PMC")] = etree.tostring(article)
                break
    return out


def main() -> None:
    collected = read_json(PROCESSED / "collected.json")
    pmids = sorted({c["pmid"] for r in collected.values() for c in r["citers"] if c["pmid"]})
    index = open_access_index(pmids)
    print("citing PMIDs", len(pmids), "open CC BY/CC0 full text", len(index))

    jobs = []
    for doi, rec in collected.items():
        rdate = next(e["date"] for e in rec["rw"]["events"] if e["type"] == "retraction") \
            if any(e["type"] == "retraction" for e in rec["rw"]["events"]) else None
        factor = SHOWCASE_FACTOR if rec["showcase"] else 1
        avail = sorted((c for c in rec["citers"] if c["pmid"] in index and c["date"]), key=lambda c: (c["date"], c["id"]))
        post = [c for c in avail if rdate and c["date"] > rdate]
        pre = [c for c in avail if rdate and c["date"] <= rdate]
        for c in spread(post, PER_SEED_POST * factor) + spread(pre, PER_SEED_PRE * factor):
            jobs.append((doi, c))
    print("full texts to inspect", len(jobs))

    wanted = sorted({index[c["pmid"]]["pmcid"] for _, c in jobs})
    articles: dict[str, bytes] = {}
    for i in range(0, len(wanted), BATCH):
        time.sleep(0.34)
        try:
            articles.update(fetch_articles(wanted[i:i + BATCH]))
        except RuntimeError as err:
            print("batch failed:", str(err)[:120])
        if i % 300 == 0:
            print("fetched", len(articles), "/", len(wanted), flush=True)

    results, outcomes = {}, {}
    for doi, citer in jobs:
        meta = index[citer["pmid"]]
        xml = articles.get(meta["pmcid"])
        seed = collected[doi]
        found = extract(xml, doi, seed["seed"]["pmid"], seed["rw"]["title_key"]) if xml else None
        if not xml:
            outcome = "no_full_text_returned"
        elif not found:
            outcome = "reference_not_located"
        elif not found["passages"]:
            outcome = "no_inline_marker"
        else:
            outcome = "ok"
            results.setdefault(doi, []).append({"citing_id": citer["id"], "pmcid": meta["pmcid"],
                                                "license": meta["license"], "retrieved": today(), **found})
        outcomes[outcome] = outcomes.get(outcome, 0) + 1
    write_json(PROCESSED / "contexts.json", {"inspected": len(jobs), "outcomes": outcomes, "contexts": results})
    print(outcomes)


if __name__ == "__main__":
    main()
