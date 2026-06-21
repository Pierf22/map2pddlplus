#!/usr/bin/env python3
"""
Esporta il grafo Bologna (primary/secondary/tertiary, tol=30m) in formato SUMO
e apre sumo-gui con sfondo OSM tile (openstreetmap).

Uso:
    python scripts/open_bologna_sumo.py
"""
from __future__ import annotations
import math
import subprocess
import sys
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, ElementTree, indent

import pyproj

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "01_osm_to_sumo"))

VENV_PY = "/home/pierfo/Documents/AutomatedPlanning/osmx/.venv/bin/python3"
OUT_DIR  = ROOT / "data" / "sumo_bologna"
OUT_DIR.mkdir(parents=True, exist_ok=True)

HIGHWAY_FILTER = '["highway"~"primary|secondary|tertiary"]'
LAT0, LON0     = 44.4941, 11.3437   # Piazza Maggiore
TOLERANCE      = 30                  # stesso usato per PDDL

# ── UTM 32N ────────────────────────────────────────────────────────────────
_proj = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:32632", always_xy=True)

def ll2xy(lat: float, lon: float) -> tuple[float, float]:
    x, y = _proj.transform(lon, lat)
    return round(x, 2), round(y, 2)

# ── EXPORT NODI ─────────────────────────────────────────────────────────────
def scrivi_nodi(G, path: Path) -> None:
    import osmnx as ox
    root = Element("nodes")
    for n, d in G.nodes(data=True):
        lat = float(d.get("y", 0)); lon = float(d.get("x", 0))
        x, y = ll2xy(lat, lon)
        SubElement(root, "node", {"id": str(n), "x": str(x), "y": str(y), "type": "priority"})
    tree = ElementTree(root)
    indent(tree, space="  ")
    with open(path, "wb") as f:
        tree.write(f, xml_declaration=True, encoding="utf-8")
    print(f"  nodi: {path.name}  ({G.number_of_nodes()} nodi)")

# ── EXPORT ARCHI ─────────────────────────────────────────────────────────────
def scrivi_archi(G, path: Path) -> None:
    root = Element("edges")
    seen = set()
    for u, v, k, d in G.edges(data=True, keys=True):
        if u == v: continue
        eid = f"{u}_{v}_{k}"
        if eid in seen: continue
        seen.add(eid)
        hw = d.get("highway", "secondary")
        if isinstance(hw, list): hw = hw[0]
        kph = float(d.get("speed_kph", 50) or 50)
        lanes = d.get("lanes", 1)
        try: lanes = int(lanes)
        except: lanes = 1
        nome = d.get("name", "")
        if isinstance(nome, list): nome = nome[0]
        attrs = {
            "id":       eid,
            "from":     str(u),
            "to":       str(v),
            "numLanes": str(max(1, lanes)),
            "speed":    str(round(kph / 3.6, 2)),
            "priority": "1",
        }
        if nome: attrs["name"] = nome
        SubElement(root, "edge", attrs)
    tree = ElementTree(root)
    indent(tree, space="  ")
    with open(path, "wb") as f:
        tree.write(f, xml_declaration=True, encoding="utf-8")
    print(f"  archi: {path.name}  ({len(seen)} archi)")

# ── GUI SETTINGS (sfondo OSM tile) ──────────────────────────────────────────
def scrivi_gui_settings(path: Path, cx: float, cy: float) -> None:
    xml = f"""<viewsettings>
  <viewport x="{cx:.2f}" y="{cy:.2f}" zoom="500"/>
  <background color="white" showGrid="0"
              tileServer="https://tile.openstreetmap.org/%d/%d/%d.png"
              tileZoomLevel="15"/>
  <edges laneEdgeMode="0" edgeColorMode="0"
         edgeColor="0.20,0.20,0.80" edgeScaleMode="0" edgeExaggeration="2.5"
         edge.showEVColor="false" edgeScaleExaggeration="1.0"
         minEdgeSize="1" edgesMinSize="1"/>
  <nodes nodeColor="0.90,0.10,0.10" nodeName.size="50"/>
</viewsettings>
"""
    path.write_text(xml)
    print(f"  gui-settings: {path.name}")

# ── SUMOCFG ──────────────────────────────────────────────────────────────────
def scrivi_sumocfg(path: Path, net: Path, gui: Path) -> None:
    xml = f"""<configuration>
  <input>
    <net-file value="{net.name}"/>
  </input>
  <gui_only>
    <gui-settings-file value="{gui.name}"/>
  </gui_only>
  <time>
    <begin value="0"/>
    <end value="3600"/>
  </time>
</configuration>
"""
    path.write_text(xml)
    print(f"  sumocfg: {path.name}")


def main() -> None:
    print("=" * 58)
    print("  BOLOGNA → SUMO")
    print("=" * 58)

    # ── download / cache via venv ─────────────────────────────
    print("[1/4] Download Bologna (cache osmnx) …")
    dl_script = f"""
import sys
sys.path.insert(0, "{ROOT}/scripts/01_osm_to_sumo")
import osmnx as ox, pickle
ox.settings.requests_kwargs = {{"verify": False}}
ox.settings.use_cache = True
ox.settings.log_console = False
G = ox.graph_from_place(
    "Bologna, Emilia-Romagna, Italy",
    network_type="drive",
    custom_filter='{HIGHWAY_FILTER}',
    retain_all=False, simplify=True,
)
G = ox.add_edge_speeds(G, fallback=50)
G = ox.add_edge_travel_times(G)
G_proj = ox.project_graph(G)
G_cons = ox.simplification.consolidate_intersections(
    G_proj, rebuild_graph=True, tolerance={TOLERANCE}, dead_ends=True
)
G_wgs = ox.project_graph(G_cons, to_crs="EPSG:4326")
import pickle
with open("{OUT_DIR}/graph.pkl", "wb") as f:
    pickle.dump(G_wgs, f)
print(f"nodi={{G_wgs.number_of_nodes()}} archi={{G_wgs.number_of_edges()}}")
"""
    r = subprocess.run([VENV_PY, "-c", dl_script], capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        print("ERRORE download:", r.stderr[-500:]); sys.exit(1)
    print(" ", r.stdout.strip())

    # ── carica graph.pkl ────────────────────────────────────────
    import pickle
    with open(OUT_DIR / "graph.pkl", "rb") as f:
        G = pickle.load(f)

    print(f"[2/4] Esporto SUMO plain-XML …")
    nod_path = OUT_DIR / "bologna.nod.xml"
    edg_path = OUT_DIR / "bologna.edg.xml"
    tll_path = OUT_DIR / "bologna.tll.xml"
    net_path = OUT_DIR / "bologna.net.xml"

    scrivi_nodi(G, nod_path)
    scrivi_archi(G, edg_path)
    tll_path.write_text('<?xml version="1.0" encoding="utf-8"?>\n<tlLogics/>\n')

    print("[3/4] netconvert …")
    cmd = [
        "netconvert",
        f"--node-files={nod_path}",
        f"--edge-files={edg_path}",
        f"--tllogic-files={tll_path}",
        f"--output-file={net_path}",
        "--geometry.remove",
        "--roundabouts.guess",
        "--junctions.join",
        "--lefthand", "false",
        "--no-warnings",
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        print("netconvert FALLITO:\n", r.stderr[-600:]); sys.exit(1)
    size_kb = net_path.stat().st_size // 1024
    print(f"  net.xml: {net_path.name}  ({size_kb} KB)")

    # Centro della rete in coordinate UTM per il viewport
    cx_sum = cy_sum = 0.0; count = 0
    for n, d in G.nodes(data=True):
        lat = float(d.get("y", LAT0)); lon = float(d.get("x", LON0))
        x, y = ll2xy(lat, lon)
        cx_sum += x; cy_sum += y; count += 1
    cx = cx_sum / count; cy = cy_sum / count

    gui_path = OUT_DIR / "bologna.gui.xml"
    cfg_path = OUT_DIR / "bologna.sumocfg"
    scrivi_gui_settings(gui_path, cx, cy)
    scrivi_sumocfg(cfg_path, net_path, gui_path)

    print(f"\n[4/4] Apro sumo-gui …")
    print(f"  Rete: {G.number_of_nodes()} nodi, {G.number_of_edges()} archi")
    print(f"  Sfondo OSM tile: openstreetmap.org")
    print()
    subprocess.Popen(["sumo-gui", "-c", str(cfg_path)])
    print("  sumo-gui aperto.")
    print()
    print("  TIP sfondo mappa:")
    print("    In sumo-gui: Edit → Edit Visualisation → Background")
    print("    oppure premi 'G' per griglia, 'B' per sfondo OSM.")


if __name__ == "__main__":
    main()
