# Report — Shortest Path (Dijkstra) via PDDL classico vs networkx

**Progetto:** map2pddlplus
**Esperimento:** sostituire/affiancare `nx.shortest_path_length` (usato nel Gravity Model di
`scenarios/scenario_1/run_scenario1.py`) con un dominio PDDL classico risolto da ENHSP,
per valutarne correttezza e performance su un caso di studio piccolo e reale.

---

## 1. Setup

- **Sottografo di test**: intorno a Piazza Maggiore (Bologna), scaricato via OSMnx
  (`network_type="drive"`, filtro `highway ∈ {primary,secondary,tertiary,residential,living_street}`),
  componente weakly-connected più grande.
- **Dimensione**: 56 nodi, 83 archi diretti (`data/dijkstra_test/subgraph.graphml`).
- **POI di test** (`pddl/problems/bologna_poi.json`, snap al nodo più vicino):
  - `poi0`: bicycle parking → `st386243830_via_giovanni_livraghi` (a 2.7 m)
  - `poi1`: Arcadia Arte (antiquariato) → `st252171070_via_castel_tialto` (a 5.8 m)
- **Problemi generati**: 2 POI × 56 nodi target = **112 problemi PDDL** (`data/dijkstra_test/problems/`).
- **Dominio**: `pddl/domain/dijkstra_domain.pddl` — classico, `:typing :fluents :action-costs`,
  azione unica `move`, costo = `(distance ?a ?b)`, metrica `minimize (total-cost)`.
- **Planner**: ENHSP (`tools/enhsp-20.jar`), CLI cost-optimal:
  `java -jar enhsp-20.jar -o dijkstra_domain.pddl -f <problem>.pddl -s WAStar -wh 1 -h hmax`
  (peso 1 + euristica ammissibile `hmax` ⇒ garanzia di ottimalità, equivalente a Dijkstra/UCS).

## 2. Correttezza (Step 5)

Confronto riga per riga (`data/dijkstra_test/validation.csv`) tra la distanza calcolata da ENHSP
e `nx.shortest_path_length(G, source=poi_node, weight="length")` sullo **stesso grafo diretto**:

| Metrica | Valore |
|---|---|
| Confronti totali | 112 |
| Match — distanza identica (±0.5 m) | 39 |
| Match — entrambi irraggiungibili | 73 |
| Mismatch | **0** |
| **Correttezza** | **100.0%** |

Nota: 73/112 coppie (POI, nodo) sono risultate **irraggiungibili** in entrambi i metodi. Non è un
bug: il sottografo è piccolo e le vie del centro storico hanno molti sensi unici, quindi la
componente è *weakly*-connected ma non *strongly*-connected — es. `poi1` raggiunge solo 3 nodi su 56
seguendo i versi di marcia reali. ENHSP e networkx concordano esattamente anche su questi casi
(entrambi restituiscono "non raggiungibile"), il che conferma che il grafo diretto è stato tradotto
in PDDL correttamente (adiacenze non duplicate/simmetrizzate per errore).

## 3. Performance (Step 6)

| Metodo | Cosa calcola per invocazione | Tempo medio | Tempo totale (112 coppie / 2 POI) |
|---|---|---|---|
| **ENHSP** (per-coppia) | 1 piano POI→nodo singolo | 0.155 s/problema (min 0.141, max 0.163) | **17.4 s** (112 invocazioni JVM) |
| **networkx** (per-sorgente) | 1 Dijkstra POI→**tutti** i nodi | 0.17 ms (poi0), 0.006 ms (poi1) | **0.18 ms** (2 invocazioni) |

Il tempo ENHSP è pressoché costante (~0.15 s) indipendentemente dall'esito (solved 0.159 s medi,
unsolvable 0.154 s medi): è dominato dall'**overhead fisso di avvio JVM + parsing + grounding**,
non dalla ricerca vera e propria (il grafo è troppo piccolo perché la ricerca pesi qualcosa).
networkx invece risolve in un colpo solo tutte le distanze da un nodo sorgente (vero Dijkstra
O((V+E) log V)) — per questo la differenza è di **~5 ordini di grandezza** sul totale.

### Proiezione sull'intero centro storico (~1300 nodi)

Il numero di problemi PDDL necessari cresce come `n_POI × n_nodi_target`, mentre networkx richiede
solo **una** esecuzione di Dijkstra per POI (restituisce le distanze a tutti i nodi contemporaneamente).
Usando il tempo medio per-problema misurato (0.155 s, verosimilmente un limite ottimistico: su un
grafo 23× più grande, grounding e ricerca costerebbero comunque di più):

| Scala | Problemi ENHSP | Tempo ENHSP stimato | Tempo networkx stimato |
|---|---|---|---|
| 1 POI × 1300 nodi | 1.300 | ~1.300 × 0.155 s ≈ **3,4 min** | 1 Dijkstra ≈ qualche ms |
| 50 POI × 1300 nodi (scala del Gravity Model in `run_scenario1.py`) | 65.000 | ~65.000 × 0.155 s ≈ **2,8 ore** | 50 Dijkstra ≈ qualche decina di ms |

Anche ipotizzando parallelizzazione delle chiamate ENHSP (unico rimedio praticabile, vedi "Rischi
noti" nel piano), l'overhead di avvio JVM per singola coppia resta il collo di bottiglia strutturale:
non è possibile chiedere a un dominio PDDL classico "tutte le distanze da un nodo" in un'unica
risoluzione, perché un solo agente non può occupare più stati contemporaneamente — è un limite del
modello, non implementativo.

## 4. Conclusioni

- Il dominio PDDL classico proposto è **corretto**: 100% di accordo con networkx sia sulle distanze
  sia sulla raggiungibilità, su dati OSM reali.
- **Non è conveniente** usare PDDL/ENHSP per shortest-path puro: l'overhead fisso per invocazione
  (JVM + grounding, ~0.15 s) moltiplicato per la cardinalità combinatoria `POI × nodi` rende
  l'approccio non scalabile oltre pochi nodi di test, mentre l'algoritmo nativo di networkx (Dijkstra
  su liste di adiacenza in memoria) risolve l'intero problema "distanza da un nodo a tutti gli altri"
  in un'unica chiamata, in tempo sub-millisecondo anche su grafi realistici.
- **Raccomandazione**: mantenere `networkx.shortest_path_length` per il calcolo delle distanze nel
  Gravity Model (come oggi in `run_scenario1.py`), e riservare **PDDL+** al suo scopo naturale — la
  simulazione di guida con vincoli dinamici (semafori, attraversamenti, congestione BPR) che
  networkx non può esprimere nativamente, dove infatti il dominio `domain.pddl` del progetto continua
  a essere lo strumento corretto.
- Questo esperimento resta comunque utile come componente "PDDL puro" del progetto: dimostra che è
  possibile modellare e risolvere shortest-path come pianificazione classica cost-optimal, utile a
  scopo didattico/di confronto tra i due paradigmi (planning vs algoritmi su grafi).

---

*Riprodurre l'esperimento:*
```bash
python scripts/03_dijkstra/extract_subgraph.py     # Step 2 — scarica il sottografo
python scripts/03_dijkstra/generate_problems.py    # Step 3 — genera i problemi POI->nodo
python scripts/03_dijkstra/run_batch.py            # Step 4 — esegue ENHSP in batch
python scripts/03_dijkstra/validate.py             # Step 5 — valida contro networkx
```
