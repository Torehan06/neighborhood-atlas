# neighborhood-atlas: Ankara, mahalle by mahalle

An interactive map of all 497 mahalle in Ankara's nine central districts (Çankaya, Altındağ, Keçiören, Mamak, Yenimahalle, Etimesgut, Sincan, Pursaklar, Gölbaşı). Each mahalle gets a full profile and a 0–100 score on 16 urban archetypes. You can rank them against your own priorities and compare any two.

`site/` is a static page (Leaflet + one `atlas.json`). Serve it with any static host (`python3 -m http.server -d site`).

## Rebuild

```bash
pip install -r pipeline/requirements.txt
pipeline/fetch_sources.sh          # raw inputs → data/raw/
cd pipeline
python3 01_base.py                 # polygons + TÜİK population + YSK voters/elections → data/build/base.json
python3 fetch_osm.py               # optional: OSM stations + building:levels (needs Overpass access)
python3 02_features.py             # rail access, commute model, estimates, archetype scores
python3 03_build.py                # → site/atlas.json
```

## What's measured, modelled and estimated

| Layer | Status | Source |
|---|---|---|
| Boundaries | measured | ABB Şeffaf Ankara MAKS mahalle layer (CC BY 4.0) via ttezer/turkiye-harita-verisi |
| Population, density | measured | TÜİK ADNKS 31.12.2023 via furkanipek/turkiye-veritabani |
| Registered voters 2014–2024, election results | measured | YSK ballot boxes aggregated by hamikumbasar/turkiye-secim-haritasi (CC BY-SA 4.0) |
| Under-18 share | proxy | 1 − voters₂₀₂₃ / population (skewed by foreigners, prisons, dorms) |
| Rail stations and lines | hand-entered | `data/rail.json`, ±300 m, drawn station to station. Replace via `fetch_osm.py` |
| Commute times | model | walk/feeder bus + half headway + ride time + 4 min per transfer |
| Rent / sale per m² | model | Emlakjet/Evdeğer district averages (mid-2026), spread by estimated wealth and building era |
| Floors, era, renewal, wealth, resident mix, vibe | estimate | `data/estimates.psv`, written by hand with per-row confidence. Former villages fall back to a rural default |
| Archetype scores | derived | formulas in `02_features.py`, scaled so the 99th percentile = 100 |

Known gaps: Çankaya/Namık Kemal has no population record. Altındağ/Gicik has no election match. Yenimahalle's Cumhuriyet and Çakırlar are on the official list but have no polygon in the ABB layer.

## Licences

Code: MIT. The derived `site/atlas.json` contains election data under CC BY-SA 4.0, so share it alike, and credit ABB Şeffaf Ankara (CC BY 4.0) and TÜİK.
