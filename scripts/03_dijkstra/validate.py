#!/usr/bin/env python3
"""
validate.py — Step 5 del piano "Dijkstra via PDDL"
======================================================
Confronta le distanze calcolate da ENHSP (data/dijkstra_test/results.csv)
con le distanze di riferimento calcolate da networkx (Dijkstra nativo,
nx.shortest_path_length, weight="length") sullo stesso sottografo.

Output:
  data/dijkstra_test/validation.csv   confronto riga per riga
  Stampa un riepilogo di correttezza (percentuale di match) e misura anche
  il tempo di calcolo networkx per la stessa batteria di query, per il
  confronto di performance dello Step 6.

Uso:
    python scripts/03_dijkstra/validate.py
"""
import csv, json, time
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
DATA_DIR = ROOT / "data" / "dijkstra_test"
GRAPHML = DATA_DIR / "subgraph.graphml"
NODES_JSON = DATA_DIR / "nodes.json"
POIS_JSON = DATA_DIR / "pois.json"
RESULTS_CSV = DATA_DIR / "results.csv"
VALIDATION_CSV = DATA_DIR / "validation.csv"
NX_TIMING_JSON = DATA_DIR / "networkx_timing.json"

TOLERANCE_M = 0.5   # tolleranza di arrotondamento tra ENHSP (2 decimali) e networkx


def main() -> None:
    import osmnx as ox
    import networkx as nx

    print("=" * 60)
    print("  Step 5 — Validazione ENHSP vs networkx")
    print("=" * 60)

    print("\n[1/4] Carico grafo e mapping …")
    G = ox.load_graphml(GRAPHML)
    nodes = json.loads(NODES_JSON.read_text())
    pois = json.loads(POIS_JSON.read_text())
    pddl_to_osmid = {n["pddl_id"]: n["osmid"] for n in nodes}
    poi_idx_to_osmid = {str(p["poi_idx"]): p["snap_osmid"] for p in pois}

    print("\n[2/4] Calcolo distanze di riferimento con networkx (per POI, singolo Dijkstra "
          "a tutti i nodi, come nel Gravity Model di run_scenario1.py) …")
    nx_dist_by_poi: dict[str, dict] = {}
    nx_timing = {}
    for poi_idx, source_osmid in poi_idx_to_osmid.items():
        t0 = time.time()
        dist = dict(nx.shortest_path_length(G, source=source_osmid, weight="length"))
        elapsed = time.time() - t0
        nx_dist_by_poi[poi_idx] = dist
        nx_timing[poi_idx] = elapsed
        print(f"  poi{poi_idx}: 1 Dijkstra networkx -> {len(dist)} nodi raggiunti  "
              f"({elapsed*1000:.3f} ms)")
    NX_TIMING_JSON.write_text(json.dumps(nx_timing, indent=2))

    print("\n[3/4] Confronto riga per riga con results.csv …")
    with RESULTS_CSV.open() as f:
        results = list(csv.DictReader(f))

    rows_out = []
    n_match, n_mismatch, n_both_unreachable, n_error = 0, 0, 0, 0
    for r in results:
        poi_id = r["poi_id"]
        target_pddl = r["target_node"]
        target_osmid = pddl_to_osmid.get(target_pddl)
        status = r["status"]
        dist_pddl = float(r["distance_pddl"]) if r["distance_pddl"] not in ("", None) else None

        dist_nx = nx_dist_by_poi.get(poi_id, {}).get(target_osmid)

        if dist_pddl is None and dist_nx is None:
            verdict = "MATCH (entrambi irraggiungibili)"
            n_both_unreachable += 1
        elif dist_pddl is not None and dist_nx is not None:
            if abs(dist_pddl - dist_nx) <= TOLERANCE_M:
                verdict = "MATCH"
                n_match += 1
            else:
                verdict = "MISMATCH"
                n_mismatch += 1
        else:
            verdict = f"MISMATCH (pddl={'unreachable' if dist_pddl is None else dist_pddl}, " \
                      f"nx={'unreachable' if dist_nx is None else dist_nx})"
            n_error += 1

        rows_out.append({
            "poi_id": poi_id,
            "target_node": target_pddl,
            "distance_pddl": dist_pddl if dist_pddl is not None else "",
            "distance_networkx": round(dist_nx, 2) if dist_nx is not None else "",
            "status_pddl": status,
            "verdict": verdict,
        })

    with VALIDATION_CSV.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["poi_id", "target_node", "distance_pddl",
                                                "distance_networkx", "status_pddl", "verdict"])
        writer.writeheader()
        writer.writerows(rows_out)

    total = len(rows_out)
    n_correct = n_match + n_both_unreachable
    pct = (n_correct / total * 100) if total else 0.0

    print(f"\n[4/4] Riepilogo validazione ({VALIDATION_CSV}):")
    print(f"  Totale confronti:              {total}")
    print(f"  Match (distanza uguale):       {n_match}")
    print(f"  Match (entrambi irraggiungibili): {n_both_unreachable}")
    print(f"  Mismatch / discrepanze:        {n_mismatch + n_error}")
    print(f"  Correttezza:                   {pct:.1f}%")

    if n_mismatch or n_error:
        print("\n  Discrepanze trovate:")
        for row in rows_out:
            if row["verdict"].startswith("MISMATCH"):
                print(f"    poi{row['poi_id']} -> {row['target_node']}: "
                      f"pddl={row['distance_pddl']} nx={row['distance_networkx']} "
                      f"({row['verdict']})")


if __name__ == "__main__":
    main()
