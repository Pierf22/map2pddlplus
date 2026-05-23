"""
mappa_citta.py
==============
Pipeline: OSMnx → strutture Python → GraphML + SUMO plain-XML

Uso:
  python script.py Cosenza
  python script.py "Reggio Calabria"
  python script.py Bologna          # default

Output generati (prefix = nome città in minuscolo)
---------------------------------------------------
  mappa_arricchita.graphml   grafo NetworkX con tutti gli attributi
  <prefix>.png               visualizzazione colorata per tipo nodo
  <prefix>.nod.xml           nodi SUMO (plain-XML)
  <prefix>.edg.xml           archi SUMO (plain-XML)
  <prefix>.tll.xml           semafori SUMO (plain-XML)
  <prefix>.net.xml           rete SUMO finale (generata da netconvert)
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Optional
from xml.etree.ElementTree import Element, SubElement, ElementTree, indent
import argparse
import os
import subprocess
import osmnx as ox
import pyproj

# ─────────────────────────────────────────────────────────────────────────────
# 0. PARAMETRI DA RIGA DI COMANDO
# ─────────────────────────────────────────────────────────────────────────────

_parser = argparse.ArgumentParser(description="Genera mappa SUMO di una città italiana")
_parser.add_argument("citta", nargs="?", default="Bologna",
                     help="Nome display della città, usato per titoli e nomi file (default: Bologna)")
_parser.add_argument("--place", default=None,
                     help="Query Nominatim completa (default: '<citta>, Italy'). "
                          "Usare per disambiguare comune da provincia, es: "
                          "--place \"Comune di Cosenza, Calabria, Italy\"")
_parser.add_argument("--radius", type=int, default=None,
                     help="Raggio in metri dal centro città (es. 1500). "
                          "Se specificato scarica solo quella porzione invece dell'intera città.")
_args = _parser.parse_args()

CITTA  = _args.citta                                          # es. "Cosenza"
PLACE  = _args.place if _args.place else f"{CITTA}, Italy"   # query Nominatim
PREFIX = CITTA.lower().replace(" ", "_")                      # es. "cosenza"
RADIUS = _args.radius                                         # es. 1500 (metri)

# ─────────────────────────────────────────────────────────────────────────────
# 1. STRUTTURE DATI
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class Nodo:
    osmid: int
    lat: float
    lon: float
    tipo: str          # semaforo | incrocio_x | incrocio_t | via | dead_end
    street_count: int = 0
    highway: Optional[str] = None

@dataclass
class Arco:
    u: int
    v: int
    key: int
    nome: str = ""
    lunghezza_m: float = 0.0
    velocita_kph: float = 50.0
    tempo_s: float = 0.0
    senso_unico: bool = False
    bearing: float = 0.0
    highway: str = ""
    corsie: int = 1
    rotonda: bool = False


def classifica_nodo(osmid: int, dati: dict) -> Nodo:
    highway = dati.get("highway", "")
    sc = int(dati.get("street_count", 0))
    if highway == "traffic_signals":
        tipo = "semaforo"
    elif sc >= 4:
        tipo = "incrocio_x"
    elif sc == 3:
        tipo = "incrocio_t"
    elif sc <= 1:
        tipo = "dead_end"
    else:
        tipo = "via"
    return Nodo(
        osmid=osmid,
        lat=dati.get("y", 0.0),
        lon=dati.get("x", 0.0),
        tipo=tipo,
        street_count=sc,
        highway=highway if isinstance(highway, str) else "|".join(highway),
    )


def classifica_arco(u: int, v: int, key: int, dati: dict) -> Arco:
    nome = dati.get("name", "")
    if isinstance(nome, list):
        nome = "|".join(nome)
    hw = dati.get("highway", "unclassified")
    if isinstance(hw, list):
        hw = hw[0]
    hw = hw.replace("-", "_")

    corsie = dati.get("lanes", 1)
    if isinstance(corsie, str):
        corsie = int(corsie.split(";")[0])
    elif isinstance(corsie, list):
        corsie = int(corsie[0])
    try:
        corsie = int(corsie)
    except (ValueError, TypeError):
        corsie = 1

    junction = dati.get("junction", "")
    rotonda = (junction == "roundabout")

    return Arco(
        u=u, v=v, key=key,
        nome=nome,
        lunghezza_m=round(dati.get("length", 0.0), 2),
        velocita_kph=round(dati.get("speed_kph", 50.0), 1),
        tempo_s=round(dati.get("travel_time", 0.0), 2),
        senso_unico=bool(dati.get("oneway", False)),
        bearing=round(dati.get("bearing", 0.0), 1),
        highway=hw,
        corsie=corsie,
        rotonda=rotonda,
    )


# ─────────────────────────────────────────────────────────────────────────────
# 2. DOWNLOAD E ARRICCHIMENTO
# ─────────────────────────────────────────────────────────────────────────────

ox.settings.overpass_url = "https://overpass.kumi.systems/api/interpreter"

if RADIUS:
    print(f"Geocoding centro di {CITTA}...")
    _centro = ox.geocode(PLACE)   # restituisce (lat, lon)
    print(f"Download rete stradale di {CITTA} entro {RADIUS}m dal centro {_centro}...")
    G = ox.graph_from_point(_centro, dist=RADIUS, network_type="drive")
else:
    print(f"Download rete stradale di {CITTA} (solo viabilità urbana)...")
    G = ox.graph_from_place(PLACE, network_type="drive")

# Rimuovi archi autostrada/superstrada dopo il download (più robusto del custom_filter)
_HIGHWAY_ESCLUSI = {"motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link"}
edges_da_rimuovere = [
    (u, v, k)
    for u, v, k, d in G.edges(data=True, keys=True)
    if (lambda hw: hw if isinstance(hw, str) else hw[0] if hw else "")(
        d.get("highway", "")
    ).replace("-", "_") in _HIGHWAY_ESCLUSI
]
G.remove_edges_from(edges_da_rimuovere)
nodi_isolati = [n for n, d in G.degree() if d == 0]
G.remove_nodes_from(nodi_isolati)
print(f"  Rimossi {len(edges_da_rimuovere)} archi e {len(nodi_isolati)} nodi isolati")

print("Aggiunta velocità e tempi di percorrenza...")
G = ox.add_edge_speeds(G)
G = ox.add_edge_travel_times(G)

print("Aggiunta bearing (direzione) degli archi...")
G = ox.add_edge_bearings(G)

print("Download features extra (semafori, stop, rotatorie, attraversamenti)...")
if RADIUS:
    semafori        = ox.features_from_point(_centro, dist=RADIUS, tags={"highway": "traffic_signals"})
    stop            = ox.features_from_point(_centro, dist=RADIUS, tags={"highway": ["stop", "give_way"]})
    rotatorie       = ox.features_from_point(_centro, dist=RADIUS, tags={"junction": "roundabout"})
    attraversamenti = ox.features_from_point(_centro, dist=RADIUS, tags={"highway": "crossing"})
else:
    semafori        = ox.features_from_place(PLACE, tags={"highway": "traffic_signals"})
    stop            = ox.features_from_place(PLACE, tags={"highway": ["stop", "give_way"]})
    rotatorie       = ox.features_from_place(PLACE, tags={"junction": "roundabout"})
    attraversamenti = ox.features_from_place(PLACE, tags={"highway": "crossing"})

# ── FIX OSMnx 2.x: indice è (element_type, id), non (element_type, osmid) ───
def get_ids(gdf) -> set:
    idx = gdf.index
    for level_name in ("id", "osmid"):
        try:
            return set(idx.get_level_values(level_name))
        except KeyError:
            pass
    return set(idx.get_level_values(1))

print("Annotazione nodi...")
semafori_ids    = get_ids(semafori)
stop_ids        = get_ids(stop)
attraversam_ids = get_ids(attraversamenti)

for node, data in G.nodes(data=True):
    data["has_traffic_signal"] = node in semafori_ids
    data["has_stop"]           = node in stop_ids
    data["has_crossing"]       = node in attraversam_ids

print("Annotazione archi con rotatorie...")
rotatorie_ids = get_ids(rotatorie)
for u, v, data in G.edges(data=True):
    osmid = data.get("osmid")
    if isinstance(osmid, list):
        data["is_roundabout"] = any(oid in rotatorie_ids for oid in osmid)
    else:
        data["is_roundabout"] = osmid in rotatorie_ids


# ─────────────────────────────────────────────────────────────────────────────
# 3. COSTRUZIONE STRUTTURE DATI PYTHON
# ─────────────────────────────────────────────────────────────────────────────

nodi: dict[int, Nodo] = {
    n: classifica_nodo(n, d)
    for n, d in G.nodes(data=True)
}
archi: list[Arco] = [
    classifica_arco(u, v, k, d)
    for u, v, k, d in G.edges(data=True, keys=True)
]

# ─────────────────────────────────────────────────────────────────────────────
# 4. STATISTICHE
# ─────────────────────────────────────────────────────────────────────────────

conteggi: dict[str, int] = {}
for nodo in nodi.values():
    conteggi[nodo.tipo] = conteggi.get(nodo.tipo, 0) + 1

print(f"\n--- Mappa {CITTA} ---")
for tipo, n in sorted(conteggi.items()):
    print(f"  {tipo:15s}: {n:>5}")
print(f"  {'archi totali':15s}: {len(archi):>5}")
print(f"  {'sensi unici':15s}: {sum(1 for a in archi if a.senso_unico):>5}")
print(f"  {'bidirezionali':15s}: {sum(1 for a in archi if not a.senso_unico):>5}")
print(f"  {'rotonde':15s}: {sum(1 for a in archi if a.rotonda):>5}")


# ─────────────────────────────────────────────────────────────────────────────
# 5. EXPORT SUMO plain-XML
# ─────────────────────────────────────────────────────────────────────────────

# SUMO usa coordinate metriche. UTM zone 32N (EPSG:32632) copre l'Italia.
_proj = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:32632", always_xy=True)

def latlon_to_xy(lat: float, lon: float) -> tuple[float, float]:
    x, y = _proj.transform(lon, lat)
    return round(x, 2), round(y, 2)


# ── FIX: tipi validi SUMO per i nodi ────────────────────────────────────────
# Valori accettati da netconvert:
#   priority | traffic_light | right_before_left | left_before_right |
#   unregulated | priority_stop | traffic_light_unregulated |
#   allway_stop | zipper | traffic_light_right_on_red | rail_crossing
# "dead_end" e "unregulated" NON sono accettati → usiamo "priority" come
# fallback sicuro per tutti i nodi non semaforici.

def _tipo_sumo(nodo: Nodo) -> str:
    if nodo.tipo == "semaforo":
        return "traffic_light"
    return "priority"   # copre incrocio_x, incrocio_t, via, dead_end


def scrivi_sumo_nodi(nodi: dict[int, Nodo], path: str) -> None:
    root = Element("nodes")
    for osmid, nd in nodi.items():
        x, y = latlon_to_xy(nd.lat, nd.lon)
        SubElement(root, "node", {
            "id":   str(osmid),
            "x":    str(x),
            "y":    str(y),
            "type": _tipo_sumo(nd),
        })
    tree = ElementTree(root)
    indent(tree, space="  ")
    with open(path, "wb") as f:
        tree.write(f, xml_declaration=True, encoding="utf-8")
    print(f"Scritto: {path}")


_HIGHWAY_ESCLUSI = {"motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link"}

def scrivi_sumo_archi(archi: list[Arco], path: str) -> None:
    root = Element("edges")
    for a in archi:
        if a.u == a.v:
            continue
        if a.highway in _HIGHWAY_ESCLUSI:
            continue
        attrs = {
            "id":       f"{a.u}_{a.v}_{a.key}",
            "from":     str(a.u),
            "to":       str(a.v),
            "numLanes": str(a.corsie),
            "speed":    str(round(a.velocita_kph / 3.6, 2)),  # km/h → m/s
            "priority": "1",
        }
        if a.nome:
            attrs["name"] = a.nome
        SubElement(root, "edge", attrs)
    tree = ElementTree(root)
    indent(tree, space="  ")
    with open(path, "wb") as f:
        tree.write(f, xml_declaration=True, encoding="utf-8")
    print(f"Scritto: {path}")


def scrivi_sumo_semafori(nodi: dict[int, Nodo], path: str) -> None:
    """
    NON scriviamo le fasi semaforiche a mano: il numero di link per ogni
    nodo semaforo dipende dalla geometria calcolata da netconvert, e non
    è noto a priori. Scriviamo solo la dichiarazione del nodo come
    traffic_light nel .nod.xml (già fatto in _tipo_sumo) e lasciamo che
    netconvert generi le fasi automaticamente con --tls.guess-signals.

    Questo file viene comunque creato vuoto per compatibilità con lo script.
    """
    root = Element("tlLogics")
    tree = ElementTree(root)
    with open(path, "wb") as f:
        tree.write(f, xml_declaration=True, encoding="utf-8")
    print(f"Scritto: {path} (vuoto — fasi generate da netconvert)")


def chiama_netconvert(prefix: str = "bologna") -> None:
    cmd = [
        "netconvert",
        f"--node-files={prefix}.nod.xml",
        f"--edge-files={prefix}.edg.xml",
        f"--tllogic-files={prefix}.tll.xml",
        f"--output-file={prefix}.net.xml",
        "--geometry.remove",
        "--roundabouts.guess",
        "--junctions.join",
        "--tls.guess-signals",
        "--lefthand", "false",
    ]
    print("Chiamata netconvert...")
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        net_file = f"{prefix}.net.xml"
        if os.path.exists(net_file):
            size_mb = os.path.getsize(net_file) / 1_000_000
            warnings = [l for l in result.stderr.splitlines() if "Warning" in l]
            print(f"netconvert OK → {net_file} ({size_mb:.1f} MB, {len(warnings)} warning)")
            print(f"Apri con: sumo-gui -n {net_file}")
        else:
            # il file non esiste: stampa tutto stderr per diagnosi
            print("netconvert FALLITO — output completo:")
            print(result.stderr)
    except FileNotFoundError:
        print("netconvert non trovato nel PATH")
        print("Installa SUMO: sudo dnf install sumo")
    except subprocess.TimeoutExpired:
        print("netconvert timeout (>180s)")


# ─────────────────────────────────────────────────────────────────────────────
# 6. SCRITTURA ATTRIBUTI SUL GRAFO + SALVATAGGIO GRAPHML
# ─────────────────────────────────────────────────────────────────────────────

print("\nScrivo attributi arricchiti sul grafo...")
for osmid, nodo in nodi.items():
    G.nodes[osmid]["tipo_nodo"]    = nodo.tipo
    G.nodes[osmid]["street_count"] = nodo.street_count

for arco in archi:
    attrs = G.edges[arco.u, arco.v, arco.key]
    attrs["nome"]         = arco.nome
    attrs["lunghezza_m"]  = arco.lunghezza_m
    attrs["velocita_kph"] = arco.velocita_kph
    attrs["tempo_s"]      = arco.tempo_s
    attrs["senso_unico"]  = arco.senso_unico
    attrs["bearing"]      = arco.bearing
    attrs["corsie"]       = arco.corsie
    attrs["rotonda"]      = arco.rotonda

print("Salvataggio mappa_arricchita.graphml...")
ox.save_graphml(G, filepath="mappa_arricchita.graphml")


# ─────────────────────────────────────────────────────────────────────────────
# 7. VISUALIZZAZIONE
# ─────────────────────────────────────────────────────────────────────────────

COLORI_TIPO = {
    "semaforo":   "#e74c3c",
    "incrocio_x": "#e67e22",
    "incrocio_t": "#f1c40f",
    "via":        "#2ecc71",
    "dead_end":   "#95a5a6",
}
node_colors = [COLORI_TIPO.get(nodi[n].tipo, "#ffffff") for n in G.nodes()]

print(f"Rendering mappa {CITTA}...")
fig, ax = ox.plot_graph(
    G,
    node_color=node_colors,
    node_size=3,
    edge_color="#333333",
    edge_linewidth=0.4,
    bgcolor="#111111",
    figsize=(20, 20),
    show=False,
    close=False,
)
ax.set_title(f"{CITTA} — rete stradale", color="white", fontsize=16, pad=12)
fig.savefig(f"{PREFIX}.png", dpi=150, bbox_inches="tight",
            facecolor=fig.get_facecolor())
print(f"Immagine salvata: {PREFIX}.png")


# ─────────────────────────────────────────────────────────────────────────────
# 8. ESPORTA SUMO E GENERA .net.xml
# ─────────────────────────────────────────────────────────────────────────────

print("\nEsportazione SUMO plain-XML...")
scrivi_sumo_nodi(nodi, f"{PREFIX}.nod.xml")
scrivi_sumo_archi(archi, f"{PREFIX}.edg.xml")
scrivi_sumo_semafori(nodi, f"{PREFIX}.tll.xml")

chiama_netconvert(PREFIX)

print(f"""
╔══════════════════════════════════════════════════════════════╗
║  File generati:                                              ║
║  mappa_arricchita.graphml  → NetworkX / Gephi                ║
║  {PREFIX+".png":<42s}  → visualizzazione      ║
║  {PREFIX+".nod.xml":<42s}  → nodi SUMO           ║
║  {PREFIX+".edg.xml":<42s}  → archi SUMO          ║
║  {PREFIX+".tll.xml":<42s}  → semafori SUMO        ║
║  {PREFIX+".net.xml":<42s}  → rete SUMO            ║
╠══════════════════════════════════════════════════════════════╣
║  Per navigare la mappa:                                      ║
║    sumo-gui -n {PREFIX+".net.xml":<46s}║
╚══════════════════════════════════════════════════════════════╝
""")