"""Integrity of the built corpus and behaviour of the API. Skipped when the data has not been built."""
import json
import sqlite3
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web" / "public" / "data"
DB = ROOT / "data" / "processed" / "science_ghost.db"
pytestmark = pytest.mark.skipif(not (DB.exists() and (WEB / "corpus.json").exists()), reason="data not built")

WAKEFIELD = "10.1016/s0140-6736(97)11096-0"


@pytest.fixture(scope="module")
def corpus():
    return json.loads((WEB / "corpus.json").read_text())


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    from backend.app.main import app
    return TestClient(app)


def test_corpus_meets_minimum_and_every_seed_has_direct_citations(corpus):
    assert len(corpus) >= 100
    assert len({p["doi"] for p in corpus}) == len(corpus)
    assert all(p["metrics"]["counted"] > 0 for p in corpus)
    assert all(p["retraction"] and p["status"] for p in corpus)


def test_paper_files_are_consistent(corpus):
    for summary in corpus:
        p = json.loads((WEB / "papers" / f"{summary['id']}.json").read_text())
        counted = [n for n in p["nodes"] if not n[8]]
        assert len(counted) == p["metrics"]["counted"], p["id"]
        direct = {a for a, b in p["edges"] if b == 0}
        assert direct == set(range(1, len(p["nodes"]) + 1)), p["id"]  # every direct citer cites the seed
        ids = [n[0] for n in p["nodes"] + p["second"]]
        assert len(ids) == len(set(ids)) and p["id"] not in {n[0] for n in counted}


def test_every_context_belongs_to_a_direct_citer():
    contexts = json.loads((WEB / "contexts.json").read_text())
    assert contexts and all(c["license"].lower() in ("cc by", "cc0", "cc-by") for c in contexts)
    with sqlite3.connect(DB) as con:
        orphans = con.execute("SELECT COUNT(*) FROM citation_contexts c LEFT JOIN citation_edges e "
                              "ON e.citing_id=c.citing_id AND e.cited_id=c.cited_id WHERE e.citing_id IS NULL").fetchone()[0]
    assert orphans == 0


def test_every_status_event_has_a_source_and_observation_date():
    with sqlite3.connect(DB) as con:
        assert con.execute("SELECT COUNT(*) FROM status_events WHERE source='' OR observed_at=''").fetchone()[0] == 0


def test_api_search_and_detail(client):
    r = client.get("/api/search", params={"q": "https://doi.org/" + WAKEFIELD.upper()}).json()
    assert r["total"] >= 1 and r["results"][0]["doi"] == WAKEFIELD
    assert client.get("/api/search", params={"q": "%%%"}).json()["total"] < 1000  # wildcard is escaped
    assert client.get("/api/publications", params={"id": "10.9999/none"}).status_code == 404


def test_api_does_not_apply_later_status_backwards(client):
    q = {"id": WAKEFIELD}
    assert client.get("/api/publications", params=q).json()["status"] == "retracted"
    assert client.get("/api/publications", params={**q, "as_of": "2003-12-31"}).json()["status"] == "no_notice"
    assert client.get("/api/publications", params={**q, "as_of": "2005-01-01"}).json()["status"] == "corrected"
    assert client.get("/api/metrics", params={**q, "as_of": "2009-12-31"}).json()["post"] == 0


def test_api_metrics_match_published_web_data(client, corpus):
    for p in corpus[::40]:
        m = client.get("/api/metrics", params={"id": p["id"]}).json()
        for k in ("counted", "pre", "post", "ambiguous", "undated"):
            assert m[k] == p["metrics"][k], (p["id"], k)


def test_api_graph_direction_and_time_filter(client):
    g = client.get("/api/graph", params={"id": WAKEFIELD, "until": "2001-12-31"}).json()
    assert g["nodes"] and all(n["published"] <= "2001-12-31" for n in g["nodes"] if n["distance"] > 0)
    assert any(cited == g["seed"] for _, cited in g["edges"])
    assert not any(citing == g["seed"] for citing, _ in g["edges"])


def test_api_reference_check(client):
    r = client.post("/api/references/check", json={"references": [WAKEFIELD, "10.9999/unknown", "short"]}).json()["results"]
    assert r[0]["method"] == "exact_doi" and r[0]["matches"][0]["status"] == "retracted"
    assert r[1]["method"] == "none" and r[2]["method"] == "none"


@pytest.mark.parametrize("fmt,marker", [("json", '"limitations"'), ("csv", "openalex_id"), ("graphml", "<graphml")])
def test_api_export(client, fmt, marker):
    r = client.get("/api/export", params={"id": WAKEFIELD, "format": fmt})
    assert r.status_code == 200 and marker in r.text and "attachment" in r.headers["content-disposition"]
