"""Verify every reference of the literature matrix against Crossref / OpenAlex and store what they return."""
from __future__ import annotations

import json
import re

from pipeline.sg.common import get, today
from pipeline.sg.sample import OPENALEX
from research.shared.common import ROOT

# (key, DOI or None, title used to search when there is no DOI)
CANDIDATES = [
    ("hsiao2022", "10.1162/qss_a_00155", None),
    ("schneider2020", "10.1007/s11192-020-03631-1", None),
    ("lu2013", "10.1038/srep03146", None),
    ("azoulay2015", "10.1162/REST_a_00469", None),
    ("furman2012", "10.1016/j.respol.2011.11.001", None),
    ("barilan2017", None, "Post retraction citations in context: a case study"),
    ("greenberg2009", "10.1136/bmj.b2680", None),
    ("vandervet2016", "10.1186/s41073-016-0008-5", None),
    ("enduring2026", "10.1007/s11192-026-05699-7", None),
    ("continue2024", "10.1007/s11192-024-05147-4", None),
    ("harm2025", "arxiv:2501.00473", None),
    ("wikipedia2025", "10.1145/3817014", None),
    ("lifespan2026", "10.1515/jdis-2026-0064", None),
    ("predict2025", "10.1186/s41073-025-00168-w", None),
    ("cohan2019", "10.18653/v1/N19-1361", None),
    ("beltagy2019", "10.18653/v1/D19-1371", None),
    ("wadden2020", "10.18653/v1/2020.emnlp-main.609", None),
    ("jurgens2018", "10.1162/tacl_a_00028", None),
    ("rossi2020", "arxiv:2006.10637", None),
    ("xu2020", "arxiv:2002.07962", None),
    ("pareja2020", "10.1609/aaai.v34i04.5984", None),
    ("huang2023", "arxiv:2307.01026", None),
    ("hamilton2017", "arxiv:1706.02216", None),
    ("velickovic2018", "arxiv:1710.10903", None),
    ("romano2019", "arxiv:1905.03222", None),
    ("gibbs2021", "arxiv:2106.00170", None),
    ("cox1972", "10.1111/j.2517-6161.1972.tb00899.x", None),
    ("guo2017", "arxiv:1706.04599", None),
    ("vickers2006", "10.1177/0272989X06295361", None),
    ("reimers2019", "10.18653/v1/D19-1410", None),
]


def abstract(index: dict | None) -> str:
    if not index:
        return ""
    words = sorted((pos, w) for w, places in index.items() for pos in places)
    return " ".join(w for _, w in words)


def norm(t: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (t or "").lower())


def arxiv(identifier: str) -> dict:
    import xml.etree.ElementTree as ET
    ns = {"a": "http://www.w3.org/2005/Atom"}
    xml = get("https://export.arxiv.org/api/query", {"id_list": identifier}, raw=True)
    e = ET.fromstring(xml).find("a:entry", ns)
    text = lambda tag: " ".join((e.findtext("a:" + tag, "", ns) or "").split())
    return {"title": text("title"), "year": int(text("published")[:4]), "doi": "10.48550/arXiv." + identifier, "openalex_id": None,
            "authors": [a.findtext("a:name", "", ns) for a in e.findall("a:author", ns)], "venue": "arXiv preprint (first posted year shown)",
            "type": "preprint", "cited_by_count": None, "is_retracted": None, "abstract": text("summary")}


def record(w: dict) -> dict:
    loc = w.get("primary_location") or {}
    return {"title": w.get("title"), "year": w.get("publication_year"), "doi": (w.get("doi") or "").replace("https://doi.org/", "") or None,
            "openalex_id": w.get("id"), "authors": [a["author"]["display_name"] for a in w.get("authorships", [])],
            "venue": (loc.get("source") or {}).get("display_name"), "type": w.get("type"), "cited_by_count": w.get("cited_by_count"),
            "is_retracted": w.get("is_retracted"), "abstract": abstract(w.get("abstract_inverted_index"))}


def main() -> None:
    out, missing = {}, []
    for key, doi, title in CANDIDATES:
        try:
            if doi and doi.startswith("arxiv:"):
                out[key] = arxiv(doi[6:]) | {"retrieved": today(), "source": "arXiv"}
                continue
            if doi:
                w = get(f"{OPENALEX}/https://doi.org/{doi}", {})
            else:
                hits = get(OPENALEX, {"filter": "title.search:" + re.sub(r"[:,|]", " ", title), "per-page": 10})["results"]
                same = [h for h in hits if norm(h.get("title")) == norm(title)]
                w = max(same, key=lambda h: h.get("cited_by_count", 0)) if same else None
            if not w or not w.get("title"):
                missing.append(key)
                continue
            out[key] = record(w) | {"retrieved": today(), "source": "OpenAlex"}
        except Exception as error:  # noqa: BLE001
            missing.append(f"{key}: {type(error).__name__}")
    path = ROOT / "data" / "research" / "literature.json"
    path.write_text(json.dumps({"retrieved": today(), "records": out, "not_found": missing}, ensure_ascii=False, indent=1))
    for k, r in out.items():
        print(k, "|", r["year"], "|", (r["authors"] or ["?"])[0], len(r["authors"]), "|", r["title"][:70], "|", r["venue"], "|", r["doi"], "| abs", len(r["abstract"]))
    print("missing", missing)


if __name__ == "__main__":
    main()
