#!/usr/bin/env python3
"""
run_batch.py — Step 4 del piano "Dijkstra via PDDL"
======================================================
Esegue ENHSP su tutti i problemi generati allo Step 3 (data/dijkstra_test/
problems/*.pddl), in modalita' cost-optimal (WAStar, peso 1, euristica
ammissibile hmax => risultato equivalente a Dijkstra/UCS), misurando tempo
di risoluzione (wall-clock, overhead JVM incluso) e costo del piano.

Output:
  data/dijkstra_test/results.csv   poi_id, target_node, distance_pddl, solve_time_s, status

Uso:
    python scripts/03_dijkstra/run_batch.py
"""
import csv, re, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
ENHSP_JAR = ROOT / "tools" / "enhsp-20.jar"
DOMAIN = ROOT / "pddl" / "domain" / "dijkstra_domain.pddl"
PROBLEMS_DIR = ROOT / "data" / "dijkstra_test" / "problems"
RESULTS_CSV = ROOT / "data" / "dijkstra_test" / "results.csv"

ENHSP_TIMEOUT_S = 60
# WAStar con peso 1 e euristica ammissibile (hmax) => ricerca cost-optimal,
# equivalente in garanzie a Dijkstra/UCS.
ENHSP_ARGS = ["-s", "WAStar", "-wh", "1", "-h", "hmax"]

FNAME_RE = re.compile(r"^poi(\d+)_to_(.+)\.pddl$")
METRIC_RE = re.compile(r"Metric \(Search\)\s*:\s*([\d.eE+-]+)")


def run_enhsp(problem_path: Path) -> tuple[str, float, float | None]:
    """Ritorna (status, elapsed_s, cost). status in {solved, unsolvable, timeout, error}."""
    cmd = ["java", "-jar", str(ENHSP_JAR), "-o", str(DOMAIN), "-f", str(problem_path), *ENHSP_ARGS]
    t0 = time.time()
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=ENHSP_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        return "timeout", round(time.time() - t0, 4), None

    elapsed = round(time.time() - t0, 4)
    out = r.stdout + r.stderr

    if "Unsolvable Problem" in out or "Problem Detected as Unsolvable" in out:
        return "unsolvable", elapsed, None

    if "Problem Solved" in out:
        m = METRIC_RE.search(out)
        cost = float(m.group(1)) if m else None
        return "solved", elapsed, cost

    return "error", elapsed, None


def main() -> None:
    if not ENHSP_JAR.exists():
        raise SystemExit(f"ENHSP jar non trovato: {ENHSP_JAR}")

    problem_files = sorted(PROBLEMS_DIR.glob("*.pddl"))
    if not problem_files:
        raise SystemExit(f"Nessun problema trovato in {PROBLEMS_DIR}. "
                          f"Esegui prima generate_problems.py")

    print("=" * 60)
    print("  Step 4 — Runner batch ENHSP")
    print("=" * 60)
    print(f"  Problemi da risolvere: {len(problem_files)}")
    print(f"  CLI: java -jar {ENHSP_JAR.name} -o {DOMAIN.name} -f <problem> "
          f"{' '.join(ENHSP_ARGS)}\n")

    rows = []
    t_start = time.time()
    for i, pf in enumerate(problem_files, 1):
        m = FNAME_RE.match(pf.name)
        if not m:
            print(f"  [{i}/{len(problem_files)}] SKIP (nome non riconosciuto): {pf.name}")
            continue
        poi_id, target_node = m.group(1), m.group(2)

        status, elapsed, cost = run_enhsp(pf)
        rows.append({
            "poi_id": poi_id,
            "target_node": target_node,
            "distance_pddl": cost if cost is not None else "",
            "solve_time_s": elapsed,
            "status": status,
        })
        tag = {"solved": "OK", "unsolvable": "UNSOLV", "timeout": "TIMEOUT", "error": "ERR"}[status]
        cost_str = f"{cost:.2f}m" if cost is not None else "-"
        print(f"  [{i}/{len(problem_files)}] poi{poi_id} -> {target_node}: "
              f"{tag}  cost={cost_str}  ({elapsed:.3f}s)")

    total_elapsed = time.time() - t_start

    RESULTS_CSV.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS_CSV.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["poi_id", "target_node", "distance_pddl",
                                                "solve_time_s", "status"])
        writer.writeheader()
        writer.writerows(rows)

    n_solved = sum(1 for r in rows if r["status"] == "solved")
    n_unsolv = sum(1 for r in rows if r["status"] == "unsolvable")
    n_other = len(rows) - n_solved - n_unsolv
    avg_time = sum(r["solve_time_s"] for r in rows) / len(rows) if rows else 0.0

    print(f"\n  Risultati salvati: {RESULTS_CSV}")
    print(f"  Totale: {len(rows)}  solved={n_solved}  unsolvable={n_unsolv}  altro={n_other}")
    print(f"  Tempo totale batch: {total_elapsed:.1f}s  (media per problema: {avg_time:.3f}s)")


if __name__ == "__main__":
    main()
