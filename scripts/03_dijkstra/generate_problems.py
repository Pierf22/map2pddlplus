#!/usr/bin/env python3
"""
generate_problems.py — Step 3 del piano "Dijkstra via PDDL"
==============================================================
Per 1-2 POI reali (pddl/problems/bologna_poi.json) che ricadono vicino al
sottografo estratto allo Step 2, genera un problema PDDL classico per ogni
coppia (POI, nodo target) del sottografo, riusando il blocco
oggetti/adjacent/distance salvato in data/dijkstra_test/subgraph_facts.pddl
(nessuna rigenerazione dal grafo).

Output:
  data/dijkstra_test/problems/poi{poi_idx}_to_{target_node}.pddl
  data/dijkstra_test/pois.json   POI selezionati + nodo di snap

Uso:
    python scripts/03_dijkstra/generate_problems.py
"""
import json, math
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
DATA_DIR = ROOT / "data" / "dijkstra_test"
NODES_JSON = DATA_DIR / "nodes.json"
FACTS_PDDL = DATA_DIR / "subgraph_facts.pddl"
POI_JSON = ROOT / "pddl" / "problems" / "bologna_poi.json"
PROBLEMS_DIR = DATA_DIR / "problems"
POIS_OUT = DATA_DIR / "pois.json"

MARK_OBJECTS = "; === OBJECTS ==="
MARK_ADJACENT = "; === ADJACENT ==="
MARK_DISTANCES = "; === DISTANCES ==="

N_POIS = 2                 # quanti POI di test selezionare
MAX_SNAP_DIST_M = 400.0    # distanza massima POI -> nodo del sottografo


def haversine_m(lat1, lon1, lat2, lon2) -> float:
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2)
    return 6_371_000 * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def nearest_node_hav(nodes: list[dict], lat_target: float, lon_target: float):
    best, best_d = None, float("inf")
    for nd in nodes:
        d = haversine_m(lat_target, lon_target, nd["lat"], nd["lon"])
        if d < best_d:
            best, best_d = nd, d
    return best, best_d


def parse_facts_block(text: str, marker: str, next_marker: str | None) -> str:
    start = text.index(marker) + len(marker)
    end = text.index(next_marker) if next_marker else len(text)
    return text[start:end].strip()


def load_candidate_pois() -> list[dict]:
    poi_json = json.loads(POI_JSON.read_text())
    pois = []
    for cat_label, items in poi_json.items():
        for item in items:
            try:
                lat = float(item.get("lat", float("nan")))
                lon = float(item.get("lon", float("nan")))
            except (TypeError, ValueError):
                continue
            if not (math.isfinite(lat) and math.isfinite(lon)):
                continue
            name = item.get("name")
            name = str(name).strip() if name and str(name) != "nan" else "(senza nome)"
            pois.append({"name": name, "cat": item.get("cat", ""), "lat": lat, "lon": lon})
    return pois


def main() -> None:
    print("=" * 60)
    print("  Step 3 — Generatore di problemi POI -> nodo")
    print("=" * 60)

    nodes = json.loads(NODES_JSON.read_text())
    facts_text = FACTS_PDDL.read_text()
    objects_block = parse_facts_block(facts_text, MARK_OBJECTS, MARK_ADJACENT)
    adjacent_block = parse_facts_block(facts_text, MARK_ADJACENT, MARK_DISTANCES)
    distances_block = parse_facts_block(facts_text, MARK_DISTANCES, None)

    print(f"\n[1/3] Sottografo caricato: {len(nodes)} nodi")

    print(f"\n[2/3] Selezione {N_POIS} POI entro {MAX_SNAP_DIST_M:.0f}m dal sottografo …")
    candidates = load_candidate_pois()
    scored = []
    for poi in candidates:
        node, dist = nearest_node_hav(nodes, poi["lat"], poi["lon"])
        if dist <= MAX_SNAP_DIST_M:
            scored.append({**poi, "snap_node": node, "snap_dist_m": round(dist, 1)})
    scored.sort(key=lambda p: p["snap_dist_m"])
    selected = scored[:N_POIS]

    if not selected:
        raise RuntimeError(
            f"Nessun POI trovato entro {MAX_SNAP_DIST_M}m dal sottografo. "
            f"Amplia MAX_SNAP_DIST_M o estrai un sottografo diverso."
        )

    pois_out = []
    for i, poi in enumerate(selected):
        pois_out.append({
            "poi_idx": i,
            "name": poi["name"],
            "cat": poi["cat"],
            "lat": poi["lat"],
            "lon": poi["lon"],
            "snap_pddl_id": poi["snap_node"]["pddl_id"],
            "snap_osmid": poi["snap_node"]["osmid"],
            "snap_dist_m": poi["snap_dist_m"],
        })
        print(f"  poi{i}: {poi['name']} ({poi['cat']}) -> {poi['snap_node']['pddl_id']} "
              f"(a {poi['snap_dist_m']:.0f}m)")
    POIS_OUT.write_text(json.dumps(pois_out, indent=2))

    print(f"\n[3/3] Generazione problemi (poi x nodo target) …")
    PROBLEMS_DIR.mkdir(parents=True, exist_ok=True)
    for f in PROBLEMS_DIR.glob("*.pddl"):
        f.unlink()

    n_generated = 0
    for poi in pois_out:
        source_id = poi["snap_pddl_id"]
        for target in nodes:
            target_id = target["pddl_id"]
            problem_name = f"poi{poi['poi_idx']}-to-{target_id}"
            fname = f"poi{poi['poi_idx']}_to_{target_id}.pddl"
            text = f"""\
; Problema shortest-path — POI {poi['poi_idx']} ({poi['name']}) -> {target_id}
; Generato da scripts/03_dijkstra/generate_problems.py (Step 3)
(define (problem {problem_name})
  (:domain dijkstra-shortest-path)

  (:objects
    {objects_block}
    c1 - car
  )

  (:init
    {adjacent_block}

    {distances_block}

    (at c1 {source_id})
    (= (total-cost) 0)
  )

  (:goal (at c1 {target_id}))

  (:metric minimize (total-cost))
)
"""
            (PROBLEMS_DIR / fname).write_text(text)
            n_generated += 1

    print(f"  Problemi generati: {n_generated}  (in {PROBLEMS_DIR})")


if __name__ == "__main__":
    main()
