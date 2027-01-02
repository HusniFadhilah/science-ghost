"""Pure graph measures for module 06: downstream citation pathways of one paper."""
from __future__ import annotations

from collections import defaultdict

import networkx as nx


def time_respecting(levels: dict, edges: list, published: str) -> dict[str, dict]:
    """Nodes reachable from the root through citations that never run backwards in time.

    Returns id -> {level, date, field, parents (valid ids one level up), paths}. A level-1 node is valid when it is
    not dated before the root; a deeper node needs a valid parent dated no later than itself.
    """
    out: dict[str, dict] = {}
    up = defaultdict(set)
    for citing, cited in edges:
        up[citing].add(cited)
    for level in (1, 2, 3):
        for node, date, field, _type in levels.get(str(level), []):
            if not date or node in out:
                continue
            if level == 1:
                if date >= published:
                    out[node] = {"level": 1, "date": date, "field": field, "parents": [], "paths": 1}
                continue
            parents = [p for p in up[node] if p in out and out[p]["level"] == level - 1 and out[p]["date"] <= date]
            if parents:
                out[node] = {"level": level, "date": date, "field": field, "parents": sorted(parents),
                             "paths": sum(out[p]["paths"] for p in parents)}
    return out


def measures(levels: dict, edges: list, published: str, event: str, field: str | None, stopped_after: int) -> dict:
    raw = {k: len(v) for k, v in levels.items()}
    nodes = time_respecting(levels, edges, published)
    by = {h: [n for n in nodes.values() if n["level"] == h] for h in (1, 2, 3)}
    m = {"n1": len(by[1]), "n2": len(by[2]), "n3": len(by[3]) if stopped_after == 3 else None}
    total_raw = sum(raw.values())
    kept = sum(len(v) for v in by.values())
    m["share_time_respecting"] = kept / total_raw if total_raw else None
    m["expansion_2_over_1"] = m["n2"] / m["n1"] if m["n1"] else None
    m["expansion_3_over_2"] = m["n3"] / m["n2"] if m["n3"] is not None and m["n2"] else None
    m["path_multiplicity_2"] = sum(len(n["parents"]) for n in by[2]) / len(by[2]) if by[2] else None
    for h in (1, 2, 3):
        known = [n for n in by[h] if n["field"]]
        m[f"cross_field_share_{h}"] = (sum(n["field"] != field for n in known) / len(known)
                                       if known and field and not (h == 3 and stopped_after < 3) else None)
    # second-hop nodes dated after the event, and how many came through a direct citer that also post-dates it
    post2 = [n for n in by[2] if n["date"] > event]
    m["n2_post_event"] = len(post2)
    m["share_post2_via_post_citer"] = (sum(any(nodes[p]["date"] > event for p in n["parents"]) for n in post2) / len(post2)
                                       if post2 else None)
    m["share_direct_post_event"] = sum(n["date"] > event for n in by[1]) / len(by[1]) if by[1] else None
    # concentration: share of second-hop nodes reachable through the single largest direct citer
    children = defaultdict(int)
    for n in by[2]:
        for p in n["parents"]:
            children[p] += 1
    m["largest_gateway_share"] = max(children.values()) / len(by[2]) if by[2] else None
    g = nx.Graph()
    two = {i for i, n in nodes.items() if n["level"] <= 2}
    g.add_nodes_from(sorted(two))
    g.add_edges_from(sorted((i, p) for i in two for p in nodes[i]["parents"]))
    m["components_without_root"] = nx.number_connected_components(g) if two else 0
    if g.number_of_edges():
        parts = nx.community.louvain_communities(g, seed=1)
        m["communities"] = sum(len(c) > 2 for c in parts)
        m["modularity"] = nx.community.modularity(g, parts)
    else:
        m["communities"], m["modularity"] = 0, None
    return m


def field_mixing(nodes: dict, rng, draws: int = 200) -> dict | None:
    """Share of second-hop citation links that cross fields, against shuffled second-hop field labels."""
    links = [(n, p) for n, d in nodes.items() if d["level"] == 2 and d["field"] for p in d["parents"] if nodes[p]["field"]]
    if len(links) < 20:
        return None
    second = sorted({n for n, _ in links})
    labels = [nodes[n]["field"] for n in second]
    position = {n: i for i, n in enumerate(second)}
    child = [position[n] for n, _ in links]
    parent = [nodes[p]["field"] for _, p in links]
    observed = sum(labels[c] != p for c, p in zip(child, parent)) / len(links)
    null = []
    for _ in range(draws):
        order = rng.permutation(len(labels))
        null.append(sum(labels[order[c]] != p for c, p in zip(child, parent)) / len(links))
    return {"observed": observed, "null_mean": float(sum(null) / draws), "links": len(links)}
