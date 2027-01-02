"""Pure, tested bibliometric functions. Definitions are documented in docs/METHODOLOGY.md."""
from __future__ import annotations

import datetime as dt
import re
from collections import Counter, deque

import numpy as np

from .common import SEED, normalize_title

HORIZONS = {"6m": 182, "1y": 365, "2y": 730, "5y": 1826, "10y": 3652}
NOTICE_TITLE = re.compile(r"^\s*(retraction|retraction note|retraction notice|notice of retraction|"
                          r"expression of concern|erratum|correction|corrigendum)\b\s*([:\-–—]|to\b|of\b|for\b|$)", re.I)


def date_of(value: str | None) -> dt.date | None:
    try:
        return dt.date.fromisoformat(value) if value else None
    except ValueError:
        return None


def relation(citing: str | None, event: str | None) -> str:
    """pre | post | ambiguous | undated, relative to the retraction notice date.

    Same-day records are ambiguous. A 1 January date may only mean "year known",
    so in the event's own year it is also ambiguous.
    """
    c, e = date_of(citing), date_of(event)
    if not c or not e:
        return "undated"
    if c == e or (c.month == 1 and c.day == 1 and c.year == e.year):
        return "ambiguous"
    return "post" if c > e else "pre"


def flag_citers(seed_id: str, notice_dois: set[str], citers: list[dict], observed: str) -> list[dict]:
    """Mark notices, self records, duplicate versions and future-dated records (kept, not counted)."""
    out, seen = [], {}
    for c in sorted(citers, key=lambda c: (c.get("type") == "preprint", c.get("date") or "9999", c["id"])):
        flag = None
        if c["id"] == seed_id:
            flag = "self"
        elif (c.get("doi") in notice_dois) or c.get("type") in ("retraction", "erratum") \
                or NOTICE_TITLE.match(c.get("title") or ""):
            flag = "notice"
        elif c.get("date") and c["date"] > observed:
            flag = "future_dated"
        else:
            key = normalize_title(c.get("title"))
            if len(key) > 30:
                if key in seen:
                    flag = "duplicate_version"
                seen.setdefault(key, c["id"])
        out.append({**c, "flag": flag})
    return sorted(out, key=lambda c: (c.get("date") or "9999", c["id"]))


def post_share(pre: int, post: int) -> float | None:
    return post / (pre + post) if pre + post else None


def metrics(published: str | None, event: str | None, citers: list[dict], observed: str) -> dict:
    counted = [c for c in citers if not c.get("flag")]
    rel = [(relation(c.get("date"), event), c) for c in counted]
    n = Counter(r for r, _ in rel)
    e, obs, pub = date_of(event), date_of(observed), date_of(published)
    exposure = (obs - e).days / 365.25 if e and obs else None
    pre_years = (e - pub).days / 365.25 if e and pub else None
    post_dates = sorted(date_of(c["date"]) for r, c in rel if r == "post")
    windows = {}
    for name, days in HORIZONS.items():
        if e and obs and e + dt.timedelta(days=days) <= obs:
            windows[name] = sum(1 for d in post_dates if (d - e).days <= days)
        else:
            windows[name] = None  # follow-up too short: not observable, not zero
    last_full = obs.year - 1 if obs else None
    return {
        "counted": len(counted), "pre": n["pre"], "post": n["post"], "ambiguous": n["ambiguous"],
        "undated": n["undated"], "excluded": dict(Counter(c["flag"] for c in citers if c.get("flag"))),
        "post_share": post_share(n["pre"], n["post"]),
        "exposure_years": exposure,
        "post_rate": n["post"] / exposure if exposure and exposure > 0 else None,
        "pre_rate": n["pre"] / pre_years if pre_years and pre_years >= 0.25 else None,
        "days_to_first_post": (post_dates[0] - e).days if post_dates else None,
        "recent_rate": sum(1 for d in post_dates if last_full - 1 <= d.year <= last_full) / 2
        if e and last_full and e.year < last_full - 1 else None,
        "windows": windows,
    }


def yearly(citers: list[dict], event: str | None) -> dict:
    out: dict[str, dict] = {}
    for c in citers:
        if c.get("flag") or not c.get("date"):
            continue
        row = out.setdefault(c["date"][:4], {"pre": 0, "post": 0, "ambiguous": 0, "undated": 0})
        row[relation(c["date"], event)] += 1
    return dict(sorted(out.items()))


def reachable(seed: str, edges: list[list[str]], max_depth: int) -> dict[str, int]:
    """Shortest citation distance downstream of seed. Edge [a, b] means a cites b."""
    cited_by: dict[str, list[str]] = {}
    for a, b in edges:
        cited_by.setdefault(b, []).append(a)
    depth = {seed: 0}
    queue = deque([seed])
    while queue:
        node = queue.popleft()
        if depth[node] >= max_depth:
            continue
        for child in cited_by.get(node, []):
            if child not in depth:
                depth[child] = depth[node] + 1
                queue.append(child)
    del depth[seed]
    return depth


def kaplan_meier(durations: list[float], observed: list[bool]) -> list[dict]:
    """Survival S(t) = probability that the event has not yet happened; censoring respected."""
    pairs = sorted(zip(durations, observed))
    at_risk, surv, out, i = len(pairs), 1.0, [], 0
    while i < len(pairs):
        t = pairs[i][0]
        events = removed = 0
        while i < len(pairs) and pairs[i][0] == t:
            events += pairs[i][1]
            removed += 1
            i += 1
        if events:
            surv *= 1 - events / at_risk
            out.append({"t": t, "survival": surv, "at_risk": at_risk})
        at_risk -= removed
    return out


def bootstrap_ci(values: list[float], stat=np.median, n: int = 2000, seed: int = SEED) -> list[float] | None:
    if len(values) < 5:
        return None
    rng = np.random.default_rng(seed)
    arr = np.asarray(values, dtype=float)
    boots = [stat(arr[rng.integers(0, len(arr), len(arr))]) for _ in range(n)]
    return [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]
