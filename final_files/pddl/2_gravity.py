import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DEMO_ROOT = os.path.dirname(HERE)
REPO_ROOT = os.path.dirname(DEMO_ROOT)
DATA = os.path.join(DEMO_ROOT, "data")
DOMAIN = os.path.join(DEMO_ROOT, "domains", "gravity_T_domain.pddl")
ENHSP_JAR = os.path.join(REPO_ROOT, "tools", "enhsp-20.jar")
OUT = os.path.join(DEMO_ROOT, "output", "pddl")
os.makedirs(OUT, exist_ok=True)

sys.path.insert(0, DEMO_ROOT)
from npt_utils import parse_npt_final_numeric, raw_final_numeric_line

ALPHA = 1.5
GAMMA = 0.5
DIST_SCALE = 400
SENTINEL = 999999
BATCH_SIZE = 100

edges = json.loads(open(os.path.join(DATA, "edge_static_facts.json")).read())["edges"]
pois = json.loads(open(os.path.join(DATA, "gravity_demo_pois.json")).read())["pois"]
dists = [json.loads(open(os.path.join(OUT, f"dist_poi{p['index']}.json")).read()) for p in pois]
weights = [p["weight"] for p in pois]

all_edges = [(e["u"], e["v"]) for e in edges]


def build_problem(batch_edges, out_path):
    node_names = sorted({n for e in batch_edges for n in e})
    lines = []
    lines.append("(define (problem gravity-T-batch)\n")
    lines.append("  (:domain gravity-T)\n")
    lines.append("  (:objects\n    " + " ".join(node_names) + " - node\n  )\n")
    lines.append("  (:init\n")
    for a, b in batch_edges:
        lines.append(f"    (adjacent {a} {b})\n")
    for i in range(3):
        for n in node_names:
            v = dists[i].get(n, SENTINEL)
            lines.append(f"    (= (dist-poi{i+1} {n}) {v})\n")
    lines.append(f"    (= (weight-poi1) {weights[0]})\n")
    lines.append(f"    (= (weight-poi2) {weights[1]})\n")
    lines.append(f"    (= (weight-poi3) {weights[2]})\n")
    lines.append(f"    (= (alpha) {ALPHA})\n")
    lines.append(f"    (= (gamma) {GAMMA})\n")
    lines.append(f"    (= (dist-scale) {DIST_SCALE})\n")
    for a, b in batch_edges:
        for i in range(3):
            da = dists[i].get(a, SENTINEL)
            db = dists[i].get(b, SENTINEL)
            toward = 1 if db < da else 0
            lines.append(f"    (= (toward-poi{i+1} {a} {b}) {toward})\n")
        lines.append(f"    (= (T {a} {b}) 0)\n")
    lines.append("    (= (clock) 0)\n")
    lines.append("  )\n")
    lines.append("  (:goal (and\n")
    for a, b in batch_edges:
        lines.append(f"    (T-done {a} {b})\n")
    lines.append("  ))\n")
    lines.append(")\n")
    with open(out_path, "w") as f:
        f.writelines(lines)


T = {}
total = 0.0
n_batches = (len(all_edges) + BATCH_SIZE - 1) // BATCH_SIZE
problem_path = os.path.join(OUT, "gravity_T_batch.pddl")
for i in range(n_batches):
    batch_edges = all_edges[i * BATCH_SIZE:(i + 1) * BATCH_SIZE]
    build_problem(batch_edges, problem_path)

    t0 = time.time()
    proc = subprocess.run(
        ["java", "-jar", ENHSP_JAR, "-o", DOMAIN, "-f", problem_path,
         "-s", "gbfs", "-h", "blind", "-pe", "-pt"],
        cwd=DEMO_ROOT,
    )
    elapsed = time.time() - t0
    total += elapsed
    proc.check_returncode()

    npt_path = problem_path + "_search_gbfs_h_blind_break_ties_arbitrary.npt"
    print(raw_final_numeric_line(npt_path))

    fluents = parse_npt_final_numeric(npt_path)
    for key, value in fluents.items():
        if key.startswith("T "):
            _, a, b = key.split(" ")
            T[f"{a}|{b}"] = value

    print(f"batch {i+1}/{n_batches}: {len(batch_edges)} archi, {elapsed:.2f}s")

maxT = max(T.values())
json.dump({"T": T, "maxT": maxT}, open(os.path.join(OUT, "gravity_T_results.json"), "w"))

print(f"archi processati: {len(T)}")
print(f"maxT: {maxT:.6f}")
print(f"tempo totale: {total:.2f}s")
