# Distribuzione del Traffico attorno ai POI — Gravity Model su Rete Stradale (B2)

Dato un insieme di POI attivi in uno scenario (es. giorno feriale), questo documento descrive come calcolare il **carico di traffico** su ogni arco della rete stradale usando il **Gravity Model con distanza sulla rete** (Dijkstra).

---

## Notazione

| Simbolo | Significato |
|---------|-------------|
| $e = (u, v)$ | Arco (strada) della rete, con estremi $u$ e $v$ |
| $p$ | POI attivo nello scenario |
| $P_s$ | Insieme di tutti i POI attivi nello scenario $s$ |
| $w_s(p)$ | Peso generativo del POI $p$ nello scenario $s$ |
| $\delta(n, p)$ | Distanza minima sulla rete dal nodo $n$ al nodo del POI $p$ |
| $d_{\text{rete}}(e, p)$ | Distanza minima sulla rete tra l'arco $e$ e il POI $p$ |
| $\alpha$ | Esponente di decadimento della distanza |
| $T(e)$ | Carico di traffico sull'arco $e$ |

---

## Il Modello

Il contributo di ogni POI attivo su un arco **decade con la distanza sulla rete** secondo una legge di potenza inversa. La formula complessiva è la somma dei contributi di tutti i POI attivi:

$$
\boxed{T(e) = \sum_{p \in P_s} \frac{w_s(p)}{\bigl(1 + d_{\text{rete}}(e,\, p)\bigr)^{\alpha}}}
$$

Il termine $+1$ al denominatore serve ad evitare la divisione per zero quando un arco è direttamente adiacente al nodo del POI ($d = 0$), garantendo che il contributo massimo in quel caso sia esattamente $w_s(p)$.

---

## Distanza sulla Rete — Perché e Come

### Perché non la distanza aerea

La distanza in linea d'aria non riflette la realtà urbana: una strada a 100m in linea d'aria può essere a 600m di percorso reale se separata da un isolato o da un senso unico.

```
         [A]    [B]────[C]
          ╲      |
           ╲   [POI]
            ╲
             [isolato]

distanza aerea:   A ≈ 141m  → sembra vicina al POI
distanza rete:    A = 600m  → deve girare intorno all'isolato

→ senza Dijkstra, A riceverebbe traffico molto più alto del reale
```

Il traffico percorre le strade, non vola. Serve quindi la distanza **sulla rete**.

### Definizione formale

La distanza tra un arco $e = (u, v)$ e un POI $p$ è la distanza del suo nodo più vicino:

$$
d_{\text{rete}}(e,\, p) = \min\bigl(\delta(u,\, p),\;\delta(v,\, p)\bigr)
$$

dove $\delta(n, p)$ è la **distanza minima percorrendo la rete** dal nodo $n$ al nodo del POI $p$, calcolata con l'algoritmo di Dijkstra su archi pesati con la lunghezza metrica.

```
Esempio:

      [U] ──60m── [V]
       |
      150m
       |
     [POI]

δ(U, POI) = 150m
δ(V, POI) = 150 + 60 = 210m

d_rete(e=(U,V), POI) = min(150, 210) = 150m
```

### Come funziona Dijkstra qui

Dijkstra viene eseguito **una volta per ogni POI**, partendo dal nodo del POI e calcolando la distanza minima verso tutti gli altri nodi della rete. Il risultato è un dizionario `{nodo: distanza_in_metri}`.

```
Rete:
  [A] ──100m── [B] ──120m── [C]
                |
               80m
                |
              [POI]

Dijkstra da [POI]:
  POI → 0m
  B   → 80m      (POI→B)
  A   → 180m     (POI→B→A)
  C   → 200m     (POI→B→C)
```

Questo viene poi usato per calcolare $d_{\text{rete}}$ di ogni arco.

---

## Esponente di Decadimento $\alpha$

$\alpha$ controlla quanto velocemente l'influenza del POI cala con la distanza.

$$
\alpha = 1.0 \quad \Rightarrow \quad \text{decadimento lento — influenza si estende lontano}
$$
$$
\alpha = 2.0 \quad \Rightarrow \quad \text{decadimento rapido — influenza molto locale}
$$

Esempio numerico con $w(p) = 10$:

```
distanza (m):     0      50     100    200    500    1000
α = 1.0:        10.0   0.98   0.91   0.83   0.66   0.50
α = 1.5:        10.0   0.34   0.22   0.13   0.05   0.02
α = 2.0:        10.0   0.04   0.01   0.002  0.000  0.000
```

**Valore consigliato:** $\alpha = 1.5$ — bilancia influenza locale e propagazione su strade secondarie vicine. Valori più alti rendono la distribuzione molto concentrata, valori più bassi la appiattiscono.

---

## Normalizzazione

Dopo aver calcolato $T(e)$ per tutti gli archi, si normalizza in $[0, 1]$ dividendo per il massimo:

$$
T_{\text{norm}}(e) = \frac{T(e)}{\displaystyle\max_{e' \in E}\, T(e')}
$$

Il valore normalizzato rappresenta la **densità di traffico relativa** sull'arco e diventa il fluente numerico iniziale nel problema PDDL+.

---

## Direzionalità del Traffico

Il gravity model base assegna lo stesso $T$ all'arco $u \rightarrow v$ e all'arco opposto $v \rightarrow u$. Nella realtà il traffico è direzionale: la mattina le strade vanno **verso** scuole e uffici, la sera se ne allontanano.

### Come si misura l'allineamento

Per ogni arco $e = (u \rightarrow v)$ si calcolano due vettori:

**Direzione dell'arco:**
$$\vec{d}_e = \text{pos}(v) - \text{pos}(u)$$

**Vettore di attrazione** (dal centro dell'arco verso il POI):
$$\vec{a}_{e,p} = \text{pos}(p) - \frac{\text{pos}(u) + \text{pos}(v)}{2}$$

Il **coseno** tra i due misura quanto l'arco punta verso il POI:

$$\cos\theta_{e,p} = \frac{\vec{d}_e \cdot \vec{a}_{e,p}}{|\vec{d}_e| \cdot |\vec{a}_{e,p}|}$$

```
cos θ = +1  →  arco punta esattamente verso il POI  → traffico massimo
cos θ =  0  →  arco perpendicolare                  → traffico neutro
cos θ = -1  →  arco punta via dal POI               → traffico minimo
```

### Formula con direzionalità

Il fattore $\beta$ scala il contributo del gravity model in base all'allineamento:

$$\beta_{e,p} = 1 + \gamma \cdot \cos\theta_{e,p}$$

La formula completa diventa:

$$\boxed{T(e) = \sum_{p \in P_s} \frac{w_s(p)}{\bigl(1 + d_{\text{rete}}(e,p)\bigr)^{\alpha}} \cdot \bigl(1 + \gamma \cdot \cos\theta_{e,p}\bigr)}$$

dove $\gamma \in [0,1]$ controlla l'intensità dell'asimmetria. Con $\gamma = 0.5$:

```
arco verso il POI  (cos θ = +1):  β = 1.5  → +50% traffico
arco perpendicolare (cos θ =  0):  β = 1.0  → invariato
arco via dal POI   (cos θ = -1):  β = 0.5  → -50% traffico
```

### Nodi indiretti (lontani dal POI)

Il coseno viene calcolato usando la direzione **euclidea** (linea d'aria) tra il centro dell'arco e il POI, non il percorso sulla rete. Per i nodi lontani questa è un'approssimazione: un arco potrebbe puntare geometricamente verso il POI ma non essergli topologicamente connesso.

Questo non è un problema grave perché il decay della distanza corregge implicitamente l'errore:

```
arco adiacente al POI:   d piccola → gravity alto  × cos θ preciso  = contributo ALTO   ✓
arco a 2 isolati:        d media   → gravity medio  × cos θ buono    = contributo MEDIO  ✓
arco lontano e "storto": d grande  → gravity quasi zero × cos θ sbagliato = contributo ≈ 0 ✓
```

I nodi lontani contribuiscono così poco che l'errore direzionale è irrilevante sul risultato finale.

---

## Pesi per Tipo di POI

I pesi $w_s(p)$ riflettono la capacità di generare traffico del tipo di POI nello scenario $s$. Scala da 0 a 10.

Un peso $w = 0$ significa che il POI è inattivo in quello scenario (es. una scuola di notte).

| POI | Tag OSM | $w$ giorno feriale | $w$ pomeriggio feriale | $w$ giorno weekend | $w$ notte weekend |
|-----|---------|-------------------:|-----------------------:|-------------------:|------------------:|
| Stazione ferroviaria | `railway=station` | 10 | 9 | 7 | 6 |
| Aeroporto | `aeroway=aerodrome` | 10 | 8 | 10 | 8 |
| Stadio (evento) | `leisure=stadium` | 9 | 7 | 10 | 8 |
| Ospedale | `amenity=hospital` | 9 | 7 | 7 | 6 |
| Centro commerciale | `shop=mall` | 8 | 9 | 10 | 2 |
| Mercato all'aperto | `amenity=marketplace` | 8 | 2 | 9 | 0 |
| Università | `amenity=university` | 8 | 5 | 2 | 1 |
| Uffici | `office=*` | 8 | 6 | 1 | 0 |
| Supermercato | `shop=supermarket` | 7 | 9 | 8 | 1 |
| Scuola | `amenity=school` | 7 | 8 | 0 | 0 |
| Asilo nido | `amenity=kindergarten` | 7 | 7 | 0 | 0 |
| Centro sportivo | `leisure=sports_centre` | 6 | 8 | 7 | 1 |
| Palestra | `leisure=fitness_centre` | 6 | 8 | 6 | 1 |
| Piscina | `leisure=swimming_pool` | 5 | 7 | 7 | 0 |
| Terminal autobus | `amenity=bus_station` | 7 | 8 | 5 | 4 |
| Terminal traghetti | `amenity=ferry_terminal` | 6 | 5 | 7 | 4 |
| Parcheggio multipiano | `amenity=parking` | 6 | 8 | 7 | 6 |
| Area industriale | `landuse=industrial` | 7 | 5 | 3 | 2 |
| Porto / Darsena | `landuse=port` | 6 | 5 | 4 | 2 |
| Ospedale / Clinica | `amenity=clinic` | 6 | 6 | 5 | 4 |
| Dentista | `amenity=dentist` | 6 | 5 | 2 | 0 |
| Veterinario | `amenity=veterinary` | 5 | 5 | 3 | 0 |
| Banca | `amenity=bank` | 6 | 2 | 1 | 0 |
| Ufficio postale | `amenity=post_office` | 5 | 3 | 2 | 0 |
| Municipio | `amenity=townhall` | 5 | 2 | 1 | 0 |
| Tribunale | `amenity=courthouse` | 5 | 2 | 0 | 0 |
| Ristorante | `amenity=restaurant` | 5 | 6 | 7 | 7 |
| Bar / Pub | `amenity=bar` | 3 | 6 | 5 | 9 |
| Fast food H24 | `amenity=fast_food` | 5 | 6 | 6 | 7 |
| Cinema | `amenity=cinema` | 4 | 7 | 6 | 7 |
| Teatro | `amenity=theatre` | 3 | 6 | 5 | 6 |
| Bowling | `leisure=bowling_alley` | 4 | 6 | 7 | 6 |
| Parco acquatico | `leisure=water_park` | 2 | 7 | 9 | 0 |
| Zoo / Acquario | `tourism=zoo` | 4 | 5 | 9 | 0 |
| Parco divertimenti | `tourism=theme_park` | 5 | 6 | 10 | 3 |
| Museo | `tourism=museum` | 5 | 6 | 7 | 0 |
| Galleria d'arte | `tourism=gallery` | 3 | 4 | 5 | 0 |
| Hotel | `tourism=hotel` | 5 | 5 | 6 | 5 |
| Taxi | `amenity=taxi` | 5 | 6 | 5 | 9 |
| Stazione di servizio H24 | `amenity=fuel` | 5 | 6 | 5 | 5 |
| Colonnina ricarica EV | `amenity=charging_station` | 4 | 5 | 4 | 3 |
| Farmacia | `amenity=pharmacy` | 5 | 5 | 4 | 2 |
| Polizia | `amenity=police` | 3 | 3 | 3 | 4 |
| Caserma pompieri | `amenity=fire_station` | 3 | 3 | 3 | 3 |
| Casa di riposo | `amenity=nursing_home` | 3 | 3 | 3 | 2 |
| Prigione | `amenity=prison` | 3 | 2 | 2 | 2 |
| Discoteca | `amenity=nightclub` | 0 | 0 | 1 | 10 |
| Locale musica dal vivo | `amenity=music_venue` | 1 | 2 | 3 | 8 |
| Casinò | `amenity=casino` | 2 | 3 | 3 | 7 |

---

## Capacità Stradale con Numero di Corsie

Il numero di corsie ($\text{lanes}$) scala la capacità dell'arco: una strada a 3 corsie regge il triplo del traffico di una a corsia singola prima di andare in saturazione.

### Lettura da OSMnx

OSMnx scarica il tag `lanes` da OSM per ogni arco. Il problema è che **non tutte le strade lo hanno compilato** — in quel caso si imputa un valore di default basato sul tipo di strada (`highway`):

```python
DEFAULT_LANES = {
    'motorway':      4,
    'trunk':         3,
    'primary':       2,
    'secondary':     2,
    'tertiary':      1,
    'residential':   1,
    'living_street': 1,
    'service':       1,
    'unclassified':  1,
}

def get_lanes(data):
    lanes = data.get('lanes', None)
    if lanes is None:
        highway = data.get('highway', 'unclassified')
        if isinstance(highway, list):
            highway = highway[0]
        return DEFAULT_LANES.get(highway, 1)
    if isinstance(lanes, list):
        lanes = lanes[0]   # può essere lista se l'arco è stato splittato in OSM
    return int(lanes)
```

### Capacità per corsia per tipo di strada

La capacità per corsia $C_{\text{lane}}$ (veicoli/ora) dipende dal tipo di strada:

| Tipo (`highway`) | $C_{\text{lane}}$ (veic/ora) |
|-----------------|-----------------------------:|
| `motorway` | 2000 |
| `trunk` | 1800 |
| `primary` | 1500 |
| `secondary` | 1200 |
| `tertiary` | 900 |
| `residential` | 600 |
| `living_street` | 300 |
| `service` | 200 |

### Capacità totale dell'arco

$$C(e) = \text{lanes}(e) \times C_{\text{lane}}\bigl(\text{highway}(e)\bigr)$$

**Esempio:**

```
Via Indipendenza (Bologna):
  highway = primary  →  C_lane = 1500 veic/ora
  lanes   = 2        →  C(e)   = 3000 veic/ora

Via residenziale:
  highway = residential  →  C_lane = 600 veic/ora
  lanes   = 1            →  C(e)   = 600 veic/ora
```

Una via residenziale satura con 5 volte meno traffico di un viale principale — anche se il gravity model assegna loro lo stesso $T_{\text{norm}}$, il travel-time reagisce in modo molto diverso.

---

## Dal Traffico al Travel-Time (BPR Function)

La **BPR function** (Bureau of Public Roads) converte il carico normalizzato $T_{\text{norm}}(e)$ in tempo di percorrenza effettivo tenendo conto della capacità:

$$t(e) = t_0(e) \cdot \left(1 + 0.15 \cdot \left(\frac{T_{\text{norm}}(e)}{C_{\text{norm}}(e)}\right)^{4}\right)$$

dove:
- $t_0(e) = \dfrac{\text{length}(e)}{\text{max\_speed}(e)}$ è il tempo a flusso libero
- $C_{\text{norm}}(e) = \dfrac{C(e)}{\max_{e'} C(e')}$ è la capacità normalizzata in $[0,1]$

Il rapporto $T_{\text{norm}} / C_{\text{norm}}$ è il **grado di saturazione** dell'arco: quando supera 1 il tempo esplode.

```
Esempio con length=500m, max_speed=50km/h → t0 = 36 sec

                        T_norm=0.5, C_norm=0.8   → t = 36 × 1.006  =  36 sec  (quasi libero)
                        T_norm=0.8, C_norm=0.8   → t = 36 × 1.15   =  41 sec  (congestionato)
                        T_norm=0.9, C_norm=0.3   → t = 36 × 10.9   = 392 sec  (saturo!)
```

La via residenziale (C_norm basso) va in crisi con carichi che una strada principale gestirebbe senza problemi.

---

## Pipeline Completa

```
OSMnx
 ├── nodi + archi
 │     ├── length        → t0(e) = length / max_speed
 │     ├── max_speed
 │     ├── highway type  → C_lane  →┐
 │     └── lanes ────────────────────┴─→ C(e) → C_norm(e)
 │
 └── POI attivi per scenario
       └── gravity model + direzionalità → T_norm(e)
                                               │
                                    BPR: t(e) = t0 × (1 + 0.15 × (T_norm/C_norm)^4)
                                               │
                                    problema PDDL+:
                               (= (travel-time u v) t)
```

---

## Implementazione Completa con NetworkX

```python
import networkx as nx
import numpy as np

# Capacità per corsia per tipo di strada (veic/ora)
C_LANE = {
    'motorway': 2000, 'trunk': 1800, 'primary': 1500,
    'secondary': 1200, 'tertiary': 900, 'residential': 600,
    'living_street': 300, 'service': 200, 'unclassified': 600,
}

# Corsie di default se non presenti in OSM
DEFAULT_LANES = {
    'motorway': 4, 'trunk': 3, 'primary': 2, 'secondary': 2,
    'tertiary': 1, 'residential': 1, 'living_street': 1,
    'service': 1, 'unclassified': 1,
}

def get_lanes(data):
    lanes = data.get('lanes', None)
    highway = data.get('highway', 'unclassified')
    if isinstance(highway, list):
        highway = highway[0]
    if lanes is None:
        return DEFAULT_LANES.get(highway, 1)
    if isinstance(lanes, list):
        lanes = lanes[0]
    return int(lanes)

def get_capacity(data):
    highway = data.get('highway', 'unclassified')
    if isinstance(highway, list):
        highway = highway[0]
    lanes = get_lanes(data)
    return lanes * C_LANE.get(highway, 600)


def compute_travel_times(G, active_pois, weights, alpha=1.5, gamma=0.5):
    """
    Restituisce dict {(u,v): travel_time_in_seconds} per ogni arco,
    tenendo conto di traffico, direzionalità e capacità stradale.
    """
    # --- Step 1: gravity model + direzionalità → T(e) ---
    raw_traffic = {(u, v): 0.0 for u, v in G.edges()}

    for poi_node, poi_type in active_pois.items():
        w = weights.get(poi_type, 0)
        if w == 0:
            continue
        px = G.nodes[poi_node]['x']
        py = G.nodes[poi_node]['y']
        dist = nx.single_source_dijkstra_length(G, poi_node, weight='length')

        for (u, v) in G.edges():
            d = min(dist.get(u, float('inf')), dist.get(v, float('inf')))
            if d == float('inf'):
                continue
            gravity = w / (1 + d) ** alpha

            # direzionalità
            ux, uy = G.nodes[u]['x'], G.nodes[u]['y']
            vx, vy = G.nodes[v]['x'], G.nodes[v]['y']
            d_vec = np.array([vx - ux, vy - uy])
            a_vec = np.array([px - (ux+vx)/2, py - (uy+vy)/2])
            norm = np.linalg.norm(d_vec) * np.linalg.norm(a_vec)
            cos_theta = np.dot(d_vec, a_vec) / norm if norm > 0 else 0.0

            raw_traffic[(u, v)] += gravity * (1 + gamma * cos_theta)

    # --- Step 2: normalizzazione T_norm ---
    max_t = max(raw_traffic.values(), default=1) or 1
    T_norm = {e: t / max_t for e, t in raw_traffic.items()}

    # --- Step 3: capacità normalizzata C_norm ---
    capacities = {(u, v): get_capacity(data) for u, v, data in G.edges(data=True)}
    max_c = max(capacities.values(), default=1) or 1
    C_norm = {e: c / max_c for e, c in capacities.items()}

    # --- Step 4: BPR → travel time ---
    travel_times = {}
    for (u, v, data) in G.edges(data=True):
        length = data.get('length', 1)
        max_speed = data.get('speed_kph', 50) / 3.6  # km/h → m/s
        t0 = length / max_speed

        ratio = T_norm[(u,v)] / C_norm[(u,v)] if C_norm[(u,v)] > 0 else 1
        t = t0 * (1 + 0.15 * ratio ** 4)
        travel_times[(u, v)] = round(t, 2)

    return travel_times


# Esempio d'uso — scenario giorno feriale mattina
weights_giorno_feriale = {
    'amenity=school':      7,
    'amenity=university':  8,
    'office':              8,
    'shop=supermarket':    7,
    'railway=station':    10,
    'amenity=hospital':    9,
    # ...
}

active_pois = {
    1234567: 'amenity=school',
    2345678: 'office',
    3456789: 'railway=station',
}

travel_times = compute_travel_times(G, active_pois, weights_giorno_feriale)
# → {(u,v): secondi} da scrivere nel problema PDDL+
```
