#!/usr/bin/env python3
"""
generate_bologna_centro.py
==========================
Scarica il centro storico di Bologna una volta sola da OSM, poi prova
diversi delta di semplificazione ophois in memoria.

Per ogni delta:
  - applica ophois sul grafo originale (nessun re-download)
  - genera il PDDL+ problem direttamente dal grafo NetworkX
  - esegue ENHSP (WAStar + hadd)
  - se risolto → salva pddl e immagine in pddl/problems/ e termina

Config:
  Place:  "Centro storico di Bologna"
  Centro: Piazza Maggiore  44.4941 N  11.3437 E
"""
import sys, re, math, unicodedata, subprocess, time, random
from collections import deque
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "01_osm_to_sumo"))
from ophois_simplify import ophois_simplify

import osmnx as ox
import networkx as nx
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

# ─── CONFIG ──────────────────────────────────────────────────────────────────
# ── start / goal personalizzati (lat/lon) ────────────────────────────────────
# None = comportamento default (start vicino a LAT0/LON0, goal BFS-based)
START_LATLON = (44.4980, 11.2947)   # Via della Barca (periferia ovest)
GOAL_LATLON  = (44.5108, 11.3843)   # Via del Pilastro (periferia nord-est)

LAT0, LON0 = 44.4941, 11.3437      # Piazza Maggiore (centro mappa)

TOLERANCES = [0]   # 0 = raw OSM (1301 nodi)

# Filtro OSM: solo strade primarie/secondarie per coprire tutta Bologna
# (scaricano veloce e coprono la città intera a scala urbana)
HIGHWAY_FILTER = '["highway"~"primary|secondary|tertiary"]'

ENHSP_JAR = str(ROOT / "tools/enhsp-20.jar")
DOMAIN    = str(ROOT / "pddl/domain/domain.pddl")
BEST_PDDL = ROOT / "pddl" / "problems" / "bologna_centro.pddl"
BEST_PNG  = ROOT / "pddl" / "problems" / "bologna_centro.png"

ENHSP_TIMEOUT = 600   # secondi per run ENHSP

# ─── HELPERS ──────────────────────────────────────────────────────────────────

def sanitize(name: str, maxlen: int = 30) -> str:
    name = unicodedata.normalize("NFD", name)
    name = "".join(c for c in name if unicodedata.category(c) != "Mn")
    name = "".join(c if c.isalnum() else "_" for c in name.lower())
    while "__" in name:
        name = name.replace("__", "_")
    return name.strip("_")[:maxlen]


def is_true(v) -> bool:
    return str(v).lower() == "true"


def node_label(G, n) -> str:
    d = G.nodes[n]
    osmid = str(d.get("osmid", n))
    # Collect street names from adjacent edges
    names = set()
    for _, _, edata in list(G.out_edges(n, data=True)) + list(G.in_edges(n, data=True)):
        raw = edata.get("name", "") or ""
        if isinstance(raw, list):
            raw = raw[0] if raw else ""
        if raw:
            names.add(sanitize(str(raw)))
    street = next(iter(sorted(names)), "")
    # semafori disabilitati nel dominio — tutti i nodi sono "st"
    return f"st{osmid}_{street}" if street else f"st{osmid}"


def bfs_dist(adj: dict, start: str) -> dict:
    dist = {start: 0}
    q = deque([start])
    while q:
        n = q.popleft()
        for nb in adj.get(n, []):
            if nb not in dist:
                dist[nb] = dist[n] + 1
                q.append(nb)
    return dist


def generate_pddl(G: nx.MultiDiGraph, id_map: dict,
                  south=0.0, north=0.0, west=0.0, east=0.0,
                  ns_km=0.0, ew_km=0.0,
                  start_id: str = None, goal_id: str = None) -> str:
    """Build PDDL+ problem text from the simplified NetworkX graph."""
    # Tutti i nodi sono street (semafori disabilitati nel dominio)
    streets = list(G.nodes())

    # Objects
    st_ids = " ".join(id_map[n] for n in streets)
    obj_lines = [f"    {st_ids} - street", "    c1 - car"]

    # Start node: usa quello passato, altrimenti il primo
    start_node = start_id if start_id else id_map[streets[0]]

    init = []
    init.append("; --- adjacency ---")
    for u, v, _ in G.edges(keys=True):
        if u in id_map and v in id_map:
            init.append(f"(adjacent {id_map[u]} {id_map[v]})")

    # (semafori rimossi)

    init.append("")
    init.append("; --- distances (m) ---")
    seen_dist: set = set()
    for u, v, edata in G.edges(data=True):
        if (u, v) not in seen_dist and u in id_map and v in id_map:
            seen_dist.add((u, v))
            length = round(float(edata.get("length", 1.0)), 2)
            init.append(f"(= (distance {id_map[u]} {id_map[v]}) {length})")

    init.append("")
    init.append("; --- speed limits per arc (m/s) ---")
    seen_spd: set = set()
    for u, v, edata in G.edges(data=True):
        if (u, v) not in seen_spd and u in id_map and v in id_map:
            seen_spd.add((u, v))
            kph = float(edata.get("speed_kph", 30.0) or 30.0)
            ms  = round(kph / 3.6, 3)
            init.append(f"(= (speed-limit {id_map[u]} {id_map[v]}) {ms})")

    init.append("")
    init.append("; --- stop signs ---")
    for n in G.nodes():
        if is_true(G.nodes[n].get("has_stop")) and n in id_map:
            init.append(f"(has-stop {id_map[n]})")

    init.append("")
    init.append("; --- car ---")
    init.append(f"(at c1 {start_node})")
    init.append("(= (speed          c1)  0)")
    init.append("(= (distance-moved c1)  0)")
    init.append("(= (segment-dist   c1)  0)")
    init.append("(= (total-distance c1)  0)")
    init.append("(= (global-timer)       0)")

    init_block = "\n    ".join(init)
    obj_block  = "\n".join(obj_lines)

    return f"""\
; Bologna centro storico — PDDL+ problem
; Centro: {LAT0} N  {LON0} E  (Piazza Maggiore)
; Sorgente: data/graphml/mappa_arricchita.graphml
; Bbox:   S={south:.6f} W={west:.6f} N={north:.6f} E={east:.6f}
; Area:   ~{ns_km:.1f} km N-S x {ew_km:.1f} km E-W
; Nodi:   {G.number_of_nodes()} (semafori disabilitati)
; Start:  {start_node}
(define (problem bologna-centro)
  (:domain urban-traffic)
  (:objects
{obj_block}
  )
  (:init
    {init_block}
  )
  (:goal (and
    (at c1 GOAL_PLACEHOLDER)
  ))
  (:metric minimize (global-timer))
)
"""


def run_enhsp(pddl_path: str) -> tuple[bool, float, str]:
    cmd = ["java", "-jar", ENHSP_JAR, "-o", DOMAIN, "-f", pddl_path,
           "-s", "WAStar", "-wh", "1.0", "-h", "hmax"]
    t0 = time.time()
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=ENHSP_TIMEOUT)
        elapsed = round(time.time() - t0, 1)
        out = r.stdout + r.stderr
        lo  = out.lower()
        solved = "problem solved" in lo or "; plan" in lo or "plan cost" in lo
        return solved, elapsed, out
    except subprocess.TimeoutExpired:
        return False, ENHSP_TIMEOUT, "TIMEOUT"


def save_image(G: nx.MultiDiGraph, out_path: Path, delta: int, n_reach: int) -> None:
    # Tutti nodi sono street (semafori disabilitati)
    nc = ["#4fc3f7"] * G.number_of_nodes()
    ns = [70] * G.number_of_nodes()

    fig, ax = ox.plot_graph(
        G, bgcolor="#1a1a2e",
        edge_color="#d0d0d0", edge_linewidth=1.4, edge_alpha=0.9,
        node_color=nc, node_size=ns,
        show=False, close=False, figsize=(14, 12),
    )
    handles = [mpatches.Patch(color="#4fc3f7", label="Intersezione")]
    ax.legend(handles=handles, loc="upper right",
              facecolor="#1a1a2e", edgecolor="#888", labelcolor="white", fontsize=11)
    title = (f"Bologna — rete viaria urbana (primary/secondary/tertiary)\n"
             f"consolidate tolerance={delta}m  |  {G.number_of_nodes()} nodi  |  {n_reach} raggiungibili")
    ax.set_title(title, color="white", fontsize=13, pad=14)
    fig.savefig(str(out_path), dpi=150, bbox_inches="tight", facecolor="#1a1a2e")
    plt.close(fig)
    print(f"  Immagine: {out_path}  ({out_path.stat().st_size//1024} KB)")


# ─── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    print("=" * 66)
    print("  BOLOGNA CITTÀ — genera problema PDDL+ risolvibile")
    print("=" * 66)
    print(f"  Centro:  {LAT0}°N  {LON0}°E  (Piazza Maggiore)")
    print(f"  Area:    Comune di Bologna (strade primary/secondary/tertiary)")
    print(f"  Tolerance: {TOLERANCES} m")

    # ── 1. Download Bologna — solo strade urbane (primary/secondary/tertiary) ──
    print(f"\n[1/3] Download Bologna (strade primarie/secondarie/terziarie) …", flush=True)
    ox.settings.requests_kwargs = {"verify": False}
    ox.settings.log_console     = False
    ox.settings.use_cache       = True
    t0 = time.time()
    for attempt in range(3):
        try:
            G_wgs = ox.graph_from_place(
                "Bologna, Emilia-Romagna, Italy",
                network_type="drive",
                custom_filter=HIGHWAY_FILTER,
                retain_all=False,
                simplify=True,
            )
            break
        except Exception as e:
            if attempt < 2:
                print(f"  Errore (tentativo {attempt+1}): {type(e).__name__} — riprovo in 20s…", flush=True)
                time.sleep(20)
            else:
                raise
    G_wgs = ox.add_edge_speeds(G_wgs, fallback=50)
    G_wgs = ox.add_edge_travel_times(G_wgs)
    print(f"  Download: {time.time()-t0:.0f}s", flush=True)

    # Aggiungi speed_kph se mancante (necessario per il PDDL)
    for u, v, k, edata in G_wgs.edges(data=True, keys=True):
        if "speed_kph" not in edata:
            edata["speed_kph"] = float(edata.get("maxspeed", 50) or 50)

    # Bbox in WGS84 per i commenti
    lats = [float(d["y"]) for _, d in G_wgs.nodes(data=True)]
    lons = [float(d["x"]) for _, d in G_wgs.nodes(data=True)]
    SOUTH = min(lats); NORTH = max(lats)
    WEST  = min(lons); EAST  = max(lons)
    ns_km = (NORTH - SOUTH) * 111.0
    ew_km = (EAST  - WEST)  * 111.0 * math.cos(math.radians(LAT0))

    print(f"  Grafo WGS84: {G_wgs.number_of_nodes()} nodi, {G_wgs.number_of_edges()} archi")
    print(f"  Area: {ns_km:.1f} km N-S × {ew_km:.1f} km E-W")

    # Proietta in UTM (m) — richiesto da consolidate_intersections
    print(f"  Proietto in UTM …", flush=True)
    G_proj = ox.project_graph(G_wgs)
    print(f"  Caricato e proiettato in {time.time()-t0:.1f}s", flush=True)

    # ── 2. Consolidate intersections con tolerance crescente ──────────────────
    print(f"\n[2/3] Provo tolerance = {TOLERANCES} m (consolidate_intersections) …\n")

    tmp_dir = ROOT / "data" / "bologna_centro_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    for tol in TOLERANCES:
        print(f"  {'─'*60}")
        print(f"  tolerance = {tol} m", flush=True)

        # Consolida intersezioni vicine (tol=0 → raw OSM, nessuna fusione)
        if tol == 0:
            G = ox.project_graph(G_proj, to_crs="EPSG:4326")
        else:
            G_cons = ox.simplification.consolidate_intersections(
                G_proj,
                rebuild_graph=True,
                tolerance=tol,
                dead_ends=True,
            )
            G = ox.project_graph(G_cons, to_crs="EPSG:4326")

        # Annota semafori: il nodo ha highway=traffic_signals se almeno uno dei merged lo era
        for n, d in G.nodes(data=True):
            hw = d.get("highway", "")
            if isinstance(hw, list):
                d["has_traffic_signal"] = str("traffic_signals" in hw)
            else:
                d["has_traffic_signal"] = str(hw == "traffic_signals")
            d["has_stop"] = "False"

        # Assicura speed_kph e length numerici
        for u, v, k, edata in G.edges(data=True, keys=True):
            try:
                edata["speed_kph"] = float(edata.get("speed_kph") or edata.get("maxspeed") or 30)
            except (ValueError, TypeError):
                edata["speed_kph"] = 30.0
            try:
                edata["length"] = float(edata.get("length") or 1.0)
            except (ValueError, TypeError):
                edata["length"] = 1.0

        # Componente connessa più grande
        import networkx as _nx
        if G.number_of_nodes() == 0:
            print("  Nessun nodo — skip"); continue
        largest_cc = max(_nx.weakly_connected_components(G), key=len)
        G = G.subgraph(largest_cc).copy()
        n_tot = G.number_of_nodes()
        print(f"  Nodi dopo consolidamento: {n_tot}", flush=True)

        # Build PDDL id map
        id_map = {n: node_label(G, n) for n in G.nodes()}

        def nearest_node(lat_target, lon_target):
            """Nodo del grafo più vicino alle coordinate date."""
            best, best_d = None, float("inf")
            for n, d in G.nodes(data=True):
                lat = float(d.get("y", 0)); lon = float(d.get("x", 0))
                dlat = math.radians(lat - lat_target)
                dlon = math.radians(lon - lon_target)
                a = (math.sin(dlat/2)**2 +
                     math.cos(math.radians(lat_target)) *
                     math.cos(math.radians(lat)) *
                     math.sin(dlon/2)**2)
                dist_m = 6371000 * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
                if dist_m < best_d:
                    best, best_d = n, dist_m
            return best, best_d

        # Start e goal da coordinate personalizzate
        start_n, start_dist = nearest_node(*START_LATLON)
        goal_n,  goal_dist  = nearest_node(*GOAL_LATLON)
        start_id = id_map[start_n]
        goal_id  = id_map[goal_n]

        start_name = G.nodes[start_n].get("name", str(start_n))
        goal_name  = G.nodes[goal_n].get("name", str(goal_n))
        if isinstance(start_name, list): start_name = start_name[0]
        if isinstance(goal_name,  list): goal_name  = goal_name[0]
        print(f"  Start: {start_id}  (a {start_dist:.0f}m da Via della Barca)")
        print(f"  Goal:  {goal_id}   (a {goal_dist:.0f}m da Via del Pilastro)")

        adj_map: dict[str, list[str]] = {}
        for u, v in G.edges():
            if u in id_map and v in id_map:
                adj_map.setdefault(id_map[u], []).append(id_map[v])

        dist_map  = bfs_dist(adj_map, start_id)
        reachable = set(dist_map.keys())
        n_reach   = len(reachable)
        bfs_to_goal = dist_map.get(goal_id, -1)

        print(f"  Raggiungibili: {n_reach}  |  BFS start→goal: {bfs_to_goal}")

        if bfs_to_goal < 0:
            print("  Goal non raggiungibile dallo start — skip"); continue
        if n_reach < 4:
            print("  Troppo pochi nodi raggiungibili — skip"); continue

        # Genera PDDL
        pddl_text = generate_pddl(G, id_map,
                                  south=SOUTH, north=NORTH, west=WEST, east=EAST,
                                  ns_km=ns_km, ew_km=ew_km,
                                  start_id=start_id, goal_id=goal_id)
        pddl_text = pddl_text.replace("GOAL_PLACEHOLDER", goal_id)
        pddl_path = tmp_dir / f"bologna_tol{tol}.pddl"
        pddl_path.write_text(pddl_text)

        # ENHSP
        print(f"  ENHSP WAStar+hadd (timeout={ENHSP_TIMEOUT}s) …", flush=True)
        solved, elapsed, out = run_enhsp(str(pddl_path))

        if solved:
            print(f"\n  *** RISOLTO in {elapsed}s! ***")

            # Salva PDDL e piano
            BEST_PDDL.write_text(pddl_text)
            print(f"  PDDL salvato: {BEST_PDDL}")
            BEST_PLAN = ROOT / "pddl" / "problems" / "bologna_centro.plan"
            BEST_PLAN.write_text(out)
            print(f"  Piano salvato: {BEST_PLAN}")

            # Salva immagine
            print(f"\n[3/3] Generazione immagine OSMnx …")
            save_image(G, BEST_PNG, tol, n_reach)

            # Piano
            plan_lines = [l for l in out.splitlines()
                          if l.strip() and any(k in l for k in ("drive", "stop", "Plan", "Metric", "Elapsed"))]
            print(f"\n  Piano ({len([l for l in plan_lines if 'drive' in l or 'stop' in l])} azioni):")
            for l in plan_lines[:18]:
                print(f"    {l}")
            if len(plan_lines) > 18:
                print(f"    …")

            print(f"\n{'='*66}")
            print(f"  CONFIGURAZIONE VINCENTE")
            print(f"{'='*66}")
            print(f"  Sorgente: data/graphml/mappa_arricchita.graphml (3km×3km)")
            print(f"  Bbox:    {ns_km:.1f}km N-S × {ew_km:.1f}km E-W")
            print(f"  Coord:   S={SOUTH:.6f} W={WEST:.6f} N={NORTH:.6f} E={EAST:.6f}")
            print(f"  Tolerance: {tol} m (consolidate_intersections)")
            print(f"  Nodi:    {n_tot} totali, {n_reach} raggiungibili")
            print(f"  Start:   {start_id}")
            print(f"  Goal:    {goal_id}  (dist BFS = {dist_map[goal_id]})")
            print(f"  Tempo simulato: {elapsed}s")
            return

        else:
            status = "TIMEOUT" if elapsed >= ENHSP_TIMEOUT else "no piano"
            print(f"  {status} ({elapsed}s)")

    print("\n  Nessuna tolerance ha prodotto una soluzione. Prova tolerance più alte.")


if __name__ == "__main__":
    main()
