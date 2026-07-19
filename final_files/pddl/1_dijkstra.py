import json
import os
import subprocess
import sys
import time
from collections import deque

HERE = os.path.dirname(os.path.abspath(__file__))
DEMO_ROOT = os.path.dirname(HERE)
REPO_ROOT = os.path.dirname(DEMO_ROOT)
DATA = os.path.join(DEMO_ROOT, "data")
DOMAIN = os.path.join(DEMO_ROOT, "domains", "dijkstra_domain.pddl")
ENHSP_JAR = os.path.join(REPO_ROOT, "tools", "enhsp-20.jar")
OUT = os.path.join(DEMO_ROOT, "output", "pddl")
os.makedirs(OUT, exist_ok=True)

sys.path.insert(0, DEMO_ROOT)
from npt_utils import parse_npt_final_numeric, raw_final_numeric_line

INF = "10000000"

edges = json.loads(open(os.path.join(DATA, "edge_static_facts.json")).read())["edges"]
pois = json.loads(open(os.path.join(DATA, "gravity_demo_pois.json")).read())["pois"]

rev_adj = {}
for e in edges:
    rev_adj.setdefault(e["v"], []).append((e["u"], e["length"]))


def reachable_from(source):
    seen = {source}
    q = deque([source])
    while q:
        n = q.popleft()
        for neighbor, _ in rev_adj.get(n, []):
            if neighbor not in seen:
                seen.add(neighbor)
                q.append(neighbor)
    return seen


total = 0.0
for poi in pois:
    source = poi["node"]
    reach = reachable_from(source)

    kept_edges = []
    for e in edges:
        a, b = e["v"], e["u"]
        if a in reach and b in reach:
            kept_edges.append((a, b, e["length"]))

    node_names = sorted(reach)
    problem_path = os.path.join(OUT, "dijkstra_problem.pddl")
    lines = []
    lines.append(f"; Dijkstra single-source da {source}\n")
    lines.append("(define (problem bologna-dijkstra-source)\n")
    lines.append("  (:domain dijkstra-shortest-path)\n")
    lines.append("  (:objects\n    " + " ".join(node_names) + " - node\n  )\n")
    lines.append("  (:init\n")
    for a, b, w in kept_edges:
        lines.append(f"    (adjacent {a} {b})\n")
    for a, b, w in kept_edges:
        lines.append(f"    (= (distance {a} {b}) {w})\n")
    lines.append(f"    (= (dist {source}) 0)\n")
    for n in node_names:
        if n != source:
            lines.append(f"    (= (dist {n}) {INF})\n")
    lines.append("    (= (global-timer) 0)\n")
    lines.append("  )\n")
    lines.append("  (:goal (forall (?n - node) (visited ?n)))\n")
    lines.append("  (:metric minimize (global-timer))\n")
    lines.append(")\n")
    with open(problem_path, "w") as f:
        f.writelines(lines)

    print(f"poi {poi['index']} ({source}): {len(node_names)} nodi, {len(kept_edges)} archi")

    t0 = time.time()
    proc = subprocess.run(
        ["java", "-jar", ENHSP_JAR, "-o", DOMAIN, "-f", problem_path,
         "-s", "gbfs", "-h", "blind", "-pe", "-pt"],
        cwd=DEMO_ROOT, capture_output=True, text=True,
    )
    elapsed = time.time() - t0
    total += elapsed
    proc.check_returncode()

    # la riga "Plan under Validation/Simulation" elenca un tick per ogni
    # metro di distanza (qui fino a ~13-14000): stessa informazione della
    # sezione "Found Plan" qui sotto ma non compressa, la saltiamo
    for line in proc.stdout.splitlines():
        if not line.startswith("Plan under Validation/Simulation"):
            print(line)

    npt_path = problem_path + "_search_gbfs_h_blind_break_ties_arbitrary.npt"
    print(raw_final_numeric_line(npt_path))

    fluents = parse_npt_final_numeric(npt_path)
    node_dist = {k.split(" ", 1)[1]: v for k, v in fluents.items() if k.startswith("dist ")}
    node_dist[source] = 0.0
    os.remove(npt_path)  # il trace su un grafo reale arriva a >1GB (una riga per ogni tick)

    json.dump(node_dist, open(os.path.join(OUT, f"dist_poi{poi['index']}.json"), "w"))
    print(f"poi {poi['index']}: {elapsed:.2f}s")

print(f"tempo totale: {total:.2f}s")
