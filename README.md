<div align="center">

<img src="images/map_3_path.png" alt="Optimal and alternative routes planned on the real Bologna road network" width="100%">

# 🗺️ map2pddlplus

**An end-to-end pipeline that turns real city maps into PDDL+ planning problems, then solves urban routing with a continuous-time automated planner.**

<p>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white">
  <img alt="PDDL+" src="https://img.shields.io/badge/PDDL+-Planning-5C2D91?style=for-the-badge">
  <img alt="ENHSP" src="https://img.shields.io/badge/Planner-ENHSP-00843D?style=for-the-badge">
  <img alt="OpenStreetMap" src="https://img.shields.io/badge/OpenStreetMap-7EBC6F?style=for-the-badge&logo=openstreetmap&logoColor=white">
  <img alt="SUMO" src="https://img.shields.io/badge/SUMO-FFB300?style=for-the-badge">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white">
</p>

</div>

---

## Overview

**map2pddlplus** turns a real geographic area into a formal model of its traffic and road network, then uses automated planning to find optimal routes that respect traffic lights, pedestrian crossings, stops, and speed limits.

The pipeline ingests real cartographic data from **OpenStreetMap**, enriches it through **SUMO**, compiles it into **PDDL+**, and solves it with the **ENHSP** planner. A **FastAPI** web interface lets you draw an area on the map and generate a planning problem from it, with no manual data wrangling.

The case study throughout is the historic centre of **Bologna, Italy**: ~95 nodes and ~168 directed edges built entirely from real OSM attributes.

## What this project demonstrates

### 1. Continuous-time route planning in PDDL+

The core is a PDDL+ domain that models the city as a hybrid system:

- **Continuous kinematics.** Vehicle motion is driven by linear processes that integrate speed and position over time.
- **Timed traffic lights.** Green/yellow/red cycles are modelled as independent timed automata the planner must wait on.
- **Dynamic obstacles.** Pedestrian crossings activate on a timer, forcing the vehicle to wait before proceeding.
- **Real road topology.** Stops, per-edge speed limits, and real OSM distances shape every decision.

### 2. Python vs PDDL+ traffic model (`final_files/`)

A side-by-side benchmark computes the **same** traffic model two ways, a direct Python implementation and the identical formulation solved by the ENHSP PDDL+ planner, across three stages:

1. **Dijkstra**: network distance from every node to each point of interest (POI)
2. **Gravity model**: traffic load on every edge as a function of the POIs
3. **BPR**: estimated speed on every edge given its load

Each script prints its runtime, so the expressiveness-versus-performance trade-off between imperative code and declarative planning is directly observable. See [`final_files/README.md`](final_files/README.md).

## Architecture

The workflow is a four-stage pipeline:

```
  ┌─────────────┐   ┌──────────────┐   ┌─────────────────┐   ┌──────────┐
  │ Web / OSM   │ → │  SUMO XML    │ → │  PDDL Translator │ → │  ENHSP   │
  │ area select │   │ (netconvert) │   │  (xml_to_pddl)   │   │  planner │
  └─────────────┘   └──────────────┘   └─────────────────┘   └──────────┘
     FastAPI           OSMnx + SUMO        road net → PDDL+       optimal plan
```

1. **Web interface.** A FastAPI app lets the user select an area on an interactive map.
2. **Data ingestion.** Python scripts pull data from OpenStreetMap (OSMnx) and convert it to SUMO XML via `netconvert`.
3. **PDDL translation.** `xml_to_pddl.py` compiles the road network and dynamic parameters into a PDDL+ problem.
4. **Planning.** ENHSP searches for a plan that optimises a metric such as travel time.

## Quick start

### Requirements

- **Python 3.10+**
- **Java 11+** (required by the ENHSP planner)
- **SUMO** (its `netconvert` tool must be on the `PATH`)

### Setup

```bash
git clone https://github.com/Pierf22/map2pddlplus.git
cd map2pddlplus
pip install -r webapp/requirements.txt
```

Make sure the ENHSP planner (`tools/enhsp-20.jar`) is available.

### Run the web interface

```bash
python -m uvicorn webapp.main:app --reload
```

Then open `http://127.0.0.1:8000`, select an area, and generate its PDDL problem.

### Generate a problem from the CLI

```bash
python scripts/02_sumo_to_pddl/xml_to_pddl.py \
  data/sumo_xml/bologna.nod.xml \
  --graphml data/graphml/mappa_arricchita.graphml
```

### Run the planner

```bash
java -jar tools/enhsp-20.jar \
  -o pddl/domain/domain.pddl \
  -f pddl/problems/problem.pddl \
  -s gbfs -h blcost -d 1
```

## From OpenStreetMap to PDDL+

Every fact in the planning problem comes from **real OSM data**, extracted via OSMnx and SUMO and compiled into PDDL+ predicates and functions.

| OSM element | OSM tag / attribute | PDDL type | Predicate / function |
|---|---|---|---|
| **Traffic light** | `highway=traffic_signals` | `traffic-light` (`tl` prefix) | `(light-green/yellow/red ...)` |
| **Pedestrian crossing** | `highway=crossing` | `crossing` (`ped` prefix) | `(ped-active ...)`, `(ped-done ...)` |
| **Stop / give-way sign** | `highway=stop` or `highway=give_way` | predicate on `street` | `(has-stop ...)` |
| **Road topology** | directed OSM edges | relation | `(adjacent ?a ?b)` per edge |
| **Edge distance** | `length` (metres, from OSM) | numeric function | `(= (distance ?a ?b) <m>)` |
| **Speed limit** | `maxspeed` → `speed_kph` (km/h → m/s) | numeric function | `(= (speed-limit ?a ?b) <m/s>)` |
| **Node coordinates** | `x`, `y` UTM (EPSG:32632) | metadata | Euclidean-distance fallback |
| **OpenStreetMap ID** | `osmid` | metadata | embedded in the PDDL id: `st{osmid}_{street}` |

**Node types.** `street` nodes are ordinary junctions (T, X, dead-end) and are freely traversable. `traffic-light` nodes force the planner to wait for the green phase (default 30 s green / 5 s yellow / 30 s red, configurable). `crossing` nodes force a wait for the pedestrian transit to clear (default activation 30 s, duration 15 s, configurable).

**Real numbers in the Bologna problem.** Edge distances range from 2.7 m to 357.9 m; speed limits are mostly 30 km/h (8.333 m/s) in the restricted-traffic zone, with stretches at 20 and 10 km/h; ~95 nodes (92 streets, 2 traffic lights, 1 crossing) and ~168 directed edges.

## Repository structure

```
map2pddlplus/
├── webapp/              # FastAPI + Jinja2 web interface
├── scripts/             # OSM → SUMO → PDDL pipeline
│   ├── 01_osm_to_sumo/
│   └── 02_sumo_to_pddl/
├── pddl/
│   ├── domain/          # domain.pddl (the PDDL+ logic)
│   └── problems/        # test problems and templates
├── scenarios/           # worked routing scenarios + interactive maps
├── final_files/         # Python vs PDDL+ traffic-model benchmark
├── data/                # OSM, SUMO XML, GraphML, generated runs
├── images/              # rendered route maps
└── presentation/        # slides (HTML + PDF)
```

## Quick test problems

Preconfigured scenarios in `pddl/problems/` validate individual features:

- `test_minimal.pddl`: basic movement between two nodes
- `test_semaforo_rosso.pddl`: the vehicle must wait for green
- `test_semaforo_verde.pddl`: immediate crossing on green

## Tech stack

`Python` · `PDDL+` · `ENHSP` · `OpenStreetMap` · `OSMnx` · `NetworkX` · `SUMO` · `FastAPI` · `Jinja2` · `Folium` · `pyproj` · `NumPy`
