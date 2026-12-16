<div align="center">
  <img src="../images/optimal_route_map.png" alt="PDDL+ optimal route computed on the real Bologna road network" width="100%">
</div>

# Python vs PDDL+ on the traffic model

This folder compares two ways of computing the same traffic model on a real
map (the historic centre of Bologna): a direct Python implementation, and the
exact same formulation solved with the ENHSP PDDL+ planner.

The computation is split into three stages:

1. **Dijkstra**: distance from every node to 3 points of interest (POIs)
2. **Gravity model**: traffic load on every edge as a function of the POIs
3. **BPR**: from traffic load to estimated speed on every edge

Each stage has two separate scripts that perform the same computation:

- `python/1_dijkstra.py`, `python/2_gravity.py`, `python/3_bpr.py`
- `pddl/1_dijkstra.py`, `pddl/2_gravity.py`, `pddl/3_bpr.py`

Each script prints its runtime, so the two approaches can be compared directly.

## Requirements

- Java (for ENHSP)
- Python 3 (no external libraries required)

## How to run

From the `final_files` folder, the Python side (a few seconds in total):

    python3 python/1_dijkstra.py
    python3 python/2_gravity.py
    python3 python/3_bpr.py

The PDDL+ side (a few minutes in total; ENHSP prints the plan it finds and the
values it computes step by step):

    python3 pddl/1_dijkstra.py
    python3 pddl/2_gravity.py
    python3 pddl/3_bpr.py

Run the scripts in order (1, then 2, then 3): each stage reads the previous
stage's output from `output/python/` or `output/pddl/`.

## Indicative timing

Python side: under a second in total.

PDDL+ side: stage 1 about 3 minutes, stage 2 about 40 seconds, stage 3 about
2 minutes.

## Structure

- `domains/`: the three PDDL+ domains (Dijkstra, gravity model, BPR)
- `data/`: input data: road graph and the 3 POIs used in the comparison
- `output/python/`, `output/pddl/`: results produced by the scripts
