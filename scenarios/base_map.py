#!/usr/bin/env python3
"""
Mappa base Bologna — rete viaria senza congestione POI.
=========================================================
Scarica il grafo (primary/secondary/tertiary), genera il PDDL+ con
i speed-limit OSM originali, risolve con ENHSP e produce una mappa
folium con strade colorate per tipo + percorso PDDL.

Uso:
    python scenarios/base_map.py
"""
import sys, json, math, re, time, webbrowser
from pathlib import Path

ROOT = Path(__file__).parent.parent
VENV_SITE = "/home/pierfo/Documents/AutomatedPlanning/osmx/.venv/lib64/python3.14/site-packages"

sys.path.insert(0, VENV_SITE)
sys.path.insert(0, str(ROOT / "scripts" / "01_osm_to_sumo"))
sys.path.insert(0, str(ROOT / "scripts"))

import networkx as nx
import osmnx as ox
import folium

from generate_bologna_centro import node_label, generate_pddl, run_enhsp

# ── CONFIG ────────────────────────────────────────────────────────────────────
OUT_DIR        = Path(__file__).parent
HIGHWAY_FILTER = '["highway"~"primary|secondary|tertiary"]'
LAT0, LON0     = 44.4941, 11.3437
START_LATLON   = (44.493199, 11.335843)    # Piazza Malpighi (ovest del centro)
GOAL_LATLON    = (44.501217, 11.369594)    # Rotonda Bernardino Spada (nord-est)


# ── HELPERS ───────────────────────────────────────────────────────────────────

def haversine_m(lat1, lon1, lat2, lon2) -> float:
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(lat1)) *
         math.cos(math.radians(lat2)) *
         math.sin(dlon / 2) ** 2)
    return 6_371_000 * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def nearest_node_hav(G, lat_target, lon_target):
    best, best_d = None, float("inf")
    for n, d in G.nodes(data=True):
        dist_m = haversine_m(lat_target, lon_target,
                              float(d.get("y", 0)), float(d.get("x", 0)))
        if dist_m < best_d:
            best, best_d = n, dist_m
    return best, best_d


def parse_plan(plan_text: str) -> list[dict]:
    raw = []
    for line in plan_text.splitlines():
        m = re.match(r'^\s*([\d.]+)\s*:\s*\((\S+)\s+c1\s+(\S+)(?:\s+(\S+))?\)', line)
        if not m:
            continue
        t, action, arg1, arg2 = float(m.group(1)), m.group(2), m.group(3), m.group(4)
        if action == "drive-from-street" and arg1 and arg2:
            raw.append({"t": t, "pid": arg1, "act": "start"})
            raw.append({"t": t, "pid": arg2, "act": "enter"})
        elif action == "drive-through-street" and arg1 and arg2:
            raw.append({"t": t, "pid": arg1, "act": "through"})
            raw.append({"t": t, "pid": arg2, "act": "enter"})
        elif action == "stop-at-destination" and arg1:
            raw.append({"t": t, "pid": arg1, "act": "goal"})
    priority = {"goal": 4, "start": 3, "through": 2, "enter": 1}
    steps = []
    for s in raw:
        if steps and steps[-1]["pid"] == s["pid"]:
            if priority.get(s["act"], 0) > priority.get(steps[-1]["act"], 0):
                steps[-1] = s
        else:
            steps.append(s)
    return steps


def pddl_to_osmid(pddl_id: str):
    stripped = pddl_id[2:] if pddl_id.startswith("st") else pddl_id
    try:
        return int(stripped.split("_")[0])
    except ValueError:
        return stripped


# ── MAIN ──────────────────────────────────────────────────────────────────────

def main() -> None:
    print("=" * 64)
    print("  MAPPA BASE — Rete viaria Bologna (no congestione POI)")
    print("=" * 64)

    # ── 1. Download grafo ─────────────────────────────────────────────────────
    print("\n[1/4] Download grafo Bologna …")
    ox.settings.requests_kwargs = {"verify": False}
    ox.settings.use_cache       = True
    ox.settings.log_console     = False

    G_raw = ox.graph_from_place(
        "Bologna, Emilia-Romagna, Italy",
        network_type="drive",
        custom_filter=HIGHWAY_FILTER,
        retain_all=False, simplify=True,
    )
    G_raw = ox.add_edge_speeds(G_raw, fallback=50)
    G = ox.project_graph(G_raw, to_crs="EPSG:4326")

    for n, d in G.nodes(data=True):
        hw = d.get("highway", "")
        d["has_traffic_signal"] = str(
            "traffic_signals" in hw if isinstance(hw, list) else hw == "traffic_signals")
        d["has_stop"] = "False"
    for u, v, k, edata in G.edges(data=True, keys=True):
        try:
            edata["speed_kph"] = float(edata.get("speed_kph") or edata.get("maxspeed") or 30)
        except (ValueError, TypeError):
            edata["speed_kph"] = 30.0
        try:
            edata["length"] = float(edata.get("length") or 1.0)
        except (ValueError, TypeError):
            edata["length"] = 1.0

    largest_cc = max(nx.weakly_connected_components(G), key=len)
    G = G.subgraph(largest_cc).copy()
    print(f"  Nodi: {G.number_of_nodes()}, Archi: {G.number_of_edges()}")

    id_map   = {n: node_label(G, n) for n in G.nodes()}
    start_n, sd = nearest_node_hav(G, *START_LATLON)
    goal_n,  gd = nearest_node_hav(G, *GOAL_LATLON)
    start_id = id_map[start_n]
    goal_id  = id_map[goal_n]
    print(f"  Start: {start_id}  (a {sd:.0f}m da Via del Triumvirato)")
    print(f"  Goal:  {goal_id}   (a {gd:.0f}m da Via Cadriano)")

    # ── 2. PDDL + ENHSP ───────────────────────────────────────────────────────
    print("\n[2/4] Genera PDDL e risolve con ENHSP …")
    pddl_text = generate_pddl(G, id_map, start_id=start_id, goal_id=goal_id)
    pddl_text = pddl_text.replace("GOAL_PLACEHOLDER", goal_id)
    pddl_path = OUT_DIR / "base.pddl"
    pddl_path.write_text(pddl_text)
    print(f"  PDDL: {pddl_path}  ({pddl_path.stat().st_size // 1024} KB)")

    solved, elapsed, out_text = run_enhsp(str(pddl_path))
    plan_steps: list[dict] = []
    if solved:
        plan_path = OUT_DIR / "base.plan"
        plan_path.write_text(out_text)
        plan_steps = parse_plan(out_text)
        n_act = len([s for s in plan_steps if s["act"] in ("through", "goal")])
        print(f"  ENHSP: RISOLTO in {elapsed}s  ({n_act} step)")
    else:
        print(f"  ENHSP: nessuna soluzione ({elapsed}s)")

    # ── 3. Mappa Folium ───────────────────────────────────────────────────────
    print("\n[3/4] Genera mappa folium …")
    m = folium.Map(location=[LAT0, LON0], zoom_start=14, tiles="OpenStreetMap")

    # Strade colorate per tipo di highway
    color_hw  = {"primary": "#e74c3c", "secondary": "#e67e22", "tertiary": "#3498db"}
    weight_hw = {"primary": 4.0,       "secondary": 2.8,       "tertiary": 2.0}

    for u, v, edata in G.edges(data=True):
        n1 = G.nodes[u]; n2 = G.nodes[v]
        lat1, lon1 = float(n1["y"]), float(n1["x"])
        lat2, lon2 = float(n2["y"]), float(n2["x"])
        name = edata.get("name", "") or ""
        if isinstance(name, list): name = name[0] if name else ""
        hw = edata.get("highway", "tertiary")
        if isinstance(hw, list): hw = hw[0]
        hw = hw.replace("_link", "")
        kph = edata.get("speed_kph", 30.0)
        tt  = f"{name} ({hw}) | {kph:.0f} km/h" if name else f"{hw} | {kph:.0f} km/h"
        folium.PolyLine(
            [[lat1, lon1], [lat2, lon2]],
            color=color_hw.get(hw, "#95a5a6"),
            weight=weight_hw.get(hw, 1.8),
            opacity=0.65,
            tooltip=tt,
        ).add_to(m)

    # Percorso PDDL
    node_info: list[tuple] = []
    if plan_steps:
        coords = []
        for step in plan_steps:
            osmid = pddl_to_osmid(step["pid"])
            if osmid not in G.nodes:
                continue
            d    = G.nodes[osmid]
            lat  = float(d["y"]); lon = float(d["x"])
            name = d.get("name", "") or d.get("ref", "") or str(osmid)
            if isinstance(name, list): name = name[0]
            coords.append([lat, lon])
            node_info.append((step["t"], name, step["act"], lat, lon))

        if len(coords) >= 2:
            folium.PolyLine(coords, color="#9b59b6", weight=6, opacity=0.92,
                            tooltip="Percorso PDDL — mappa base").add_to(m)
            for i in range(len(coords) - 1):
                mid = [(coords[i][0] + coords[i+1][0]) / 2,
                       (coords[i][1] + coords[i+1][1]) / 2]
                folium.Marker(mid, icon=folium.DivIcon(
                    html='<div style="font-size:13px;color:#9b59b6;font-weight:bold">▶</div>',
                    icon_size=(16, 16), icon_anchor=(8, 8))).add_to(m)
            for t, name, act, lat, lon in node_info:
                mins = int(t) // 60; secs = int(t) % 60
                if act == "start":
                    color, icon_n = "green", "play"
                    label = f"<b>START</b><br>{name}<br>t = 0s"
                elif act == "goal":
                    color, icon_n = "red", "stop"
                    label = f"<b>GOAL</b><br>{name}<br>t = {int(t)}s ({mins}min {secs}s)"
                else:
                    color, icon_n = "purple", "map-marker"
                    label = f"{name}<br>t = {int(t)}s"
                folium.Marker(
                    [lat, lon],
                    tooltip=label,
                    popup=folium.Popup(label, max_width=220),
                    icon=folium.Icon(color=color, icon=icon_n),
                ).add_to(m)

    # Info box (top-right)
    total_sec = int(node_info[-1][0]) if node_info else 0
    total_min = total_sec // 60; total_s = total_sec % 60
    n_tratte  = len([s for s in plan_steps if s["act"] in ("through", "goal")])
    sn = node_info[0][1]  if node_info else "—"
    gn = node_info[-1][1] if node_info else "—"
    route_block = (
        '<hr style="margin:4px 0">'
        f'<b>Da:</b> {sn}<br>'
        f'<b>A:</b> {gn}<br>'
        f'<b>Tempo PDDL:</b> {total_sec}s ({total_min}min {total_s}s)<br>'
        f'<b>Tratte:</b> {n_tratte}'
    ) if node_info else ""
    info_html = (
        '<div style="position:fixed;top:10px;right:10px;z-index:9999;'
        'background:white;padding:12px 16px;border-radius:8px;'
        'border:2px solid #9b59b6;font-size:12px;min-width:250px;line-height:1.8">'
        '<b style="color:#9b59b6">&#128663; Mappa Base Bologna</b><br>'
        '<span style="color:#888;font-size:11px">Rete viaria — speed-limit OSM originali</span><br>'
        '<hr style="margin:4px 0">'
        '<b>Congestione:</b> nessuna (baseline)<br>'
        f'<b>Nodi:</b> {G.number_of_nodes()} &nbsp; <b>Archi:</b> {G.number_of_edges()}'
        + route_block +
        '</div>'
    )
    m.get_root().html.add_child(folium.Element(info_html))

    # Legenda (bottom-left)
    route_row = '<br><span style="color:#9b59b6">━━</span> Percorso PDDL' if plan_steps else ""
    legend_html = (
        '<div style="position:fixed;bottom:30px;left:30px;z-index:9999;'
        'background:white;padding:12px 16px;border-radius:8px;'
        'border:1px solid #ccc;font-size:12px;line-height:2">'
        '<b>Bologna — rete viaria OSM (baseline)</b><br>'
        '<span style="color:#e74c3c">━━</span> primary &nbsp;'
        '<span style="color:#e67e22">━━</span> secondary &nbsp;'
        '<span style="color:#3498db">━━</span> tertiary'
        + route_row +
        f'<br><small>{G.number_of_nodes()} nodi · {G.number_of_edges()} archi</small>'
        '</div>'
    )
    m.get_root().html.add_child(folium.Element(legend_html))

    out_html = OUT_DIR / "base_map.html"
    m.save(str(out_html))
    sz = out_html.stat().st_size // 1024
    print(f"  Mappa: {out_html}  ({sz} KB)")

    print("\n[4/4] Apro nel browser …")
    webbrowser.open(f"file://{out_html.resolve()}")
    print("Fatto.")


if __name__ == "__main__":
    main()
