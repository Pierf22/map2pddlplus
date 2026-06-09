# 🗺️ map2pddlplus

**map2pddlplus** è una piattaforma end-to-end per la pianificazione di percorsi in ambienti urbani complessi. Il sistema integra dati cartografici reali (OpenStreetMap), simulazione di traffico (SUMO) e pianificazione automatizzata avanzata utilizzando il linguaggio **PDDL+**.

Il progetto permette di selezionare un'area geografica, generare automaticamente un modello formale del traffico e trovare percorsi ottimali che tengano conto di semafori, pedoni e limiti di velocità.

## 🚀 Caratteristiche Principali

Il cuore del sistema è un dominio PDDL+ che modella:
- **Cinematica Continua**: Il movimento del veicolo è simulato tramite processi lineari che integrano velocità e posizione nel tempo.
- **Semafori Intelligenti**: I cicli semaforici (Verde/Giallo/Rosso) sono modellati come automi temporizzati indipendenti.
- **Ostacoli Dinamici**: Gli attraversamenti pedonali vengono attivati casualmente o secondo pattern specifici, costringendo il veicolo ad attendere.
- **Topologia Stradale Reale**: Supporto per stop, limiti di velocità differenziati e distanze reali derivate da dati OSM.

---

## 🏗️ Architettura del Progetto

Il workflow è suddiviso in quattro fasi principali:

1.  **Web Interface**: Un'applicazione FastAPI permette all'utente di selezionare un'area sulla mappa.
2.  **Data Ingestion**: Script Python scaricano i dati da OpenStreetMap e li convertono in formato SUMO XML (`netconvert`).
3.  **PDDL Translation**: Il compilatore interno (`xml_to_pddl.py`) trasforma la rete stradale e i parametri dinamici in un file di problema PDDL.
4.  **Planning**: Il planner **ENHSP** risolve il problema cercando un piano che massimizzi/minimizzi una metrica (es. tempo di percorrenza).

---

## 🛠️ Installazione e Requisiti

### Prerequisiti
- **Python 3.10+**
- **Java 11+** (per il planner ENHSP)
- **SUMO** (il tool `netconvert` deve essere nel PATH)

### Setup
1. Clonare il repository.
2. Installare le dipendenze Python:
   ```bash
   pip install -r webapp/requirements.txt
   ```
3. Assicurarsi che il file `tools/enhsp-20.jar` sia presente.

---

## 🚦 Come Utilizzare il Progetto

### 1. Avvio dell'Interfaccia Web
Il modo più semplice per usare il sistema è tramite la webapp:
```bash
python -m uvicorn webapp.main:app --reload
```
Naviga su `http://127.0.0.1:8000` per selezionare un'area e generare il problema PDDL.

### 2. Generazione Manuale (CLI)
È possibile generare un problema PDDL partendo da file SUMO esistenti:
```bash
python scripts/02_sumo_to_pddl/xml_to_pddl.py data/sumo_xml/bologna.nod.xml --graphml data/graphml/mappa_arricchita.graphml
```

### 3. Esecuzione del Planner
Per risolvere un problema generato (es. `problem.pddl`):
```bash
java -jar tools/enhsp-20.jar \
  -o pddl/domain/domain.pddl \
  -f pddl/problems/problem.pddl \
  -s gbfs -h blcost -d 1
```

---

## 📁 Struttura delle Cartelle

- `data/`: Contiene i dati OSM, i file XML di SUMO e le "run" generate dalla webapp.
- `pddl/domain/`: Il file di dominio `domain.pddl` con la logica PDDL+.
- `pddl/problems/`: Problemi di test e template.
- `scripts/`: Script per la pipeline di conversione (OSM -> SUMO -> PDDL).
- `webapp/`: Codice sorgente dell'interfaccia utente (FastAPI + Jinja2).
- `tools/`: Binari esterni (es. planner ENHSP).

---

## 🧪 Problemi di Test Rapidi

Nella cartella `pddl/problems/` trovi scenari preconfigurati per validare singole funzionalità:
- `test_minimal.pddl`: Test base di movimento tra due nodi.
- `test_semaforo_rosso.pddl`: Verifica la capacità del veicolo di attendere il verde.
- `test_semaforo_verde.pddl`: Test di attraversamento immediato.

---

## 🗺️ Elementi OSM Mappati in PDDL

Tutti i dati del problema PDDL sono **dati reali** estratti da OpenStreetMap tramite OSMnx e SUMO. La pipeline scarica e converte automaticamente gli attributi OSM in predicati e funzioni PDDL+.


### Corrispondenza OSM → PDDL

| Elemento OSM | Tag / Attributo OSM | Tipo PDDL | Predicato / Funzione |
|---|---|---|---|
| **Semaforo** | `highway=traffic_signals` | `traffic-light` (prefisso `tl`) | `(light-green/yellow/red ...)` |
| **Attraversamento pedonale** | `highway=crossing` | `crossing` (prefisso `ped`) | `(ped-active ...)`, `(ped-done ...)` |
| **Segnale di stop / precedenza** | `highway=stop` o `highway=give_way` | predicato su `street` | `(has-stop ...)` |
| **Topologia stradale** | Archi OSM direzionati | — | `(adjacent ?a ?b)` per ogni arco |
| **Distanza reale arco** | `length` (metri, da OSM) | funzione numerica | `(= (distance ?a ?b) <m>)` |
| **Limite di velocità** | `maxspeed` → `speed_kph` (km/h → m/s) | funzione numerica | `(= (speed-limit ?a ?b) <m/s>)` |
| **Coordinate nodo** | `x`, `y` UTM (EPSG:32632) | — | usate come fallback per distanza euclidea |
| **ID OpenStreetMap** | `osmid` | — | incluso nell'identificatore PDDL: `st{osmid}_{nome_via}` |

### Dettaglio tipi di nodo

- **`street`** — incroci ordinari (a T, a X, dead-end): diventano nodi percorribili liberamente.
- **`traffic-light`** — nodi semaforici reali; il pianificatore deve attendere la fase verde. Parametri: verde 30 s, giallo 5 s, rosso 30 s (configurabili via CLI).
- **`crossing`** — attraversamenti pedonali reali; il pianificatore deve attendere la fine del transito pedonale. Parametri: attivazione a 30 s, durata 15 s (configurabili).

### Valori numerici reali presenti nel problema di Bologna

- **Distanze**: da 2,7 m (tratto cortissimo su Via Quattro Novembre) a 357,9 m (Via Francesco Rizzoli).
- **Limiti di velocità**: principalmente 30 km/h (8,333 m/s) nelle ZTL, con alcuni tratti a 20 km/h (5,556 m/s) e 10 km/h (2,778 m/s) nelle piazze.
- **Nodi totali**: ~95 nodi (92 strade, 2 semafori, 1 attraversamento pedonale).
- **Archi totali**: ~168 connessioni direzionate.

### Elementi OSM disponibili ma non ancora in PDDL

I seguenti dati vengono estratti e salvati nel GraphML ma non sono ancora modellati nel dominio PDDL:
- Rotatorie (`junction=roundabout`)
- Numero di corsie (`lanes`)
- Senso unico (`oneway`)
- Tipo di strada (`highway`: secondary, residential, living_street, ecc.)
