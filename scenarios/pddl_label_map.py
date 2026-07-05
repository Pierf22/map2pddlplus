import re

_SRC = "/home/pierfo/Documents/AutomatedPlanning/urban_traffic_planner/scenarios/map1_base.pddl"
_OBJ_RE = re.compile(r"\(:objects\s*\n\s*(.*?)\s*-\s*street", re.S)
_TOKEN_RE = re.compile(r"^st(\d+)(_.*)?$")


def load_label_by_osmid(src: str = _SRC) -> dict[int, str]:
    """Canonical osmid -> PDDL node label, parsed directly from map1_base.pddl.

    node_label() (scripts/generate_bologna_centro.py) picks a street name from
    a node's adjacent edges non-deterministically across independent osmnx
    fetches (observed: osmid 82550591 labeled 'piazza_della_mercanzia' in
    map1_base.pddl but 'strada_maggiore' on a fresh fetch in this session).
    Any script that needs a PDDL label for a given osmid must go through this
    map instead of recomputing node_label() on a freshly fetched graph.
    """
    text = open(src).read()
    tokens = _OBJ_RE.search(text).group(1).split()
    result = {}
    for tok in tokens:
        m = _TOKEN_RE.match(tok)
        if m:
            result[int(m.group(1))] = tok
    return result
