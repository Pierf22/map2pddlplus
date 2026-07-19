import heapq
import json
import os
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "output", "python")
os.makedirs(OUT, exist_ok=True)

edges = json.loads(open(os.path.join(DATA, "edge_static_facts.json")).read())["edges"]
pois = json.loads(open(os.path.join(DATA, "gravity_demo_pois.json")).read())["pois"]

# grafo invertito: un arco originale u->v conta come v->u per il Dijkstra
# a sorgente = POI, esattamente come G_rev in run_scenario1.py
rev_adj = {}
for e in edges:
    rev_adj.setdefault(e["v"], []).append((e["u"], e["length"]))


def dijkstra(source):
    dist = {source: 0.0}
    pq = [(0.0, source)]
    settled = set()
    while pq:
        d, n = heapq.heappop(pq)
        if n in settled:
            continue
        settled.add(n)
        for neighbor, w in rev_adj.get(n, []):
            nd = d + w
            if nd < dist.get(neighbor, float("inf")):
                dist[neighbor] = nd
                heapq.heappush(pq, (nd, neighbor))
    return dist


total = 0.0
for poi in pois:
    t0 = time.time()
    dist = dijkstra(poi["node"])
    elapsed = time.time() - t0
    total += elapsed
    print(f"poi {poi['index']} ({poi['node']}): {len(dist)} nodi raggiunti, {elapsed:.4f}s")
    json.dump(dist, open(os.path.join(OUT, f"dist_poi{poi['index']}.json"), "w"))

print(f"tempo totale: {total:.4f}s")
