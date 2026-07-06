#!/usr/bin/env python3
"""
Scenario 1 — Giorno Feriale, Ora di Punta (08:00-09:00)
=========================================================
Genera 3 mappe nella cartella scenarios/:

  map_1_base.html          — percorso OTTIMALE senza traffico (velocità OSM)
  map_2_no_deviazione.html — STESSO percorso ma su rete congestionata (tempo reale)
  map_3_ottimale.html      — percorso RICALCOLATO considerando il traffico

Uso:
    python scenarios/run_scenario1.py
"""
import sys, json, math, re, time, webbrowser
from collections import defaultdict
from pathlib import Path
from folium.plugins import HeatMap

ROOT       = Path(__file__).parent.parent
VENV_SITE  = "/home/pierfo/Documents/AutomatedPlanning/osmx/.venv/lib64/python3.14/site-packages"

sys.path.insert(0, VENV_SITE)
sys.path.insert(0, str(ROOT / "scripts" / "01_osm_to_sumo"))
sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np
import networkx as nx
import osmnx as ox
import folium

from generate_bologna_centro import node_label, generate_pddl, run_enhsp

# ── CONFIG ────────────────────────────────────────────────────────────────────
SCENARIO_OUT   = Path(__file__).parent
HIGHWAY_FILTER = '["highway"~"primary|secondary|tertiary"]'
LAT0, LON0     = 44.4941, 11.3437
START_LATLON   = (44.491300, 11.341700)   # Via de' Carbonesi (centro storico sud)
GOAL_LATLON    = (44.488500, 11.357800)   # Viale Carducci (quartiere Murri, sud-est)
ALPHA          = 1.5
GAMMA          = 0.5
GRAVITY_DIST_SCALE = 400   # metri: raggio "5 minuti a piedi", scala il decadimento a dimensione urbana
MAX_REDUCTION  = 0.90
PEAK_FLOW      = 3000   # veic/ora stimati sull'arco più trafficato in ora di punta

WEIGHTS_S1: dict[str, int] = {
    "railway=station":10,"aeroway=aerodrome":10,
    "amenity=hospital":9,"leisure=stadium":9,
    "amenity=university":8,"amenity=college":8,"amenity=marketplace":8,"shop=mall":8,"office":8,
    "amenity=school":7,"amenity=kindergarten":7,"amenity=bus_station":7,
    "shop=supermarket":7,"landuse=industrial":7,
    "amenity=clinic":6,"amenity=doctors":6,"amenity=dentist":6,"amenity=bank":6,
    "leisure=sports_centre":6,"leisure=fitness_centre":6,"amenity=parking":6,
    "landuse=port":6,"amenity=ferry_terminal":6,
    "amenity=veterinary":5,"amenity=pharmacy":5,"amenity=post_office":5,
    "amenity=townhall":5,"amenity=courthouse":5,"amenity=fuel":5,"amenity=taxi":5,
    "amenity=fast_food":5,"amenity=restaurant":5,"tourism=hotel":5,"tourism=museum":5,
    "tourism=theme_park":5,"shop=convenience":5,"leisure=swimming_pool":5,
    "amenity=cinema":4,"shop=bakery":4,"leisure=bowling_alley":4,
    "tourism=zoo":4,"amenity=charging_station":4,
    "amenity=police":3,"amenity=fire_station":3,"amenity=cafe":3,"amenity=theatre":3,
    "amenity=bar":3,"tourism=gallery":3,"amenity=nursing_home":3,"amenity=prison":3,
    "amenity=casino":2,
    "amenity=music_venue":1,
}

POI_COLORS = {
    "istruzione":"#3498db","uffici":"#7f8c8d","sanita":"#27ae60",
    "commercio":"#f39c12","trasporti":"#9b59b6","servizi_pa":"#2c3e50",
    "h24":"#e74c3c","ristorazione":"#e67e22","altro":"#95a5a6",
}
POI_LABELS = {
    "istruzione":"Istruzione","uffici":"Uffici","sanita":"Sanità",
    "commercio":"Commercio","trasporti":"Trasporti","servizi_pa":"Servizi PA",
    "h24":"H24 (ospedale/polizia/pompieri)","ristorazione":"Ristorazione",
}

# Capacità per corsia (veic/ora) e corsie di default per tipo di strada
C_LANE: dict[str, int] = {
    'motorway': 2000, 'trunk': 1800, 'primary': 1500,
    'secondary': 1200, 'tertiary': 900, 'residential': 600,
    'living_street': 300, 'service': 200, 'unclassified': 600,
}
DEFAULT_LANES: dict[str, int] = {
    'motorway': 4, 'trunk': 3, 'primary': 2, 'secondary': 2,
    'tertiary': 1, 'residential': 1, 'living_street': 1,
    'service': 1, 'unclassified': 1,
}

# ── HELPERS ───────────────────────────────────────────────────────────────────

def get_lanes(data: dict) -> int:
    hw = data.get('highway', 'unclassified')
    if isinstance(hw, list): hw = hw[0]
    hw = hw.replace('_link', '')
    lanes = data.get('lanes', None)
    if lanes is None: return DEFAULT_LANES.get(hw, 1)
    if isinstance(lanes, list): lanes = lanes[0]
    try: return max(1, int(lanes))
    except: return DEFAULT_LANES.get(hw, 1)

def get_capacity(data: dict) -> float:
    hw = data.get('highway', 'unclassified')
    if isinstance(hw, list): hw = hw[0]
    hw = hw.replace('_link', '')
    return get_lanes(data) * C_LANE.get(hw, 600)

def poi_weight(cat: str) -> int:
    key = cat.replace(":", "=", 1)
    if key in WEIGHTS_S1: return WEIGHTS_S1[key]
    if cat.startswith("office:"): return 8
    if cat.startswith("landuse:"): return WEIGHTS_S1.get(f"landuse={cat.split(':',1)[1]}", 0)
    return 0

def poi_super_cat(cat: str) -> str:
    if any(cat.startswith(f"amenity:{t}") for t in
           ("school","kindergarten","university","college")): return "istruzione"
    if cat.startswith("office:"): return "uffici"
    if any(cat.startswith(f"amenity:{t}") for t in
           ("hospital","clinic","doctors","dentist","veterinary","pharmacy")): return "sanita"
    if cat.startswith("shop:") or cat.startswith("amenity:marketplace"): return "commercio"
    if any(cat.startswith(f"amenity:{t}") for t in
           ("bus_station","fuel","parking","taxi")): return "trasporti"
    if any(cat.startswith(f"amenity:{t}") for t in
           ("bank","post_office","townhall","courthouse")): return "servizi_pa"
    if any(cat.startswith(f"amenity:{t}") for t in
           ("police","fire_station")): return "h24"
    if any(cat.startswith(f"amenity:{t}") for t in
           ("restaurant","cafe","fast_food","cinema","theatre")): return "ristorazione"
    return "altro"

def congestion_color(saturation: float) -> str:
    if saturation < 0.40: return "#2ecc71"   # sat<40% — scorrevole
    if saturation < 0.70: return "#f1c40f"   # 40-70% — rallentato
    if saturation < 1.00: return "#e67e22"   # 70-100% — congestionato
    return "#e74c3c"                          # >100% — saturo/bloccato

def haversine_m(lat1, lon1, lat2, lon2) -> float:
    dlat = math.radians(lat2 - lat1); dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat/2)**2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2)
    return 6_371_000 * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

def nearest_node_hav(G, lat_target, lon_target):
    best, best_d = None, float("inf")
    for n, d in G.nodes(data=True):
        dist_m = haversine_m(lat_target, lon_target, float(d.get("y",0)), float(d.get("x",0)))
        if dist_m < best_d: best, best_d = n, dist_m
    return best, best_d

def parse_plan(plan_text: str) -> list[dict]:
    raw = []
    for line in plan_text.splitlines():
        m = re.match(r'^\s*([\d.]+)\s*:\s*\((\S+)\s+c1\s+(\S+)(?:\s+(\S+))?\)', line)
        if not m: continue
        t, action, arg1, arg2 = float(m.group(1)), m.group(2), m.group(3), m.group(4)
        if action == "drive-from-street" and arg1 and arg2:
            raw.append({"t":t,"pid":arg1,"act":"start"})
            raw.append({"t":t,"pid":arg2,"act":"enter"})
        elif action == "drive-through-street" and arg1 and arg2:
            raw.append({"t":t,"pid":arg1,"act":"through"})
            raw.append({"t":t,"pid":arg2,"act":"enter"})
        elif action == "stop-at-destination" and arg1:
            raw.append({"t":t,"pid":arg1,"act":"goal"})
    priority = {"goal":4,"start":3,"through":2,"enter":1}
    steps = []
    for s in raw:
        if steps and steps[-1]["pid"] == s["pid"]:
            if priority.get(s["act"],0) > priority.get(steps[-1]["act"],0): steps[-1] = s
        else: steps.append(s)
    return steps

def pddl_to_osmid(pddl_id: str):
    stripped = pddl_id[2:] if pddl_id.startswith("st") else pddl_id
    try: return int(stripped.split("_")[0])
    except ValueError: return stripped

def plan_osmids(plan_steps: list[dict], G) -> list:
    nodes = []
    for step in plan_steps:
        osmid = pddl_to_osmid(step["pid"])
        if osmid in G.nodes: nodes.append(osmid)
    return nodes

def osmids_to_steps(osmid_path: list, time_seq: list) -> list[dict]:
    """Converte una lista di OSM IDs (networkx path) in formato plan_steps."""
    steps = []
    for i, n in enumerate(osmid_path):
        if i == 0:   act = "start"
        elif i == len(osmid_path)-1: act = "goal"
        else:        act = "through"
        steps.append({"t": time_seq[i], "pid": f"st{n}", "act": act})
    return steps

def route_km(G, osmid_seq: list) -> float:
    total = 0.0
    for u, v in zip(osmid_seq, osmid_seq[1:]):
        if G.has_edge(u, v):
            total += G[u][v][min(G[u][v].keys())].get("length", 0.0)
    return total / 1000.0

def route_time_with_speed(G, osmid_seq: list, speed_attr: str = "speed_kph") -> float:
    """Calcola il tempo (s) del percorso usando speed_attr come velocità."""
    total = 0.0
    for u, v in zip(osmid_seq, osmid_seq[1:]):
        if not G.has_edge(u, v): continue
        edata = G[u][v][min(G[u][v].keys())]
        spd = max(float(edata.get(speed_attr, 30.0) or 30.0), 1.0)
        total += edata.get("length", 1.0) / (spd / 3.6)
    return total

def route_bpr_time(G, osmid_seq: list) -> float:
    """Calcola il tempo (s) del percorso usando i bpr_time pre-calcolati."""
    total = 0.0
    for u, v in zip(osmid_seq, osmid_seq[1:]):
        if not G.has_edge(u, v): continue
        edata = G[u][v][min(G[u][v].keys())]
        total += edata.get("bpr_time", edata.get("time_base", 0))
    return total

def fmt_time(sec: float) -> str:
    s = int(sec); m = s // 60; ss = s % 60
    return f"{s}s ({m}min {ss:02d}s)"

# ── LAYER HELPERS ─────────────────────────────────────────────────────────────

def add_road_layer_highway(m, G):
    """Strade colorate per tipo highway (mappa base)."""
    color_hw  = {"primary":"#e74c3c","secondary":"#e67e22","tertiary":"#3498db"}
    weight_hw = {"primary":4.0,"secondary":2.8,"tertiary":2.0}
    for u, v, edata in G.edges(data=True):
        n1,n2 = G.nodes[u], G.nodes[v]
        hw = edata.get("highway","tertiary")
        if isinstance(hw,list): hw=hw[0]
        hw = hw.replace("_link","")
        name = edata.get("name","") or ""
        if isinstance(name,list): name=name[0] if name else ""
        kph = edata.get("_base_kph", edata.get("speed_kph",30))
        tt = f"{name} ({hw}) | {kph:.0f} km/h" if name else f"{hw} | {kph:.0f} km/h"
        folium.PolyLine(
            [[float(n1["y"]),float(n1["x"])],[float(n2["y"]),float(n2["x"])]],
            color=color_hw.get(hw,"#95a5a6"), weight=weight_hw.get(hw,1.8),
            opacity=0.65, tooltip=tt,
        ).add_to(m)

def add_road_layer_congestion(m, G):
    """Strade colorate per livello congestione Scenario 1 (BPR saturation)."""
    weight_hw = {"primary":4.0,"secondary":2.8,"tertiary":2.0}
    for u, v, edata in G.edges(data=True):
        n1,n2 = G.nodes[u], G.nodes[v]
        hw = edata.get("highway","tertiary")
        if isinstance(hw,list): hw=hw[0]
        hw = hw.replace("_link","")
        name = edata.get("name","") or ""
        if isinstance(name,list): name=name[0] if name else ""
        sat  = edata.get("_saturation", 0.0)
        slow = edata.get("_congestion", 0.0)
        base = edata.get("_base_kph", 30.0)
        cong = edata.get("speed_kph", base)
        tt = (f"{name} ({hw}) | {base:.0f}→{cong:.1f} km/h"
              f" | sat={sat*100:.0f}% slow={slow*100:.0f}%")
        folium.PolyLine(
            [[float(n1["y"]),float(n1["x"])],[float(n2["y"]),float(n2["x"])]],
            color=congestion_color(sat), weight=weight_hw.get(hw,1.8),
            opacity=0.72, tooltip=tt,
        ).add_to(m)

def add_poi_layer(m, active_pois):
    for poi in active_pois:
        sc  = poi_super_cat(poi.get("cat",""))
        col = POI_COLORS.get(sc,"#95a5a6")
        raw_name = poi.get("name")
        name = str(raw_name).strip() if raw_name and str(raw_name) != "nan" else "(senza nome)"
        tt = f"{name} | {poi['cat']} | w={poi['weight']}"
        folium.CircleMarker(
            location=[poi["lat"],poi["lon"]], radius=3,
            color=col, fill=True, fill_color=col,
            fill_opacity=0.75, opacity=0.8, tooltip=tt,
        ).add_to(m)

def add_route_solid(m, G, plan_steps, color="#2980b9", label="Percorso base"):
    """Percorso in colore unico (per Map 1, no congestione)."""
    osmids = plan_osmids(plan_steps, G)
    coords = [[float(G.nodes[n]["y"]),float(G.nodes[n]["x"])] for n in osmids if n in G.nodes]
    if len(coords) < 2: return
    folium.PolyLine(coords, color="white",  weight=9,  opacity=0.8).add_to(m)
    folium.PolyLine(coords, color=color,    weight=5,  opacity=0.95,
                    tooltip=label).add_to(m)
    for i in range(len(coords)-1):
        mid = [(coords[i][0]+coords[i+1][0])/2,(coords[i][1]+coords[i+1][1])/2]
        folium.Marker(mid, icon=folium.DivIcon(
            html=f'<div style="font-size:13px;color:{color};font-weight:bold">▶</div>',
            icon_size=(16,16), icon_anchor=(8,8))).add_to(m)

def add_route_colored_by_congestion(m, G, plan_steps, label="Percorso"):
    """Percorso con ogni segmento colorato per livello congestione."""
    osmids = plan_osmids(plan_steps, G)
    for i in range(len(osmids)-1):
        u, v = osmids[i], osmids[i+1]
        if not G.has_edge(u, v): continue
        key   = min(G[u][v].keys())
        edata = G[u][v][key]
        cong  = edata.get("_congestion", 0.0)
        color = congestion_color(cong)
        lat1,lon1 = float(G.nodes[u]["y"]),float(G.nodes[u]["x"])
        lat2,lon2 = float(G.nodes[v]["y"]),float(G.nodes[v]["x"])
        name = edata.get("name","") or ""
        if isinstance(name,list): name=name[0] if name else ""
        base_s = edata.get("_base_kph",30)
        cong_s = edata.get("speed_kph",base_s)
        tt = (f"<b>{name or '(no name)'}</b><br>"
              f"Congestione: <b>{cong*100:.0f}%</b><br>"
              f"Velocità: {base_s:.0f} → {cong_s:.1f} km/h")
        folium.PolyLine([[lat1,lon1],[lat2,lon2]], color="white", weight=9, opacity=0.85).add_to(m)
        folium.PolyLine([[lat1,lon1],[lat2,lon2]], color=color,   weight=5, opacity=1.0,
                         tooltip=folium.Tooltip(tt)).add_to(m)

def add_start_goal_markers(m, G, plan_steps):
    osmids = plan_osmids(plan_steps, G)
    if not osmids: return
    def marker(osmid, act):
        nd = G.nodes.get(osmid,{})
        lat,lon = float(nd.get("y",0)), float(nd.get("x",0))
        name = nd.get("name","") or str(osmid)
        if isinstance(name,list): name=name[0]
        if act == "start":
            folium.Marker([lat,lon], tooltip=f"<b>START</b><br>{name}",
                popup=folium.Popup(f"<b>START</b><br>{name}",max_width=220),
                icon=folium.Icon(color="green",icon="play")).add_to(m)
        else:
            step = next((s for s in plan_steps if s["act"]=="goal"),None)
            t = step["t"] if step else 0
            label = f"<b>GOAL</b><br>{name}<br>t = {fmt_time(t)}"
            folium.Marker([lat,lon], tooltip=label,
                popup=folium.Popup(label,max_width=220),
                icon=folium.Icon(color="red",icon="stop")).add_to(m)
    marker(osmids[0], "start")
    marker(osmids[-1], "goal")

def cong_legend_scale() -> str:
    return (
        '<span style="color:#2ecc71">━━</span> sat&lt;40% &nbsp;'
        '<span style="color:#f1c40f">━━</span> 40–70% &nbsp;'
        '<span style="color:#e67e22">━━</span> 70–100% &nbsp;'
        '<span style="color:#e74c3c">━━</span> &gt;100% (saturo)'
    )

def poi_legend_rows() -> str:
    return "".join(
        f'<br><span style="color:{POI_COLORS.get(k,"#95a5a6")}">&#9679;</span> {v}'
        for k,v in POI_LABELS.items()
    )

# ── MAP BUILDERS ──────────────────────────────────────────────────────────────

def build_map_1(G, base_steps, km_base: float, time_base: float) -> folium.Map:
    """Map 1: percorso ottimale SENZA traffico, strade per tipo highway."""
    m = folium.Map(location=[LAT0, LON0], zoom_start=13, tiles="OpenStreetMap")
    add_road_layer_highway(m, G)
    add_route_solid(m, G, base_steps, color="#2980b9", label="Percorso base")
    add_start_goal_markers(m, G, base_steps)

    info = (
        '<div style="position:fixed;top:10px;right:10px;z-index:9999;background:white;'
        'padding:12px 16px;border-radius:8px;border:2px solid #2980b9;font-size:12px;'
        'min-width:280px;line-height:1.8">'
        '<b style="color:#2980b9">&#128663; Map 1 — Percorso base (S1)</b><br>'
        '<span style="color:#888;font-size:11px">Velocità OSM originali — nessuna congestione</span>'
        '<hr style="margin:4px 0">'
        f'<b>Distanza:</b> {km_base:.1f} km<br>'
        f'<b>Tempo:</b> {fmt_time(time_base)}'
        '<hr style="margin:4px 0">'
        '<b style="color:#2980b9">Perché questo percorso?</b><br>'
        '<span style="font-size:11px">'
        'Da <b>Piazza Malpighi</b> (ovest) a <b>Rotonda Spada</b> (nord-est).<br>'
        'La rotta naturale attraversa il corridoio universitario:<br>'
        '&nbsp;• Via Irnerio → Università (w=8)<br>'
        '&nbsp;• Zona scuole e uffici (w=7, w=8)<br>'
        'In S1 (08:00) questi POI generano un flusso<br>'
        '<b>centripeto</b> intenso che satura le corsie inbound.<br>'
        'PDDL+ trova il bypass ottimale in Map 3.'
        '</span>'
        '</div>'
    )
    m.get_root().html.add_child(folium.Element(info))

    hw_legend = (
        '<span style="color:#e74c3c">━━</span> primary &nbsp;'
        '<span style="color:#e67e22">━━</span> secondary &nbsp;'
        '<span style="color:#3498db">━━</span> tertiary'
    )
    legend = (
        '<div style="position:fixed;bottom:30px;left:30px;z-index:9999;background:white;'
        'padding:12px 16px;border-radius:8px;border:1px solid #ccc;font-size:12px;line-height:2">'
        '<b>Legenda — Mappa base</b><br>'
        + hw_legend +
        '<br><span style="color:white;text-shadow:0 0 2px #2980b9">━━</span>'
        ' <span style="color:#2980b9">━━</span> Percorso base<br>'
        f'<small>Distanza percorso: {km_base:.1f} km</small>'
        '</div>'
    )
    m.get_root().html.add_child(folium.Element(legend))
    return m

def build_map_2(G, base_steps, active_pois, km_base: float,
                time_base: float, time_base_congested: float, time_optimal: float) -> folium.Map:
    """Map 2: percorso BASE su rete congestionata — mostra rallentamento."""
    m = folium.Map(location=[LAT0, LON0], zoom_start=13, tiles="OpenStreetMap")
    add_road_layer_congestion(m, G)
    add_poi_layer(m, active_pois)
    add_route_solid(m, G, base_steps, color="#2980b9", label="Percorso base con traffico")
    add_start_goal_markers(m, G, base_steps)

    info = (
        '<div style="position:fixed;top:10px;right:10px;z-index:9999;background:white;'
        'padding:12px 16px;border-radius:8px;border:2px solid #e67e22;font-size:12px;'
        'min-width:240px;line-height:1.9">'
        '<b style="color:#e67e22">&#128663; Map 2 — Percorso base CON traffico</b><br>'
        '<span style="color:#888;font-size:11px">Stessa rotta di Map 1, velocità ridotte dal traffico</span>'
        '<hr style="margin:4px 0">'
        f'<b>Distanza:</b> {km_base:.1f} km<br>'
        f'<b>Tempo:</b> {fmt_time(time_base_congested)}'
        '</div>'
    )
    m.get_root().html.add_child(folium.Element(info))

    poi_rows = poi_legend_rows()
    legend = (
        '<div style="position:fixed;bottom:30px;left:30px;z-index:9999;background:white;'
        'padding:12px 16px;border-radius:8px;border:1px solid #ccc;font-size:12px;line-height:2">'
        '<b>Congestione strade (Scenario 1)</b><br>'
        + cong_legend_scale() +
        '<br><span style="color:white;text-shadow:0 0 3px #2980b9">━━</span>'
        ' <span style="color:#2980b9">━━━━</span> Percorso base con traffico<br>'
        '<b>POI attivi Scenario 1</b>'
        + poi_rows +
        f'<br><small>Distanza percorso: {km_base:.1f} km</small>'
        '</div>'
    )
    m.get_root().html.add_child(folium.Element(legend))
    return m

def build_map_3(G, s1_steps, active_pois, km_s1: float,
                time_base: float, time_base_congested: float, time_optimal: float) -> folium.Map:
    """Map 3: percorso OTTIMALE ricalcolato con traffico."""
    m = folium.Map(location=[LAT0, LON0], zoom_start=13, tiles="OpenStreetMap")
    add_road_layer_congestion(m, G)
    add_poi_layer(m, active_pois)
    add_route_solid(m, G, s1_steps, color="#2980b9", label="Percorso ottimale con traffico")
    add_start_goal_markers(m, G, s1_steps)

    info = (
        '<div style="position:fixed;top:10px;right:10px;z-index:9999;background:white;'
        'padding:12px 16px;border-radius:8px;border:2px solid #27ae60;font-size:12px;'
        'min-width:240px;line-height:1.9">'
        '<b style="color:#27ae60">&#128663; Map 3 — Percorso OTTIMALE con traffico</b><br>'
        '<span style="color:#888;font-size:11px">Percorso ricalcolato tenendo conto del traffico</span>'
        '<hr style="margin:4px 0">'
        f'<b>Distanza:</b> {km_s1:.1f} km<br>'
        f'<b>Tempo:</b> {fmt_time(time_optimal)}'
        '</div>'
    )
    m.get_root().html.add_child(folium.Element(info))

    poi_rows = poi_legend_rows()
    legend = (
        '<div style="position:fixed;bottom:30px;left:30px;z-index:9999;background:white;'
        'padding:12px 16px;border-radius:8px;border:1px solid #ccc;font-size:12px;line-height:2">'
        '<b>Congestione strade (Scenario 1)</b><br>'
        + cong_legend_scale() +
        '<br><span style="color:white;text-shadow:0 0 3px #2980b9">━━</span>'
        ' <span style="color:#2980b9">━━━━</span> Percorso ottimale con traffico<br>'
        '<b>POI attivi Scenario 1</b>'
        + poi_rows +
        f'<br><small>Distanza percorso: {km_s1:.1f} km</small>'
        '</div>'
    )
    m.get_root().html.add_child(folium.Element(legend))
    return m

def build_map_heatmap(G) -> folium.Map:
    """Map 4: heatmap della congestione — intensità = saturazione BPR (vol/cap)."""
    m = folium.Map(location=[LAT0, LON0], zoom_start=13, tiles="CartoDB dark_matter")

    heat_data = []
    for u, v, edata in G.edges(data=True):
        sat = edata.get("_saturation", 0.0)
        if sat < 0.05:
            continue
        n1, n2 = G.nodes[u], G.nodes[v]
        lat = (float(n1["y"]) + float(n2["y"])) / 2
        lon = (float(n1["x"]) + float(n2["x"])) / 2
        # campiona più punti lungo l'arco per strade lunghe
        heat_data.append([lat, lon, min(sat, 2.0)])
        # punto intermedio aggiuntivo per archi lunghi
        length = edata.get("length", 0)
        if length > 150:
            for frac in [0.25, 0.75]:
                lat2 = float(n1["y"]) + frac * (float(n2["y"]) - float(n1["y"]))
                lon2 = float(n1["x"]) + frac * (float(n2["x"]) - float(n1["x"]))
                heat_data.append([lat2, lon2, min(sat, 2.0)])

    HeatMap(
        heat_data,
        min_opacity=0.3,
        max_val=1.5,
        radius=18,
        blur=22,
        gradient={0.0: "blue", 0.4: "cyan", 0.6: "lime", 0.8: "yellow", 1.0: "red"},
    ).add_to(m)

    # Marker partenza/arrivo
    folium.CircleMarker([START_LATLON[0], START_LATLON[1]], radius=8,
        color="white", fill=True, fill_color="#2ecc71", fill_opacity=1.0,
        tooltip="START — Piazza Malpighi").add_to(m)
    folium.CircleMarker([GOAL_LATLON[0], GOAL_LATLON[1]], radius=8,
        color="white", fill=True, fill_color="#e74c3c", fill_opacity=1.0,
        tooltip="GOAL — Rotonda Spada").add_to(m)

    info = (
        '<div style="position:fixed;top:10px;right:10px;z-index:9999;background:#1a1a2e;'
        'padding:12px 16px;border-radius:8px;border:2px solid #e74c3c;font-size:12px;'
        'min-width:260px;line-height:1.9;color:#eee">'
        '<b style="color:#e74c3c">&#128293; Map 4 — Traffic Heatmap (Scenario 1)</b><br>'
        '<span style="color:#aaa;font-size:11px">Congestion intensity = BPR saturation (vol/cap)</span>'
        '<hr style="margin:4px 0;border-color:#444">'
        '<span style="color:#3498db">&#9608;</span> free-flow &nbsp;'
        '<span style="color:#2ecc71">&#9608;</span> light &nbsp;'
        '<span style="color:#f1c40f">&#9608;</span> heavy &nbsp;'
        '<span style="color:#e74c3c">&#9608;</span> gridlock'
        '</div>'
    )
    m.get_root().html.add_child(folium.Element(info))
    return m


# ── MAIN ──────────────────────────────────────────────────────────────────────

def main() -> None:
    SCENARIO_OUT.mkdir(parents=True, exist_ok=True)
    cos_lat = math.cos(math.radians(LAT0))

    print("=" * 64)
    print("  SCENARIO 1 — Giorno Feriale, Ora di Punta 08:00-09:00")
    print("  Genera 3 mappe: base / base+traffico / ottimale")
    print("=" * 64)

    # ── 1. Download grafo ─────────────────────────────────────────────────────
    print("\n[1/6] Download grafo Bologna …")
    ox.settings.requests_kwargs = {"verify": False}
    ox.settings.use_cache       = True
    ox.settings.log_console     = False

    G_raw = ox.graph_from_place("Bologna, Emilia-Romagna, Italy",
        network_type="drive", custom_filter=HIGHWAY_FILTER, retain_all=False, simplify=True)
    G_raw = ox.add_edge_speeds(G_raw, fallback=50)
    G = ox.project_graph(G_raw, to_crs="EPSG:4326")

    for n, d in G.nodes(data=True):
        hw = d.get("highway","")
        d["has_traffic_signal"] = str("traffic_signals" in hw if isinstance(hw,list)
                                      else hw=="traffic_signals")
        d["has_stop"] = "False"
    for u, v, k, edata in G.edges(data=True, keys=True):
        try: edata["speed_kph"] = float(edata.get("speed_kph") or edata.get("maxspeed") or 30)
        except: edata["speed_kph"] = 30.0
        try: edata["length"] = float(edata.get("length") or 1.0)
        except: edata["length"] = 1.0
        edata["_base_kph"] = edata["speed_kph"]   # salva velocità OSM originale

    largest_cc = max(nx.weakly_connected_components(G), key=len)
    G = G.subgraph(largest_cc).copy()
    print(f"  Nodi: {G.number_of_nodes()}, Archi: {G.number_of_edges()}")

    id_map   = {n: node_label(G,n) for n in G.nodes()}
    start_n, sd = nearest_node_hav(G, *START_LATLON)
    goal_n,  gd = nearest_node_hav(G, *GOAL_LATLON)
    start_id = id_map[start_n]; goal_id = id_map[goal_n]
    print(f"  Start: {start_id}  (a {sd:.0f}m da Piazza Malpighi)")
    print(f"  Goal:  {goal_id}   (a {gd:.0f}m da Rotonda Bernardino Spada)")

    # ── 2. Routing BASE con PDDL+ENHSP (velocità OSM originali) ─────────────
    print("\n[2/6] PDDL+ENHSP con velocità OSM (percorso base ottimale) …")
    pddl_base = generate_pddl(G, id_map, start_id=start_id, goal_id=goal_id)
    pddl_base = pddl_base.replace("GOAL_PLACEHOLDER", goal_id)
    p1 = SCENARIO_OUT / "map1_base.pddl"; p1.write_text(pddl_base)
    print(f"  PDDL salvato: {p1}  ({p1.stat().st_size//1024} KB)")

    print("  ENHSP in esecuzione …")
    solved_base, elapsed_base, out_base = run_enhsp(str(p1))
    if not solved_base:
        raise RuntimeError(f"ENHSP non ha trovato un piano base ({elapsed_base}s)")
    base_steps = parse_plan(out_base)
    time_base  = base_steps[-1]["t"] if base_steps else 0.0
    print(f"  Percorso base: {len(base_steps)} passi, {fmt_time(time_base)}  (ENHSP {elapsed_base}s)")

    # ── 3. POI attivi Scenario 1 ──────────────────────────────────────────────
    print("\n[3/6] Carico POI e applico Gravity Model …")
    poi_json = json.loads((ROOT / "pddl/problems/bologna_poi.json").read_text())
    active_pois: list[dict] = []
    for items in poi_json.values():
        for item in items:
            try:
                lat = float(item.get("lat", float("nan")))
                lon = float(item.get("lon", float("nan")))
            except: continue
            if not (math.isfinite(lat) and math.isfinite(lon)): continue
            w = poi_weight(item.get("cat",""))
            if w > 0: active_pois.append({**item,"lat":lat,"lon":lon,"weight":w})
    print(f"  POI attivi: {len(active_pois)}")

    # ── 4. Gravity Model con direzionalità → BPR travel-time ─────────────────
    t_grav = time.time()
    node_ids  = list(G.nodes())
    node_lats = np.array([float(G.nodes[n]["y"]) for n in node_ids])
    node_lons = np.array([float(G.nodes[n]["x"]) for n in node_ids])

    # Snap POI → nodo grafo, raccogliendo (weight, lat, lon) per nodo
    node_pois: dict[int, list[tuple]] = defaultdict(list)
    for poi in active_pois:
        dlat = node_lats - poi["lat"]
        dlon = (node_lons - poi["lon"]) * cos_lat
        idx  = int(np.argmin(dlat*dlat + dlon*dlon))
        node_pois[node_ids[idx]].append((poi["weight"], poi["lat"], poi["lon"]))

    # T(e) = Σ w_s(p) / (1+d)^α  ×  (1 + γ·(2·toward−1))
    # toward=1 se δ(v→poi) < δ(u→poi): percorrere u→v avvicina al POI sulla rete reale.
    # Si usa G_rev per ottenere δ(n→poi) con un Dijkstra da poi_node sul grafo invertito,
    # invece di δ(poi→n) sul grafo diretto — corretto anche per strade a senso unico.
    G_rev = G.reverse()
    traffic: dict[tuple, float] = {(u,v,k): 0.0 for u,v,k in G.edges(keys=True)}
    n_poi_nodes = len(node_pois)
    for i, (poi_node, poi_list) in enumerate(node_pois.items()):
        if i % 50 == 0: print(f"    Dijkstra {i}/{n_poi_nodes} …", flush=True)
        if poi_node not in G.nodes: continue
        dist = dict(nx.shortest_path_length(G_rev, source=poi_node, weight="length"))
        for u, v, k in G.edges(keys=True):
            d = min(dist.get(u, 1e18), dist.get(v, 1e18))
            if d >= 1e18: continue
            toward = 1 if dist.get(v, 1e18) < dist.get(u, 1e18) else 0
            for w_poi, _, _ in poi_list:
                gravity = w_poi / (1.0 + d / GRAVITY_DIST_SCALE) ** ALPHA
                traffic[(u, v, k)] += gravity * (1.0 + GAMMA * (2 * toward - 1))

    # volume(e) in veic/ora: scala il traffico relativo al flusso di punta stimato
    max_t = max(traffic.values()) or 1.0
    volume = {e: (t / max_t) * PEAK_FLOW for e, t in traffic.items()}

    # Capacità assoluta in veic/ora
    capacities = {(u,v,k): get_capacity(G[u][v][k]) for u,v,k in G.edges(keys=True)}

    # BPR: t(e) = t0 × (1 + 0.15 × (volume/capacity)^4)
    total_red = 0.0
    for u, v, k, edata in G.edges(keys=True, data=True):
        base_kph = float(edata.get("_base_kph", 30) or 30)
        length   = float(edata.get("length", 1) or 1)
        t0       = length / max(base_kph / 3.6, 0.1)
        vol      = volume.get((u, v, k), 0.0)
        cap      = capacities.get((u, v, k), 600.0)
        ratio    = min(vol / cap if cap > 0 else 0.0, 2.0)   # cap a 2× per stabilità BPR
        bpr_t    = t0 * (1.0 + 0.15 * ratio ** 4)
        sat      = ratio

        edata["bpr_time"]      = round(bpr_t, 3)
        edata["_saturation"]   = round(sat, 4)
        edata["_traffic_norm"] = round(vol / PEAK_FLOW, 4)
        edata["speed_kph"]     = round(length / bpr_t * 3.6, 2)
        edata["_congestion"]   = round(min((bpr_t - t0) / t0, 0.99), 4) if t0 > 0 else 0.0
        total_red += edata["_congestion"]

    avg_red = total_red / G.number_of_edges()
    print(f"  Riduzione media: {avg_red*100:.1f}%  ({time.time()-t_grav:.1f}s)")

    # ── 4b. Calcola tempo percorso BASE con BPR ───────────────────────────────
    base_osmids = plan_osmids(base_steps, G)
    km_base = route_km(G, base_osmids)
    # Slowdown medio BPR sugli archi trovati, applicato al tempo ENHSP (evita gap osmid)
    _bpr_ratios = []
    for _u, _v in zip(base_osmids, base_osmids[1:]):
        if G.has_edge(_u, _v):
            _ed = G[_u][_v][min(G[_u][_v].keys())]
            _t0 = float(_ed.get("length", 1) or 1) / max(float(_ed.get("_base_kph", 30) or 30) / 3.6, 0.1)
            _bpr = _ed.get("bpr_time", _t0)
            if _t0 > 0:
                _bpr_ratios.append(_bpr / _t0)
    _avg_slowdown = sum(_bpr_ratios) / len(_bpr_ratios) if _bpr_ratios else 1.0
    time_base_congested = time_base * _avg_slowdown
    print(f"  Percorso base su rete congestionata: {fmt_time(time_base_congested)}")
    print(f"  Distanza percorso base: {km_base:.1f} km")

    # ── 5. Routing OTTIMALE con PDDL+ENHSP (velocità BPR congestionate) ───────
    print("\n[4/6] PDDL+ENHSP con velocità BPR congestionate (percorso ottimale) …")
    pddl_s1 = generate_pddl(G, id_map, start_id=start_id, goal_id=goal_id)
    pddl_s1 = pddl_s1.replace("GOAL_PLACEHOLDER", goal_id)
    p3 = SCENARIO_OUT / "map3_ottimale.pddl"; p3.write_text(pddl_s1)
    print(f"  PDDL salvato: {p3}  ({p3.stat().st_size//1024} KB)")

    print("  ENHSP in esecuzione …")
    solved_s1, elapsed_s1, out_s1 = run_enhsp(str(p3))
    if not solved_s1:
        raise RuntimeError(f"ENHSP non ha trovato un piano ottimale ({elapsed_s1}s)")
    s1_steps     = parse_plan(out_s1)
    time_optimal = s1_steps[-1]["t"] if s1_steps else 0.0
    print(f"  Percorso ottimale: {len(s1_steps)} passi, {fmt_time(time_optimal)}  (ENHSP {elapsed_s1}s)")

    s1_osmids = plan_osmids(s1_steps, G)
    km_s1 = route_km(G, s1_osmids)
    print(f"  Distanza percorso ottimale: {km_s1:.1f} km")

    # ── 6. Genera 3 mappe ─────────────────────────────────────────────────────
    print("\n[5/6] Genera le 3 mappe folium …")

    saving = time_base_congested - time_optimal
    saving_pct = (saving / time_base_congested * 100) if time_base_congested > 0 else 0

    m1 = build_map_1(G, base_steps, km_base, time_base)
    out1_html = SCENARIO_OUT / "map_1_base.html"
    m1.save(str(out1_html))
    print(f"  Map 1 (base): {out1_html}  ({out1_html.stat().st_size//1024} KB)")

    m2 = build_map_2(G, base_steps, active_pois, km_base,
                     time_base, time_base_congested, time_optimal)
    out2_html = SCENARIO_OUT / "map_2_no_deviazione.html"
    m2.save(str(out2_html))
    print(f"  Map 2 (base+traffico): {out2_html}  ({out2_html.stat().st_size//1024} KB)")

    m3 = build_map_3(G, s1_steps, active_pois, km_s1,
                     time_base, time_base_congested, time_optimal)
    out3_html = SCENARIO_OUT / "map_3_ottimale.html"
    m3.save(str(out3_html))
    print(f"  Map 3 (ottimale): {out3_html}  ({out3_html.stat().st_size//1024} KB)")

    m4 = build_map_heatmap(G)
    out4_html = SCENARIO_OUT / "map_4_heatmap.html"
    m4.save(str(out4_html))
    print(f"  Map 4 (heatmap):  {out4_html}  ({out4_html.stat().st_size//1024} KB)")

    # ── 7. Riepilogo ─────────────────────────────────────────────────────────
    print("\n[6/6] Riepilogo:")
    print(f"  ① Tempo senza traffico:          {fmt_time(time_base)}  ({km_base:.1f} km)")
    print(f"  ② Base route CON traffico:       {fmt_time(time_base_congested)}"
          f"  (+{(time_base_congested/time_base-1)*100:.0f}%)" if time_base > 0 else "")
    print(f"  ③ Ottimale CON traffico:         {fmt_time(time_optimal)}  ({km_s1:.1f} km)")
    print(f"  ✓ Risparmio ricalcolo (②-③):     {fmt_time(saving)}  (-{saving_pct:.0f}%)")

    for html in [out1_html, out2_html, out3_html, out4_html]:
        webbrowser.open(f"file://{html.resolve()}")


if __name__ == "__main__":
    main()
