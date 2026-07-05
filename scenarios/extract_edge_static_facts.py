import json
import re
import sys

sys.path.insert(0, "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner/scripts")
import networkx as nx
import osmnx as ox
sys.path.insert(0, "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner/scenarios")
from run_scenario1 import HIGHWAY_FILTER, get_capacity
from pddl_label_map import load_label_by_osmid

ox.settings.requests_kwargs = {"verify": False}
ox.settings.use_cache = True
ox.settings.log_console = False
ox.settings.cache_folder = "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner/cache"

ROOT = "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner"
SRC_PDDL = f"{ROOT}/scenarios/map1_base.pddl"
OUT = f"{ROOT}/scenarios/edge_static_facts.json"

# Same pruned node/edge universe as dijkstra_problem_all.pddl (forward graph
# from Piazza Malpighi) -- reuse the generator's internals directly.
from build_dijkstra_source_problem import _load_graph

all_nodes, edges, dist_w, G_pddl = _load_graph()
reachable = set(nx.shortest_path_length(G_pddl, source="st251623733_piazza_malpighi").keys())
kept_edges = [(a, b) for (a, b) in edges if a in reachable and b in reachable]

G_raw = ox.graph_from_place("Bologna, Emilia-Romagna, Italy",
    network_type="drive", custom_filter=HIGHWAY_FILTER, retain_all=False, simplify=True)
G_raw = ox.add_edge_speeds(G_raw, fallback=50)
G_osm = ox.project_graph(G_raw, to_crs="EPSG:4326")
largest_cc = max(nx.weakly_connected_components(G_osm), key=len)
G_osm = G_osm.subgraph(largest_cc).copy()
label_by_osmid = load_label_by_osmid()
id_map = {n: label_by_osmid[n] for n in G_osm.nodes() if n in label_by_osmid}
label_to_osmid = {v: k for k, v in id_map.items()}

result = {"edges": []}
missing = 0
for a, b in kept_edges:
    ua, ub = label_to_osmid.get(a), label_to_osmid.get(b)
    if ua is None or ub is None or not G_osm.has_edge(ua, ub):
        missing += 1
        continue
    edata = G_osm[ua][ub][min(G_osm[ua][ub].keys())]
    length = float(edata.get("length", 1) or 1)
    try:
        base_kph = float(edata.get("speed_kph") or edata.get("maxspeed") or 30)
    except Exception:
        base_kph = 30.0
    capacity = get_capacity(edata)
    t0 = length / max(base_kph / 3.6, 0.1)
    result["edges"].append({"u": a, "v": b, "length": round(length, 3),
                             "base_kph": round(base_kph, 2),
                             "capacity": round(capacity, 2), "t0": round(t0, 4)})

with open(OUT, "w") as f:
    json.dump(result, f)

print(f"edges written: {len(result['edges'])}  missing_from_osm_graph: {missing}")
