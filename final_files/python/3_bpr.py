import json
import os
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "output", "python")
os.makedirs(OUT, exist_ok=True)

PEAK_FLOW = 3000

edges = json.loads(open(os.path.join(DATA, "edge_static_facts.json")).read())["edges"]
gravity = json.loads(open(os.path.join(OUT, "gravity_T_results.json")).read())
T = gravity["T"]
maxT = gravity["maxT"]

t0 = time.time()
speed_kph = {}
for e in edges:
    key = f"{e['u']}|{e['v']}"
    t_val = T.get(key, 0.0)
    volume = (t_val / maxT) * PEAK_FLOW
    ratio = min(volume / e["capacity"], 2.0)
    bpr_time = e["t0"] * (1 + 0.15 * ratio ** 4)
    speed_kph[key] = e["length"] / bpr_time * 3.6
elapsed = time.time() - t0

json.dump({"speed_kph": speed_kph}, open(os.path.join(OUT, "gravity_bpr_results.json"), "w"))

print(f"archi processati: {len(speed_kph)}")
print(f"tempo: {elapsed:.4f}s")
