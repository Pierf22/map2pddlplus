# Confronto Python vs PDDL+ sul modello di traffico

Questa cartella confronta due modi di calcolare lo stesso modello di
traffico su una mappa reale (Bologna, centro storico): un'implementazione
diretta in Python e la stessa identica formula risolta con il planner PDDL+
ENHSP.

Il calcolo è diviso in tre stadi:

1. Dijkstra: distanza di ogni nodo da 3 punti di interesse (POI)
2. Gravity Model: carico di traffico su ogni arco in funzione dei POI
3. BPR: dal carico di traffico alla velocità stimata su ogni arco

Ogni stadio ha due script separati che fanno lo stesso calcolo:

- `python/1_dijkstra.py`, `python/2_gravity.py`, `python/3_bpr.py`
- `pddl/1_dijkstra.py`, `pddl/2_gravity.py`, `pddl/3_bpr.py`

Ogni script stampa il tempo impiegato. Il confronto si fa a occhio guardando
i due tempi.

## Prerequisiti

- Java (per ENHSP)
- Python 3 (nessuna libreria esterna da installare)

## Come eseguire

Dalla cartella `final_files`, lato Python (pochi secondi in totale):

    python3 python/1_dijkstra.py
    python3 python/2_gravity.py
    python3 python/3_bpr.py

Lato PDDL+ (alcuni minuti in totale, ENHSP stampa a schermo il piano trovato
e i valori calcolati passo per passo):

    python3 pddl/1_dijkstra.py
    python3 pddl/2_gravity.py
    python3 pddl/3_bpr.py

Gli script vanno eseguiti in ordine (1, poi 2, poi 3): ogni stadio legge
l'output del precedente da `output/python/` o `output/pddl/`.

## Tempo indicativo

Lato Python: meno di un secondo in totale.

Lato PDDL+: stadio 1 circa 3 minuti, stadio 2 circa 40 secondi, stadio 3
circa 2 minuti.

## Struttura

- `domains/` — i tre domini PDDL+ (Dijkstra, Gravity Model, BPR)
- `data/` — dati di input: grafo stradale e i 3 POI usati nel confronto
- `output/python/`, `output/pddl/` — risultati generati dagli script
