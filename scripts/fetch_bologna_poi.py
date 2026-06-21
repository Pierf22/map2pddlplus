#!/usr/bin/env python3
"""
Scarica tutti i POI (Punti di Interesse) di Bologna da OpenStreetMap
e li elenca per categoria con coordinate.

Uso:
    python scripts/fetch_bologna_poi.py
    python scripts/fetch_bologna_poi.py --out pddl/problems/bologna_poi.json
"""
import json
import subprocess
import sys
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).parent.parent
VENV_PY = "/home/pierfo/Documents/AutomatedPlanning/osmx/.venv/bin/python3"
OUT_JSON = ROOT / "pddl" / "problems" / "bologna_poi.json"


# ── Script da eseguire nel venv con osmnx ────────────────────────────────────
VENV_SITE = "/home/pierfo/Documents/AutomatedPlanning/osmx/.venv/lib64/python3.14/site-packages"

FETCH_SCRIPT = (
    'import sys, json, warnings\n'
    'warnings.filterwarnings("ignore")\n'
    'sys.path.insert(0, "' + VENV_SITE + '")\n'
    'import osmnx as ox\n'
    'ox.settings.requests_kwargs = {"verify": False}\n'
    'ox.settings.use_cache = True\n'
    'ox.settings.log_console = False\n'
    'PLACE = "Bologna, Emilia-Romagna, Italy"\n'
    'QUERIES = [\n'
    '    {"amenity": ["hospital","clinic","pharmacy","doctors","dentist","veterinary","nursing_home"]},\n'
    '    {"amenity": ["school","university","college","kindergarten","library"]},\n'
    '    {"amenity": ["restaurant","cafe","bar","fast_food","pub","nightclub","cinema","theatre","casino","arts_centre"]},\n'
    '    {"amenity": ["parking","bicycle_parking","fuel","car_rental","taxi","bus_station"]},\n'
    '    {"amenity": ["bank","post_office","police","fire_station","courthouse","townhall","embassy","marketplace"]},\n'
    '    {"office": True},\n'
    '    {"leisure": ["park","garden","sports_centre","stadium","swimming_pool","fitness_centre","playground","pitch"]},\n'
    '    {"tourism": ["museum","gallery","hotel","hostel","guest_house","monument","attraction","viewpoint","information"]},\n'
    '    {"historic": True},\n'
    '    {"shop": True},\n'
    '    {"amenity": ["place_of_worship"]},\n'
    ']\n'
    'all_rows = []\n'
    'for query_tags in QUERIES:\n'
    '    try:\n'
    '        gdf = ox.features_from_place(PLACE, tags=query_tags)\n'
    '        for idx, row in gdf.iterrows():\n'
    '            geom = row.get("geometry")\n'
    '            if geom is None: continue\n'
    '            try:\n'
    '                pt = geom.centroid\n'
    '                lat, lon = round(pt.y, 6), round(pt.x, 6)\n'
    '            except Exception: continue\n'
    '            name = row.get("name", "")\n'
    '            if not name or not isinstance(name, str):\n'
    '                name = row.get("name:it", "") or row.get("name:en", "") or ""\n'
    '            cat = "altro"\n'
    '            for tag in ["amenity", "shop", "leisure", "tourism", "historic", "office"]:\n'
    '                val = row.get(tag)\n'
    '                if val and isinstance(val, str) and val not in ("yes", "no"):\n'
    '                    cat = tag + ":" + val\n'
    '                    break\n'
    '                elif val in (True, "yes"):\n'
    '                    cat = tag\n'
    '                    break\n'
    '            all_rows.append({"name": name, "cat": cat, "lat": lat, "lon": lon})\n'
    '    except Exception: pass\n'
    'print(json.dumps(all_rows, ensure_ascii=False))\n'
)


def fetch_poi() -> list[dict]:
    import tempfile, os
    print("  Download POI Bologna da OSM (può richiedere 2-5 minuti alla prima esecuzione) …")
    # Scrivi script su file temporaneo per evitare problemi con args lunghi
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as tf:
        tf.write(FETCH_SCRIPT)
        tmp_path = tf.name
    try:
        r = subprocess.run(
            [VENV_PY, tmp_path],
            capture_output=True, text=True, timeout=600,
        )
    finally:
        os.unlink(tmp_path)
    if r.returncode != 0:
        print("ERRORE fetch:", r.stderr[-800:], file=sys.stderr)
        sys.exit(1)
    lines = [l for l in r.stdout.strip().splitlines() if l.startswith("[")]
    if not lines:
        print("Nessun output JSON trovato.\nStderr:", r.stderr[-400:], file=sys.stderr)
        sys.exit(1)
    return json.loads(lines[-1])


def categorize(rows: list[dict]) -> dict[str, list[dict]]:
    """Raggruppa per super-categoria leggibile."""
    MAPPING = {
        "amenity:hospital":       "🏥 Ospedali & Cliniche",
        "amenity:clinic":         "🏥 Ospedali & Cliniche",
        "amenity:pharmacy":       "💊 Farmacie",
        "amenity:doctors":        "👨‍⚕️ Medici",
        "amenity:dentist":        "🦷 Dentisti",
        "amenity:veterinary":     "🐾 Veterinari",
        "amenity:nursing_home":   "🏥 Ospedali & Cliniche",
        "amenity:school":         "🏫 Scuole",
        "amenity:university":     "🎓 Università",
        "amenity:college":        "🎓 Università",
        "amenity:kindergarten":   "🏫 Scuole",
        "amenity:library":        "📚 Biblioteche",
        "amenity:restaurant":     "🍽️ Ristoranti",
        "amenity:cafe":           "☕ Bar & Caffè",
        "amenity:bar":            "🍺 Bar & Pub",
        "amenity:pub":            "🍺 Bar & Pub",
        "amenity:fast_food":      "🍔 Fast Food",
        "amenity:nightclub":      "🎉 Discoteche & Nightclub",
        "amenity:cinema":         "🎬 Cinema & Teatro",
        "amenity:theatre":        "🎬 Cinema & Teatro",
        "amenity:casino":         "🎰 Casino",
        "amenity:arts_centre":    "🎨 Centri Artistici",
        "amenity:parking":        "🅿️ Parcheggi",
        "amenity:bicycle_parking":"🚲 Parcheggi Bici",
        "amenity:fuel":           "⛽ Distributori",
        "amenity:car_rental":     "🚗 Noleggio Auto",
        "amenity:taxi":           "🚕 Taxi",
        "amenity:bus_station":    "🚌 Stazioni Bus",
        "amenity:bank":           "🏦 Banche",
        "amenity:post_office":    "📮 Poste",
        "amenity:police":         "👮 Polizia",
        "amenity:fire_station":   "🚒 Vigili del Fuoco",
        "amenity:courthouse":     "⚖️ Tribunali",
        "amenity:townhall":       "🏛️ Comune & PA",
        "amenity:embassy":        "🏛️ Comune & PA",
        "amenity:marketplace":    "🛒 Mercati",
        "amenity:place_of_worship":"⛪ Luoghi di Culto",
        "office":                 "🏢 Uffici",
        "leisure:park":           "🌳 Parchi & Giardini",
        "leisure:garden":         "🌳 Parchi & Giardini",
        "leisure:sports_centre":  "⚽ Sport",
        "leisure:stadium":        "🏟️ Stadi",
        "leisure:swimming_pool":  "🏊 Piscine",
        "leisure:fitness_centre": "💪 Palestre",
        "leisure:playground":     "🎠 Parchi Giochi",
        "leisure:pitch":          "⚽ Sport",
        "tourism:museum":         "🏛️ Musei & Gallerie",
        "tourism:gallery":        "🏛️ Musei & Gallerie",
        "tourism:hotel":          "🏨 Hotel & Alloggi",
        "tourism:hostel":         "🏨 Hotel & Alloggi",
        "tourism:guest_house":    "🏨 Hotel & Alloggi",
        "tourism:monument":       "🗿 Monumenti & Attrazioni",
        "tourism:attraction":     "🗿 Monumenti & Attrazioni",
        "tourism:viewpoint":      "🗿 Monumenti & Attrazioni",
        "tourism:information":    "ℹ️ Info Turistiche",
        "shop":                   "🛍️ Negozi",
        "historic":               "🏰 Patrimonio Storico",
    }
    result: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        cat = MAPPING.get(row["cat"], f"❓ Altro ({row['cat']})")
        result[cat].append(row)
    return dict(sorted(result.items(), key=lambda x: -len(x[1])))


def print_summary(by_cat: dict[str, list[dict]]) -> None:
    total = sum(len(v) for v in by_cat.values())
    print(f"\n{'='*60}")
    print(f"  POI Bologna — {total} totali")
    print(f"{'='*60}")
    for cat, items in by_cat.items():
        print(f"\n{cat}  ({len(items)})")
        # Mostra max 8 esempi con nome
        named = [i for i in items if i["name"]][:8]
        for i in named:
            print(f"    · {i['name']}")
        resto = len(items) - len(named)
        if resto > 0:
            print(f"    … e altri {resto} senza nome")
    print(f"\n{'='*60}\n")


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT_JSON)
    args = parser.parse_args()

    rows    = fetch_poi()
    by_cat  = categorize(rows)

    print_summary(by_cat)

    # Salva JSON strutturato
    structured = {cat: items for cat, items in by_cat.items()}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(structured, ensure_ascii=False, indent=2))
    print(f"JSON salvato: {args.out}  ({args.out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
