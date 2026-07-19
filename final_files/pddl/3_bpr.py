import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DEMO_ROOT = os.path.dirname(HERE)
REPO_ROOT = os.path.dirname(DEMO_ROOT)
DATA = os.path.join(DEMO_ROOT, "data")
DOMAIN = os.path.join(DEMO_ROOT, "domains", "gravity_bpr_domain.pddl")
ENHSP_JAR = os.path.join(REPO_ROOT, "tools", "enhsp-20.jar")
OUT = os.path.join(DEMO_ROOT, "output", "pddl")
os.makedirs(OUT, exist_ok=True)

sys.path.insert(0, DEMO_ROOT)
from npt_utils import parse_npt_final_numeric, raw_final_numeric_line

PEAK_FLOW = 3000
BATCH_SIZE = 20

edges = json.loads(open(os.path.join(DATA, "edge_static_facts.json")).read())["edges"]
gravity = json.loads(open(os.path.join(OUT, "gravity_T_results.json")).read())
T = gravity["T"]
maxT = gravity["maxT"]


def build_problem(batch, out_path):
    node_names = sorted({e["u"] for e in batch} | {e["v"] for e in batch})
    lines = []
    lines.append("(define (problem gravity-bpr-batch)\n")
    lines.append("  (:domain gravity-bpr)\n")
    lines.append("  (:objects\n    " + " ".join(node_names) + " - node\n  )\n")
    lines.append("  (:init\n")
    for e in batch:
        a, b = e["u"], e["v"]
        t_val = T.get(f"{a}|{b}", 0.0)
        lines.append(f"    (adjacent {a} {b})\n")
        lines.append(f"    (= (T {a} {b}) {t_val:.10f})\n")
        lines.append(f"    (= (capacity {a} {b}) {e['capacity']})\n")
        lines.append(f"    (= (t0 {a} {b}) {e['t0']})\n")
        lines.append(f"    (= (length {a} {b}) {e['length']})\n")
        lines.append(f"    (= (volume {a} {b}) 0)\n")
        lines.append(f"    (= (ratio {a} {b}) 0)\n")
        lines.append(f"    (= (bpr-time {a} {b}) 0)\n")
        lines.append(f"    (= (speed-kph {a} {b}) 0)\n")
    lines.append(f"    (= (maxT) {maxT})\n")
    lines.append(f"    (= (peak-flow) {PEAK_FLOW})\n")
    lines.append("    (= (clock) 0)\n")
    lines.append("  )\n")
    lines.append("  (:goal (and\n")
    for e in batch:
        lines.append(f"    (speed-done {e['u']} {e['v']})\n")
    lines.append("  ))\n")
    lines.append(")\n")
    with open(out_path, "w") as f:
        f.writelines(lines)


speed_kph = {}
total = 0.0
n_batches = (len(edges) + BATCH_SIZE - 1) // BATCH_SIZE
problem_path = os.path.join(OUT, "gravity_bpr_batch.pddl")
for i in range(n_batches):
    batch = edges[i * BATCH_SIZE:(i + 1) * BATCH_SIZE]
    build_problem(batch, problem_path)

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
        if key.startswith("speed-kph "):
            _, a, b = key.split(" ")
            speed_kph[f"{a}|{b}"] = value

    print(f"batch {i+1}/{n_batches}: {len(batch)} archi, {elapsed:.2f}s")

json.dump({"speed_kph": speed_kph}, open(os.path.join(OUT, "gravity_bpr_results.json"), "w"))

print(f"archi processati: {len(speed_kph)}")
print(f"tempo totale: {total:.2f}s")
