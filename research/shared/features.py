"""Leakage-safe features: only citing records dated on or before the cutoff are read.

Known limits (documented, not fixable from one snapshot): field, venue and type labels are today's
metadata, and records indexed late by OpenAlex would not have been visible at the cutoff.
"""
from __future__ import annotations

import datetime as dt
import math

from .common import add_months

DOMAINS = ["BLS", "HSC", "PHY", "SOC", "B/T", "ENV", "HUM"]
AGE = ["publication_age", "years_since_retraction"]
META = AGE + [f"domain_{d}" for d in DOMAINS] + ["venue_oa"]
PRE = ["pre_total", "pre_rate"]
HISTORY = ["n_total", "n_6m", "n_12m", "n_24m", "rate", "trend_12m", "months_since_last", "post_total", "post_rate"]
NETWORK = ["edges_per_citer", "recent_indegree", "recent_cited_within", "recent_same_field", "recent_fields",
           "recent_venues", "recent_review_share", "pagerank_recent_mass"]
ALL = META + PRE + HISTORY + NETWORK


def years(a: str, b: str) -> float:
    return (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days / 365.25


def _pagerank_recent_mass(nodes: list[str], edges: list[tuple], recent: set, iterations: int = 20) -> float:
    """Share of PageRank (on the snapshot's internal citations) held by the last 24 months' records."""
    if not edges or not recent:
        return len(recent) / len(nodes) if nodes else 0.0
    out: dict[str, list] = {}
    for a, b in edges:
        out.setdefault(a, []).append(b)
    n = len(nodes)
    rank = dict.fromkeys(nodes, 1 / n)
    for _ in range(iterations):
        new = dict.fromkeys(nodes, 0.0)
        dangling = sum(rank[u] for u in nodes if u not in out)
        for u, vs in out.items():
            share = rank[u] / len(vs)
            for v in vs:
                new[v] += share
        rank = {u: 0.15 / n + 0.85 * (new[u] + dangling / n) for u in nodes}
    return sum(rank[u] for u in recent)


def features(paper: dict, cutoff: str) -> dict:
    past = [c for c in paper["citers"] if c["date"] <= cutoff]
    ids = {c["id"]: c for c in past}
    retraction, published = paper["retraction"], paper["published"]
    window = {m: add_months(cutoff, -m) for m in (6, 12, 24)}
    n = {m: sum(c["date"] > window[m] for c in past) for m in window}
    previous_year = sum(add_months(cutoff, -24) < c["date"] <= window[12] for c in past)
    exposure = max(years(published, cutoff), 0.5)
    after = [c for c in past if c["date"] > retraction]
    post_years = years(retraction, cutoff)
    pre = sum(c["date"] < retraction for c in past) if retraction <= cutoff else len(past)
    f = {"publication_age": years(published, cutoff), "years_since_retraction": post_years,
         "venue_oa": int(bool(paper["oa"])),
         "pre_total": pre, "pre_rate": pre / max(years(published, min(retraction, cutoff)), 0.5),
         "n_total": len(past), "n_6m": n[6], "n_12m": n[12], "n_24m": n[24], "rate": len(past) / exposure,
         "trend_12m": n[12] - previous_year,
         "months_since_last": min(240.0, years(max(c["date"] for c in past), cutoff) * 12) if past else 240.0,
         "post_total": len(after), "post_rate": len(after) / max(post_years, 0.5)}
    f.update({f"domain_{d}": int(paper["domain"] == d) for d in DOMAINS})

    edges = [(a, b) for a, b in paper["intra"] if a in ids and b in ids]
    recent = {i for i, c in ids.items() if c["date"] > window[24]}
    f["edges_per_citer"] = len(edges) / len(past) if past else 0.0
    f["recent_indegree"] = sum(b in recent for _, b in edges) / len(recent) if recent else 0.0
    f["recent_cited_within"] = len({b for _, b in edges if b in recent})
    f["recent_same_field"] = sum(ids[i]["field"] == paper["field"] for i in recent) / len(recent) if recent else 0.0
    f["recent_fields"] = len({ids[i]["field"] for i in recent if ids[i]["field"]})
    f["recent_venues"] = len({ids[i]["venue"] for i in recent if ids[i]["venue"]})
    f["recent_review_share"] = sum(ids[i]["type"] == "review" for i in recent) / len(recent) if recent else 0.0
    f["pagerank_recent_mass"] = _pagerank_recent_mass(list(ids), edges, recent)
    return f


LOG_COLUMNS = {"pre_total", "pre_rate", "n_total", "n_6m", "n_12m", "n_24m", "rate", "months_since_last",
               "post_total", "post_rate", "recent_cited_within", "recent_fields", "recent_venues"}


def matrix(frame, columns: list[str]):
    """Stateless transform (log1p of counts). Scaling is fitted inside each model on training rows only."""
    x = frame[columns].to_numpy(float).copy()
    for j, col in enumerate(columns):
        if col in LOG_COLUMNS:
            x[:, j] = [math.log1p(v) for v in x[:, j]]
    return x
