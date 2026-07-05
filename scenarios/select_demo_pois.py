import sys, json, math
sys.path.insert(0, "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner/scripts")
sys.path.insert(0, "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner/scenarios")
import numpy as np
import networkx as nx
import osmnx as ox
from collections import defaultdict
from run_scenario1 import HIGHWAY_FILTER, poi_weight
from pddl_label_map import load_label_by_osmid

ox.settings.requests_kwargs = {"verify": False}
ox.settings.use_cache = True
ox.settings.log_console = False
ox.settings.cache_folder = "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner/cache"

K = 3
OUT = "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner/scenarios/gravity_demo_pois.json"
ROOT = "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner"

G_raw = ox.graph_from_place("Bologna, Emilia-Romagna, Italy",
    network_type="drive", custom_filter=HIGHWAY_FILTER, retain_all=False, simplify=True)
G_raw = ox.add_edge_speeds(G_raw, fallback=50)
G = ox.project_graph(G_raw, to_crs="EPSG:4326")
largest_cc = max(nx.weakly_connected_components(G), key=len)
G = G.subgraph(largest_cc).copy()

label_by_osmid = load_label_by_osmid()
id_map = {n: label_by_osmid[n] for n in G.nodes() if n in label_by_osmid}

poi_json = json.loads(open(f"{ROOT}/pddl/problems/bologna_poi.json").read())
active_pois = []
for items in poi_json.values():
    for item in items:
        try:
            lat = float(item.get("lat", float("nan")))
            lon = float(item.get("lon", float("nan")))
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
    dlat = node_lats - poi["lat"]
    dlon = (node_lons - poi["lon"]) * cos_lat
    idx = int(np.argmin(dlat*dlat + dlon*dlon))
    node_pois[node_ids[idx]].append((poi["weight"], poi.get("cat", "")))

node_weight_sum = {n: sum(w for w, _ in lst) for n, lst in node_pois.items()}
top_k = sorted(node_weight_sum.items(), key=lambda kv: -kv[1])[:K]

result = {"pois": []}
for i, (n, wsum) in enumerate(top_k, start=1):
    cats = sorted({c for _, c in node_pois[n]})[:5]
    result["pois"].append({
        "index": i,
        "node": id_map[n],
        "weight": wsum,
        "categories_sample": cats,
    })

with open(OUT, "w") as f:
    json.dump(result, f, indent=2)

print(f"n_distinct_poi_nodes_total={len(node_pois)}")
print(json.dumps(result, indent=2))
