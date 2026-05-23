# Urban Traffic Planner — How to Run

## Quick Start

From the project root (`urban_traffic_planner/`):

```bash
python scripts/03_planner/runner.py pddl/domain/domain.pddl pddl/problems/problem.pddl
```

## What Happens

```
runner.py
   │
   ├─ reads domain.pddl  (PDDL+ domain: traffic lights, crossings, car kinematics)
   ├─ reads problem.pddl (road topology, distances, speed limits, pedestrian timing)
   │
   └─ invokes ENHSP-20
         java -jar tools/enhsp-20.jar
              -o domain.pddl
              -f problem.pddl
              -onlyplan
              -s gbfs          ← Greedy Best First Search
              -h blcost        ← 1-0 heuristic (only one that works with mandatory waits in PDDL+)
              -d 1             ← time discretization: 1 second per step
```

ENHSP solves the PDDL+ problem with continuous processes (car speed/acceleration, signal timers, pedestrian timers) and instantaneous events (phase transitions, crossing start/end, car arrival).

## Output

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

Each line is an instantaneous car action. The time `t=N` is the second at which the action fires. Between actions, PDDL+ processes advance autonomously (lights cycle, pedestrians cross, the car accelerates/brakes).

## Drive Actions

| Action | Preconditions |
|--------|---------------|
| `drive-from-street`   | car at a `street` node, edge exists |
| `drive-from-signal`   | car at a `traffic-light` node, edge exists, **light is green** |
| `drive-from-crossing` | car at a `crossing` node, edge exists, **no pedestrians active** |

## Problems Available

| File | Description |
|---|---|
| `pddl/problems/problem.pddl` | Example: st-start→tl-red→st-mid→ped-cross→tl-green→st-end |
| `pddl/problems/bologna_problem.pddl` | Real Bologna network (807 nodes, 8 traffic lights, 6 crossings) |
| `pddl/problems/test_minimal.pddl` | 2 street nodes, no obstacles |
| `pddl/problems/test_semaforo_verde.pddl` | 1 traffic light, starts green |
| `pddl/problems/test_semaforo_rosso.pddl` | 1 traffic light, starts red (mandatory wait) |

Run a specific problem:

```bash
python scripts/03_planner/runner.py pddl/domain/domain.pddl pddl/problems/test_semaforo_rosso.pddl
```

## Override Heuristic / Delta

Extra arguments after the problem file are passed directly to ENHSP, overriding defaults:

```bash
# Increase delta to 2 s (faster search, less precise timing)
python scripts/03_planner/runner.py pddl/domain/domain.pddl pddl/problems/problem.pddl -d 2

# Force hadd heuristic (warning: may stall on mandatory waits)
python scripts/03_planner/runner.py pddl/domain/domain.pddl pddl/problems/problem.pddl -h hadd
```

## Heuristic and Performance Notes

- **`-h blcost`** (default): falls back to 1-0 heuristic — explores systematically. Always finds a plan but does not guide toward shortest time.
- **`-h hadd`**: stalls when `h` stays constant during mandatory waits (red light, active crossing) — GBFS abandons the branch.
- **`-d 1`** (default): 1-second granularity. Increase (e.g. `-d 2`) to shrink the state space at the cost of possibly skipping events.

## Regenerate the Bologna Problem

```bash
python scripts/02_sumo_to_pddl/xml_to_pddl.py data/sumo_xml/bologna.nod.xml \
  --graphml data/graphml/mappa_arricchita.graphml
mv bologna_problem.pddl pddl/problems/
```
