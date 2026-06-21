#!/usr/bin/env python3
"""
test_bologna.py
===============
Testa diverse combinazioni (bbox size × simplify delta) attorno al centro di Bologna,
inietta goal + metriche nel PDDL generato e verifica se ENHSP trova una soluzione.

Il problema vincitore viene salvato in pddl/problems/bologna_centro.pddl.

Uso:
  python scripts/test_bologna.py
"""
import re
import subprocess
import sys
import time
from pathlib import Path

# ─── paths ───────────────────────────────────────────────────────────────────
ROOT     = Path(__file__).parent.parent
VENV_PY  = "/home/pierfo/Documents/AutomatedPlanning/osmx/.venv/bin/python3"
ENHSP    = str(ROOT / "tools/enhsp-20.jar")
DOMAIN   = str(ROOT / "pddl/domain/domain.pddl")
OUT_DIR  = ROOT / "data" / "test_bologna"
BEST_OUT = ROOT / "pddl" / "problems" / "bologna_centro.pddl"

# ─── Bologna — Piazza Maggiore ────────────────────────────────────────────────
LAT0, LON0 = 44.4941, 11.3437

# (label, half_dlat, half_dlon)  — approx metres = dlat*111000, dlon*111000*cos(lat)
SIZES = [
    ("xs",  0.0009, 0.0014),   # ~100m × 104m
    ("s",   0.0014, 0.0022),   # ~155m × 162m
    ("m",   0.0020, 0.0032),   # ~222m × 236m
    ("l",   0.0028, 0.0045),   # ~311m × 333m
]

DELTAS = [0, 10, 20, 30]

ENHSP_TIMEOUT = 90   # seconds per ENHSP run
GEN_TIMEOUT   = 180  # seconds for map generation

# ─── helpers ─────────────────────────────────────────────────────────────────

def bbox_str(dlat, dlon):
    return f"{LAT0-dlat:.6f},{LON0-dlon:.6f},{LAT0+dlat:.6f},{LON0+dlon:.6f}"


def parse_problem(text: str):
    """
    Returns (all_node_ids, start_node) from a generated PDDL problem.
    Node IDs include street, traffic-light nodes (not 'c1').
    """
    # Objects section: grab everything before " - <type>" tokens
    objects_block = re.search(r':objects(.*?)\)', text, re.DOTALL)
    if not objects_block:
        return [], None

    obj_text = objects_block.group(1)
    # Lines like: "  st123_via_abc tl456_piazza ... - street"
    node_ids: list[str] = []
    seen: set[str] = set()
    for token in re.split(r'\s+', obj_text):
        token = token.strip()
        if not token or token.startswith(';') or token == '-':
            continue
        if token in ('street', 'traffic-light', 'crossing', 'car', 'node'):
            continue
        if re.match(r'^(st|tl|ped)\w+$', token) and token not in seen:
            seen.add(token)
            node_ids.append(token)

    at_match = re.search(r'\(at c1 (\S+)\)', text)
    start = at_match.group(1) if at_match else (node_ids[0] if node_ids else None)
    return node_ids, start


def inject_goal_and_metric(text: str, goal_node: str) -> str:
    """Add total-distance/global-timer inits, proper goal, and minimize metric."""
    # 1. Add missing numeric inits after (= (segment-dist c1) 0)
    if '(global-timer)' not in text:
        text = re.sub(
            r'(\(= \(segment-dist\s+c1\)\s+0\))',
            r'\1\n    (= (total-distance c1) 0)\n    (= (global-timer) 0)',
            text,
        )

    # 2. Replace TODO goal block
    text = re.sub(
        r'\(:goal \(and\s*\n.*?TODO.*?\n.*?\)\)',
        f'(:goal (and\n    (at c1 {goal_node})\n  ))',
        text,
        flags=re.DOTALL,
    )

    # 3. Add metric before the very last closing paren
    if '(:metric' not in text:
        text = text.rstrip()
        if text.endswith(')'):
            text = text[:-1].rstrip() + '\n  (:metric minimize (global-timer))\n)'
    return text


def enhsp_solved(output: str) -> bool:
    lower = output.lower()
    return (
        "problem solved" in lower
        or "solution found" in lower
        or "; plan" in lower
        or "found plan" in lower
        or "plan cost" in lower
    )


def run_config(label: str, dlat: float, dlon: float, delta: int) -> dict:
    name    = f"{label}_d{delta}"
    run_dir = OUT_DIR / name
    run_dir.mkdir(parents=True, exist_ok=True)
    res     = {"name": name, "status": "?", "n_nodes": 0, "time_s": None}

    sep = "─" * 60
    print(f"\n{sep}")
    print(f"  {name}  bbox≈{dlat*2*111000:.0f}m×{dlon*2*111000*0.72:.0f}m  delta={delta}m")
    print(sep)

    # ── Step 1: generate_map.py ──────────────────────────────────────────────
    cmd1 = [
        VENV_PY, "-u",
        str(ROOT / "scripts/01_osm_to_sumo/generate_map.py"),
        "--bbox", bbox_str(dlat, dlon),
        "--output-dir", str(run_dir),
    ]
    if delta > 0:
        cmd1 += ["--simplify-delta", str(delta)]

    print("  [1/3] generate_map.py …")
    try:
        r1 = subprocess.run(cmd1, capture_output=True, text=True, timeout=GEN_TIMEOUT)
    except subprocess.TimeoutExpired:
        print("  TIMEOUT (map generation)")
        res["status"] = "map_timeout"; return res

    if r1.returncode != 0:
        short = (r1.stdout + r1.stderr)[-400:]
        print(f"  FAILED:\n{short}")
        res["status"] = "map_failed"; return res

    for line in r1.stdout.splitlines():
        if any(k in line for k in ("nodi", "archi", "ophois", "Nodi", "Archi")):
            print(f"    {line.rstrip()}")

    # ── Step 2: xml_to_pddl.py ──────────────────────────────────────────────
    nod_xml  = run_dir / "current.nod.xml"
    graphml  = run_dir / "mappa_arricchita.graphml"
    raw_pddl = run_dir / "problem_raw.pddl"

    cmd2 = [
        VENV_PY, "-u",
        str(ROOT / "scripts/02_sumo_to_pddl/xml_to_pddl.py"),
        str(nod_xml),
        "--output", str(raw_pddl),
    ]
    if graphml.exists():
        cmd2 += ["--graphml", str(graphml)]

    print("  [2/3] xml_to_pddl.py …")
    try:
        r2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        res["status"] = "pddl_timeout"; return res

    if r2.returncode != 0:
        print(f"  FAILED:\n{(r2.stdout+r2.stderr)[-300:]}")
        res["status"] = "pddl_failed"; return res

    for line in r2.stdout.splitlines():
        if any(k in line for k in ("Streets", "Traffic", "Crossing", "Edge")):
            print(f"    {line.rstrip()}")

    # ── Step 3: inject goal + metric ─────────────────────────────────────────
    raw_text  = raw_pddl.read_text()
    all_nodes, start_node = parse_problem(raw_text)
    n_nodes   = len(all_nodes)
    res["n_nodes"] = n_nodes
    print(f"  Nodi PDDL: {n_nodes}  |  start: {start_node}")

    if n_nodes < 2 or not start_node:
        print("  Troppo pochi nodi, skip.")
        res["status"] = "too_small"; return res

    # Goal: nodo a ~2/3 della lista, diverso dallo start
    candidates = [n for n in all_nodes if n != start_node]
    goal_node  = candidates[min(len(candidates) * 2 // 3, len(candidates) - 1)]
    print(f"  goal:  {goal_node}")

    final_text = inject_goal_and_metric(raw_text, goal_node)
    final_pddl = run_dir / "problem_final.pddl"
    final_pddl.write_text(final_text)

    # ── Step 4: ENHSP ────────────────────────────────────────────────────────
    print(f"  [3/3] ENHSP (timeout={ENHSP_TIMEOUT}s) …")
    cmd3 = [
        "java", "-jar", ENHSP,
        "-o", DOMAIN,
        "-f", str(final_pddl),
        "-s", "gbfs", "-h", "blcost", "-d", "1",
    ]
    t0 = time.time()
    try:
        r3 = subprocess.run(cmd3, capture_output=True, text=True, timeout=ENHSP_TIMEOUT)
        elapsed = round(time.time() - t0, 1)
        res["time_s"] = elapsed
        output = r3.stdout + r3.stderr

        if enhsp_solved(output):
            res["status"] = "SOLVED"
            print(f"  *** SOLVED in {elapsed}s ***")
            (run_dir / "plan.txt").write_text(output)
            res["final_pddl"]  = str(final_pddl)
            res["goal_node"]   = goal_node
            res["start_node"]  = start_node
        elif "unsolvable" in output.lower():
            res["status"] = "unsolvable"
            print(f"  UNSOLVABLE ({elapsed}s)")
        else:
            res["status"] = "no_plan"
            print(f"  No plan found ({elapsed}s)")
            # Print last meaningful lines
            tail = [l for l in output.splitlines() if l.strip()][-6:]
            for l in tail:
                print(f"    {l}")
    except subprocess.TimeoutExpired:
        elapsed = ENHSP_TIMEOUT
        res["status"] = "timeout"
        res["time_s"] = elapsed
        print(f"  TIMEOUT ({elapsed}s)")

    return res


# ─── main ────────────────────────────────────────────────────────────────────

def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("=" * 60)
    print("  TEST BOLOGNA — bbox × delta configurations")
    print("=" * 60)
    print(f"  Centro: {LAT0}°N  {LON0}°E  (Piazza Maggiore)")
    print(f"  ENHSP timeout: {ENHSP_TIMEOUT}s per run")

    results = []

    for size_label, dlat, dlon in SIZES:
        for delta in DELTAS:
            r = run_config(size_label, dlat, dlon, delta)
            results.append(r)
            if r["status"] == "SOLVED":
                # Save as the best problem
                best_src = Path(r["final_pddl"])
                BEST_OUT.write_text(best_src.read_text())
                print(f"\n  Salvato in: {BEST_OUT}")
                break
        else:
            continue
        break  # stop at first solved config

    # ── Summary ──────────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("  RIEPILOGO")
    print("=" * 60)
    print(f"  {'Config':<18} {'Nodi':>5} {'Status':<14} {'Tempo':>8}")
    print("  " + "-" * 50)
    for r in results:
        t = f"{r['time_s']}s" if r["time_s"] is not None else "—"
        print(f"  {r['name']:<18} {r['n_nodes']:>5} {r['status']:<14} {t:>8}")

    solved = [r for r in results if r["status"] == "SOLVED"]
    if solved:
        best = solved[0]
        print(f"\n  Configurazione vincitrice: {best['name']}")
        print(f"  Nodi: {best['n_nodes']}  |  Tempo: {best['time_s']}s")
        print(f"  Start: {best.get('start_node')}  →  Goal: {best.get('goal_node')}")
        print(f"\n  Problema salvato in: {BEST_OUT}")
        plan_file = OUT_DIR / best['name'] / "plan.txt"
        if plan_file.exists():
            plan_lines = [l for l in plan_file.read_text().splitlines()
                          if l.strip().startswith("0") or ";" in l or "action" in l.lower()]
            print("\n  Piano trovato (excerpt):")
            for line in plan_lines[:20]:
                print(f"    {line}")
    else:
        print("\n  Nessuna configurazione risolta.")
        print("  Prova aree più piccole o delta più alti.")


if __name__ == "__main__":
    main()
