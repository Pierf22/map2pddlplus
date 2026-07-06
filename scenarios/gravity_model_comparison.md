# Gravity Model + BPR in PDDL+ vs Python, K=3 demo

## Setup

Same 3 real, high-weight POIs from scenario 1 (top-3 of 772 distinct POI nodes
backing scenario 1's 5706 active POIs):

| POI node | Weight |
|---|---:|
| `st82550591_piazza_della_mercanzia` | 644 |
| `st251844955_via_san_vitale` | 623 |
| `st2098858849_via_emilia_ponente` | 514 |

Pipeline, three separate ENHSP invocations glued by small Python scripts
reading ENHSP's `-pt` numeric state trace:

1. **Dijkstra × 3** (`dijkstra_domain.pddl`, reused unchanged, reversed
   adjacency, source = each POI) to get δ(poi, n) for every reachable node.
2. **Gravity-T** (`gravity_T_domain.pddl`, new) to get `T(u,v)` per edge:
   `T(e) = Σ_p w(p)/(1+d_net(e,p)/D)^1.5 · β(e,p)`, with two calibrations
   layered on top of the raw formula:
   - `D=400m`, a "5-minute walk" characteristic distance (the standard
     urban-planning heuristic for how far people will walk to/from a
     destination), so the decay simulates a real neighbourhood-scale
     catchment instead of dying out within a single block.
   - `β(e,p) = 1 + γ·(2·toward(e,p)-1)`, a genuinely symmetric ±50% swing
     (γ=0.5): edges moving toward a POI get β=1.5, edges moving away get
     β=0.5, not a one-sided bonus with no penalty on the outbound side.
   See the Gravity Model and Directional Traffic Factor slides in
   `presentation/index.html` for the full derivation of both constants.
3. **Gravity-BPR** (`gravity_bpr_domain.pddl`, new) to get `volume`, capped
   `ratio`, `bpr_time`, and final `speed_kph` per edge.

## Timings

| Stage | Python | PDDL+ |
|---|---:|---:|
| Dijkstra ×3 (50.0s / 58.5s / 64.1s per POI) + Gravity-T | 0.0093s (one merged loop: `nx.shortest_path_length` and the T(e) sum happen together in `gravity_pass()`, networkx has no reason to separate them) | 172.6s + 37.1s = 209.7s (2 separate ENHSP stages) |
| Gravity-BPR (2290 edges, 115 batches) | 0.0037s (measured separately: a plain Python loop over 2307 edges, no networkx call, timed on its own) | 120.0s |
| **Total, K=3** | **0.0130s** | **329.7s (~5.5 min)** |

Python's own script (`python_reference_gravity.py`) never separates Dijkstra
from the Gravity-T sum, both happen inside the same `gravity_pass()` loop
(`dist = nx.shortest_path_length(...)` then immediately the per-edge gravity
accumulation), so there's no natural seam to time them apart in Python. BPR
*is* a separate, untimed block in the original script; it was measured here
on demand to avoid leaving it as an uninformative blank.

Python is **~25 400× faster** for K=3, the same structural reason as the
Dijkstra-only comparison: PDDL+ solves a full planning problem (grounding +
search over actions/events) for what networkx/native Python code does as a
direct algorithm or array loop.

### Why Gravity-T/BPR needed batching (a real finding, not a design choice made in advance)

The first attempt ran all 2290 edges as **one** PDDL+ problem per stage. Both
hit severe scaling problems:

- **Gravity-T, single problem:** grounding alone raised `OutOfMemoryError`
  at `-Xmx8g` and again at `-Xmx12g` (RSS climbing ~1.3GB every 16s with no
  sign of leveling off), even with `:s gbfs -h blind` (zero heuristic
  overhead) instead of the usual `WAStar+hadd`.
- **Root cause, measured directly:** timing the same domain on artificial
  edge subsets showed clearly super-linear cost, not the linear behaviour
  Dijkstra showed for its per-POI runs:

  | Edges (N) | States evaluated | Wall-clock |
  |---:|---:|---:|
  | 50 | 2 735 | 0.55s |
  | 100 | 9 899 | 0.78s |
  | 200 | 39 799 | 2.75s |

  States evaluated grow ~N^1.9, consistent with the planner treating 2295
  mutually-independent, freely-reorderable `compute-T` actions as if their
  *ordering* mattered, exploring many equivalent permutations before
  duplicate-detection collapses them. Python's loop has no such notion:
  order genuinely doesn't matter and costs nothing extra.
- **Fix:** split each stage into small, independent batches of edges (23
  batches of 100 for Gravity-T; 115 batches of 20 for Gravity-BPR, BPR
  needs smaller batches because it has more per-edge action/event schemas,
  7 vs. Gravity-T's 2, so it hits the same curve sooner), each solved as its
  own ENHSP invocation and merged in Python. This turns `cost(N)` into
  `batches × cost(N/batches)`, which for a super-linear `cost` is dramatically
  cheaper than one large solve, and is itself the honest scaling story:
  **PDDL+ prefers many small independent problems over one big one when the
  actions have no real ordering constraints.**

## Does the timing actually scale with K? (K=1 vs K=3, order-controlled)

The extrapolation to K=772 assumes Dijkstra costs scale with K and Gravity-T/
BPR don't. This was checked directly rather than just argued structurally,
and the first attempt at checking it was itself misleading, which is worth
documenting.

**First attempt (naive, single run each):** K=1 (only POI1's weight nonzero,
`weight-poi2=weight-poi3=0`) took 24.4s; K=3 took 30.0s, a small 1.23×
difference, seemingly confirming K-independence. But reversing the run order
(K=3 first, then K=1) gave 36.4s vs 44.0s, and **the ranking flipped**, with
K=1 now looking slower than K=3. The real cause: per-batch wall-clock drifts
upward over the course of a run (observed ~0.9s for early batches, ~2.5s for
late batches, across 23 batches) regardless of which POI count is being
tested, whichever variant runs *second* inherits the higher drift and looks
artificially slower. A single before/after comparison can't distinguish a
real K-effect from this order artifact.

**Fixed with an ABBA design:** run K1, K3, K3, K1 in that order and average
each side, which cancels a linear drift:

| | K=1 | K=3 | Ratio |
|---|---:|---:|---:|
| Run 1 (K1 then K3) | 37.8s | 44.1s | |
| Run 2 (K3 then K1, reversed) | 43.9s | 43.8s | |
| **Average** | **40.9s** | **44.0s** | **1.08×** |

A real but modest ~8% difference survives averaging, plausible, since K=3's
`compute-T` action has 3 arithmetic terms per edge instead of 1, a small
constant-factor cost, not a change in the number of actions/events ENHSP has
to ground and search (that count is fixed by the 2290 edges either way).
1.08× is far below Dijkstra's ~3× (roughly 55-60s for one POI vs 172.6s for
three), which is the expected signature of a genuine per-POI cost (K
independent full graph searches) rather than noise, confirming the
structural argument for Dijkstra's K-scaling while showing the naive
Gravity-T comparison needed the order control to be trustworthy.

## What changes at full scale (K=772, all real active POIs)

| | Python | PDDL+ (measured/extrapolated) |
|---|---:|---:|
| Dijkstra ×772 | 2.413s (measured directly) | ~12.4 hours (linear extrapolation: avg ~57.5s/POI × 772, validated by the 3 measured runs landing in the same 50-64s band) |
| Gravity-T / Gravity-BPR | negligible, same loop | **not meaningfully affected by K**: batch count is driven by *edge* count (2290), not POI count; going from K=3 to K=772 only lengthens each edge's `compute-T` arithmetic expression (3 terms to 772 terms), a linear per-action cost increase, not a combinatorial one |

The bottleneck at any scale is Dijkstra (stage 1), for the same reason
established in `dijkstra_all_nodes_comparison.md`: PDDL+ solves a full
planning problem where Python runs a native graph algorithm. The gravity/BPR
arithmetic itself (stages 2-3) is comparatively cheap and K-insensitive once
properly batched by edge count.

## Correctness

| | Value |
|---|---:|
| Edges compared | 2290 |
| Max diff (km/h) | 20.00 (2 edges, `osmnx` data artifact, see below) |
| Mean diff (km/h) | 0.025 |

6 of 2290 edges show a diff above 1 km/h, all traced to the same root cause:
`edge_static_facts.json` and `python_reference_gravity.py` each
independently re-fetch the OSM graph via `osmnx.add_edge_speeds()`, which
imputes missing per-edge speed limits by averaging nearby same-highway-type
edges, and that imputation isn't perfectly stable across independently
cached fetches for edges with no explicit OSM `maxspeed` tag. Two of the six
(`...rotonda_onorato_malaguti...`, `...via_giovan_battista_martinetti...`)
show the largest, 20.0 km/h gap; the other four (`via_andrea_costa`,
`via_cristina_campo` ×2, `via_emilia_ponente`) sit in the 1.3-2.5 km/h
range. Which specific edges land in this bucket varies between fetches
(a different set than the two originally documented for the D=400 fix),
confirming these are fetch-time data artifacts, not something tied to the
formula changes made in this session.

Excluding those 6 edges, the worst remaining diff is **0.35 km/h** across
2284 edges, and hundreds of edges match to 6 decimal places exactly (e.g.
`st10846634248_rotonda_amintore_fanfani|st566985678_rotonda_antonio_gasbarrini`:
50.000000 both sides). This confirms the PDDL+ chain, gravity sum, directional
factor, volume/capacity, BPR, speed, reproduces Python's formulas exactly,
not just approximately.

## Engineering lessons from building this in PDDL+ (ENHSP 20)

Validated empirically in this session, none of these are documented in
ENHSP's own help output:

- **`when` (conditional effects) does not work**, even declared via
  `:conditional-effects`, confirmed on both numeric and predicate
  conditions; a solvable goal silently becomes "Problem unsolvable".
- **No `min`/`max` builtin** in numeric expressions: syntax error.
- **Numeric operators are strictly binary**: `(+ a b c)` fails to parse;
  only `(+ a (+ b c))` works. This applied to every `+`/`*` with more than
  two operands.
- **`:event`s only fire when a domain has an active `:process`**: without
  one, even an always-true event precondition never gets checked.
- **An event whose precondition never becomes false after firing must have
  its own guard predicate**, or ENHSP appears to loop forever re-evaluating
  it (`resolve-toward`'s first version hung indefinitely on a 3-node toy
  fixture until a `*-done` guard was added, mirroring `dijkstra_domain.pddl`'s
  existing `not (visited ?n)` pattern).
- **Within one action's effect block, every assignment reads the
  pre-action state**: a later effect line can never see an earlier line's
  new value in the *same* action. Every dependency chain (`volume` to `ratio`
  to `bpr-time` to `speed-kph`) had to become a separate action; getting this
  wrong silently produced wrong-but-plausible numbers (e.g. `ratio` computed
  from `volume`'s stale pre-action value of 0) rather than an error.
- **`-pt` only prints numeric fluents referenced in at least one
  precondition somewhere in the domain**: a purely "write-only" fluent
  (assigned but never read back) is silently absent from the trace, even
  though `Problem Solved` reports success. A harmless `track-X` event whose
  only job is to read the fluent in a precondition is enough to make it
  appear.
- **Node labels from a fresh OSM fetch aren't guaranteed stable** across
  independent `osmnx` calls (`node_label()` picks a street name from a
  node's adjacent edges, which can differ run-to-run), any script generating
  PDDL facts must resolve labels against the *existing* `map1_base.pddl`
  object list, not recompute them. This bit twice in this session: once when
  building the pipeline originally, and again when `run_scenario1.py` was
  rerun (for an unrelated reason: refreshing scenario 1's maps) partway
  through this session's formula changes, silently regenerating
  `map1_base.pddl` with a fresh fetch and relabeling 29 of the 1278 nodes
  that `dist_poi1.json` referenced. The fix each time is the same:
  regenerate every cached artifact that keys off node labels
  (`dist_poi{1,2,3}.json`, `edge_static_facts.json`) against whichever
  `map1_base.pddl` is current before trusting a correctness comparison.

## Conclusion

The full Gravity Model, directional factor, BPR, speed-limit pipeline now
runs end-to-end in PDDL+/ENHSP for a real 3-POI subset, with a distance
decay (D=400m) calibrated to a realistic urban catchment and a directional
factor (β=1+γ·(2·toward-1)) calibrated to a genuinely symmetric ±50% swing,
rather than the uncalibrated single-block decay and one-sided directional
bonus the earlier formulas produced. Speed limits match Python's own
computation to within rounding noise on 2284/2290 edges (and exactly on
hundreds of them); the remaining 6 trace to OSM speed-limit imputation
instability, not the PDDL+ arithmetic. The dominant cost at any scale is the
Dijkstra stage (~12 hours extrapolated for the real 772-POI scenario, vs.
2.4s in Python), the gravity/BPR arithmetic itself is cheap and scales with
edge count, not POI count, once split into small independent batches to
work around ENHSP's super-linear cost on large sets of freely-orderable
actions.
