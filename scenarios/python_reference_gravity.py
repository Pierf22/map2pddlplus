import json
import math
import sys
import time
from collections import defaultdict

sys.path.insert(0, "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner/scripts")
sys.path.insert(0, "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner/scenarios")
import numpy as np
import networkx as nx
import osmnx as ox
from run_scenario1 import HIGHWAY_FILTER, poi_weight, get_capacity, ALPHA, GAMMA, PEAK_FLOW, GRAVITY_DIST_SCALE
from pddl_label_map import load_label_by_osmid

ox.settings.requests_kwargs = {"verify": False}
ox.settings.use_cache = True
ox.settings.log_console = False
ox.settings.cache_folder = "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner/cache"

ROOT = "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner"

G_raw = ox.graph_from_place("Bologna, Emilia-Romagna, Italy",
    network_type="drive", custom_filter=HIGHWAY_FILTER, retain_all=False, simplify=True)
G_raw = ox.add_edge_speeds(G_raw, fallback=50)
G = ox.project_graph(G_raw, to_crs="EPSG:4326")
largest_cc = max(nx.weakly_connected_components(G), key=len)
G = G.subgraph(largest_cc).copy()
for u, v, k, edata in G.edges(data=True, keys=True):
    try: edata["speed_kph"] = float(edata.get("speed_kph") or edata.get("maxspeed") or 30)
    except Exception: edata["speed_kph"] = 30.0
    try: edata["length"] = float(edata.get("length") or 1.0)
    except Exception: edata["length"] = 1.0
    edata["_base_kph"] = edata["speed_kph"]

label_by_osmid = load_label_by_osmid()
id_map = {n: label_by_osmid[n] for n in G.nodes() if n in label_by_osmid}
label_to_osmid = {v: k for k, v in id_map.items()}

poi_json = json.loads(open(f"{ROOT}/pddl/problems/bologna_poi.json").read())
active_pois = []
for items in poi_json.values():
    for item in items:
        try:
            lat = float(item.get("lat", float("nan"))); lon = float(item.get("lon", float("nan")))
        except Exception:
            continue
        if not (math.isfinite(lat) and math.isfinite(lon)):
            continue
        w = poi_weight(item.get("cat", ""))
        if w > 0:
            active_pois.append({**item, "lat": lat, "lon": lon, "weight": w})

node_ids = list(G.nodes())
node_lats = np.array([float(G.nodes[n]["y"]) for n in node_ids])
node_lons = np.array([float(G.nodes[n]["x"]) for n in node_ids])
cos_lat = math.cos(math.radians(node_lats.mean()))

node_pois = defaultdict(list)
for poi in active_pois:
    dlat = node_lats - poi["lat"]; dlon = (node_lons - poi["lon"]) * cos_lat
    idx = int(np.argmin(dlat*dlat + dlon*dlon))
    node_pois[node_ids[idx]].append(poi["weight"])

n_poi_nodes_total = len(node_pois)


def gravity_pass(selected_poi_osmids: set) -> tuple[dict, float]:
    G_rev = G.reverse()
    traffic = {(u, v, k): 0.0 for u, v, k in G.edges(keys=True)}
    t0 = time.time()
    for poi_node in selected_poi_osmids:
        if poi_node not in G.nodes:
            continue
        dist = dict(nx.shortest_path_length(G_rev, source=poi_node, weight="length"))
        w_sum = sum(node_pois[poi_node])
        for u, v, k in G.edges(keys=True):
            d = min(dist.get(u, 1e18), dist.get(v, 1e18))
            if d >= 1e18:
                continue
            toward = 1 if dist.get(v, 1e18) < dist.get(u, 1e18) else 0
            gravity = w_sum / (1.0 + d / GRAVITY_DIST_SCALE) ** ALPHA
            traffic[(u, v, k)] += gravity * (1.0 + GAMMA * (2 * toward - 1))
    elapsed = time.time() - t0
    return traffic, elapsed


demo = json.loads(open(f"{ROOT}/scenarios/gravity_demo_pois.json").read())["pois"]
demo_osmids = {label_to_osmid[p["node"]] for p in demo}

traffic_k3, t_k3 = gravity_pass(demo_osmids)
_, t_k772 = gravity_pass(set(node_pois.keys()))

max_t = max(traffic_k3.values()) or 1.0
volume = {e: (t / max_t) * PEAK_FLOW for e, t in traffic_k3.items()}
capacities = {(u, v, k): get_capacity(G[u][v][k]) for u, v, k in G.edges(keys=True)}

speed_kph = {}
for u, v, k, edata in G.edges(keys=True, data=True):
    base_kph = float(edata.get("_base_kph", 30) or 30)
    length = float(edata.get("length", 1) or 1)
    t0v = length / max(base_kph / 3.6, 0.1)
    vol = volume.get((u, v, k), 0.0)
    cap = capacities.get((u, v, k), 600.0)
    ratio = min(vol / cap if cap > 0 else 0.0, 2.0)
    bpr_t = t0v * (1.0 + 0.15 * ratio ** 4)
    a_label, b_label = id_map.get(u), id_map.get(v)
    if a_label is None or b_label is None:
        continue
    speed_kph[f"{a_label}|{b_label}"] = round(length / bpr_t * 3.6, 4)

out = {
    "k3_wall_clock_seconds": round(t_k3, 5),
    "k772_wall_clock_seconds": round(t_k772, 3),
    "n_poi_nodes_total": n_poi_nodes_total,
    "speed_kph": speed_kph,
}
with open(f"{ROOT}/scenarios/python_reference_gravity.json", "w") as f:
    json.dump(out, f)

print(f"k3: {t_k3:.5f}s  k772: {t_k772:.3f}s  n_poi_nodes_total: {n_poi_nodes_total}  "
      f"n_edges: {len(speed_kph)}")
