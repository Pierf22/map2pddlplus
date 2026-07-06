import json
import sys

sys.path.insert(0, "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner/scenarios")
from build_dijkstra_source_problem import _load_graph

ROOT = "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner"
ALPHA = 1.5
GAMMA = 0.5
DIST_SCALE = 400  # metres -- "5-minute walk" characteristic distance, see run_scenario1.py
SENTINEL = 999999  # "unreachable from this POI" -> contributes ~0, never wins toward


def build(dist_paths: list[str], weights: list[float], out_path: str,
          edges: list[tuple] | None = None) -> dict:
    assert len(dist_paths) == 3 and len(weights) == 3, "this generator is fixed at K=3"

    if edges is None:
        all_nodes, edges_raw, _, G = _load_graph()
        import networkx as nx
        reachable = set(nx.shortest_path_length(G, source="st251623733_piazza_malpighi").keys())
        edges = [(a, b) for (a, b) in edges_raw if a in reachable and b in reachable]
        node_names = [n for n in all_nodes if n in reachable]
    else:
        node_names = sorted({n for e in edges for n in e})

    dists = []
    for p in dist_paths:
        d = json.loads(open(p).read())["distances"]
        dists.append(d)

    out = []
    out.append("; Bologna centro storico -- Gravity Model stage 2: T(e)\n")
    out.append("(define (problem bologna-gravity-T)\n")
    out.append("  (:domain gravity-T)\n")
    out.append("  (:objects\n    " + " ".join(node_names) + " - node\n  )\n")
    out.append("  (:init\n")
    for a, b in edges:
        out.append(f"    (adjacent {a} {b})\n")
    out.append("\n")
    for pi in range(3):
        for n in node_names:
            v = dists[pi].get(n, SENTINEL)
            out.append(f"    (= (dist-poi{pi+1} {n}) {v})\n")
        out.append("\n")
    out.append(f"    (= (weight-poi1) {weights[0]})\n")
    out.append(f"    (= (weight-poi2) {weights[1]})\n")
    out.append(f"    (= (weight-poi3) {weights[2]})\n")
    out.append(f"    (= (alpha) {ALPHA})\n")
    out.append(f"    (= (gamma) {GAMMA})\n")
    out.append(f"    (= (dist-scale) {DIST_SCALE})\n")
    for a, b in edges:
        for pi in range(3):
            d = dists[pi]
            da = d.get(a, SENTINEL)
            db = d.get(b, SENTINEL)
            toward = 1 if db < da else 0
            out.append(f"    (= (toward-poi{pi+1} {a} {b}) {toward})\n")
        out.append(f"    (= (T {a} {b}) 0)\n")
    out.append("    (= (clock) 0)\n")
    out.append("  )\n")
    out.append("  (:goal (and\n")
    for a, b in edges:
        out.append(f"    (T-done {a} {b})\n")
    out.append("  ))\n")
    out.append(")\n")

    with open(out_path, "w") as f:
        f.writelines(out)

    return {"n_nodes": len(node_names), "n_edges": len(edges)}


if __name__ == "__main__":
    pois = json.loads(open(f"{ROOT}/scenarios/gravity_demo_pois.json").read())["pois"]
    dist_paths = [f"{ROOT}/scenarios/dist_poi{p['index']}.json" for p in pois]
    weights = [p["weight"] for p in pois]
    stats = build(dist_paths, weights, f"{ROOT}/scenarios/gravity_T_problem.pddl")
    print(stats)
