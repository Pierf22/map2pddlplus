# map2pddlplus

Convert urban road networks into **PDDL+** planning problems and solve them with a temporal planner.

Given a city map (via OpenStreetMap / SUMO), `map2pddlplus` generates a PDDL+ domain and problem that models traffic lights, pedestrian crossings, and a vehicle navigating the network — then invokes [ENHSP](https://gitlab.com/enricos83/ENHSP-Public) to find a valid timed plan.

---

## Pipeline

```
OpenStreetMap
     │
     ▼
  SUMO XML          (nodes, edges, traffic lights)
     │
     ▼
  PDDL+ domain      (vehicle, traffic lights, pedestrian crossings as processes/events)
  PDDL+ problem     (topology, distances, timing, initial state)
     │
     ▼
  ENHSP-20          (temporal planner, GBFS + blcost heuristic)
     │
     ▼
  Timed action plan
```

---

## Requirements

- Python 3.10+
- Java 11+ (for ENHSP)
- [SUMO](https://sumo.dlr.de/) (`netconvert`) — for map conversion

---

## Quick Start

```bash
# 1. Convert OSM to SUMO network
bash scripts/01_osm_to_sumo/build_network.sh

# 2. Convert SUMO XML to PDDL+
python scripts/02_sumo_to_pddl/xml_to_pddl.py data/sumo_xml/bologna.nod.xml \
  --graphml data/graphml/mappa_arricchita.graphml

# 3. Solve
python scripts/03_planner/runner.py pddl/domain/domain.pddl pddl/problems/problem.pddl
```

---

## Example Output

```
=== PLAN ===
  Step  1 [t= 1]:  (drive-from-street   car1  st-start  tl-red)
  Step  2 [t=10]:  (drive-from-signal   car1  tl-red    st-mid)
  Step  3 [t=14]:  (drive-from-street   car1  st-mid    ped-cross)
  Step  4 [t=28]:  (drive-from-crossing car1  ped-cross tl-green)
  Step  5 [t=44]:  (drive-from-signal   car1  tl-green  st-end)
============
Total steps: 5
```

Each step is an instantaneous vehicle action. Between steps, PDDL+ processes advance autonomously: traffic lights cycle, pedestrians cross, the vehicle accelerates/brakes.

---

## Available Problems

| File | Description |
|------|-------------|
| `pddl/problems/problem.pddl` | Example route with 2 traffic lights and 1 crossing |
| `pddl/problems/bologna_problem.pddl` | Real Bologna network (807 nodes, 8 traffic lights, 6 crossings) |
| `pddl/problems/test_minimal.pddl` | 2 street nodes, no obstacles |
| `pddl/problems/test_semaforo_verde.pddl` | 1 traffic light, already green |
| `pddl/problems/test_semaforo_rosso.pddl` | 1 traffic light, red (mandatory wait) |

---

## Planner Options

Extra arguments after the problem file are forwarded directly to ENHSP:

```bash
# Coarser time discretization (faster, less precise)
python scripts/03_planner/runner.py pddl/domain/domain.pddl pddl/problems/problem.pddl -d 2

# Alternative heuristic (may stall on mandatory waits)
python scripts/03_planner/runner.py pddl/domain/domain.pddl pddl/problems/problem.pddl -h hadd
```

| Flag | Default | Notes |
|------|---------|-------|
| `-s` | `gbfs` | Search strategy |
| `-h` | `blcost` | Heuristic — use `blcost` when mandatory waits are present |
| `-d` | `1` | Time delta in seconds — increase to reduce state space |

---

## Project Structure

```
map2pddlplus/
├── data/
│   ├── graphml/          # Enriched graph (speed, crossings, …)
│   ├── images/           # Map visualizations
│   └── sumo_xml/         # Raw SUMO network files
├── pddl/
│   ├── domain/           # domain.pddl  (PDDL+ processes & events)
│   └── problems/         # One .pddl per scenario
├── scripts/
│   ├── 01_osm_to_sumo/   # OSM → SUMO conversion
│   ├── 02_sumo_to_pddl/  # SUMO XML → PDDL+ problem generator
│   └── 03_planner/       # ENHSP runner
└── tools/
    └── enhsp-20.jar
```

---

## How It Works

The PDDL+ domain models three kinds of graph nodes:

- **Street** — plain road segment with a length and per-arc speed limit
- **Traffic-light** — cyclic red/yellow/green process; car must wait for green before driving through
- **Crossing** — pedestrian crossing with a timed occupancy window; car must wait if pedestrians are present

The vehicle (`car1`) moves through the network by executing instantaneous drive actions. Continuous processes (acceleration, cruising, braking, signal timers, pedestrian timers) run in parallel and are integrated by ENHSP at each time step.

Speed limits are per road arc (read from the OSMnx GraphML `velocita_kph` attribute), reflecting real Bologna limits: 30 km/h (8.33 m/s) in the centre, 10 km/h (2.78 m/s) in ZTL zones, 50 km/h (13.89 m/s) on main roads.

---

## License

MIT
