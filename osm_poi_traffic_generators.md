# POI OSM che Generano Traffico — Classificazione Diurna/Notturna

Fonte: [OSM Map Features](https://wiki.openstreetmap.org/wiki/Map_features)

Solo POI che generano traffico veicolare e/o pedonale significativo nelle strade vicine. Esclusi elementi passivi (panchine, fontane, cestini, ecc.).

---

## Legenda

| Simbolo | Significato |
|---------|-------------|
| ☀️ | Prevalentemente diurno (picchi: 7-9, 12-14, 17-19) |
| 🌙 | Prevalentemente notturno (picchi: 20-02) |
| 🔄 | Entrambi / H24 |

---

## ☀️ POI Diurni

Generano traffico principalmente nelle ore diurne (06:00–22:00), con picchi nelle ore di punta mattutine e serali.

### Istruzione
| Tag OSM | Nome | Note traffico |
|---------|------|---------------|
| `amenity=school` | Scuola | Forte picco ingresso/uscita 8-9 e 13-16 |
| `amenity=kindergarten` | Asilo nido / Scuola infanzia | Picco 8-9 e 16-17 |
| `amenity=college` | Istituto superiore | Picco mattutino e pomeridiano |
| `amenity=university` | Università | Traffico distribuito 8-20 |
| `amenity=driving_school` | Scuola guida | Traffico leggero continuo |
| `amenity=language_school` | Scuola di lingue | Traffico leggero |
| `amenity=music_school` | Scuola di musica | Pomeridiano |
| `amenity=dancing_school` | Scuola di danza | Pomeridiano |

### Uffici e Servizi Amministrativi
| Tag OSM | Nome | Note traffico |
|---------|------|---------------|
| `office=*` | Uffici (vari: lawyer, accountant, government…) | Picchi pendolarismo 8-9 e 17-18 |
| `amenity=townhall` | Municipio / Comune | Traffico utenti 9-17 |
| `amenity=courthouse` | Tribunale | Traffico utenti e avvocati 8-18 |
| `amenity=post_office` | Ufficio postale | Traffico utenti 8-18 |
| `amenity=bank` | Banca | Traffico utenti 8-17 |
| `amenity=bureau_de_change` | Cambio valuta | Traffico leggero diurno |

### Commercio al Dettaglio
| Tag OSM | Nome | Note traffico |
|---------|------|---------------|
| `shop=supermarket` | Supermercato | Picco 10-13 e 17-20 |
| `shop=mall` | Centro commerciale | Picco weekend e 10-20 |
| `shop=department_store` | Grande magazzino | Traffico distribuito 9-20 |
| `shop=convenience` | Minimarket | Traffico continuo 7-22 |
| `shop=bakery` | Panificio | Picco molto mattutino 6-9 |
| `shop=butcher` | Macelleria | Mattino |
| `shop=greengrocer` | Fruttivendolo | Mattino |
| `shop=clothes` / `shop=shoes` | Abbigliamento / Calzature | 10-19 |
| `shop=electronics` | Elettronica | 10-19 |
| `shop=furniture` | Arredamento | 10-19 |
| `shop=car` | Concessionaria auto | 9-19 |
| `shop=motorcycle` | Concessionaria moto | 9-19 |
| `shop=bicycle` | Negozio biciclette | 9-19 |
| `shop=garden_centre` | Garden center | 8-18 |
| `shop=hardware` | Ferramenta / Brico | 8-18 |
| `shop=wholesale` | Grossista | Molto mattutino 5-14 |
| `shop=market` / `amenity=marketplace` | Mercato all'aperto | Mattino, spesso solo certi giorni |
| `shop=kiosk` | Chiosco / Edicola | 6-20 |
| `shop=newsagent` | Edicola | 6-13 |

### Sanità Non-Urgente
| Tag OSM | Nome | Note traffico |
|---------|------|---------------|
| `amenity=doctors` | Ambulatorio medico | 8-18 |
| `amenity=dentist` | Dentista | 8-19 |
| `amenity=veterinary` | Veterinario | 8-19 |
| `amenity=clinic` | Clinica (no pronto soccorso) | 7-20 |
| `amenity=pharmacy` | Farmacia (orario standard) | 8-20 |

### Cultura e Turismo Diurno
| Tag OSM | Nome | Note traffico |
|---------|------|---------------|
| `amenity=library` | Biblioteca | 9-19 |
| `amenity=museum` | Museo | 9-18 |
| `tourism=museum` | Museo (tag tourism) | 9-18 |
| `tourism=gallery` / `amenity=arts_centre` | Galleria d'arte / Centro artistico | 10-19 |
| `tourism=zoo` | Zoo | 9-18 |
| `tourism=aquarium` | Acquario | 9-18 |
| `tourism=theme_park` | Parco divertimenti | 9-20 |
| `tourism=attraction` | Attrazione turistica generica | Diurno |
| `tourism=viewpoint` | Belvedere | Diurno |
| `amenity=planetarium` | Planetario | 9-18 + serate eventi |
| `amenity=exhibition_centre` | Centro esposizioni | Diurno |
| `amenity=conference_centre` | Centro congressi | 8-20 |

### Sport e Tempo Libero Diurno
| Tag OSM | Nome | Note traffico |
|---------|------|---------------|
| `leisure=sports_centre` | Centro sportivo | 7-22, picchi 8-10 e 17-20 |
| `leisure=fitness_centre` | Palestra | 6-23, picchi mattino e sera |
| `leisure=swimming_pool` | Piscina coperta/scoperta | 7-21 |
| `leisure=stadium` | Stadio | Traffico intenso durante eventi |
| `leisure=golf_course` | Campo da golf | 7-18 |
| `leisure=horse_riding` | Maneggio | 8-18 |
| `leisure=water_park` | Parco acquatico | 9-19 |
| `leisure=trampoline_park` | Parco trampolini | 10-20 |
| `leisure=ice_rink` | Pista di pattinaggio | 9-22 |
| `leisure=bowling_alley` | Bowling (se solo mattino/pomeriggio) | 10-22 |
| `leisure=pitch` | Campo sportivo all'aperto | 8-21 |
| `leisure=track` | Pista atletica/ciclismo | 7-21 |

### Ristorazione Diurna
| Tag OSM | Nome | Note traffico |
|---------|------|---------------|
| `amenity=cafe` | Bar / Caffè | 7-19 (molti chiudono la sera) |
| `amenity=restaurant` | Ristorante (pranzo) | Picco 12-14 |
| `amenity=food_court` | Area ristoro | 11-21 |

### Servizi Diurni Vari
| Tag OSM | Nome | Note traffico |
|---------|------|---------------|
| `amenity=car_wash` | Autolavaggio | 8-19 |
| `amenity=car_rental` | Noleggio auto | 7-20 |
| `amenity=bicycle_rental` | Noleggio biciclette | 8-20 |
| `amenity=boat_rental` | Noleggio barche | 8-18 |
| `amenity=vehicle_inspection` | Revisione veicoli | 8-17 |
| `shop=car_repair` | Autofficina | 8-18 |
| `amenity=community_centre` | Centro civico | 9-21 |
| `amenity=social_centre` | Centro sociale | 9-21 |
| `amenity=internet_cafe` | Internet café | 9-21 |
| `amenity=dive_centre` | Centro immersioni | 8-18 |
| `shop=travel_agency` | Agenzia viaggi | 9-18 |
| `shop=copyshop` | Copisteria | 8-19 |
| `shop=laundry` | Lavanderia a gettoni (con operatori) | 8-20 |

---

## 🌙 POI Notturni

Generano traffico principalmente nelle ore serali e notturne (20:00–04:00).

### Vita Notturna e Intrattenimento
| Tag OSM | Nome | Note traffico |
|---------|------|---------------|
| `amenity=nightclub` | Discoteca / Nightclub | Picco 23-03, forte traffico ingresso/uscita |
| `amenity=bar` | Bar notturno | 20-02 |
| `amenity=pub` | Pub | 18-02 |
| `amenity=biergarten` | Biergarten | 17-23 |
| `amenity=music_venue` | Locale musica dal vivo | 20-02 |
| `amenity=casino` | Casinò | 20-06 |
| `amenity=gambling` | Sale giochi/scommesse | 18-02 |
| `leisure=adult_gaming_centre` | Sala slot machine | 18-02 |
| `amenity=theatre` | Teatro (repliche serali) | Picco 20-23 ingresso/uscita |
| `amenity=cinema` | Cinema (ultime proiezioni) | Picco 21-24 |

### Intrattenimento per Adulti
| Tag OSM | Nome | Note traffico |
|---------|------|---------------|
| `amenity=brothel` | Casa chiusa | Notturno |
| `amenity=stripclub` | Locale spogliarelliste | Notturno |
| `amenity=swingerclub` | Club per coppie | Notturno |
| `amenity=love_hotel` | Love hotel | Notturno |

---

## 🔄 POI Sia Diurni che Notturni (H24 o bimodali)

Generano traffico significativo sia di giorno che di notte, per natura operativa continua o per doppio picco serale.

### Emergenza e Sicurezza Pubblica
| Tag OSM | Nome | Note traffico |
|---------|------|---------------|
| `amenity=hospital` | Ospedale / Pronto Soccorso | H24: picchi diurni (visite) + notturni (emergenze) |
| `amenity=police` | Caserma / Commissariato di polizia | H24: turni continui, interventi |
| `amenity=fire_station` | Caserma dei vigili del fuoco | H24: uscite di emergenza |
| `amenity=clinic` | Clinica con guardia medica H24 | Traffico continuo |
| `amenity=pharmacy` | Farmacia di turno notturno | H24 a rotazione |

### Trasporti e Mobilità
| Tag OSM | Nome | Note traffico |
|---------|------|---------------|
| `aeroway=aerodrome` | Aeroporto | H24: voli, taxi, bus, parcheggi |
| `railway=station` | Stazione ferroviaria | H24: treni anche notturni |
| `amenity=bus_station` | Stazione autobus / terminal | H24 nelle città principali |
| `amenity=ferry_terminal` | Terminal traghetti | H24 su molte tratte |
| `amenity=taxi` | Posteggio taxi | H24: fortissimo la notte (post-locali) |
| `amenity=fuel` | Stazione di servizio H24 | H24: picco serale e notturno |
| `amenity=charging_station` | Colonnina ricarica EV | H24 |
| `amenity=parking` | Parcheggio (soprattutto multipiano) | H24 vicino a zone traffico continuo |

### Ristorazione H24 o Estesa
| Tag OSM | Nome | Note traffico |
|---------|------|---------------|
| `amenity=fast_food` | Fast food (molti H24) | Picco diurno E notturno (post-locali, lavoratori notturni) |
| `amenity=restaurant` | Ristorante (cena) | Forte picco serale 19-22 |
| `amenity=bar` | Bar (aperitivo → notte) | 7-02 con doppio picco |
| `amenity=ice_cream` | Gelateria (estate) | 11-24 |

### Strutture Ricettive
| Tag OSM | Nome | Note traffico |
|---------|------|---------------|
| `tourism=hotel` | Hotel | H24: check-in notturni, taxi, navette |
| `tourism=hostel` | Ostello | H24 |
| `tourism=motel` | Motel | H24: clientela automobilistica continua |
| `tourism=guest_house` | B&B / Pensione | H24 |
| `tourism=camp_site` | Campeggio | H24 in stagione |
| `tourism=caravan_site` | Area camper | H24 in stagione |

### Strutture con Turni di Lavoro
| Tag OSM | Nome | Note traffico |
|---------|------|---------------|
| `amenity=prison` | Carcere | H24: cambi turno guardie, trasporti detenuti |
| `amenity=social_facility` | Struttura sociale (case rifugio, dormitori) | H24 |
| `amenity=nursing_home` | Casa di riposo | H24: turni infermieri |
| `landuse=industrial` | Area industriale / Fabbrica | H24 con turni notturni |
| `landuse=port` / `waterway=dock` | Porto / Darsena commerciale | H24: merci e logistica |

### Intrattenimento Bimodale
| Tag OSM | Nome | Note traffico |
|---------|------|---------------|
| `amenity=cinema` | Cinema (multisala) | Pomeriggio + sera |
| `amenity=theatre` | Teatro | Pomeriggio + sera |
| `leisure=bowling_alley` | Bowling | Pomeriggio + sera-notte |
| `leisure=amusement_arcade` | Sala giochi | 10-24 |
| `leisure=escape_game` | Escape room | 10-23 |
| `amenity=events_venue` | Venue per eventi / Fiere | Dipende dagli eventi: giorno e notte |
| `tourism=theme_park` | Parco divertimenti (con eventi serali) | Estate: anche fino a 23-24 |

---

## Scenari di Simulazione

I 4 scenari coprono le situazioni più significative e contrastanti in termini di densità e distribuzione del traffico:

```
              FERIALE                    WEEKEND / SERALE
         ┌─────────────────────┬──────────────────────────┐
MATTINA  │     Scenario 1      │                          │
(07–09)  │  Giorno feriale     │      Scenario 2          │
         │  pendolarismo       │    Giorno weekend        │
POMERIG. ├─────────────────────┤    turismo/commercio     │
(15–19)  │     Scenario 4      │                          │
         │  Pomeriggio feriale ├──────────────────────────┤
         │  uscita scuole/uff. │      Scenario 3          │
NOTTE    │                     │    Notte weekend         │
(22–02)  │      (escluso)      │       movida             │
         └─────────────────────┴──────────────────────────┘
```

---

### Scenario 1 — Giorno Feriale Mattina (ora di punta)
**Densità:** Alta | **Orario rappresentativo:** 07:30–09:00

POI che contribuiscono al traffico:

| Categoria | POI attivi |
|-----------|-----------|
| Istruzione | `school`, `kindergarten`, `university`, `college` |
| Lavoro | `office=*`, `landuse=industrial` |
| Sanità | `hospital`, `clinic`, `doctors`, `dentist`, `pharmacy` |
| Commercio | `supermarket`, `convenience`, `bakery`, `marketplace` |
| Trasporti | `railway=station`, `bus_station`, `fuel`, `parking`, `taxi` |
| Servizi | `bank`, `post_office`, `townhall`, `courthouse` |
| H24 sempre attivi | `police`, `fire_station`, `hospital` |

**Caratteristica:** massimo pendolarismo, flusso centripeto verso il centro città. Le strade che puntano verso scuole e uffici sono sature, quelle in direzione opposta quasi vuote — il caso ideale per mostrare la direzionalità.

---

### Scenario 2 — Giorno Weekend (traffico distribuito)
**Densità:** Media–Alta | **Orario rappresentativo:** 11:00–14:00

POI che contribuiscono al traffico:

| Categoria | POI attivi |
|-----------|-----------|
| Commercio e svago | `mall`, `department_store`, `supermarket`, `market` |
| Ristorazione | `restaurant`, `cafe`, `fast_food`, `ice_cream` |
| Turismo e cultura | `museum`, `zoo`, `aquarium`, `theme_park`, `gallery`, `tourism=attraction` |
| Sport e leisure | `sports_centre`, `swimming_pool`, `stadium` (eventi), `park` |
| Strutture ricettive | `hotel`, `hostel`, `guest_house` (check-out/in) |
| Trasporti | `railway=station`, `bus_station`, `parking`, `taxi` |
| H24 sempre attivi | `hospital`, `police`, `fire_station` |

**Caratteristica:** traffico distribuito senza picchi pendolari; forte affluenza verso zone commerciali e turistiche. Nessuna asimmetria direzionale dominante — il traffico è multidirezionale.

---

### Scenario 3 — Notte Weekend (movida)
**Densità:** Alta | **Orario rappresentativo:** 23:00–02:00

POI che contribuiscono al traffico:

| Categoria | POI attivi |
|-----------|-----------|
| Vita notturna | `nightclub`, `bar`, `pub`, `music_venue`, `casino` |
| Intrattenimento adulti | `brothel`, `stripclub`, `swingerclub`, `love_hotel` |
| Ristorazione notturna | `fast_food` H24, `restaurant` (chiusura), `ice_cream` |
| Trasporti | `taxi` (domanda altissima), `parking`, `bus_station` (bus notte) |
| Ricettivo | `hotel`, `hostel` (arrivi post-evento) |
| Emergenza | `hospital` (pronto soccorso), `police` |

**Caratteristica:** traffico concentrato nelle zone di aggregazione notturna. Forti picchi di arrivo (21–23) e deflusso (02–04); altissima domanda di taxi. Distribuzione opposta allo Scenario 1 — le strade sature sono quelle dei quartieri della vita notturna, non del centro lavorativo.

---

### Scenario 4 — Pomeriggio Feriale (seconda ora di punta)
**Densità:** Media–Alta | **Orario rappresentativo:** 15:30–18:30

POI che contribuiscono al traffico:

| Categoria | POI attivi |
|-----------|-----------|
| Istruzione (uscita) | `school`, `kindergarten` (ritiro bambini) |
| Lavoro (uscita anticipata) | `office=*` |
| Commercio (picco post-lavoro) | `supermarket`, `mall`, `convenience` |
| Sport e leisure | `sports_centre`, `fitness_centre`, `swimming_pool`, `pitch` |
| Ristorazione (aperitivo) | `bar`, `restaurant`, `cafe` |
| Cinema e cultura | `cinema`, `theatre`, `museum` |
| Trasporti | `railway=station`, `bus_station`, `parking`, `taxi` |
| H24 sempre attivi | `hospital`, `police`, `fire_station` |

**Caratteristica:** flusso centrifugo dal centro verso le periferie residenziali — direzione opposta allo Scenario 1. Le strade che la mattina erano sature in entrata ora sono sature in uscita. Mostra chiaramente come la direzionalità inverte il traffico sugli stessi archi.

---

## Note Metodologiche

- La classificazione assume orari "standard" europei; in contesti specifici (zone turistiche, aree universitarie) gli orari possono slittare.
- I **fuel** (stazioni di servizio) senza servizio H24 rientrano nel diurno; se H24, nel gruppo 🔄.
- I **cinema** e **teatri** sono stati inseriti in 🔄 perché pur avendo un'identità "culturale" diurna, il loro picco di traffico principale è serale.
- Per la modellazione PDDL+, i POI 🔄 richiedono profili di domanda variabili nel tempo (funzioni continue o step functions) separati per fascia oraria.
- Gli Scenari 1 e 4 (mattina e pomeriggio feriale) sono particolarmente utili per dimostrare la **direzionalità**: le stesse strade fisiche hanno `travel-time` invertito nei due scenari.
