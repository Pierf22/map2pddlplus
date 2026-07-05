import json

ROOT = "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner"


def build(T_path: str, edge_facts_path: str, out_path: str,
          peak_flow: float = 3000, edges: list | None = None) -> dict:
    T_data = json.loads(open(T_path).read())
    edge_facts = json.loads(open(edge_facts_path).read())["edges"]

    if edges is not None:
        wanted = {(a, b) for a, b in edges}
        edge_facts = [e for e in edge_facts if (e["u"], e["v"]) in wanted]

    node_names = sorted({e["u"] for e in edge_facts} | {e["v"] for e in edge_facts})

    out = []
    out.append("; Bologna centro storico -- Gravity Model stage 3: BPR -> speed_kph\n")
    out.append("(define (problem bologna-gravity-bpr)\n")
    out.append("  (:domain gravity-bpr)\n")
    out.append("  (:objects\n    " + " ".join(node_names) + " - node\n  )\n")
    out.append("  (:init\n")
    for e in edge_facts:
        a, b = e["u"], e["v"]
        t_val = T_data["T"].get(f"{a}|{b}", 0.0)
        out.append(f"    (adjacent {a} {b})\n")
        out.append(f"    (= (T {a} {b}) {t_val:.10f})\n")
        out.append(f"    (= (capacity {a} {b}) {e['capacity']})\n")
        out.append(f"    (= (t0 {a} {b}) {e['t0']})\n")
        out.append(f"    (= (length {a} {b}) {e['length']})\n")
        out.append(f"    (= (volume {a} {b}) 0)\n")
        out.append(f"    (= (ratio {a} {b}) 0)\n")
        out.append(f"    (= (bpr-time {a} {b}) 0)\n")
        out.append(f"    (= (speed-kph {a} {b}) 0)\n")
    out.append(f"    (= (maxT) {T_data['maxT']})\n")
    out.append(f"    (= (peak-flow) {peak_flow})\n")
    out.append("    (= (clock) 0)\n")
    out.append("  )\n")
    out.append("  (:goal (and\n")
    for e in edge_facts:
        out.append(f"    (speed-done {e['u']} {e['v']})\n")
    out.append("  ))\n")
    out.append(")\n")

    with open(out_path, "w") as f:
        f.writelines(out)

    return {"n_nodes": len(node_names), "n_edges": len(edge_facts)}


if __name__ == "__main__":
    stats = build(
        f"{ROOT}/scenarios/gravity_T_results.json",
        f"{ROOT}/scenarios/edge_static_facts.json",
        f"{ROOT}/scenarios/gravity_bpr_problem.pddl",
    )
    print(stats)
