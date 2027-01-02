"""Stage 1: collect and normalize the Retraction Watch dataset (distributed by Crossref)."""
from __future__ import annotations

import csv
import sys

from .common import (PROCESSED, RAW, get, normalize_doi, normalize_title, parse_rw_date,
                     sha256, today, write_json)

SOURCE_URL = "https://gitlab.com/crossref/retraction-watch-data/-/raw/main/retraction_watch.csv"
CSV_PATH = RAW / "retraction_watch.csv"


def download() -> None:
    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    text = get(SOURCE_URL, raw=True)
    CSV_PATH.write_text(text, encoding="utf-8")


def status_from_events(events: list[dict]) -> str:
    """Current status from dated notices. A correction is never promoted to a retraction."""
    ordered = sorted(events, key=lambda e: e["date"] or "")
    retractions = [e for e in ordered if e["type"] == "retraction"]
    reinstated = [e for e in ordered if e["type"] == "reinstatement"]
    if reinstated and (not retractions or (reinstated[-1]["date"] or "") >= (retractions[-1]["date"] or "")):
        return "reinstated"
    if retractions:
        if any("retract and replace" in r.lower() for e in retractions for r in e.get("reasons", [])):
            return "retracted_republished"
        return "retracted"
    if any(e["type"] == "expression_of_concern" for e in ordered):
        return "expression_of_concern"
    if any(e["type"] == "correction" for e in ordered):
        return "corrected"
    return "unknown"


NATURE = {"Retraction": "retraction", "Expression of concern": "expression_of_concern",
          "Correction": "correction", "Reinstatement": "reinstatement"}


def split_list(value: str) -> list[str]:
    return [v.strip().lstrip("+") for v in (value or "").split(";") if v.strip()]


def load() -> tuple[dict, list]:
    """Return (records keyed by original DOI, records without DOI)."""
    by_doi: dict[str, dict] = {}
    no_doi: list[dict] = []
    with open(CSV_PATH, encoding="utf-8", errors="replace", newline="") as fh:
        for row in csv.DictReader(fh):
            doi = normalize_doi(row["OriginalPaperDOI"])
            event = {
                "type": NATURE.get(row["RetractionNature"], "unknown"),
                "date": parse_rw_date(row["RetractionDate"]),
                "notice_doi": normalize_doi(row["RetractionDOI"]),
                "notice_pmid": row["RetractionPubMedID"] if row["RetractionPubMedID"] not in ("", "0") else None,
                "reasons": split_list(row["Reason"]),
                "source": "retraction-watch",
                "record_id": row["Record ID"],
            }
            rec = {
                "doi": doi,
                "title": row["Title"].strip(),
                "title_key": normalize_title(row["Title"]),
                "authors": split_list(row["Author"]),
                "journal": row["Journal"],
                "publisher": row["Publisher"],
                "published": parse_rw_date(row["OriginalPaperDate"]),
                "pmid": row["OriginalPaperPubMedID"] if row["OriginalPaperPubMedID"] not in ("", "0") else None,
                "article_types": split_list(row["ArticleType"]),
                "subjects": split_list(row["Subject"]),
                "events": [event],
            }
            if not doi:
                no_doi.append(rec)
            elif doi in by_doi:
                by_doi[doi]["events"].append(event)
            else:
                by_doi[doi] = rec
    for rec in list(by_doi.values()) + no_doi:
        rec["events"].sort(key=lambda e: e["date"] or "")
        rec["status"] = status_from_events(rec["events"])
    return by_doi, no_doi


def main() -> None:
    if "--download" in sys.argv or not CSV_PATH.exists():
        download()
    by_doi, no_doi = load()
    write_json(PROCESSED / "rw_meta.json", {
        "source": SOURCE_URL, "retrieved": today(), "sha256": sha256(CSV_PATH),
        "records_with_unique_doi": len(by_doi), "records_without_doi": len(no_doi),
    })
    print(len(by_doi), "DOIs;", len(no_doi), "without DOI")


if __name__ == "__main__":
    main()
