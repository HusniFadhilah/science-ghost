"""Leakage-safe feature extraction: nothing dated after the cutoff is ever read."""
from __future__ import annotations

import datetime as dt

DOMAIN_CODES = ["BLS", "HSC", "PHY", "SOC", "B/T", "ENV", "HUM"]
TABULAR = ["last1", "last2", "last3", "cumulative", "pre_total", "pre_rate", "years_since_retraction",
           "publication_age", "trend"] + [f"domain_{c}" for c in DOMAIN_CODES]
GRAPH = ["internal_edges_per_citer", "recent_cited_within", "recent_internal_indegree",
         "recent_same_field_share", "recent_distinct_fields", "recent_distinct_venues"]


def paper_view(rec: dict, citers: list[dict]) -> dict:
    """Reduce a collected record to what the models may see."""
    retraction = next(e["date"] for e in rec["rw"]["events"] if e["type"] == "retraction")
    return {"published": rec["rw"]["published"], "retraction": retraction, "domain": rec["stratum"],
            "field": rec["seed"]["field"],
            "citers": [c for c in citers if not c.get("flag") and c.get("date")], "intra": rec["intra"]}


def features(view: dict, cutoff: int) -> dict:
    end = f"{cutoff}-12-31"
    past = [c for c in view["citers"] if c["date"] <= end]
    ids = {c["id"]: c for c in past}
    per_year = lambda y: sum(1 for c in past if c["date"][:4] == str(y))
    ry, py = int(view["retraction"][:4]), int(view["published"][:4])
    pre = sum(1 for c in past if c["date"] < view["retraction"])
    pre_years = max((dt.date.fromisoformat(view["retraction"]) - dt.date.fromisoformat(view["published"])).days / 365.25, 0.5)
    f = {"last1": per_year(cutoff), "last2": per_year(cutoff - 1), "last3": per_year(cutoff - 2),
         "cumulative": len(past), "pre_total": pre, "pre_rate": pre / pre_years,
         "years_since_retraction": cutoff - ry, "publication_age": cutoff - py}
    f["trend"] = f["last1"] - f["last2"]
    f.update({f"domain_{c}": int(view["domain"] == c) for c in DOMAIN_CODES})

    edges = [(a, b) for a, b in view["intra"] if a in ids and b in ids]
    recent = {i for i, c in ids.items() if int(c["date"][:4]) >= cutoff - 1}
    indegree = sum(1 for _, b in edges if b in recent)
    f["internal_edges_per_citer"] = len(edges) / len(past) if past else 0
    f["recent_cited_within"] = len({b for _, b in edges if b in recent})
    f["recent_internal_indegree"] = indegree / len(recent) if recent else 0
    f["recent_same_field_share"] = (sum(ids[i]["field"] == view["field"] for i in recent) / len(recent)) if recent else 0
    f["recent_distinct_fields"] = len({ids[i]["field"] for i in recent if ids[i]["field"]})
    f["recent_distinct_venues"] = len({ids[i]["venue"] for i in recent if ids[i]["venue"]})
    return f


def target(view: dict, cutoff: int) -> int:
    return sum(1 for c in view["citers"] if c["date"][:4] == str(cutoff + 1))


def next_citation(view: dict, cutoff: int, censor: str) -> tuple[int, bool]:
    """Days from the cutoff to the next citation, censored at `censor`."""
    start = dt.date(cutoff, 12, 31)
    later = sorted(c["date"] for c in view["citers"] if f"{cutoff}-12-31" < c["date"] <= censor)
    if later:
        return (dt.date.fromisoformat(later[0]) - start).days, True
    return (dt.date.fromisoformat(censor) - start).days, False
