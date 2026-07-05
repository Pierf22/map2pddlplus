import json
import subprocess
import sys
import time

sys.path.insert(0, "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner/scenarios")
from build_gravity_bpr_problem import build
from npt_utils import parse_npt_final_numeric

ROOT = "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner"
DOMAIN = f"{ROOT}/scenarios/gravity_bpr_domain.pddl"
BATCH_SIZE = 20  # gravity-bpr has more per-edge schemas than gravity-T (7 vs 2:
# compute-volume, compute-ratio, cap-ratio-{needed,not-needed}, compute-bpr-time,
# compute-speed, track-speed), so it hits the same N^2-ish scaling much sooner --
# N=40 already produced 6831 evaluated states vs gravity-T's 2735 at N=50.
# batch_size=100 here made a single batch take minutes; 20 keeps every batch
# under a second.

T_path = f"{ROOT}/scenarios/gravity_T_results.json"
edge_facts_path = f"{ROOT}/scenarios/edge_static_facts.json"
all_edge_facts = json.loads(open(edge_facts_path).read())["edges"]
all_edges = [(e["u"], e["v"]) for e in all_edge_facts]

speed_kph = {}
total_elapsed = 0.0
n_batches = (len(all_edges) + BATCH_SIZE - 1) // BATCH_SIZE
for i in range(n_batches):
    batch_edges = all_edges[i * BATCH_SIZE:(i + 1) * BATCH_SIZE]
    problem_path = f"{ROOT}/scenarios/gravity_bpr_batch.pddl"
    build(T_path, edge_facts_path, problem_path, edges=batch_edges)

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
        if key.startswith("speed-kph "):
            _, a, b = key.split(" ")
            speed_kph[f"{a}|{b}"] = value

    print(f"  batch {i+1}/{n_batches}: {len(batch_edges)} edges, {elapsed:.2f}s, "
          f"total speed_kph so far: {len(speed_kph)}")

out = {"wall_clock_seconds": round(total_elapsed, 2), "n_batches": n_batches,
       "batch_size": BATCH_SIZE, "speed_kph": speed_kph}
with open(f"{ROOT}/scenarios/gravity_bpr_results.json", "w") as f:
    json.dump(out, f)

print(f"TOTAL wall_clock={total_elapsed:.1f}s  n_edges={len(speed_kph)}  n_batches={n_batches}")
