#!/usr/bin/env python3
"""
extract_subgraph.py — Step 2 del piano "Dijkstra via PDDL"
============================================================
Scarica un sottografo PICCOLO (50-100 nodi) attorno a Piazza Maggiore
(Bologna) e genera un blocco PDDL riusabile (oggetti + adjacent + distance)
da inserire in ogni problema (POI -> nodo) generato allo Step 3.

Riusa la stessa logica di download/etichettatura di
scripts/generate_bologna_centro.py (node_label, filtro highway, largest
connected component).

Output:
  data/dijkstra_test/subgraph.graphml     grafo NetworkX/OSMnx completo
  data/dijkstra_test/nodes.json           [{osmid, pddl_id, lat, lon}, ...]
  data/dijkstra_test/subgraph_facts.pddl  blocco PDDL riusabile (oggetti/init)

Uso:
    python scripts/03_dijkstra/extract_subgraph.py
"""
import sys, json
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import osmnx as ox
import networkx as nx

from generate_bologna_centro import node_label

# ── CONFIG ────────────────────────────────────────────────────────────────────
CENTER_LATLON  = (44.4941, 11.3437)   # Piazza Maggiore
HIGHWAY_FILTER = '["highway"~"primary|secondary|tertiary|residential|living_street"]'
TARGET_MIN     = 50
TARGET_MAX     = 100
DIST_START     = 350   # metri, raggio iniziale per graph_from_point
DIST_STEP      = 50

OUT_DIR   = ROOT / "data" / "dijkstra_test"
GRAPHML   = OUT_DIR / "subgraph.graphml"
NODES_JSON = OUT_DIR / "nodes.json"
FACTS_PDDL = OUT_DIR / "subgraph_facts.pddl"

MARK_OBJECTS = "; === OBJECTS ==="
MARK_ADJACENT = "; === ADJACENT ==="
MARK_DISTANCES = "; === DISTANCES ==="


def download_subgraph() -> nx.MultiDiGraph:
    """Scarica un sottografo attorno a CENTER_LATLON, aumentando/riducendo il
    raggio finche' il numero di nodi (componente connessa piu' grande) non
    rientra in [TARGET_MIN, TARGET_MAX]."""
    ox.settings.requests_kwargs = {"verify": False}
    ox.settings.use_cache = True
    ox.settings.log_console = False

    dist = DIST_START
    best = None
    for attempt in range(12):
        print(f"  Tentativo {attempt+1}: dist={dist}m …", flush=True)
        G_raw = ox.graph_from_point(
            CENTER_LATLON, dist=dist, network_type="drive",
            custom_filter=HIGHWAY_FILTER, simplify=True, retain_all=False,
        )
        G_raw = ox.add_edge_speeds(G_raw, fallback=30)
        G = ox.project_graph(G_raw, to_crs="EPSG:4326")

        largest_cc = max(nx.weakly_connected_components(G), key=len)
        G = G.subgraph(largest_cc).copy()
        n = G.number_of_nodes()
        print(f"    Nodi (largest CC): {n}", flush=True)

        if TARGET_MIN <= n <= TARGET_MAX:
            return G

        best = G  # tieni comunque l'ultimo tentativo come fallback
        if n < TARGET_MIN:
            dist += DIST_STEP
        else:
            dist -= DIST_STEP
            if dist <= 0:
                break

    print(f"  ATTENZIONE: nessun raggio ha prodotto un grafo in "
          f"[{TARGET_MIN},{TARGET_MAX}] nodi. Uso l'ultimo tentativo "
          f"({best.number_of_nodes()} nodi).", flush=True)
    return best


def build_facts(G: nx.MultiDiGraph, id_map: dict) -> str:
    nodes = list(G.nodes())
    obj_line = " ".join(id_map[n] for n in nodes) + " - node"

    adjacent_lines = []
    for u, v in G.edges():
        if u in id_map and v in id_map:
            adjacent_lines.append(f"(adjacent {id_map[u]} {id_map[v]})")

    distance_lines = []
    seen = set()
    for u, v, edata in G.edges(data=True):
        if (u, v) in seen or u not in id_map or v not in id_map:
            continue
        seen.add((u, v))
        length = round(float(edata.get("length", 1.0)), 2)
        distance_lines.append(f"(= (distance {id_map[u]} {id_map[v]}) {length})")

    return (
        f"{MARK_OBJECTS}\n"
        f"{obj_line}\n\n"
        f"{MARK_ADJACENT}\n"
        + "\n".join(adjacent_lines) + "\n\n"
        f"{MARK_DISTANCES}\n"
        + "\n".join(distance_lines) + "\n"
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("  Step 2 — Estrazione sottografo di test (Piazza Maggiore)")
    print("=" * 60)
    print(f"\n[1/3] Download sottografo (target {TARGET_MIN}-{TARGET_MAX} nodi) …")
    G = download_subgraph()
    print(f"  Nodi: {G.number_of_nodes()}, Archi: {G.number_of_edges()}")

    print("\n[2/3] Etichettatura nodi (node_label) …")
    id_map = {n: node_label(G, n) for n in G.nodes()}

    nodes_out = [
        {
            "osmid": int(n),
            "pddl_id": id_map[n],
            "lat": float(G.nodes[n]["y"]),
            "lon": float(G.nodes[n]["x"]),
        }
        for n in G.nodes()
    ]
    NODES_JSON.write_text(json.dumps(nodes_out, indent=2))
    print(f"  Nodi salvati: {NODES_JSON}")

    ox.save_graphml(G, GRAPHML)
    print(f"  Grafo salvato: {GRAPHML}")

    print("\n[3/3] Generazione blocco PDDL riusabile …")
    facts = build_facts(G, id_map)
    FACTS_PDDL.write_text(facts)
    print(f"  Blocco PDDL salvato: {FACTS_PDDL}  ({FACTS_PDDL.stat().st_size} bytes)")

    n_adj = facts.count("(adjacent ")
    n_dist = facts.count("(= (distance ")
    print(f"\n  Riepilogo: {len(nodes_out)} nodi, {n_adj} adjacent, {n_dist} distance")


if __name__ == "__main__":
    main()
