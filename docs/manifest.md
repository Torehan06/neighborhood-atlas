# Capability manifest

The build writes `<slug>/manifest.json` for every city (Ankara included) with `pipeline/world/manifest.py`, called at the end of `pipeline/world/w_build.py`. It reads only the built output, so a feature is `available` exactly when the data for it is present.

```json
{"schema": 1, "slug": "london",
 "features": {"heat": {"available": true, "source": "Landsat 8/9 surface temperature", "note": "..."},
              "commute": {"available": false}}}
```

- `available`: the city's generated data contains the feature. Per-unit metrics count when at least 10% of units have a value; file-based features need a non-empty file.
- `source`: where the data comes from (only when available).
- `note`: optional caveat, for example that a value is a model or an estimate.
- `schema`: bumped when the shape changes.

Features: density, walkability, amenities, street_connectivity, green_space, building_cover, footprints, transit_access, centre_distance, heat, terrain, skyline, floors, building_age, earthquake_code, hazards, census, age, income, housing_tenure, rent, archetypes, archetypes_v2, change_flipped, change_grew, change_densified, commute, priorities_match, similar_places, rail, rail_q, station_catchments, elections, election_turnout, contests, political_history, twins, places, websites, directory, representatives, reach, reach_poi, centre_travel_time, where_live.

A missing feature is hidden, never filled in. Run `python3 pipeline/world/manifest.py --dir dist` to rebuild the manifests and print per-feature availability counts.

## One page, capability modules

`pipeline/world/page.py` renders every city page, Ankara included, from `pipeline/world/city.html`, and every page runs `site/ui/city-core.js`. At load the page reads `<slug>/manifest.json` and loads a module file only for the features that city has: `mod-buildings.js` (building_age, earthquake_code), `mod-hazards.js` (hazards), `mod-people.js` (age), `mod-transit.js` (commute, station_catchments), `mod-politics.js` (political_history) and `mod-model.js` (archetypes, priorities_match, rent). The table is `MODFILES` in `city-core.js`. A module registers hooks: extra layers, profile blocks, tabs, Explore views, compare rows, election blocks and old layer-id aliases. A city adds a capability by shipping the data and the manifest feature; nothing in `site/ui` is keyed on a city slug.

## Parity test

`node pipeline/visual/parity.mjs --site dist` (a CI job) opens every city page in Advanced mode and checks that every feature with `available: true` has a visible, non-empty element carrying `data-feature="<id>"`. The hooks are stamped by `site/ui/features.js`, which holds the one table of which page element renders which feature, for both page flavours. `websites`, `directory` and `representatives` appear only inside per-neighbourhood sections and are not checked. Gaps that exist today are listed with reasons in `pipeline/parity_known_gaps.json`; the test fails on a new gap and also when a listed gap has been fixed, so the list can only shrink.

## Reach (`reach`, `reach_poi`)

`reach` is added by `pipeline/fetch_reach.py` after the shared reach dataset is installed (it re-runs `manifest.py`): available when `reach/v1/index.json` lists the city, with `id` (the dataset's id for the city, from `data/reach-cities.json` where it differs from the atlas slug) and `bytes`. The `reach` tab (`mod-reach.js`, worker `reach-worker.js`) loads the dataset only when first used. `reach_poi` is available when the city has `reach-poi.json` (food-shop points and park outlines points; today Ankara only, built by `pipeline/reach_poi.py`); without it the food-shop and park rows are hidden, never estimated.

`centre_travel_time`: `pipeline/reach_commute.mjs` (run by `fetch_reach.py` right after the engine is installed) writes `<slug>/commute.json`: minutes on foot and by rail from the centre point in `cities.json` to each neighbourhood's centroid, one decimal; neighbourhoods with no street within 400 m of the centroid or more than 120 minutes away are left out. The page adds the layer `tt_centre`, a profile block and a compare row, all labelled a model. Ankara keeps its own commute model (`commute`, with its five destinations and bus-and-rail assumptions) and shows this engine number next to it, labelled as such.


`where_live` ("Where should I live?", `mod-where.js`): available when `reach`, `centre_travel_time` and `density` are. A tab with a destination (places search, map click or the centre), a commute limit and 0 to 3 weights over the measured metrics the city's manifest has (density, green space, walkability, amenities, rail access, heat, rent where a census rent field exists). Each measure is a 0 to 100 percentile among residential neighbourhoods; the score is the weighted mean; a neighbourhood missing a weighted measure is left out. Where a city has Match me (`priorities_match`, Ankara) there is no second tab: Match me gains the same destination and commute limit, and its old `layer=match` URL is unchanged. Shareable state: `?where=lon,lat&max=<min>&w=<key:weight,...>&rail=0`.
