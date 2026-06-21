#!/usr/bin/env python3
"""
test_bologna_large.py
=====================
Testa configurazioni di bbox grande (1-3 km) + delta alto (50-200 m)
per trovare una porzione VISIVAMENTE significativa del centro di Bologna
che ENHSP riesca comunque a risolvere.

Il problema vincitore viene salvato in pddl/problems/bologna_centro.pddl
e l'immagine OSMnx in pddl/problems/bologna_centro.png.
"""
import re
import subprocess
import sys
import time
from collections import deque
from pathlib import Path

ROOT    = Path(__file__).parent.parent
VENV_PY = "/home/pierfo/Documents/AutomatedPlanning/osmx/.venv/bin/python3"
ENHSP   = str(ROOT / "tools/enhsp-20.jar")
DOMAIN  = str(ROOT / "pddl/domain/domain.pddl")
OUT_DIR = ROOT / "data" / "test_bologna_large"
BEST_PDDL = ROOT / "pddl" / "problems" / "bologna_centro.pddl"
BEST_PNG  = ROOT / "pddl" / "problems" / "bologna_centro.png"

LAT0, LON0 = 44.4941, 11.3437   # Piazza Maggiore

# (label, dlat, dlon, delta_m)  —  approx area = 2*dlat*111000 m  ×  2*dlon*111000*0.72 m
CONFIGS = [
    # ~1 km raggio, delta crescente
    ("1km_d50",  0.0070, 0.0120, 50),
    ("1km_d75",  0.0070, 0.0120, 75),
    ("1km_d100", 0.0070, 0.0120, 100),
    # ~1.5 km raggio
    ("15k_d75",  0.0110, 0.0180, 75),
    ("15k_d100", 0.0110, 0.0180, 100),
    ("15k_d150", 0.0110, 0.0180, 150),
    # ~2 km raggio (tutto il centro storico)
    ("2km_d100", 0.0150, 0.0240, 100),
    ("2km_d150", 0.0150, 0.0240, 150),
    ("2km_d200", 0.0150, 0.0240, 200),
]

ENHSP_TIMEOUT = 180
GEN_TIMEOUT   = 240


def bbox_str(dlat, dlon):
    return f"{LAT0-dlat:.6f},{LON0-dlon:.6f},{LAT0+dlat:.6f},{LON0+dlon:.6f}"


def parse_adj_and_start(text):
    adj = {}
    for u, v in re.findall(r'\(adjacent (\S+) (\S+)\)', text):
        adj.setdefault(u, []).append(v)
    m = re.search(r'\(at c1 (\S+)\)', text)
    start = m.group(1) if m else None
    return adj, start


def bfs_reachable(adj, start):
    visited = {start}
    q = deque([start])
    while q:
        n = q.popleft()
        for nb in adj.get(n, []):
            if nb not in visited:
                visited.add(nb); q.append(nb)
    return visited


def bfs_dist(adj, start):
    dist = {start: 0}
    q = deque([start])
    while q:
        n = q.popleft()
        for nb in adj.get(n, []):
            if nb not in dist:
                dist[nb] = dist[n] + 1; q.append(nb)
    return dist


def inject_goal_metric(text, goal_node):
    if '(global-timer)' not in text:
        text = re.sub(
            r'(\(= \(segment-dist\s+c1\)\s+0\))',
            r'\1\n    (= (total-distance c1) 0)\n    (= (global-timer) 0)',
            text,
        )
    text = re.sub(
        r'\(:goal \(and.*?\)\)',
        f'(:goal (and\n    (at c1 {goal_node})\n  ))',
        text, flags=re.DOTALL,
    )
    if '(:metric' not in text:
        text = text.rstrip()
        if text.endswith(')'):
            text = text[:-1].rstrip() + '\n  (:metric minimize (global-timer))\n)'
    return text


def enhsp_solved(out):
    lo = out.lower()
    return "problem solved" in lo or "solution found" in lo or "; plan" in lo or "plan cost" in lo


def make_image(graphml_path, out_path, label):
    script = f"""
import osmnx as ox, matplotlib.pyplot as plt, matplotlib.patches as mpatches
from pathlib import Path
G = ox.load_graphml("{graphml_path}")
def is_true(v): return str(v).lower() == "true"
nc, ns = [], []
for n, d in G.nodes(data=True):
    if is_true(d.get("has_traffic_signal")):
        nc.append("#f5a623"); ns.append(120)
    elif is_true(d.get("has_stop")):
        nc.append("#e74c3c"); ns.append(80)
    else:
        nc.append("#4fc3f7"); ns.append(50)
fig, ax = ox.plot_graph(G, bgcolor="#1a1a2e", edge_color="#d0d0d0",
    edge_linewidth=1.4, edge_alpha=0.9, node_color=nc, node_size=ns,
    show=False, close=False, figsize=(14, 12))
ax.legend(handles=[
    mpatches.Patch(color="#4fc3f7", label="Strada"),
    mpatches.Patch(color="#f5a623", label="Semaforo"),
    mpatches.Patch(color="#e74c3c", label="Stop"),
], loc="upper right", facecolor="#1a1a2e", edgecolor="#aaaaaa", labelcolor="white", fontsize=11)
ax.set_title("{label}", color="white", fontsize=14, pad=14)
fig.savefig("{out_path}", dpi=150, bbox_inches="tight", facecolor="#1a1a2e")
plt.close(fig)
print("IMG OK")
"""
    r = subprocess.run([VENV_PY, "-c", script], capture_output=True, text=True, timeout=30)
    return "IMG OK" in r.stdout


def run_config(label, dlat, dlon, delta):
    run_dir = OUT_DIR / label
    run_dir.mkdir(parents=True, exist_ok=True)
    res = {"label": label, "status": "?", "n_reach": 0, "n_total": 0, "time_s": None}

    ns = dlat * 2 * 111000
    ew = dlon * 2 * 111000 * 0.72
    print(f"\n{'─'*64}")
    print(f"  {label}  area≈{ns:.0f}m×{ew:.0f}m  delta={delta}m")
    print(f"{'─'*64}")

    # ── 1. generate_map ──
    cmd1 = [VENV_PY, "-u",
            str(ROOT / "scripts/01_osm_to_sumo/generate_map.py"),
            "--bbox", bbox_str(dlat, dlon),
            "--output-dir", str(run_dir),
            "--simplify-delta", str(delta)]
    print("  [1/3] generate_map …", flush=True)
    try:
        r1 = subprocess.run(cmd1, capture_output=True, text=True, timeout=GEN_TIMEOUT)
    except subprocess.TimeoutExpired:
        print("  TIMEOUT"); res["status"] = "map_timeout"; return res
    if r1.returncode != 0:
        print(f"  FAILED: {(r1.stdout+r1.stderr)[-300:]}"); res["status"] = "map_failed"; return res
    for ln in r1.stdout.splitlines():
        if any(k in ln for k in ("ophois", "Nodi", "nodi")):
            print(f"    {ln.rstrip()}")

    # ── 2. xml_to_pddl ──
    nod_xml  = run_dir / "current.nod.xml"
    graphml  = run_dir / "mappa_arricchita.graphml"
    raw_pddl = run_dir / "problem_raw.pddl"
    cmd2 = [VENV_PY, "-u",
            str(ROOT / "scripts/02_sumo_to_pddl/xml_to_pddl.py"),
            str(nod_xml), "--output", str(raw_pddl)]
    if graphml.exists():
        cmd2 += ["--graphml", str(graphml)]
    print("  [2/3] xml_to_pddl …", flush=True)
    try:
        r2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=90)
    except subprocess.TimeoutExpired:
        res["status"] = "pddl_timeout"; return res
    if r2.returncode != 0:
        print(f"  FAILED: {(r2.stdout+r2.stderr)[-200:]}"); res["status"] = "pddl_failed"; return res

    # ── 3. BFS + goal ──
    raw = raw_pddl.read_text()
    adj, start = parse_adj_and_start(raw)
    if not start:
        res["status"] = "no_start"; return res

    reachable = bfs_reachable(adj, start)
    dist_map  = bfs_dist(adj, start)
    n_reach   = len(reachable)
    res["n_reach"] = n_reach
    res["n_total"] = len(adj)
    print(f"  Nodi raggiungibili: {n_reach}  (su {len(adj)} totali)  start={start}")

    if n_reach < 3:
        print("  Troppo pochi nodi raggiungibili."); res["status"] = "too_small"; return res

    # Scegli goal: nodo raggiungibile con massima distanza BFS (escludendo start)
    goal_node = max(
        (n for n in reachable if n != start),
        key=lambda n: dist_map.get(n, 0)
    )
    print(f"  Goal (dist={dist_map[goal_node]}): {goal_node}", flush=True)

    final_text = inject_goal_metric(raw, goal_node)
    final_pddl = run_dir / "problem_final.pddl"
    final_pddl.write_text(final_text)

    # ── 4. ENHSP (WAStar + hadd) ──
    print(f"  [3/3] ENHSP WAStar+hadd (timeout={ENHSP_TIMEOUT}s) …", flush=True)
    cmd3 = ["java", "-jar", ENHSP,
            "-o", DOMAIN, "-f", str(final_pddl),
            "-s", "WAStar", "-h", "hadd"]
    t0 = time.time()
    try:
        r3 = subprocess.run(cmd3, capture_output=True, text=True, timeout=ENHSP_TIMEOUT)
        elapsed = round(time.time() - t0, 1)
        res["time_s"] = elapsed
        out = r3.stdout + r3.stderr
        if enhsp_solved(out):
            res["status"] = "SOLVED"
            print(f"  *** SOLVED in {elapsed}s ***")
            (run_dir / "plan.txt").write_text(out)
            res["final_pddl"] = str(final_pddl)
            res["graphml"]    = str(graphml)
            res["goal_node"]  = goal_node
            res["start_node"] = start
            res["elapsed"]    = elapsed
        elif "unsolvable" in out.lower():
            res["status"] = "unsolvable"; print(f"  UNSOLVABLE ({elapsed}s)")
        else:
            res["status"] = "no_plan"; print(f"  No plan ({elapsed}s)")
            for l in [l for l in out.splitlines() if l.strip()][-4:]:
                print(f"    {l}")
    except subprocess.TimeoutExpired:
        res["status"] = "timeout"; res["time_s"] = ENHSP_TIMEOUT
        print(f"  TIMEOUT ({ENHSP_TIMEOUT}s)")

    return res


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("=" * 64)
    print("  TEST BOLOGNA LARGE — centro storico completo")
    print("=" * 64)

    results = []
    winner  = None

    for label, dlat, dlon, delta in CONFIGS:
        r = run_config(label, dlat, dlon, delta)
        results.append(r)
        if r["status"] == "SOLVED":
            winner = r
            break

    # ── Summary ──
    print("\n" + "=" * 64)
    print(f"  {'Config':<14} {'Reach':>5} {'Tot':>5} {'Status':<14} {'Tempo':>8}")
    print("  " + "─" * 50)
    for r in results:
        t = f"{r['time_s']}s" if r["time_s"] else "—"
        print(f"  {r['label']:<14} {r['n_reach']:>5} {r['n_total']:>5} {r['status']:<14} {t:>8}")

    if winner:
        # Copy PDDL
        BEST_PDDL.write_text(Path(winner["final_pddl"]).read_text())
        print(f"\n  PDDL salvato: {BEST_PDDL}")

        # Generate image
        ns = [c for c in CONFIGS if c[0] == winner["label"]][0]
        dlat, dlon, delta = ns[1], ns[2], ns[3]
        img_label = (f"Bologna centro storico — bbox≈{dlat*2*111000:.0f}m×{dlon*2*111000*0.72:.0f}m"
                     f"  delta={delta}m  ({winner['n_reach']} nodi raggiungibili)")
        ok = make_image(winner["graphml"], str(BEST_PNG), img_label)
        if ok:
            print(f"  Immagine salvata: {BEST_PNG}")

        print(f"\n  Start: {winner['start_node']}")
        print(f"  Goal : {winner['goal_node']}")
        print(f"  Tempo simulato: {winner['elapsed']}s")

        plan_file = Path(winner["final_pddl"]).parent / "plan.txt"
        if plan_file.exists():
            plan_lines = [l for l in plan_file.read_text().splitlines()
                          if l.strip() and ("drive" in l or "stop" in l or "Plan" in l or "Metric" in l)]
            print(f"\n  Piano ({len(plan_lines)} azioni drive/stop):")
            for l in plan_lines[:15]:
                print(f"    {l}")
            if len(plan_lines) > 15:
                print(f"    ... +{len(plan_lines)-15} azioni")
    else:
        print("\n  Nessuna configurazione risolta. Prova delta più alti.")


if __name__ == "__main__":
    main()
