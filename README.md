# neighborhood-atlas: Ankara, mahalle by mahalle

An interactive map of all 497 mahalle in Ankara's nine central districts (Çankaya, Altındağ, Keçiören, Mamak, Yenimahalle, Etimesgut, Sincan, Pursaklar, Gölbaşı). Each mahalle gets a full profile and a 0–100 score on 16 urban archetypes. You can rank them against your own priorities and compare any two.

Beyond the profile, there are about 60 map layers. They cover every vote since 2009 (blocs, swing, turnout, fragmentation, the HDP/YSP/DEM vote), transit access measured on where people actually live (rail and bus catchments, what Dikimevi–Natoyolu will change), and urban form (ABB's building counts by earthquake code, plus footprint coverage, street intersections and public green space from OpenStreetMap, and amenities and everyday essentials within 800 m from OpenStreetMap and Overture Maps). An Explore tab plots any metric against any other, ranks mahalle, compares districts, lists every station's catchment, and downloads everything as CSV or GeoJSON.

`site/` is a static page (Leaflet + one `atlas.json`), deployed to GitHub Pages by `.github/workflows/build-deploy.yml` on every push to `main`. Locally: `python3 -m http.server -d site`.

## Elsewhere (experimental)

`site/elsewhere/` drops the city as the unit: every populated neighbourhood of all 29 cities lies on one landscape, arranged by likeness.
It is a separate tab, marked experimental. `python3 pipeline/elsewhere.py`, after the normal build, builds its data. See [docs/elsewhere.md](docs/elsewhere.md).

## Interface and translations

**Discover** and **Advanced** experience modes are toggled from the header switcher across all pages (saved under `atlas-mode` in `localStorage`, or seeded with `?mode=discover` / `?mode=advanced`). Discover (the default for first-time visitors) focuses on everyday questions, story summaries, city spotlights, and visual comparisons without eagerly loading heavy analytical payloads; Advanced preserves all analytical panels, rankings, and the correlation Lab (`ui/lab.html`). Both share canonical metric definitions (`site/ui/metrics.js`), and switching preserves the active city, neighborhood, and comparison pair. See [Experience modes documentation](docs/modes.md).

English is the default. Choose a language from the globe menu, or open a URL with
`?lang=tr`. The selection is remembered across pages. Use `/` or Ctrl/⌘ K to
search, `[` and `]` to change layers and `?` for keyboard help.

For the previous layout, append `?ui=classic` (or `&ui=classic` after another
query parameter). Switch back with `?ui=new` or the interface link under the
data notes. This changes the layout while keeping the current data and runtime.
For a full code rollback, revert the atlas UI merge and rebuild the site.

Edit the one city-page template, `pipeline/world/city.html`, which builds every
city page including Ankara. One program, `site/ui/city-core.js`, renders every
city; what a city has beyond the generic layers comes from capability modules
(`site/ui/mod-*.js`) that the page loads only when the city's manifest lists the
feature (see `docs/manifest.md`). Locale files live under
`site/i18n/locales/<language>/`. Keep original names, code literals and
placeholders intact. The English profiles retain their detailed source narratives.
Other languages render the same selected facts from the structured story stored alongside each English description.
Many translations are machine-assisted and need native-speaker review,
particularly statistical terminology and local election notes.

Run `python3 pipeline/i18n_check.py --strict` and `node pipeline/i18n_smoke.cjs`
to check key coverage, markup, formatting and summary rendering. These checks
cannot assess translation quality.

## Rebuild

```bash
pip install -r pipeline/requirements.txt
pipeline/fetch_sources.sh          # raw inputs → data/raw/
cd pipeline
python3 01_base.py                 # polygons + TÜİK population + YSK voters/elections → data/build/base.json
python3 osm_rail.py                # data/osm/ snapshot → data/rail.json (stations + track geometry)
python3 osm_levels.py              # data/osm/ snapshot → per-mahalle building:levels, README coverage table
python3 02_features.py             # rail access, commute model (+ Dikimevi–Natoyolu scenario), estimates, archetype scores
python3 04_details.py              # politics 2009–2024, residents near rail / bus / essentials, urban form, station catchments
python3 03_build.py                # → site/atlas.json, site/elections.json
python3 check_stations.py          # every station inside an official mahalle polygon; OSM disagreements listed
python3 check_estimates.py         # every place named in data/estimates.psv is really near that mahalle (data/ankara/areas.json)
```

The OSM inputs are a committed snapshot in `data/osm/`, the two ABB GIS layers (EGO bus stops; buildings by earthquake code) one in `data/abb/` (refresh with `python3 fetch_abb.py`), and Overture places one in `data/overture/` (refresh with `pip install overturemaps && python3 fetch_overture.py`), so builds never hit Overpass, ABB or Overture. To refresh it, run `python3 fetch_osm.py` (needs Overpass access) and `python3 fetch_osm.py --only buildings urban --pbf ankara.osm.pbf` on a Geofabrik Turkey extract cut with `osmium extract -s smart -b 32.23,39.24,33.18,40.22`, or let `.github/workflows/refresh-osm.yml` do it. It runs every Monday (or on demand): it first builds the atlas from the committed snapshot, then re-pulls the sources, rebuilds, runs the station check, and compares the two builds with `pipeline/data_diff.py`. If anything changed it opens a pull request whose body is a readable data diff (per city: stations and lines added, removed or renamed, how many neighbourhoods changed per metric, the largest swings in absolute terms and in %, and building and mapped-place totals before and after); the full report is committed as `data/refresh-reports/<date>.md`. The anomaly rules and their thresholds are in `pipeline/refresh_anomalies.json` (a station or line vanished, a neighbourhood metric beyond its limit, a city-wide total moving more than 10%, neighbourhoods added or removed). When any rule fires the PR is labelled `data-anomaly` and its `refresh-anomaly-gate` status is red, so it cannot be merged on green; a maintainer lifts it after reviewing, by adding the `anomaly-reviewed` label or committing `data/refresh-reports/<date>.ack` (`pipeline/refresh_gate.py`, `.github/workflows/refresh-gate.yml`). Start the workflow with `dry_run` to get the report as a workflow artifact without opening a PR. To make the red status a hard block, mark `refresh-anomaly-gate` as a required status check in the repository's branch rules. The refresh never commits to main directly and redeploys only after its PR is merged.

## What's measured, modelled and estimated

| Layer | Status | Source |
|---|---|---|
| Boundaries | measured | [ABB Şeffaf Ankara](https://seffaf.ankara.bel.tr/) MAKS mahalle layer (CC BY 4.0), via the [ttezer/turkiye-harita-verisi](https://github.com/ttezer/turkiye-harita-verisi/tree/HEAD/source/yayinlanabilir/municipal/06-ankara/mahalle) copy |
| Population, density | measured | TÜİK ADNKS 31.12.2023 via furkanipek/turkiye-veritabani |
| Registered voters, turnout and results of all 15 votes since 2009 | measured | YSK ballot boxes aggregated to mahalle by hamikumbasar/turkiye-secim-haritasi (CC BY-SA 4.0); that repository is no longer public, so the part used here is kept in `data/secim/`. Local races are the district mayor vote, compared as blocs (AKP+MHP+BBP) because alliances decide who runs |
| Newcomers since 2019 | derived | net growth of the voter roll 2019→2024 as a share of 2024 voters |
| University degree, graduate degree, middle-aged, civil servants | estimate | indices (99th percentile = 100) built from the wealth level, building era, the measured adult share, white-collar and state-housing tags and distance to a university. TÜİK publishes no education, age or occupation figures per mahalle. Graduate degree and civil servants are low confidence |
| Swing, fragmentation, Erdoğan / "Yes" share | derived | 2019→24 change in the AKP+MHP+BBP district-mayor share; effective number of parties 1/Σs² (2023 general); Erdoğan's share in 2014, 2018 and 2023 and the Yes share in the 2010 and 2017 referendums |
| Building count; share built before the 2007 and under the 2018 earthquake code | measured | ABB building report (planaski `deprem/ilceMahalleRapor`), snapshot in `data/abb/bina_donemi.csv`. Older stock is reported inconsistently (some mahalle split at 1998), so only the 2007/2018 splits are compared |
| Bus stops | measured | EGO's 10,351 stops from ABB's city-guide map (baskentcbs `ego_kent_Rehberi`, layer 8), snapshot in `data/abb/ego_stops.csv.gz`. OSM's stops were too thin in Sincan, Etimesgut and Pursaklar to use |
| Footprint coverage, public green space | measured | OpenStreetMap via the Geofabrik extract (`data/osm/buildings.csv.gz`, `green.json.gz`). OSM has under half of ABB's buildings in about 200 mahalle; footprint figures are blank where it has under 70% |
| Amenities (food, cafés, grocers, shops, pharmacies, schools, health, worship, libraries, cinemas, theatres, museums, banks and ATMs, sport) | measured | the higher of two counts per mahalle: OpenStreetMap (`data/osm/pois.csv.gz`) and [Overture Maps](https://overturemaps.org/) places (`data/overture/places.csv.gz`, release 2026-11-18, confidence ≥ 0.5, not closed). OSM alone had about 2,500 places to eat for 5.2 million people; with Overture it is about 11,600. Both still undercount, so read them as minimums |
| Street intersections per km² of built-up land | measured | OpenStreetMap streets open to walkers and ESA WorldCover 2021, counted the same way in every city ([docs/walking.md](docs/walking.md), `data/walk/`) |
| Places within a 10-minute walk (places to eat, cafés, bars, groceries, shops) | model | mean over residents of the places reached within 800 m along streets, paths and stairs, across borders; OpenStreetMap or Overture Maps, whichever has more ([docs/walking.md](docs/walking.md), `data/walk/`). How complete the place data is differs between cities |
| Residents near rail / bus / everyday essentials, station catchments | derived | TÜİK population spread over each mahalle's residential-looking OSM buildings by footprint area, with the share living in buildings OSM lacks (by ABB's count) spread evenly over the mahalle; straight-line distances (800 m rail, 300 m bus, 800 m to a grocer, pharmacy, school, park ≥ 0.1 ha and a stop) |
| Dikimevi–Natoyolu scenario | model | the commute model re-run with the line in service at its assumed speed and headway |
| Under-18 share | proxy | 1 − voters₂₀₂₃ / population (skewed by foreigners, prisons, dorms) |
| Rail stations and track | measured | OpenStreetMap route relations for M1–M4, Ankaray (A1), Başkentray and the Yenimahalle–Şentepe cable car; Dikimevi–Natoyolu marked under construction. Built into `data/rail.json` by `osm_rail.py` |
| Commute times | model | walk/feeder bus + half headway + ride time + 4 min per transfer |
| Rent / sale per m² | model | Emlakjet/Evdeğer district averages (mid-2026), spread by estimated wealth and building era |
| Floors (homes, tallest) | measured / estimate | OSM `building:levels` median and 90th percentile where a mahalle has ≥ 30 tagged buildings; hand estimate elsewhere (see coverage below) |
| Commercial floors, era, renewal, wealth, resident mix, vibe | estimate | `data/estimates.psv`, written by hand with per-row confidence. Former villages fall back to a rural default |
| Median age, share aged 65+ | model | `pipeline/age.py`. District totals are TÜİK ADNKS 2023 (`data/age/tuik_ilce_yas_2023.csv`, via İŞKUR's 2024 Ankara report); within a district, a real age pyramid (Kadıköy 2023, `data/age/kadikoy_single_age_2023.csv`, CC BY 4.0) is tilted to each mahalle's share of residents not on the YSK voter roll. Validated on Kadıköy's 21 mahalle: 65+ mean error 2.8 points vs 4.1 for the district average; Turkey 2023 median 33.5 vs TÜİK 34.0 |
| Height, slope, relief | measured | Copernicus GLO-30 DEM (30 m), `pipeline/fetch_terrain.py` → `data/terrain/terrain.csv`. Slope on a ~150 m smoothed surface (GLO-30 sees buildings), averaged where people live (OSM residential buildings by footprint) |
| Summer heat | measured | Landsat 8/9 Collection 2 surface temperature, seven clear July–August passes 2023–25 (path 177), clouds and water masked, via Microsoft Planetary Computer; `pipeline/fetch_heat.py` → `data/heat/heat.csv`. Shown as °C above or below the population-weighted city mean of each pass. Ground, not air, temperature |
| Flood callouts | measured | Ankara fire brigade flood callouts 2017–25 (ABB GIS `hidroloji_analizi`), placed by recorded position or mahalle name; `pipeline/fetch_hazards.py` |
| Active faults | measured | MTA active-fault map as served by ABB (`deprem/diriFay`); distance from where people live |
| Main-road exposure | measured | residents within 100 m of OSM motorway / trunk / primary roads (`fetch_osm.py --only roads`) |
| Walkability, similar mahalle | derived | `pipeline/derived.py`: walkability = average percentile of street connectivity (the older intersection count in `data/osm/intersections.csv.gz`: public roads only, per km² of the whole area), everyday places within 500 m, essentials within 800 m, bus stop within 300 m and flatness; similar = 5 nearest on 12 standardised measures |
| Description paragraph | measured | `pipeline/describe.py`, built only from the measured fields above (TÜİK, YSK, ABB, EGO, OSM/Overture, rail). A clause appears only when the mahalle stands out on that measure |
| Archetype scores (v1, Ankara) | derived | formulas in `02_features.py`, scaled so the 99th percentile = 100; they use the hand estimates in `data/estimates.psv` and are labelled as such on the page |
| Archetype scores (v2, every city) | derived | measured inputs only, the same formulas in every city plus local ones where the measured signal exists: `pipeline/world/archetypes2.py`, documented with the check against v1 in `docs/archetypes-v2.md` |

### OSM building-height coverage

A mahalle uses OSM floors when at least 30 of its buildings carry `building:levels`. Where fewer do, the hand estimate in `data/estimates.psv` stays. Generated by `pipeline/osm_levels.py`:

<!-- coverage:start -->
| District | Mahalle | Using OSM floors | OSM buildings | With `building:levels` | Tagged share |
|---|---:|---:|---:|---:|---:|
| Çankaya | 124 | 25 | 43,625 | 2,543 | 6% |
| Altındağ | 26 | 3 | 15,859 | 349 | 2% |
| Keçiören | 51 | 1 | 22,826 | 421 | 2% |
| Mamak | 64 | 3 | 19,636 | 317 | 2% |
| Yenimahalle | 57 | 7 | 24,618 | 1,116 | 5% |
| Etimesgut | 38 | 8 | 20,127 | 694 | 3% |
| Sincan | 62 | 3 | 16,702 | 629 | 4% |
| Pursaklar | 21 | 0 | 8,234 | 17 | 0% |
| Gölbaşı | 54 | 0 | 14,168 | 67 | 0% |
| **Total** | **497** | **50** | **185,795** | **6,153** | **3%** |
<!-- coverage:end -->

Known gaps. Each was checked against all the sources (ABB, TÜİK, YSK and OSM); none of these values exists in them, so the atlas leaves them blank rather than guessing:

- **Çankaya/Namık Kemal**: no TÜİK 2023 population. In the YSK data it appears only in 2014 (383 voters), so it has no population, density, elections or rent.
- **Altındağ/Gicik**: 366 residents in TÜİK, but no YSK ballot-box data in any year, so no elections or voter counts.
- **Yenimahalle/Cumhuriyet and Çakırlar**: on the official mahalle list and in OSM, but they have no ABB polygon, TÜİK record or YSK data. They look newly split from Yeni Batı, which still holds their area, residents and voters.
- **Mahalle created after 2014** (Etimesgut's Atayurt, Turkuaz, Orhun, Devlet and Yeni Bağlıca; Mamak's Zirvekent; Yenimahalle's Ata and İvedikköy) have no voter counts from before they existed, so there is no 2014→24 voter growth.
- **Blank by design**: the 7 organised industrial zones (OSB) have no residents. Rent and sale prices are only shown where more than 200 people live and the area isn't industrial (37 mahalle are blank). The under-18 share is only shown above 2,000 residents. Every mahalle that isn't an industrial zone or a former village has a hand-written row with a one-line description.

## World cities

Profiles now include searchable named places (482,537 mapped places with Google Maps links and, where tagged, Wikipedia and Wikidata links across all 29 cities), representatives and party chairs (including executives, legislative/parliamentary overlays, municipal councils, muhtars, and local party chairs), and detailed election breakdowns (extending to unit, section, district, or ward archives back to 1991 where official open records exist). [Coverage, sources and refresh instructions](docs/directory.md) describe the exact coverage and gaps by city.

`site/<city>/` holds the same kind of atlas for other cities, built by `pipeline/world/` from one config per city
(`pipeline/world/cities.json`); `site/cities/` lists them all. Two tiers:

- **The same everywhere, so cities can be compared**: buildings, streets, green space, stations and bus stops (OSM),
  amenities (OSM + Overture, merged with the Ankara rules), height and slope (Copernicus GLO-30), summer heat (Landsat 8/9),
  main-road exposure, street intersections per km² of built-up land, places within a 10-minute walk, walkability, and *twins* (nearest neighbourhoods in every other city, Ankara included).
- **Each city's official statistics**, through one adapter per source in `adapters.py`:

| Adapter | Cities | Source |
|---|---|---|
| `london` | London | ONS Census 2021 by MSOA (Nomis); House of Commons Library names |
| `newyork`, `us` | New York, Chicago, Boston, Washington, Philadelphia, Los Angeles, San Francisco | ACS 2019–23 5-year by tract (Census Reporter), apportioned to each city's neighbourhoods by area |
| `tokyo`, `japan` | Tokyo, Osaka | 2020 census small-area tables (e-Stat) |
| `istanbul`, `turkey` | Istanbul, İzmir, Bursa, Adana | TÜİK ADNKS 2023 mahalle population, YSK voter roll, OSM mahalle boundaries; district age groups via İBB (Istanbul), İzmir BB open data, and the provincial İŞKUR employment-board reports that reprint TÜİK (Bursa, Adana) |
| `kazakhstan` | Almaty, Astana, Shymkent | Bureau of National Statistics population by city district (estimate of 1 January 2026), spread over ~1 km² hexagons by GHSL GHS-POP 2020; OSM district boundaries and place names; no census fields, no elections |
| `cbs` | Amsterdam | CBS Kerncijfers wijken en buurten (PDOK) |
| `insee` | Paris | INSEE Recensement 2021 and Filosofi 2021 by IRIS |
| `berlin` | Berlin | Monitoring Soziale Stadtentwicklung 2025 and Einwohnerregister age bands (CC BY 3.0 DE), LOR planning areas |
| `scb` | Stockholm | Statistics Sweden RegSO statistics |
| `ine_es` | Madrid, Barcelona | INE Atlas de distribución de renta de los hogares, census sections |
| `toronto` | Toronto | City of Toronto 2021 Neighbourhood Profiles |
| `abs_au` | Sydney, Melbourne | ABS Census 2021 (Data API), SA2 |
| `inegi` | Mexico City | INEGI Censo 2020 by urban AGEB, Marco Geoestadístico 2020; colonia names from OSM |
| `milan` | Milan | Comune di Milano population register by NIL (age, citizenship, household types) |

| Step | Writes |
|---|---|
| `adapters.py <city>` | `data/world/<city>/units.geojson.gz`, `meta.json` (boundaries, population, census) |
| `w_osm.py <city>` | `data/raw/world/<city>/osm/` from the Geofabrik or BBBike extract in `data/raw/world/pbf/` (not committed) |
| `w_overture.py <city>` | `data/raw/world/<city>/places.csv.gz` (not committed) |
| `w_measure.py <city>` | `data/world/<city>/measures.json` |
| `w_land.py <city>` | `data/world/<city>/land.csv` (DEM tiles and Landsat windows read over HTTP) |
| `w_height.py <city>` | `data/world/<city>/heights.json`: GHS-BUILT-H 2018 building height (EU JRC, 100 m) per unit, plus OSM `building:levels` where well tagged |
| `w_rail.py <city>` | `data/world/<city>/rail.json`: metro, light rail, tram and suburban lines from OSM route relations (one Overpass query) |
| `w_elections.py <city>` | `data/world/<city>/elections.json`: results per unit for cities with an `elections` adapter (Istanbul, İzmir, Bursa and Adana: all 15 YSK votes since 2009; US cities: president, U.S. Senate, governor and U.S. House from VEST precinct files 2016–2020, the California Statewide Database 2002–2024 including propositions, MEDSL precinct returns on city precinct shapes (Chicago and Washington, 2022–2024), official city and state precinct results (New York 2016–2024, Philadelphia 2016–2024, Boston 2016–2024) and 2024 block-group results, split by area; Sydney and Melbourne: AEC House results by polling place spread over SA1s, 2019–2025; Paris: Ministry of the Interior results by polling station, 2022 presidential, 2024 European and 2024 legislative, spread over IRIS by area with the data.gouv.fr polling-station outlines; Berlin: official results by polling district (Bundestag 2021 and 2025, Abgeordnetenhaus 2023 and 2026, European 2024), postal votes assigned to their polling districts; Toronto: Elections Canada poll-by-poll results, 2021 and 2025, spread over neighbourhoods by area; Madrid and Barcelona: results by census section from the cities' open-data portals (Congreso 2019, 2023 and, for Barcelona, provisional 2026; municipal 2023; European 2024); Amsterdam: Tweede Kamer 2021–2025 per polling station from the municipality, placed by postcode (Voronoi cells); Stockholm: Riksdag 2018 and 2022 per valdistrikt from Valmyndigheten, split by area; London: Mayor and London-wide Assembly 2021 by ward and 2024 by Assembly constituency (London Elects), split over MSOAs by area; Milan: Comune di Milano results per sezione (Camera 2022, European 2024, mayor 2021), placed on NIL through the addresses each sezione serves; Mexico City: INE presidency, Chamber and Senate results by casilla, 2018 and 2024, summed to sección and spread over AGEBs by area using [year-specific maps](docs/directory.md#mexico-city-election-boundaries)) |
| `w_build.py` | `site/<city>/atlas.json` (with district outlines dissolved from the units), `twins.json`, `rail.json`, `index.html` (from `city.html`), `site/cities.json`, `site/cities/index.html` |

CI reruns `w_build.py` from the committed inputs and fails if the output differs. Adding a city means a config entry
and an adapter function for its official statistics; everything else is shared.

## Licences

Code: [MITNC-1.0](LICENSE) (MIT + NO CLAUDE; SPDX `LicenseRef-MITNC-1.0`). Source-available, not OSI open source.

Rail stations, track geometry, building heights, footprints, streets, amenities, green space and the admin boundaries used by the station check are © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the [Open Database Licence (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/). The snapshot in `data/osm/` and the data derived from it (`data/rail.json`, the floor and rail fields in `site/atlas.json`) are shared under the ODbL. The derived `site/atlas.json` and `site/elections.json` contain election data under CC BY-SA 4.0, so share them alike, and credit [ABB Şeffaf Ankara](https://seffaf.ankara.bel.tr/) (CC BY 4.0) and TÜİK.

The Overture places in `data/overture/` are © Overture Maps Foundation and its sources (Meta, Microsoft, Foursquare, AllThePlaces and others) under CDLA-Permissive-2.0, Apache-2.0 and CC0 1.0; see [overturemaps.org/attribution](https://docs.overturemaps.org/attribution/).

The EGO bus stops and the building-by-earthquake-code counts in `data/abb/` come from Ankara Büyükşehir Belediyesi's public GIS services (baskentcbs.ankara.bel.tr, planaski.ankara.bel.tr). Those services state no licence; the data is credited to ABB and EGO and redistributed here as published.
