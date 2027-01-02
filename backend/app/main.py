"""Read-only HTTP API over the SQLite database built by pipeline/sg/build.py.

The web app does not need it (it reads static files); it is for scripts and integrations.
Run:  uvicorn backend.app.main:app --port 8000
"""
from __future__ import annotations

import csv
import io
import json
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import networkx as nx
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline"))
from sg import analytics as an  # noqa: E402
from sg.common import normalize_doi, normalize_title  # noqa: E402
from sg.rw import status_from_events  # noqa: E402

app = FastAPI(title="Science Ghost API", version="0.1.0",
              description="Citation links are bibliographic connections, not evidence of acceptance or misconduct.")


def db() -> sqlite3.Connection:
    path = Path(os.environ.get("SG_DB", ROOT / "data" / "processed" / "science_ghost.db"))
    if not path.exists():
        raise HTTPException(503, "Database not built. Run: python -m sg.build")
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def publication(con, ident: str) -> sqlite3.Row:
    doi = normalize_doi(ident)
    row = (con.execute("SELECT * FROM publications WHERE doi=? ORDER BY is_seed DESC, id", (doi,)) if doi
           else con.execute("SELECT * FROM publications WHERE id=?", (ident,))).fetchone()
    if not row:
        raise HTTPException(404, "Publication not in the collected corpus")
    return row


def events_of(con, pid: str, as_of: str | None) -> list[dict]:
    rows = con.execute("SELECT type, event_date AS date, notice_doi, reasons, source, observed_at FROM status_events "
                       "WHERE publication_id=? ORDER BY event_date, id", (pid,)).fetchall()
    out = [dict(r, reasons=[x for x in (r["reasons"] or "").split("; ") if x]) for r in rows]
    # A past view applies only notices already published by then; undated notices cannot be placed.
    return [e for e in out if not as_of or (e["date"] and e["date"] <= as_of)]


def status_of(events: list[dict]) -> str:
    if not events:
        return "no_notice"
    types = {e["type"] for e in events}
    for special, label in (("partial_retraction", "partially_retracted"), ("withdrawal", "withdrawn"), ("removal", "removed")):
        if special in types and "retraction" not in types:
            return label
    return status_from_events(events)


def neighbourhood(con, pid: str, depth: int, until: str | None):
    """Downstream publications by shortest citation distance. `until` drops later records before traversal."""
    edges, seen, frontier, distance = [], {pid}, [pid], {pid: 0}
    for level in range(1, depth + 1):
        found = []
        for i in range(0, len(frontier), 500):
            chunk = frontier[i:i + 500]
            sql = (f"SELECT e.citing_id, e.cited_id, p.published FROM citation_edges e JOIN publications p ON p.id=e.citing_id "
                   f"WHERE e.cited_id IN ({','.join('?' * len(chunk))})")
            for r in con.execute(sql, chunk):
                if until and not (r["published"] and r["published"] <= until):
                    continue
                edges.append((r["citing_id"], r["cited_id"]))
                if r["citing_id"] not in seen:
                    seen.add(r["citing_id"])
                    distance[r["citing_id"]] = level
                    found.append(r["citing_id"])
        frontier = found
    return distance, sorted(set(edges))


def node_rows(con, ids: list[str]) -> list[dict]:
    out = []
    for i in range(0, len(ids), 500):
        chunk = ids[i:i + 500]
        out += [dict(r) for r in con.execute(f"SELECT * FROM publications WHERE id IN ({','.join('?' * len(chunk))})", chunk)]
    return sorted(out, key=lambda r: (r["published"] or "9999", r["id"]))


@app.get("/api/health")
def health():
    with closing(db()) as con:
        return {"status": "ok", "publications": con.execute("SELECT COUNT(*) FROM publications").fetchone()[0]}


@app.get("/api/search")
def search(q: str = Query(min_length=3, max_length=300), page: int = Query(1, ge=1), per_page: int = Query(20, ge=1, le=100)):
    doi = normalize_doi(q)
    with closing(db()) as con:
        if doi:
            where, args = "doi = ?", [doi]
        else:
            like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            where, args = "title LIKE ? ESCAPE '\\'", [like]
        total = con.execute(f"SELECT COUNT(*) FROM publications WHERE {where}", args).fetchone()[0]
        rows = con.execute(f"SELECT id, doi, title, published, venue, is_seed FROM publications WHERE {where} "
                           "ORDER BY is_seed DESC, published, id LIMIT ? OFFSET ?", [*args, per_page, (page - 1) * per_page])
        return {"total": total, "page": page, "per_page": per_page, "results": [dict(r) for r in rows]}


@app.get("/api/publications")
def detail(id: str, as_of: str | None = None):
    with closing(db()) as con:
        row = publication(con, id)
        events = events_of(con, row["id"], as_of)
        return {**dict(row), "status": status_of(events), "as_of": as_of, "events": events}


@app.get("/api/graph")
def graph(id: str, depth: int = Query(1, ge=1, le=3), until: str | None = None, limit: int = Query(2000, ge=1, le=10000)):
    with closing(db()) as con:
        pid = publication(con, id)["id"]
        distance, edges = neighbourhood(con, pid, depth, until)
        keep = sorted(distance, key=lambda k: (distance[k], k))[:limit]
        kept = set(keep)
        return {"seed": pid, "edge_direction": "citing -> cited", "total_nodes": len(distance), "truncated": len(distance) > limit,
                "nodes": [{**n, "distance": distance[n["id"]]} for n in node_rows(con, keep)],
                "edges": [e for e in edges if e[0] in kept and e[1] in kept]}


@app.get("/api/metrics")
def metric(id: str, as_of: str | None = None):
    with closing(db()) as con:
        row = publication(con, id)
        if not row["is_seed"]:
            raise HTTPException(422, "Indicators are computed for traced (seed) publications only")
        events = events_of(con, row["id"], None)
        observed = con.execute("SELECT MAX(retrieved) FROM citation_edges").fetchone()[0]
        if as_of and as_of < observed:
            observed = as_of
        dated = [e for e in events if e["type"] == "retraction" and e["date"] and e["date"] <= observed]
        # Retraction Watch is the primary date (as in the web data); publisher deposits can carry placeholder dates.
        primary = [e for e in events if e["type"] == "retraction" and e["source"] == "retraction-watch" and e["date"]]
        retraction = next((e["date"] for e in (primary or dated) if e["date"] <= observed), None)
        notices = {e["notice_doi"] for e in events if e["notice_doi"]} - {row["doi"]}
        citers = [dict(id=r["id"], doi=r["doi"], title=r["title"], date=r["published"], type=r["type"]) for r in con.execute(
            "SELECT p.* FROM citation_edges e JOIN publications p ON p.id=e.citing_id WHERE e.cited_id=?", (row["id"],))
            if not as_of or (r["published"] and r["published"] <= as_of)]
        flagged = an.flag_citers(row["id"], notices, citers, observed)
        return {"observed": observed, "retraction": retraction,
                **an.metrics(row["published"], retraction, flagged, observed)}


class References(BaseModel):
    references: list[str] = Field(max_length=2000, description="One DOI or exact title per item")


@app.post("/api/references/check")
def check(body: References):
    """Match DOIs and exact titles against the Retraction Watch snapshot. Nothing is stored or logged."""
    out = []
    with closing(db()) as con:
        for text in body.references:
            doi = normalize_doi(text[:2000])
            method, rows = "none", []
            if doi:
                rows = con.execute("SELECT * FROM rw_records WHERE doi=?", (doi,)).fetchall()
                method = "exact_doi" if rows else "none"
                if not rows:
                    rows = con.execute("SELECT * FROM rw_records WHERE notice_doi=?", (doi,)).fetchall()
                    method = "notice_doi" if rows else "none"
            else:
                key = normalize_title(text[:2000])
                if len(key) > 15:
                    rows = con.execute("SELECT * FROM rw_records WHERE title_key=?", (key,)).fetchall()
                    method = "exact_title" if rows else "none"
            out.append({"input": text, "method": method, "needs_review": method != "exact_doi",
                        "matches": [{k: r[k] for k in ("doi", "title", "status", "event_date", "notice_doi")} for r in rows[:5]]})
    return {"results": out, "note": "No match does not certify a reference. Do not remove a reference on this result alone."}


@app.get("/api/export")
def export(id: str, format: str = Query("json", pattern="^(json|csv|graphml)$"), depth: int = Query(1, ge=1, le=2)):
    with closing(db()) as con:
        row = publication(con, id)
        distance, edges = neighbourhood(con, row["id"], depth, None)
        nodes = node_rows(con, list(distance))
        observed = con.execute("SELECT MAX(retrieved) FROM citation_edges").fetchone()[0]
        events = events_of(con, row["id"], None)
    meta = {"seed": row["id"], "observed": observed, "depth": depth, "source": "OpenAlex (CC0), Retraction Watch via Crossref",
            "limitations": "Citation links show bibliographic connection, not acceptance or use. Coverage is incomplete."}
    name = f"science-ghost-{row['id']}-d{depth}"
    head = {"Content-Disposition": f'attachment; filename="{name}.{format}"'}
    if format == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["openalex_id", "doi", "title", "published", "distance", "observed", "source"])
        for n in nodes:
            # A leading = + - @ would be run as a formula by spreadsheet programs.
            title = "'" + n["title"] if n["title"].startswith(("=", "+", "-", "@")) else n["title"]
            w.writerow([n["id"], n["doi"], title, n["published"], distance[n["id"]], observed, meta["source"]])
        return Response(buf.getvalue(), media_type="text/csv", headers=head)
    if format == "graphml":
        g = nx.DiGraph(**{k: str(v) for k, v in meta.items()})
        for n in nodes:
            g.add_node(n["id"], doi=n["doi"] or "", title=n["title"], published=n["published"] or "", distance=distance[n["id"]])
        g.add_edges_from(edges)
        return Response("\n".join(nx.generate_graphml(g)), media_type="application/graphml+xml", headers=head)
    return Response(json.dumps({**meta, "status": status_of(events), "events": events,
                                "nodes": [{**n, "distance": distance[n["id"]]} for n in nodes], "edges": edges}, ensure_ascii=False),
                    media_type="application/json", headers=head)
