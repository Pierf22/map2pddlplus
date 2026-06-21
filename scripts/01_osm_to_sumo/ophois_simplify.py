"""
ophois_simplify.py
==================
Python port of the ophois graph simplification algorithm.
https://github.com/ethicnology/ophois

Adapted for NetworkX MultiDiGraph (OSMnx output).
Nodes must have 'x' (longitude) and 'y' (latitude) attributes.

Four steps (same order as ophois):
  1. bfs_largest_component     — keep largest weakly connected component
  2. remove_degree_two_nodes   — remove pass-through nodes (exactly 2 undirected neighbors)
  3. remove_under_delta_nodes  — remove nodes where ALL neighbors are within delta m
  4. remove_under_delta_links  — merge bidirectional edges shorter than delta m

Nodes with has_traffic_signal=True or has_stop=True are never removed.
"""

from __future__ import annotations
import math
import random
from typing import Union

import networkx as nx

NodeId = Union[int, str]


# ─────────────────────────────────────────────────────────────────────────────
# GEO HELPERS  (same constants as ophois/src/geo.rs)
# ─────────────────────────────────────────────────────────────────────────────

def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in metres. Uses IUGG mean radius like ophois."""
    R = 6_371_008.7714
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2
         + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2))
         * math.sin(dlon / 2) ** 2)
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def _pos(G: nx.MultiDiGraph, n: NodeId) -> tuple[float, float]:
    """Return (lat, lon) = (y, x) of node n."""
    d = G.nodes[n]
    return d.get("y", 0.0), d.get("x", 0.0)


def _dist(G: nx.MultiDiGraph, u: NodeId, v: NodeId) -> float:
    lu, lou = _pos(G, u)
    lv, lov = _pos(G, v)
    return haversine_m(lu, lou, lv, lov)


# ─────────────────────────────────────────────────────────────────────────────
# GRAPH HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def _neighbors(G: nx.MultiDiGraph, n: NodeId) -> set:
    """Undirected view: predecessors ∪ successors, self excluded."""
    return (set(G.predecessors(n)) | set(G.successors(n))) - {n}


def _is_protected(G: nx.MultiDiGraph, n: NodeId) -> bool:
    """Traffic signals and stop signs are never removed."""
    d = G.nodes[n]
    return bool(d.get("has_traffic_signal")) or bool(d.get("has_stop"))


def _merge_attrs(edata_list: list[dict]) -> dict:
    """
    Merge a list of edge attribute dicts.
    Lengths are summed; speeds are averaged; other attrs use the first non-None value.
    """
    result: dict = {}
    lengths = [e["length"] for e in edata_list if e.get("length") is not None]
    if lengths:
        result["length"] = sum(lengths)
    speeds = [e["speed_kph"] for e in edata_list if e.get("speed_kph") is not None]
    if speeds:
        result["speed_kph"] = sum(speeds) / len(speeds)
    for key in ("name", "highway", "oneway", "maxspeed", "lanes"):
        for e in edata_list:
            if e.get(key) is not None:
                result[key] = e[key]
                break
    return result


def _copy_attrs(edata_list: list[dict]) -> dict:
    """Copy edge attrs as-is (no merging) — for reconnection after link merge."""
    if not edata_list:
        return {}
    best = max(edata_list, key=lambda e: e.get("length", 0))
    return {k: v for k, v in best.items()}


# ─────────────────────────────────────────────────────────────────────────────
# STEP 1 — bfs_largest_component
# ─────────────────────────────────────────────────────────────────────────────

def bfs_largest_component(G: nx.MultiDiGraph) -> nx.MultiDiGraph:
    """Keep only the largest weakly connected component (port of ophois step 1)."""
    if G.number_of_nodes() == 0:
        return G
    largest = max(nx.weakly_connected_components(G), key=len)
    return G.subgraph(largest).copy()


# ─────────────────────────────────────────────────────────────────────────────
# STEP 2 — remove_degree_two_nodes
# ─────────────────────────────────────────────────────────────────────────────

def remove_degree_two_nodes(G: nx.MultiDiGraph) -> nx.MultiDiGraph:
    """
    Remove nodes with exactly 2 undirected neighbors (pass-through nodes).
    Directed paths through the removed node are reconnected directly.
    Protected nodes (traffic signals, stops) are skipped.

    Port of ophois remove_degree_two_nodes / replace_node_by_links.
    """
    G = G.copy()
    # Collect upfront like ophois (not iterative — one pass)
    candidates = [
        n for n in list(G.nodes())
        if len(_neighbors(G, n)) == 2 and not _is_protected(G, n)
    ]
    for n in candidates:
        if n not in G:
            continue
        nbrs = _neighbors(G, n)
        if len(nbrs) != 2:
            continue

        preds = [p for p in G.predecessors(n) if p != n]
        succs = [s for s in G.successors(n) if s != n]

        new_edges: list[tuple] = []
        for p in preds:
            for s in succs:
                if p == s:
                    continue
                in_data  = list(G[p][n].values())
                out_data = list(G[n][s].values())
                attrs = _merge_attrs(in_data + out_data)
                # Length = sum of the two joined segments
                attrs["length"] = (
                    sum(e.get("length", 0) for e in in_data)
                    + sum(e.get("length", 0) for e in out_data)
                )
                new_edges.append((p, s, attrs))

        G.remove_node(n)
        for p, s, attrs in new_edges:
            if p in G and s in G and not G.has_edge(p, s):
                G.add_edge(p, s, **attrs)

    return G


# ─────────────────────────────────────────────────────────────────────────────
# STEP 3 — remove_under_delta_nodes
# ─────────────────────────────────────────────────────────────────────────────

def remove_under_delta_nodes(G: nx.MultiDiGraph, delta: float) -> nx.MultiDiGraph:
    """
    Remove nodes whose ALL undirected neighbors are within `delta` meters.
    Directed paths through the removed node are reconnected.
    Shuffles node order (like ophois).

    Port of ophois remove_under_delta_nodes / replace_node_by_links.
    """
    G = G.copy()
    nodes = list(G.nodes())
    random.shuffle(nodes)

    for n in nodes:
        if n not in G or _is_protected(G, n):
            continue
        nbrs = _neighbors(G, n)
        if not nbrs:
            continue
        if not all(_dist(G, n, nb) < delta for nb in nbrs):
            continue

        in_data  = {p: list(G[p][n].values()) for p in list(G.predecessors(n)) if p != n}
        out_data = {s: list(G[n][s].values()) for s in list(G.successors(n)) if s != n}

        G.remove_node(n)

        for p, p_edata in in_data.items():
            for s, s_edata in out_data.items():
                if p == s or p not in G or s not in G:
                    continue
                if G.has_edge(p, s):
                    continue
                attrs = _merge_attrs(p_edata + s_edata)
                attrs["length"] = (
                    sum(e.get("length", 0) for e in p_edata)
                    + sum(e.get("length", 0) for e in s_edata)
                )
                G.add_edge(p, s, **attrs)

    return G


# ─────────────────────────────────────────────────────────────────────────────
# STEP 4 — remove_under_delta_links
# ─────────────────────────────────────────────────────────────────────────────

def remove_under_delta_links(G: nx.MultiDiGraph, delta: float) -> nx.MultiDiGraph:
    """
    Replace bidirectional edges shorter than `delta` meters with a midpoint node.
    Loops until no such edges remain (like ophois).

    Port of ophois remove_under_delta_links / replace_link_by_node.
    """
    G = G.copy()

    is_below_delta = True
    while is_below_delta:
        edges = list(G.edges())
        random.shuffle(edges)

        for u, v in edges:
            if u not in G or v not in G:
                continue
            # Like ophois: only process if both directions exist
            if not G.has_edge(u, v) or not G.has_edge(v, u):
                continue
            if _is_protected(G, u) or _is_protected(G, v):
                continue
            if _dist(G, u, v) >= delta:
                continue

            # Build midpoint node ID (deterministic, like ophois)
            ids = sorted([str(u), str(v)])
            m_id: NodeId = f"{ids[0]}-{ids[1]}"
            while m_id in G:
                m_id = str(m_id) + "_"

            yu, xu = _pos(G, u)
            yv, xv = _pos(G, v)
            ym, xm = (yu + yv) / 2.0, (xu + xv) / 2.0

            # Collect neighbors of u and v (excluding each other)
            u_preds = {a: list(G[a][u].values()) for a in list(G.predecessors(u)) if a not in (u, v)}
            u_succs = {b: list(G[u][b].values()) for b in list(G.successors(u))   if b not in (u, v)}
            v_preds = {a: list(G[a][v].values()) for a in list(G.predecessors(v)) if a not in (u, v)}
            v_succs = {b: list(G[v][b].values()) for b in list(G.successors(v))   if b not in (u, v)}

            G.remove_node(u)
            G.remove_node(v)

            G.add_node(m_id,
                       y=ym, x=xm,
                       osmid=m_id,
                       has_traffic_signal=False,
                       has_stop=False,
                       tipo_nodo="via",
                       street_count=0)

            # Reconnect all former neighbors to midpoint (deduplicated)
            added_in:  set = set()
            added_out: set = set()

            for src, edata_list in {**u_preds, **v_preds}.items():
                if src in G and (src, m_id) not in added_in:
                    added_in.add((src, m_id))
                    G.add_edge(src, m_id, **_copy_attrs(edata_list))

            for dst, edata_list in {**u_succs, **v_succs}.items():
                if dst in G and (m_id, dst) not in added_out:
                    added_out.add((m_id, dst))
                    G.add_edge(m_id, dst, **_copy_attrs(edata_list))

        # Termination check: any bidirectional edge still below delta?
        is_below_delta = any(
            G.has_edge(v, u) and _dist(G, u, v) < delta
            for u, v in list(G.edges())
            if u in G and v in G
        )

    return G


# ─────────────────────────────────────────────────────────────────────────────
# PUBLIC ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────

def ophois_simplify(G: nx.MultiDiGraph, delta: float) -> nx.MultiDiGraph:
    """
    Full ophois simplification pipeline on a NetworkX MultiDiGraph.

    Steps (identical order to ophois):
      1. bfs_largest_component
      2. remove_degree_two_nodes
      3. remove_under_delta_nodes(delta)
      4. remove_under_delta_links(delta)

    Args:
        G:     OSMnx MultiDiGraph — nodes need 'x' (lon) and 'y' (lat) attributes.
        delta: distance threshold in metres.

    Returns:
        Simplified MultiDiGraph (copy, original is unchanged).
    """
    print(f"  [ophois] prima:                  {G.number_of_nodes():>5} nodi, {G.number_of_edges():>5} archi")

    G = bfs_largest_component(G)
    print(f"  [ophois] largest_component:      {G.number_of_nodes():>5} nodi")

    G = remove_degree_two_nodes(G)
    print(f"  [ophois] degree_two_nodes:       {G.number_of_nodes():>5} nodi")

    G = remove_under_delta_nodes(G, delta)
    print(f"  [ophois] under_delta_nodes:      {G.number_of_nodes():>5} nodi")

    G = remove_under_delta_links(G, delta)
    print(f"  [ophois] under_delta_links:      {G.number_of_nodes():>5} nodi, {G.number_of_edges():>5} archi")

    return G
