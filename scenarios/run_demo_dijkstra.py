import json
import subprocess
import sys
import time

sys.path.insert(0, "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner/scenarios")
from build_dijkstra_source_problem import build
from npt_utils import parse_npt_final_numeric

ROOT = "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner"
DOMAIN = f"{ROOT}/scenarios/dijkstra_domain.pddl"

pois = json.loads(open(f"{ROOT}/scenarios/gravity_demo_pois.json").read())["pois"]

for poi in pois:
    i = poi["index"]
    source = poi["node"]
    problem_path = f"{ROOT}/scenarios/dijkstra_problem_poi{i}.pddl"
    stats = build(source, reversed_graph=True, out_path=problem_path)
    print(f"POI {i} ({source}): {stats}")

    t0 = time.time()
    subprocess.run(
        ["java", "-jar", "tools/enhsp-20.jar", "-o", DOMAIN, "-f", problem_path,
         "-s", "WAStar", "-h", "hadd", "-pe", "-pt"],
        cwd=ROOT, check=True, capture_output=True, text=True,
    )
    elapsed = time.time() - t0

    npt_path = f"{problem_path}_search_WAStar_h_hadd_break_ties_arbitrary.npt"
    fluents = parse_npt_final_numeric(npt_path)
    distances = {
        key.split(" ", 1)[1]: value
        for key, value in fluents.items()
        if key.startswith("dist ")
    }

    out_path = f"{ROOT}/scenarios/dist_poi{i}.json"
    with open(out_path, "w") as f:
        json.dump({"source": source, "wall_clock_seconds": round(elapsed, 2),
                    "distances": distances}, f)
    print(f"  wall_clock={elapsed:.1f}s  n_reachable={len(distances)}  "
          f"dist[source]={distances.get(source)}")
