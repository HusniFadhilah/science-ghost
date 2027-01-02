"""Shared identifiers, dates, HTTP and provenance helpers."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import time
import unicodedata
from pathlib import Path
from urllib.parse import unquote

import requests

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
CACHE = RAW / "cache"
VERSION = "0.1.0"
SEED = 20261231
USER_AGENT = f"ScienceGhost/{VERSION} (research-integrity bibliometrics)"

_DOI = re.compile(r"10\.\d{4,9}/\S+", re.I)


def normalize_doi(value: str | None) -> str | None:
    """Lower-case bare DOI, or None. Mirrors web/src/lib/normalize.ts."""
    if not value:
        return None
    text = unquote(unicodedata.normalize("NFKC", str(value))).strip()
    match = _DOI.search(text)
    if not match:
        return None
    doi = match.group(0).rstrip(".,;:\"'>]}")
    while doi.endswith(")") and doi.count(")") > doi.count("("):
        doi = doi[:-1].rstrip(".,;:")
    return doi.lower()


def normalize_title(value: str | None) -> str:
    """Canonical title key. Mirrors web/src/lib/normalize.ts."""
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    text = re.sub(r"^\s*(retracted( article)?|withdrawn|retraction)\s*[:\-–—]\s*", "", text)
    text = text.replace("&", " and ")
    text = "".join(c if c.isalnum() else " " for c in text)
    return " ".join(text.split())


def parse_rw_date(value: str | None) -> str | None:
    """Retraction Watch 'M/D/YYYY 0:00' to ISO."""
    if not value:
        return None
    try:
        return dt.datetime.strptime(value.split()[0], "%m/%d/%Y").date().isoformat()
    except ValueError:
        return None


def today() -> str:
    return dt.date.today().isoformat()


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, obj) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


_session = requests.Session()
_session.headers["User-Agent"] = USER_AGENT


def get(url: str, params: dict | None = None, *, tries: int = 7, ok404: bool = False, raw: bool = False):
    """Cached, polite GET. Honors 429 Retry-After; never retries around a refusal."""
    key = hashlib.sha256((url + json.dumps(params or {}, sort_keys=True)).encode()).hexdigest()
    path = CACHE / key[:2] / (key + (".txt" if raw else ".json"))
    if path.exists():
        text = path.read_text(encoding="utf-8")
        return text if raw else json.loads(text)
    for attempt in range(tries):
        if "api.crossref.org" in url:
            time.sleep(0.25)  # public pool: 5 requests/s, concurrency 1
        try:
            r = _session.get(url, params=params, timeout=90)
        except requests.RequestException:
            time.sleep(2 ** attempt)
            continue
        if r.status_code == 200:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(r.text, encoding="utf-8")
            return r.text if raw else r.json()
        if r.status_code == 404 and ok404:
            return None
        if r.status_code in (429, 500, 502, 503, 504):
            wait = r.headers.get("Retry-After", "")
            time.sleep(min(int(wait), 60) if wait.isdigit() else 2 ** attempt)
            continue
        raise RuntimeError(f"HTTP {r.status_code} for {r.url}: {r.text[:200]}")
    raise RuntimeError(f"gave up after {tries} tries: {url} {params}")
