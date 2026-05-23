# Urban Traffic Planner

Questo progetto modella una rete stradale urbana e utilizza un planner PDDL+ per trovare un percorso per un veicolo, tenendo conto di semafori, incroci e limiti di velocità.

Il flusso di lavoro utilizza `netconvert` di SUMO per l'elaborazione della rete, uno script Python per convertire la topologia in un problema PDDL, e il planner ENHSP per risolvere tale problema.

## Prerequisiti

- Java
- Python 3
- SUMO (in particolare, il tool `netconvert` deve essere nel tuo PATH)

## Flusso di Lavoro Completo

Questo esempio mostra come generare il problema PDDL per la mappa di Bologna ed eseguire il planner.

### 1. Genera il file del Problema PDDL

Esegui lo script di conversione per generare il file `bologna_problem.pddl` partendo dai dati XML di SUMO e dal file GraphML arricchito.

```bash
python scripts/02_sumo_to_pddl/xml_to_pddl.py data/sumo_xml/bologna.nod.xml 
  --graphml data/graphml/mappa_arricchita.graphml
```

Questo creerà il file `bologna_problem.pddl` nella cartella principale del progetto.

### 2. Sposta il file del Problema

Sposta il file generato nella cartella dei problemi PDDL per mantenere il progetto ordinato.

```bash
mv bologna_problem.pddl pddl/problems/
```

### 3. Esegui il Planner ENHSP

Lancia il planner specificando il file di dominio e il file del problema appena generato.

```bash
java -jar tools/enhsp-20.jar 
  -o pddl/domain/domain.pddl 
  -f pddl/problems/bologna_problem.pddl 
  -s gbfs -h blcost -d 1
```

**Nota:** La pianificazione su mappe grandi come Bologna può richiedere molto tempo. Per ottenere solo il piano senza output aggiuntivo, aggiungi il flag `-onlyplan`.

### Eseguire Problemi di Test

Nella cartella `pddl/problems/` sono disponibili problemi più piccoli per test rapidi:

- `test_minimal.pddl`: 2 nodi stradali, nessun ostacolo.
- `test_semaforo_verde.pddl`: 1 semaforo, che parte verde.
- `test_semaforo_rosso.pddl`: 1 semaforo, che parte rosso (richiede un'attesa).

Per eseguire un problema di test (es. `test_semaforo_rosso.pddl`):

```bash
java -jar tools/enhsp-20.jar 
  -o pddl/domain/domain.pddl 
  -f pddl/problems/test_semaforo_rosso.pddl 
  -s gbfs -h blcost -d 1
```
