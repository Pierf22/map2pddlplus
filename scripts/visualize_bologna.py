#!/usr/bin/env python3
"""
Visualizza la rete viaria di Bologna su mappa OpenStreetMap interattiva.
Opzionalmente sovrappone il percorso pianificato da ENHSP.

Uso:
    python scripts/visualize_bologna.py
    python scripts/visualize_bologna.py --plan pddl/problems/bologna_centro.plan
    python scripts/visualize_bologna.py --plan mio_piano.txt --out output.html
"""
import argparse
import json
import os
import re
import sys
import webbrowser
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "01_osm_to_sumo"))

VENV_SITE = "/home/pierfo/Documents/AutomatedPlanning/osmx/.venv/lib64/python3.14/site-packages"
sys.path.insert(0, VENV_SITE)

HIGHWAY_FILTER = '["highway"~"primary|secondary|tertiary"]'
LAT0, LON0     = 44.4941, 11.3437
DEFAULT_OUT    = ROOT / "pddl" / "problems" / "bologna_osm.html"


# ── PARSING PIANO ENHSP ───────────────────────────────────────────────────────

def parse_plan(plan_text: str) -> list[dict]:
    """Estrae la sequenza di nodi dal piano ENHSP come lista di dict."""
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
            # stop-at-destination ha solo un arg dopo c1
            raw.append({"t": t, "pid": arg1, "act": "goal"})

    # deduplicazione: nodi consecutivi uguali → tieni quello con act più importante
    # priorità: goal > start > through > enter
    priority = {"goal": 4, "start": 3, "through": 2, "enter": 1}
    steps = []
    for s in raw:
        if steps and steps[-1]["pid"] == s["pid"]:
            if priority.get(s["act"], 0) > priority.get(steps[-1]["act"], 0):
                steps[-1] = s   # sostituisce con act più importante
        else:
            steps.append(s)
    return steps


def pddl_to_osmid(pddl_id: str):
    """'st82550591_strada_maggiore' → 82550591"""
    stripped = pddl_id[2:] if pddl_id.startswith("st") else pddl_id
    numeric  = stripped.split("_")[0]
    try:
        return int(numeric)
    except ValueError:
        return stripped


# ── COSTRUZIONE MAPPA ─────────────────────────────────────────────────────────

def build_map(plan_steps: list | None, out_path: Path) -> None:
    import osmnx as ox
    import folium

    ox.settings.requests_kwargs = {"verify": False}
    ox.settings.use_cache       = True
    ox.settings.log_console     = False

    print("  Download grafo Bologna (cache) …")
    G = ox.graph_from_place(
        "Bologna, Emilia-Romagna, Italy",
        network_type="drive",
        custom_filter=HIGHWAY_FILTER,
        retain_all=False, simplify=True,
    )

    m = folium.Map(location=[LAT0, LON0], zoom_start=14, tiles="OpenStreetMap")

    # ── strade ────────────────────────────────────────────────────────────────
    color_hw  = {"primary": "#e74c3c", "secondary": "#e67e22", "tertiary": "#3498db"}
    weight_hw = {"primary": 3.5, "secondary": 2.5, "tertiary": 1.8}

    for u, v, data in G.edges(data=True):
        n1 = G.nodes[u]; n2 = G.nodes[v]
        lat1, lon1 = float(n1["y"]), float(n1["x"])
        lat2, lon2 = float(n2["y"]), float(n2["x"])
        name = data.get("name", "")
        if isinstance(name, list): name = name[0]
        hw = data.get("highway", "tertiary")
        if isinstance(hw, list): hw = hw[0]
        hw = hw.replace("_link", "")
        folium.PolyLine(
            [[lat1, lon1], [lat2, lon2]],
            color=color_hw.get(hw, "#95a5a6"),
            weight=weight_hw.get(hw, 1.5),
            opacity=0.60,
            tooltip=f"{name} ({hw})" if name else hw,
        ).add_to(m)

    # ── percorso PDDL ─────────────────────────────────────────────────────────
    if plan_steps:
        coords     = []
        node_info  = []   # (t, name, act, lat, lon)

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
            # linea percorso
            folium.PolyLine(
                coords,
                color="#9b59b6", weight=6, opacity=0.92,
                tooltip="Percorso PDDL",
            ).add_to(m)

            # frecce intermedie
            for i in range(len(coords) - 1):
                mid = [(coords[i][0] + coords[i+1][0]) / 2,
                       (coords[i][1] + coords[i+1][1]) / 2]
                folium.Marker(
                    mid,
                    icon=folium.DivIcon(
                        html='<div style="font-size:13px;color:#9b59b6;font-weight:bold">▶</div>',
                        icon_size=(16, 16), icon_anchor=(8, 8),
                    ),
                ).add_to(m)

            # marker nodi
            for t, name, act, lat, lon in node_info:
                mins = int(t) // 60; secs = int(t) % 60
                if act == "start":
                    color = "green"; icon_n = "play"
                    label = f"<b>START</b><br>{name}<br>t = 0s"
                elif act == "goal":
                    color = "red"; icon_n = "stop"
                    label = f"<b>GOAL</b><br>{name}<br>t = {int(t)}s ({mins}min {secs}s)"
                else:
                    color = "purple"; icon_n = "map-marker"
                    label = f"{name}<br>t = {int(t)}s"
                folium.Marker(
                    [lat, lon],
                    tooltip=label,
                    popup=folium.Popup(label, max_width=220),
                    icon=folium.Icon(color=color, icon=icon_n),
                ).add_to(m)

            # info box percorso (angolo in alto a destra)
            total_sec  = int(node_info[-1][0])
            total_min  = total_sec // 60; total_s = total_sec % 60
            n_tratte   = len([s for s in plan_steps if s["act"] in ("through", "goal")])
            start_name = node_info[0][1]
            goal_name  = node_info[-1][1]
            route_html = (
                '<div style="position:fixed;top:10px;right:10px;z-index:9999;'
                'background:white;padding:12px 16px;border-radius:8px;'
                'border:2px solid #9b59b6;font-size:12px;min-width:230px;line-height:1.8">'
                '<b style="color:#9b59b6">&#128663; Percorso PDDL</b><br>'
                '<hr style="margin:4px 0">'
                f'<b>Da:</b> {start_name}<br>'
                f'<b>A:</b> {goal_name}<br>'
                f'<b>Tempo simulato:</b> {total_sec}s ({total_min}min {total_s}s)<br>'
                f'<b>Tratte:</b> {n_tratte}'
                '</div>'
            )
            m.get_root().html.add_child(folium.Element(route_html))

    # ── legenda ───────────────────────────────────────────────────────────────
    route_legend = '<br><span style="color:#9b59b6">━━</span> percorso PDDL' if plan_steps else ""
    legend_html = (
        '<div style="position:fixed;bottom:30px;left:30px;z-index:9999;'
        'background:white;padding:12px 16px;border-radius:8px;'
        'border:1px solid #ccc;font-size:12px;line-height:2">'
        '<b>Bologna — rete viaria OSM</b><br>'
        '<span style="color:#e74c3c">━━</span> primary &nbsp;'
        '<span style="color:#e67e22">━━</span> secondary &nbsp;'
        '<span style="color:#3498db">━━</span> tertiary'
        + route_legend +
        f'<br><small>{G.number_of_nodes()} nodi · {G.number_of_edges()} archi</small>'
        '</div>'
    )
    m.get_root().html.add_child(folium.Element(legend_html))

    m.save(str(out_path))
    print(f"  Mappa salvata: {out_path}  ({out_path.stat().st_size // 1024} KB)")


# ── MAIN ──────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="Visualizza Bologna + percorso PDDL su OSM")
    parser.add_argument("--plan", type=Path, default=None,
                        help="File piano ENHSP (es. pddl/problems/bologna_centro.plan)")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT,
                        help=f"HTML di output (default: {DEFAULT_OUT.name})")
    args = parser.parse_args()

    plan_steps = None
    if args.plan:
        if not args.plan.exists():
            print(f"Errore: piano non trovato: {args.plan}", file=sys.stderr)
            sys.exit(1)
        plan_steps = parse_plan(args.plan.read_text())
        n = len(plan_steps)
        if n:
            print(f"Piano: {n} nodi letti da '{args.plan.name}'")
        else:
            print(f"Attenzione: nessuna azione trovata in '{args.plan.name}'")

    build_map(plan_steps, args.out)
    print("Apro nel browser …")
    webbrowser.open(f"file://{args.out.resolve()}")


if __name__ == "__main__":
    main()
