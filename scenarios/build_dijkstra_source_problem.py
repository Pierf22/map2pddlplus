import re
import sys
import networkx as nx

SRC = "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner/scenarios/map1_base.pddl"
INF = "10000000"

_OBJ_RE = re.compile(r"\(:objects\s*\n\s*(.*?)\s*-\s*street", re.S)
_ADJ_RE = re.compile(r"\(adjacent (\S+) (\S+)\)")
_DIST_RE = re.compile(r"\(= \(distance (\S+) (\S+)\) ([\d.]+)\)")


def _load_graph():
    text = open(SRC).read()
    all_nodes = _OBJ_RE.search(text).group(1).split()
    edges = []
    dist_w = {}
    G = nx.DiGraph()
    G.add_nodes_from(all_nodes)
    for line in text.splitlines():
        m = _DIST_RE.search(line)
        if m:
            a, b, w = m.group(1), m.group(2), m.group(3)
            dist_w[(a, b)] = w
            continue
        m = _ADJ_RE.search(line)
        if m:
            a, b = m.group(1), m.group(2)
            edges.append((a, b))
            G.add_edge(a, b)
    return all_nodes, edges, dist_w, G


def build(source: str, reversed_graph: bool, out_path: str) -> dict:
    all_nodes, edges, dist_w, G = _load_graph()
    assert source in all_nodes, f"unknown source node {source}"

    if reversed_graph:
        G = G.reverse()
        edges = [(b, a) for (a, b) in edges]
        dist_w = {(b, a): w for (a, b), w in dist_w.items()}

    reachable = set(nx.shortest_path_length(G, source=source).keys())
    node_names = [n for n in all_nodes if n in reachable]
    kept_edges = [(a, b) for (a, b) in edges if a in reachable and b in reachable]

    out = []
    out.append(f"; Bologna centro storico -- Dijkstra single-source da {source}\n")
    out.append(f"; Grafo {'invertito (G_rev)' if reversed_graph else 'diretto'}, "
                f"potato al componente raggiungibile da {source}\n")
    out.append("(define (problem bologna-dijkstra-source)\n")
    out.append("  (:domain dijkstra-shortest-path)\n")
    out.append("  (:objects\n")
    out.append("    " + " ".join(node_names) + " - node\n")
    out.append("  )\n")
    out.append("  (:init\n")
    for a, b in kept_edges:
        out.append(f"    (adjacent {a} {b})\n")
    out.append("\n")
    for a, b in kept_edges:
        out.append(f"    (= (distance {a} {b}) {dist_w[(a, b)]})\n")
    out.append("\n")
    out.append(f"    (= (dist {source}) 0)\n")
    for n in node_names:
        if n != source:
            out.append(f"    (= (dist {n}) {INF})\n")
    out.append("\n")
    out.append("    (= (global-timer) 0)\n")
    out.append("  )\n")
    out.append("  (:goal (forall (?n - node) (visited ?n)))\n")
    out.append("  (:metric minimize (global-timer))\n")
    out.append(")\n")

    with open(out_path, "w") as f:
        f.writelines(out)

    return {"n_nodes": len(node_names), "n_edges": len(kept_edges)}


if __name__ == "__main__":
    source, reversed_flag, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
    stats = build(source, reversed_flag == "1", out_path)
    print(stats)
