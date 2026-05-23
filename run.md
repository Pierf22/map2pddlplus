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
   ├─ reads domain.pddl  (PDDL+ domain: semafori, passaggi, macchina)
   ├─ reads problem.pddl (topologia, distanze, timing pedoni, stato iniziale)
   │
   └─ invokes ENHSP-20
         java -jar tools/enhsp-20.jar
              -o domain.pddl
              -f problem.pddl
              -onlyplan
              -s gbfs          ← Greedy Best First Search
              -h blcost        ← euristica 1-0 (unica che funziona con attese obbligatorie PDDL+)
              -d 1             ← discretizzazione temporale 1 secondo
```

ENHSP risolve il problema PDDL+ con processi continui (velocità/accelerazione macchina, timer semafori, timer pedoni) ed eventi istantanei (cambio fase semaforo, inizio/fine attraversamento).

## Output

```
=== PLAN ===
  Step  1 [t=1]:  (startDriveFromVia auto1 via-start s-red)
  Step  2 [t=10]: (startDriveFromSemaforo auto1 s-red via-mid)
  Step  3 [t=14]: (startDriveFromVia auto1 via-mid p-cross)
  Step  4 [t=28]: (startDriveFromPassaggio auto1 p-cross s-green)
  Step  5 [t=44]: (startDriveFromSemaforo auto1 s-green via-end)
============
Total steps: 5
```

Ogni riga è un'azione istantanea della macchina. Il tempo `t=N` è il secondo in cui l'azione scatta. Tra un'azione e l'altra i processi PDDL+ avanzano autonomamente (semafori ciclano, pedoni attraversano, la macchina accelera/frena).

## Problems Available

| File | Descrizione |
|---|---|
| `pddl/problems/problem.pddl` | Esempio: via-start→s-red→via-mid→p-cross→s-green→via-end |
| `pddl/problems/bologna_problem.pddl` | Rete reale Bologna (807 nodi, 8 semafori, 6 passaggi) |
| `pddl/problems/test_minimal.pddl` | 2 nodi, nessun ostacolo |
| `pddl/problems/test_semaforo_verde.pddl` | 1 semaforo già verde |
| `pddl/problems/test_semaforo_rosso.pddl` | 1 semaforo rosso (attesa obbligatoria) |

Esempio con un problema diverso:

```bash
python scripts/03_planner/runner.py pddl/domain/domain.pddl pddl/problems/test_semaforo_rosso.pddl
```

## Override Heuristic / Delta

Gli argomenti extra dopo i file vengono passati direttamente a ENHSP, sovrascrivendo i default:

```bash
# Aumenta il delta a 2s (più veloce, meno preciso)
python scripts/03_planner/runner.py pddl/domain/domain.pddl pddl/problems/problem.pddl -d 2

# Forza euristica hadd (attenzione: può bloccarsi su attese obbligatorie)
python scripts/03_planner/runner.py pddl/domain/domain.pddl pddl/problems/problem.pddl -h hadd
```

## Note su Euristica e Performance

- **`-h blcost`** (default): fa fallback a euristica 1-0, esplora sistematicamente. Funziona sempre ma non guida verso l'ottimo.
- **`-h hadd`**: si blocca quando `h` rimane costante durante attese obbligatorie (semaforo rosso, pedone che attraversa) — la GBFS abbandona il ramo.
- **`-d 1`** (default): granularità 1 secondo. Aumentare (es. `-d 2`) riduce lo spazio di stati ma può far saltare eventi.

## Rigenerare il Problema Bologna

```bash
cd data/sumo_xml
python ../../scripts/02_sumo_to_pddl/xml_to_pddl.py bologna.nod.xml \
  --graphml ../graphml/mappa_arricchita.graphml
mv bologna_problem.pddl ../../pddl/problems/
```
