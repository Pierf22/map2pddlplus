import json
import os
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "output", "python")
os.makedirs(OUT, exist_ok=True)

ALPHA = 1.5
GAMMA = 0.5
DIST_SCALE = 400
SENTINEL = 999999

edges = json.loads(open(os.path.join(DATA, "edge_static_facts.json")).read())["edges"]
pois = json.loads(open(os.path.join(DATA, "gravity_demo_pois.json")).read())["pois"]
dists = [json.loads(open(os.path.join(OUT, f"dist_poi{p['index']}.json")).read()) for p in pois]
weights = [p["weight"] for p in pois]

t0 = time.time()
T = {}
for e in edges:
    a, b = e["u"], e["v"]
    total = 0.0
    for i in range(3):
        da = dists[i].get(a, SENTINEL)
        db = dists[i].get(b, SENTINEL)
        toward = 1 if db < da else 0
        d_net = db if toward else da
        gravity = weights[i] / (1 + d_net / DIST_SCALE) ** ALPHA
        beta = 1 + GAMMA * (2 * toward - 1)
        total += gravity * beta
    T[f"{a}|{b}"] = total
elapsed = time.time() - t0

maxT = max(T.values())
json.dump({"T": T, "maxT": maxT}, open(os.path.join(OUT, "gravity_T_results.json"), "w"))

print(f"archi processati: {len(T)}")
print(f"maxT: {maxT:.6f}")
print(f"tempo: {elapsed:.4f}s")
