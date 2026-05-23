"""
xml_to_pddl.py
==============
Read <prefix>.nod.xml, <prefix>.edg.xml and (optionally) mappa_arricchita.graphml
and generate <prefix>_problem.pddl compatible with the urban-traffic PDDL+ domain.

PDDL node IDs:
  tl{osmid}_{street_name}  — traffic-light node
  st{osmid}_{street_name}  — street node
  ped{osmid}               — crossing node

Usage:
  python xml_to_pddl.py bologna.nod.xml
  python xml_to_pddl.py bologna.nod.xml --graphml mappa_arricchita.graphml
  python xml_to_pddl.py bologna.nod.xml --green 30 --yellow 5 --red 30 \
         --ped-start 20 --ped-dur 15
"""

from __future__ import annotations
import argparse
import math
import os
import unicodedata
from dataclasses import dataclass
from xml.etree.ElementTree import parse as xml_parse


# ─────────────────────────────────────────────────────────────────────────────
# DATA STRUCTURES
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class Node:
    osmid: int
    x: float           # UTM easting (m)
    y: float           # UTM northing (m)
    node_type: str     # "traffic_light" | "priority"
    has_crossing: bool = False
    has_stop: bool = False


@dataclass
class Edge:
    u: int
    v: int
    key: int
    name: str = ""
    speed_ms: float = 13.89    # m/s (from edg.xml)
    lanes: int = 1
    length_m: float = 0.0
    speed_limit_ms: float = 0.0   # m/s (from graphml velocita_kph, overrides speed_ms)


# ─────────────────────────────────────────────────────────────────────────────
# PARSING
# ─────────────────────────────────────────────────────────────────────────────

def _node_type(sumo_type: str) -> str:
    return "traffic_light" if sumo_type == "traffic_light" else "priority"


def read_nodes(path: str) -> dict[int, Node]:
    root = xml_parse(path).getroot()
    nodes: dict[int, Node] = {}
    for el in root.findall("node"):
        osmid = int(el.attrib["id"])
        nodes[osmid] = Node(
            osmid=osmid,
            x=float(el.attrib["x"]),
            y=float(el.attrib["y"]),
            node_type=_node_type(el.attrib.get("type", "priority")),
        )
    return nodes


def read_edges(path: str) -> list[Edge]:
    root = xml_parse(path).getroot()
    edges: list[Edge] = []
    for el in root.findall("edge"):
        edge_id = el.attrib["id"]          # format: u_v_key
        parts = edge_id.rsplit("_", 2)
        if len(parts) != 3:
            continue
        u, v, key = int(parts[0]), int(parts[1]), int(parts[2])
        try:
            lanes = int(el.attrib.get("numLanes", "1"))
        except ValueError:
            lanes = 1
        edges.append(Edge(
            u=u, v=v, key=key,
            name=el.attrib.get("name", ""),
            speed_ms=float(el.attrib.get("speed", 13.89)),
            lanes=lanes,
        ))
    return edges


def read_graphml(
    path: str,
) -> tuple[dict[int, dict], dict[tuple[int,int,int], float], dict[tuple[int,int,int], float]]:
    """
    Read extra attributes from the OSMnx-generated GraphML file.
    Returns:
      - node_attrs:  {osmid: {'has_crossing': str, 'has_stop': str, ...}}
      - edge_lengths: {(u, v, key): length_m}  — real OSM arc length in metres
      - edge_speeds:  {(u, v, key): speed_limit_ms} — speed limit in m/s
    """
    NS = "http://graphml.graphdrawing.org/xmlns"
    root = xml_parse(path).getroot()

    node_keys: dict[str, str] = {}
    edge_keys: dict[str, str] = {}
    for k in root.iter(f"{{{NS}}}key"):
        kid  = k.attrib["id"]
        name = k.attrib.get("attr.name", "")
        if k.attrib.get("for") == "node":
            node_keys[kid] = name
        elif k.attrib.get("for") == "edge":
            edge_keys[kid] = name

    graph = root.find(f"{{{NS}}}graph")

    node_attrs: dict[int, dict] = {}
    for node in graph.findall(f"{{{NS}}}node"):
        try:
            osmid = int(node.attrib["id"])
        except ValueError:
            continue
        attrs: dict[str, str] = {}
        for data in node.findall(f"{{{NS}}}data"):
            attr_name = node_keys.get(data.attrib["key"], "")
            if attr_name:
                attrs[attr_name] = data.text or ""
        node_attrs[osmid] = attrs

    edge_lengths: dict[tuple[int,int,int], float] = {}
    edge_speeds:  dict[tuple[int,int,int], float] = {}
    for edge in graph.findall(f"{{{NS}}}edge"):
        try:
            u   = int(edge.attrib["source"])
            v   = int(edge.attrib["target"])
            key = int(edge.attrib.get("id", "0"))
        except ValueError:
            continue
        for data in edge.findall(f"{{{NS}}}data"):
            attr = edge_keys.get(data.attrib["key"], "")
            if attr in ("length", "lunghezza_m"):
                try:
                    edge_lengths[(u, v, key)] = float(data.text)
                except (TypeError, ValueError):
                    pass
            elif attr in ("velocita_kph", "speed_kph"):
                try:
                    edge_speeds[(u, v, key)] = round(float(data.text) / 3.6, 3)
                except (TypeError, ValueError):
                    pass

    return node_attrs, edge_lengths, edge_speeds


def enrich_nodes(nodes: dict[int, Node], graphml_data: dict[int, dict]) -> None:
    """Set has_crossing / has_stop / node_type flags on Node objects from the GraphML."""
    for osmid, node in nodes.items():
        attrs = graphml_data.get(osmid, {})
        node.has_crossing = attrs.get("has_crossing", "False") == "True"
        node.has_stop     = attrs.get("has_stop",     "False") == "True"
        # Force traffic_light type if explicitly found in GraphML tags
        if attrs.get("has_traffic_signal", "False") == "True":
            node.node_type = "traffic_light"


def enrich_edges(
    edges: list[Edge],
    lengths: dict[tuple[int,int,int], float],
    speeds: dict[tuple[int,int,int], float],
) -> int:
    """Set real length_m and speed_limit_ms on each Edge from GraphML. Returns count updated."""
    updated = 0
    for e in edges:
        l = lengths.get((e.u, e.v, e.key))
        if l is not None:
            e.length_m = round(l, 2)
            updated += 1
        s = speeds.get((e.u, e.v, e.key))
        if s is not None:
            e.speed_limit_ms = s
    return updated


# ─────────────────────────────────────────────────────────────────────────────
# PDDL IDs:  {tl|st|ped}{osmid}_{street_name}
# ─────────────────────────────────────────────────────────────────────────────

def _sanitize(name: str, max_len: int = 30) -> str:
    name = unicodedata.normalize("NFD", name)
    name = "".join(c for c in name if unicodedata.category(c) != "Mn")
    name = name.lower()
    name = "".join(c if c.isalnum() else "_" for c in name)
    while "__" in name:
        name = name.replace("__", "_")
    return name.strip("_")[:max_len]


def build_id_map(nodes: dict[int, Node], edges: list[Edge]) -> dict[int, str]:
    """Map each node osmid to a PDDL-safe identifier string."""
    node_street: dict[int, str] = {}
    for e in edges:
        if e.name:
            san = _sanitize(e.name)
            if e.u not in node_street:
                node_street[e.u] = san
            if e.v not in node_street:
                node_street[e.v] = san

    id_map: dict[int, str] = {}
    for osmid, node in nodes.items():
        if node.node_type == "traffic_light":
            prefix = "tl"
        elif node.has_crossing:
            prefix = "ped"
        else:
            prefix = "st"
        street = node_street.get(osmid, "")
        id_map[osmid] = f"{prefix}{osmid}_{street}" if street else f"{prefix}{osmid}"
    return id_map


# ─────────────────────────────────────────────────────────────────────────────
# PDDL PROBLEM GENERATION
# ─────────────────────────────────────────────────────────────────────────────

def _dist(n1: Node, n2: Node) -> float:
    return round(math.sqrt((n1.x - n2.x) ** 2 + (n1.y - n2.y) ** 2), 2)


def write_problem(
    nodes: dict[int, Node],
    edges: list[Edge],
    prefix: str,
    path: str,
    green_dur: int,
    yellow_dur: int,
    red_dur: int,
    fallback_speed_ms: float,
    ped_start: int,
    ped_dur: int,
) -> None:
    id_map = build_id_map(nodes, edges)

    # Re-apply prioritization logic for object categorization
    traffic_lights = {oid: n for oid, n in nodes.items() if n.node_type == "traffic_light"}
    crossings      = {oid: n for oid, n in nodes.items() if n.has_crossing and oid not in traffic_lights}
    streets        = {oid: n for oid, n in nodes.items() if oid not in traffic_lights and oid not in crossings}

    start_candidates = {**streets, **traffic_lights}
    first_node = id_map[next(iter(start_candidates))] if start_candidates else id_map[next(iter(nodes))]

    # ── Objects ──────────────────────────────────────────────────────────────
    st_ids  = " ".join(id_map[oid] for oid in streets)
    tl_ids  = " ".join(id_map[oid] for oid in traffic_lights)
    ped_ids = " ".join(id_map[oid] for oid in crossings)

    obj_lines = []
    if st_ids:
        obj_lines.append(f"    {st_ids} - street")
    if tl_ids:
        obj_lines.append(f"    {tl_ids} - traffic-light")
    if ped_ids:
        obj_lines.append(f"    {ped_ids} - crossing")
    obj_lines.append("    c1 - car")
    objects_block = "\n".join(obj_lines)

    # ── Init ─────────────────────────────────────────────────────────────────
    init: list[str] = []

    # Adjacency
    init.append("; --- adjacency ---")
    for e in edges:
        if e.u in nodes and e.v in nodes:
            init.append(f"(adjacent {id_map[e.u]} {id_map[e.v]})")

    # Traffic lights
    init.append("\n    ; --- traffic lights ---")
    for oid in traffic_lights:
        tid = id_map[oid]
        init.append(f"(light-green {tid})")
        init.append(f"(= (signal-timer {tid}) 0)")
        init.append(f"(= (green-dur  {tid}) {green_dur})")
        init.append(f"(= (yellow-dur {tid}) {yellow_dur})")
        init.append(f"(= (red-dur    {tid}) {red_dur})")

    # Arc distances — use real OSM length if available, else Euclidean UTM
    init.append("\n    ; --- distances (m) ---")
    seen: set[tuple[int, int]] = set()
    for e in edges:
        pair = (e.u, e.v)
        if pair not in seen and e.u in nodes and e.v in nodes:
            seen.add(pair)
            d = e.length_m if e.length_m > 0 else _dist(nodes[e.u], nodes[e.v])
            init.append(f"(= (distance {id_map[e.u]} {id_map[e.v]}) {d})")

    # Speed limit per arc
    init.append("\n    ; --- speed limits per arc (m/s) ---")
    seen_sl: set[tuple[int, int]] = set()
    for e in edges:
        pair = (e.u, e.v)
        if pair not in seen_sl and e.u in nodes and e.v in nodes:
            seen_sl.add(pair)
            sl = e.speed_limit_ms if e.speed_limit_ms > 0 else round(e.speed_ms, 3)
            init.append(f"(= (speed-limit {id_map[e.u]} {id_map[e.v]}) {sl})")

    # Pedestrian crossings
    if crossings:
        init.append("\n    ; --- pedestrian crossings ---")
        for oid in crossings:
            pid = id_map[oid]
            init.append(f"(= (ped-timer {pid}) 0)")
            init.append(f"(= (ped-start {pid}) {ped_start})")
            init.append(f"(= (ped-dur   {pid}) {ped_dur})")

    # Stop signs (Independent predicate)
    init.append("\n    ; --- stop signs ---")
    for oid, node in nodes.items():
        if node.has_stop:
            init.append(f"(has-stop {id_map[oid]})")

    # Car c1
    init.append("\n    ; --- car ---")
    init.append(f"(at c1 {first_node})")
    init.append(f"(= (speed          c1)  0)")
    init.append(f"(= (distance-moved c1)  0)")
    init.append(f"(= (segment-dist   c1)  0)")

    init_block = "\n    ".join(init)

    content = f"""\
(define (problem {prefix}-traffic)
  (:domain urban-traffic)
  (:objects
{objects_block}
  )
  (:init
    {init_block}
  )
  (:goal (and
    ; TODO: replace with actual destination node, e.g.:
    ; (at c1 <destination-node-id>)
  ))
)
"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Written: {path}")
    print(f"  Streets: {len(streets)}  |  Traffic-lights: {len(traffic_lights)}  |  Crossings: {len(crossings)}  |  Edges: {len(edges)}")
    print(f"  c1 starts at: {first_node}")


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate PDDL+ problem from SUMO nod/edg XML"
    )
    parser.add_argument("nod_xml",
                        help="Path to .nod.xml (the matching .edg.xml is looked up in the same folder)")
    parser.add_argument("--graphml", default=None,
                        help="GraphML file with extra node attributes (has_crossing, has_stop, velocita_kph). "
                             "Default: searches for mappa_arricchita.graphml in the same folder.")
    parser.add_argument("--output", default=None,
                        help="Output path for the generated problem PDDL (default: {prefix}_problem.pddl)")
    parser.add_argument("--green",     type=int,   default=30,
                        help="Green phase duration in seconds (default: 30)")
    parser.add_argument("--yellow",    type=int,   default=5,
                        help="Yellow phase duration in seconds (default: 5)")
    parser.add_argument("--red",       type=int,   default=30,
                        help="Red phase duration in seconds (default: 30)")
    parser.add_argument("--speed",     type=float, default=8.33,
                        help="Fallback speed limit in m/s when GraphML is unavailable (default: 8.33 = 30 km/h)")
    parser.add_argument("--ped-start", type=int,   default=30,
                        help="Seconds from simulation start before pedestrians begin crossing (default: 30)")
    parser.add_argument("--ped-dur",   type=int,   default=15,
                        help="Pedestrian crossing duration in seconds (default: 15)")
    args = parser.parse_args()

    nod_path = args.nod_xml
    edg_path = nod_path.replace(".nod.xml", ".edg.xml")
    prefix   = os.path.basename(nod_path).replace(".nod.xml", "")

    graphml_path = args.graphml
    if graphml_path is None:
        candidate = os.path.join(os.path.dirname(nod_path) or ".", "mappa_arricchita.graphml")
        if os.path.exists(candidate):
            graphml_path = candidate

    if not os.path.exists(nod_path):
        raise FileNotFoundError(f"Not found: {nod_path}")
    if not os.path.exists(edg_path):
        raise FileNotFoundError(f"Not found: {edg_path}")

    print(f"Reading nodes:  {nod_path}")
    nodes = read_nodes(nod_path)
    n_tl = sum(1 for n in nodes.values() if n.node_type == "traffic_light")
    print(f"  {len(nodes)} nodes  ({n_tl} traffic-lights, {len(nodes)-n_tl} streets)")

    print(f"Reading edges: {edg_path}")
    edges = read_edges(edg_path)
    print(f"  {len(edges)} edges")

    if graphml_path:
        print(f"Reading graphml: {graphml_path}")
        graphml_nodes, graphml_lengths, graphml_speeds = read_graphml(graphml_path)
        enrich_nodes(nodes, graphml_nodes)
        n_updated = enrich_edges(edges, graphml_lengths, graphml_speeds)
        n_cross = sum(1 for n in nodes.values() if n.has_crossing)
        n_stop  = sum(1 for n in nodes.values() if n.has_stop)
        n_speed = sum(1 for e in edges if e.speed_limit_ms > 0)
        print(f"  Pedestrian crossings: {n_cross}  |  Stop/give-way: {n_stop}")
        print(f"  Real OSM lengths: {n_updated}/{len(edges)} edges updated")
        print(f"  Speed limits from graphml: {n_speed}/{len(edges)} edges")
    else:
        print("No graphml found — using Euclidean distances, no pedestrian crossings.")

    problem_path = args.output if args.output else f"{prefix}_problem.pddl"
    write_problem(
        nodes, edges, prefix, problem_path,
        args.green, args.yellow, args.red, args.speed,
        args.ped_start, args.ped_dur,
    )
    print(f"\nDone → {problem_path}")


if __name__ == "__main__":
    main()
