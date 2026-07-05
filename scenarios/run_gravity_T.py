import json
import subprocess
import sys
import time

sys.path.insert(0, "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner/scenarios")
from build_dijkstra_source_problem import _load_graph
from build_gravity_T_problem import build
from npt_utils import parse_npt_final_numeric

ROOT = "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner"
DOMAIN = f"{ROOT}/scenarios/gravity_T_domain.pddl"
BATCH_SIZE = 100

# ENHSP's search over N mutually-independent, freely-orderable compute-T actions
# scales roughly quadratically in N (measured: N=50 -> 2735 states evaluated,
# N=200 -> 39799, N=2295 in one problem OOM-killed the JVM even at -Xmx8g,
# RSS growing ~1.3GB every 16s with no sign of leveling off). Splitting into
# independent batches turns this into B * cost(N/B) instead of cost(N),
# which is dramatically cheaper for a cost(N) ~ N^2 curve.
import networkx as nx

all_nodes, edges_raw, _, G = _load_graph()
reachable = set(nx.shortest_path_length(G, source="st251623733_piazza_malpighi").keys())
all_edges = [(a, b) for (a, b) in edges_raw if a in reachable and b in reachable]

pois = json.loads(open(f"{ROOT}/scenarios/gravity_demo_pois.json").read())["pois"]
dist_paths = [f"{ROOT}/scenarios/dist_poi{p['index']}.json" for p in pois]
weights = [p["weight"] for p in pois]

T = {}
total_elapsed = 0.0
n_batches = (len(all_edges) + BATCH_SIZE - 1) // BATCH_SIZE
for i in range(n_batches):
    batch_edges = all_edges[i * BATCH_SIZE:(i + 1) * BATCH_SIZE]
    problem_path = f"{ROOT}/scenarios/gravity_T_batch.pddl"
    build(dist_paths, weights, problem_path, edges=batch_edges)

    t0 = time.time()
    proc = subprocess.run(
        ["java", "-jar", "tools/enhsp-20.jar", "-o", DOMAIN, "-f", problem_path,
         "-s", "gbfs", "-h", "blind", "-pe", "-pt"],
        cwd=ROOT, capture_output=True, text=True,
    )
    elapsed = time.time() - t0
    total_elapsed += elapsed
    proc.check_returncode()

    npt_path = f"{problem_path}_search_gbfs_h_blind_break_ties_arbitrary.npt"
    fluents = parse_npt_final_numeric(npt_path)
    for key, value in fluents.items():
        if key.startswith("T "):
            _, a, b = key.split(" ")
            T[f"{a}|{b}"] = value

    print(f"  batch {i+1}/{n_batches}: {len(batch_edges)} edges, {elapsed:.2f}s, "
          f"total T so far: {len(T)}")

maxT = max(T.values())
out = {"maxT": maxT, "wall_clock_seconds": round(total_elapsed, 2),
       "n_batches": n_batches, "batch_size": BATCH_SIZE, "T": T}
with open(f"{ROOT}/scenarios/gravity_T_results.json", "w") as f:
    json.dump(out, f)

print(f"TOTAL wall_clock={total_elapsed:.1f}s  n_edges={len(T)}  maxT={maxT}  "
      f"n_batches={n_batches}")
