"""
xml_to_pddl.py
==============
Legge <prefix>.nod.xml, <prefix>.edg.xml e (opzionalmente) mappa_arricchita.graphml
e genera <prefix>_problem.pddl compatibile con domain_urban_traffic.pddl.

ID nodi PDDL:  {s|v}{osmid}_{nome_via_sanitizzato}
  s = semaforo (traffic_light)   v = via (priority)
ID passaggi:   p{osmid}

Uso:
  python xml_to_pddl.py bologna.nod.xml
  python xml_to_pddl.py bologna.nod.xml --graphml mappa_arricchita.graphml
  python xml_to_pddl.py bologna.nod.xml --verde 30 --giallo 5 --rosso 30 \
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
# STRUTTURE DATI
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class Nodo:
    osmid: int
    x: float          # coordinata UTM x (metri)
    y: float          # coordinata UTM y (metri)
    tipo: str         # "semaforo" | "priority"
    has_crossing: bool = False
    has_stop: bool = False


@dataclass
class Arco:
    u: int
    v: int
    key: int
    nome: str = ""
    velocita_ms: float = 13.89    # m/s (da edg.xml)
    corsie: int = 1
    lunghezza_m: float = 0.0
    speed_limit_ms: float = 0.0   # m/s (da graphml velocita_kph, sovrascrive velocita_ms)


# ─────────────────────────────────────────────────────────────────────────────
# PARSING
# ─────────────────────────────────────────────────────────────────────────────

def _tipo_sumo(sumo_type: str) -> str:
    return "semaforo" if sumo_type == "traffic_light" else "priority"


def leggi_nodi(path: str) -> dict[int, Nodo]:
    root = xml_parse(path).getroot()
    nodi: dict[int, Nodo] = {}
    for el in root.findall("node"):
        osmid = int(el.attrib["id"])
        nodi[osmid] = Nodo(
            osmid=osmid,
            x=float(el.attrib["x"]),
            y=float(el.attrib["y"]),
            tipo=_tipo_sumo(el.attrib.get("type", "priority")),
        )
    return nodi


def leggi_archi(path: str) -> list[Arco]:
    root = xml_parse(path).getroot()
    archi: list[Arco] = []
    for el in root.findall("edge"):
        edge_id = el.attrib["id"]          # formato: u_v_key
        parts = edge_id.rsplit("_", 2)
        if len(parts) != 3:
            continue
        u, v, key = int(parts[0]), int(parts[1]), int(parts[2])
        try:
            corsie = int(el.attrib.get("numLanes", "1"))
        except ValueError:
            corsie = 1
        archi.append(Arco(
            u=u, v=v, key=key,
            nome=el.attrib.get("name", ""),
            velocita_ms=float(el.attrib.get("speed", 13.89)),
            corsie=corsie,
        ))
    return archi


def leggi_graphml(
    path: str,
) -> tuple[dict[int, dict], dict[tuple[int,int,int], float], dict[tuple[int,int,int], float]]:
    """
    Legge attributi extra dal graphml generato da script.py.
    Restituisce:
      - nodi_attrs:  {osmid: {'has_crossing': str, 'has_stop': str, ...}}
      - archi_lungh: {(u, v, key): lunghezza_m}  — lunghezza reale OSM in metri
      - archi_vel:   {(u, v, key): speed_limit_ms} — limite di velocità in m/s
    """
    NS = "http://graphml.graphdrawing.org/xmlns"
    root = xml_parse(path).getroot()

    # mappa key_id -> attr_name separata per nodi ed archi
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

    # nodi
    nodi_attrs: dict[int, dict] = {}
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
        nodi_attrs[osmid] = attrs

    # archi — legge lunghezza reale e velocità kph
    archi_lungh: dict[tuple[int,int,int], float] = {}
    archi_vel:   dict[tuple[int,int,int], float] = {}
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
                    archi_lungh[(u, v, key)] = float(data.text)
                except (TypeError, ValueError):
                    pass
            elif attr in ("velocita_kph", "speed_kph"):
                try:
                    archi_vel[(u, v, key)] = round(float(data.text) / 3.6, 3)
                except (TypeError, ValueError):
                    pass

    return nodi_attrs, archi_lungh, archi_vel


def arricchisci_nodi(nodi: dict[int, Nodo], graphml_data: dict[int, dict]) -> None:
    """Aggiorna i flag has_crossing / has_stop sui Nodo usando il graphml."""
    for osmid, nodo in nodi.items():
        attrs = graphml_data.get(osmid, {})
        nodo.has_crossing = attrs.get("has_crossing", "False") == "True"
        nodo.has_stop     = attrs.get("has_stop",     "False") == "True"


def arricchisci_archi(
    archi: list[Arco],
    lunghezze: dict[tuple[int,int,int], float],
    velocita: dict[tuple[int,int,int], float],
) -> int:
    """Imposta lunghezza_m e speed_limit_ms reali su ogni Arco dal graphml. Ritorna archi aggiornati."""
    aggiornati = 0
    for a in archi:
        l = lunghezze.get((a.u, a.v, a.key))
        if l is not None:
            a.lunghezza_m = round(l, 2)
            aggiornati += 1
        v = velocita.get((a.u, a.v, a.key))
        if v is not None:
            a.speed_limit_ms = v
    return aggiornati


# ─────────────────────────────────────────────────────────────────────────────
# NOMI PDDL:  {s|v}{osmid}_{nome_via}
# ─────────────────────────────────────────────────────────────────────────────

def _sanitize(name: str, max_len: int = 30) -> str:
    name = unicodedata.normalize("NFD", name)
    name = "".join(c for c in name if unicodedata.category(c) != "Mn")
    name = name.lower()
    name = "".join(c if c.isalnum() else "_" for c in name)
    while "__" in name:
        name = name.replace("__", "_")
    return name.strip("_")[:max_len]


def build_id_map(nodi: dict[int, Nodo], archi: list[Arco]) -> dict[int, str]:
    """Associa ogni nodo al primo nome-via trovato negli archi adiacenti."""
    node_via: dict[int, str] = {}
    for a in archi:
        if a.nome:
            san = _sanitize(a.nome)
            if a.u not in node_via:
                node_via[a.u] = san
            if a.v not in node_via:
                node_via[a.v] = san

    id_map: dict[int, str] = {}
    for osmid, nodo in nodi.items():
        if nodo.has_crossing:
            prefix = "p"
        elif nodo.tipo == "semaforo":
            prefix = "s"
        else:
            prefix = "v"
        via = node_via.get(osmid, "")
        id_map[osmid] = f"{prefix}{osmid}_{via}" if via else f"{prefix}{osmid}"
    return id_map


# ─────────────────────────────────────────────────────────────────────────────
# GENERAZIONE PROBLEM PDDL
# ─────────────────────────────────────────────────────────────────────────────

def _dist(n1: Nodo, n2: Nodo) -> float:
    return round(math.sqrt((n1.x - n2.x) ** 2 + (n1.y - n2.y) ** 2), 2)


def scrivi_problem(
    nodi: dict[int, Nodo],
    archi: list[Arco],
    prefix: str,
    path: str,
    verde_dur: int,
    giallo_dur: int,
    rosso_dur: int,
    velocita_ms: float,
    ped_start: int,
    ped_dur: int,
) -> None:
    id_map = build_id_map(nodi, archi)

    passaggi  = {oid: n for oid, n in nodi.items() if n.has_crossing}
    semafori  = {oid: n for oid, n in nodi.items() if n.tipo == "semaforo" and not n.has_crossing}
    vie       = {oid: n for oid, n in nodi.items() if n.tipo != "semaforo" and not n.has_crossing}

    start_candidates = {**vie, **semafori}
    first_node = id_map[next(iter(start_candidates))] if start_candidates else id_map[next(iter(nodi))]

    # ── Objects ──────────────────────────────────────────────────────────────
    via_ids = " ".join(id_map[oid] for oid in vie)
    sem_ids = " ".join(id_map[oid] for oid in semafori)
    ped_ids = " ".join(id_map[oid] for oid in passaggi)

    obj_lines = []
    if via_ids:
        obj_lines.append(f"    {via_ids} - via")
    if sem_ids:
        obj_lines.append(f"    {sem_ids} - semaforo")
    if ped_ids:
        obj_lines.append(f"    {ped_ids} - passaggio")
    obj_lines.append("    c1 - macchina")
    objects_block = "\n".join(obj_lines)

    # ── Init ─────────────────────────────────────────────────────────────────
    init: list[str] = []

    # Adiacenze
    init.append("; --- adiacenze ---")
    for a in archi:
        if a.u in nodi and a.v in nodi:
            init.append(f"(adjacent {id_map[a.u]} {id_map[a.v]})")

    # Semafori
    init.append("\n    ; --- semafori ---")
    for oid in semafori:
        sid = id_map[oid]
        init.append(f"(verde {sid})")
        init.append(f"(= (phase-timer {sid}) 0)")
        init.append(f"(= (verde-dur {sid}) {verde_dur})")
        init.append(f"(= (giallo-dur {sid}) {giallo_dur})")
        init.append(f"(= (rosso-dur {sid}) {rosso_dur})")

    # Distanze — usa lunghezza OSM reale se disponibile, altrimenti euclidea UTM
    init.append("\n    ; --- distanze (m) ---")
    seen: set[tuple[int, int]] = set()
    for a in archi:
        pair = (a.u, a.v)
        if pair not in seen and a.u in nodi and a.v in nodi:
            seen.add(pair)
            d = a.lunghezza_m if a.lunghezza_m > 0 else _dist(nodi[a.u], nodi[a.v])
            init.append(f"(= (distance {id_map[a.u]} {id_map[a.v]}) {d})")

    # Speed limit per arco
    init.append("\n    ; --- limiti di velocità per arco (m/s) ---")
    seen_sl: set[tuple[int, int]] = set()
    for a in archi:
        pair = (a.u, a.v)
        if pair not in seen_sl and a.u in nodi and a.v in nodi:
            seen_sl.add(pair)
            sl = a.speed_limit_ms if a.speed_limit_ms > 0 else round(a.velocita_ms, 3)
            init.append(f"(= (speed-limit {id_map[a.u]} {id_map[a.v]}) {sl})")

    # Passaggi pedonali — il nodo stesso è il passaggio
    if passaggi:
        init.append("\n    ; --- passaggi pedonali ---")
        for oid in passaggi:
            pid = id_map[oid]
            init.append(f"(= (ped-timer {pid}) 0)")
            init.append(f"(= (ped-start {pid}) {ped_start})")
            init.append(f"(= (ped-duration {pid}) {ped_dur})")

    # Macchina c1
    init.append("\n    ; --- macchina ---")
    init.append(f"(at-car c1 {first_node})")
    init.append(f"(= (current-speed c1) 0)")
    init.append(f"(= (acceleration c1) 2)")
    init.append(f"(= (deceleration c1) 4)")
    init.append(f"(= (brake-distance c1) 25)")
    init.append(f"(= (moved-distance c1) 0)")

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
    ; TODO: sostituire con nodo destinazione, es:
    ; (at-car c1 <id-nodo-destinazione>)
  ))
)
"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Scritto: {path}")
    print(f"  Via: {len(vie)}  |  Semafori: {len(semafori)}  |  Passaggi: {len(passaggi)}  |  Archi: {len(archi)}")
    print(f"  c1 parte da: {first_node}")


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Genera PDDL problem da SUMO nod/edg XML"
    )
    parser.add_argument("nod_xml",
                        help="File .nod.xml (il .edg.xml viene cercato nella stessa cartella)")
    parser.add_argument("--graphml", default=None,
                        help="File .graphml con attributi extra nodi (has_crossing, has_stop). "
                             "Default: cerca mappa_arricchita.graphml nella stessa cartella.")
    parser.add_argument("--verde",     type=int,   default=30,
                        help="Durata fase verde in secondi (default: 30)")
    parser.add_argument("--giallo",    type=int,   default=5,
                        help="Durata fase giallo in secondi (default: 5)")
    parser.add_argument("--rosso",     type=int,   default=30,
                        help="Durata fase rosso in secondi (default: 30)")
    parser.add_argument("--velocita",  type=float, default=8.33,
                        help="Velocità fallback in m/s se graphml non disponibile (default: 8.33 = 30 km/h)")
    parser.add_argument("--ped-start", type=int,   default=30,
                        help="Secondi dall'avvio simulazione prima che i pedoni inizino ad attraversare (default: 30)")
    parser.add_argument("--ped-dur",   type=int,   default=15,
                        help="Durata attraversamento pedonale in secondi (default: 15)")
    args = parser.parse_args()

    nod_path = args.nod_xml
    edg_path = nod_path.replace(".nod.xml", ".edg.xml")
    prefix   = os.path.basename(nod_path).replace(".nod.xml", "")

    # cerca graphml nella stessa cartella se non specificato
    graphml_path = args.graphml
    if graphml_path is None:
        candidate = os.path.join(os.path.dirname(nod_path) or ".", "mappa_arricchita.graphml")
        if os.path.exists(candidate):
            graphml_path = candidate

    if not os.path.exists(nod_path):
        raise FileNotFoundError(f"Non trovato: {nod_path}")
    if not os.path.exists(edg_path):
        raise FileNotFoundError(f"Non trovato: {edg_path}")

    print(f"Lettura nodi:  {nod_path}")
    nodi = leggi_nodi(nod_path)
    n_sem = sum(1 for n in nodi.values() if n.tipo == "semaforo")
    print(f"  {len(nodi)} nodi  ({n_sem} semafori, {len(nodi)-n_sem} via)")

    print(f"Lettura archi: {edg_path}")
    archi = leggi_archi(edg_path)
    print(f"  {len(archi)} archi")

    if graphml_path:
        print(f"Lettura graphml: {graphml_path}")
        graphml_nodi, graphml_lungh, graphml_vel = leggi_graphml(graphml_path)
        arricchisci_nodi(nodi, graphml_nodi)
        n_aggiornati = arricchisci_archi(archi, graphml_lungh, graphml_vel)
        n_cross = sum(1 for n in nodi.values() if n.has_crossing)
        n_stop  = sum(1 for n in nodi.values() if n.has_stop)
        n_vel   = sum(1 for a in archi if a.speed_limit_ms > 0)
        print(f"  Attraversamenti pedonali: {n_cross}  |  Stop/give_way: {n_stop}")
        print(f"  Lunghezze reali OSM: {n_aggiornati}/{len(archi)} archi aggiornati")
        print(f"  Speed limit da graphml: {n_vel}/{len(archi)} archi")
    else:
        print("Nessun graphml trovato — distanza euclidea, nessun passaggio pedonale.")

    problem_path = f"{prefix}_problem.pddl"
    scrivi_problem(
        nodi, archi, prefix, problem_path,
        args.verde, args.giallo, args.rosso, args.velocita,
        args.ped_start, args.ped_dur,
    )
    print(f"\nDone → {problem_path}")


if __name__ == "__main__":
    main()
