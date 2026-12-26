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
- `partial`, `covered_share`, `source_url`, `scenes`: set on `heat` only for cities whose summers are too cloudy for a full map (`heat_min_cover` in `cities.json`): the share of neighbourhoods with a value, the Landsat Collection 2 Level-2 catalogue page and the scene ids used. The UI shows a warning with the link and draws blank neighbourhoods as no data.
- `schema`: bumped when the shape changes.

Features: density, walkability, amenities, street_connectivity, walk_reach, walk_scores, green_space, building_cover, footprints, transit_access, centre_distance, heat, terrain, skyline, floors, building_age, earthquake_code, hazards, census, age, income, housing_tenure, rent, archetypes, archetypes_v2, change_flipped, change_grew, change_densified, commute, priorities_match, similar_places, rail, rail_q, station_catchments, elections, election_turnout, contests, political_history, twins, places, websites, directory, representatives, reach, transit_reach_link, reach_poi, centre_travel_time, where_live.

A missing feature is hidden, never filled in. Run `python3 pipeline/world/manifest.py --dir dist` to rebuild the manifests and print per-feature availability counts.

## One page, capability modules

`pipeline/world/page.py` renders every city page, Ankara included, from `pipeline/world/city.html`, and every page runs `site/ui/city-core.js`. At load the page reads `<slug>/manifest.json` and loads a module file only for the features that city has: `mod-buildings.js` (building_age, earthquake_code), `mod-hazards.js` (hazards), `mod-people.js` (age), `mod-transit.js` (commute, station_catchments), `mod-politics.js` (political_history) and `mod-model.js` (archetypes, priorities_match; Ankara's modelled rent estimate comes with it, while a census `rent` field in any other city is an ordinary census layer and loads no module). The table is `MODFILES` in `city-core.js`. A module registers hooks: extra layers, profile blocks, tabs, Explore views, compare rows, election blocks and old layer-id aliases. A city adds a capability by shipping the data and the manifest feature; nothing in `site/ui` is keyed on a city slug.

## Parity test

`node pipeline/visual/parity.mjs --site dist` (a CI job) opens every city page in Advanced mode and checks that every feature with `available: true` has a visible, non-empty element carrying `data-feature="<id>"`. The hooks are stamped by `site/ui/features.js`, which holds the one table of which page element renders which feature, for both page flavours. `websites`, `directory` and `representatives` appear only inside per-neighbourhood sections and are not checked. Gaps that exist today are listed with reasons in `pipeline/parity_known_gaps.json`; the test fails on a new gap and also when a listed gap has been fixed, so the list can only shrink.

## Reach (`reach`, `reach_poi`)

`reach` is added by `pipeline/fetch_reach.py` after the shared reach dataset is installed (it re-runs `manifest.py`): available when `reach/v1/index.json` lists the city, with `id` (the dataset's id for the city, from `data/reach-cities.json` where it differs from the atlas slug) and `bytes`. The `reach` tab (`mod-reach.js`, worker `reach-worker.js`) loads the dataset only when first used. `reach_poi` is available when the city has `reach-poi.json` (food-shop points and park outlines points; today Ankara only, built by `pipeline/reach_poi.py`); without it the food-shop and park rows are hidden, never estimated.

`centre_travel_time`: `pipeline/reach_commute.mjs` (run by `fetch_reach.py` right after the engine is installed) writes `<slug>/commute.json`: minutes on foot and by rail from the centre point in `cities.json` to each neighbourhood's centroid, one decimal; neighbourhoods with no street within 400 m of the centroid or more than 120 minutes away are left out. The page adds the layer `tt_centre`, a profile block and a compare row, all labelled a model. Ankara keeps its own commute model (`commute`, with its five destinations and bus-and-rail assumptions) and shows this engine number next to it, labelled as such.


`where_live` ("Where should I live?", `mod-where.js`): available when `reach`, `centre_travel_time` and `density` are. A tab with a destination (places search, map click or the centre), a commute limit and 0 to 3 weights over the measured metrics the city's manifest has (density, green space, walkability, amenities, rail access, heat, rent where a census rent field exists). Each measure is a 0 to 100 percentile among residential neighbourhoods; the score is the weighted mean; a neighbourhood missing a weighted measure is left out. Where a city has Match me (`priorities_match`, Ankara) there is no second tab: Match me gains the same destination and commute limit, and its old `layer=match` URL is unchanged. Shareable state: `?where=lon,lat&max=<min>&w=<key:weight,...>&rail=0`.

## Change view (`change_flipped`, `change_grew`, `change_densified`)

`pipeline/world/change.py` (called by `w_build.py`) writes `<slug>/change.json` from the years that exist and nothing else; the Change tab (`mod-change.js`) offers a slider over those years only, and a mode is hidden for a city that lacks its data.

- `change_flipped`: election results of one kind (same office) in `elections.json` (Ankara: the root `elections.json`). A neighbourhood flipped between two consecutive elections of a kind when its top-scoring choice, not counting "Other", changed. The winner is left unknown when "Other" is larger than the top named choice or two choices tie. A pair is offered only when most of the earlier winners also exist as choices in the later election (so a renamed party is not a flip) and enough neighbourhoods have both results. Referendums, ballot propositions and presidential rounds are left out. An election is flagged `coarse` when fewer than half of its neighbourhoods have their own result vector (results given for a larger area), and the panel says so.
- `change_grew`: built-up surface added between two GHS-BUILT-S epochs (hectares), and for Ankara also registered voters 2014, 2019, 2023 and 2024 (percent). Built-up data comes from `data/change/builtup/<slug>.json`, made by the manual workflow `builtup-epochs.yml` (`pipeline/world/w_builtup.py`): the epochs 1975 to 2020 in 5-year steps; the product's 2025 and 2030 epochs are projections and are not used. A cell belongs to the unit holding its centre.
- `change_densified`: change of the built-up share of the neighbourhood (percentage points) where at least 10% was already built at the start year; elsewhere the change is growth into open land and shows under Growth.
- No second vintage of a census exists for the world cities, so "grew" there is built-up surface only. GHS-BUILT-S is read from satellite imagery in 100 m cells; small decreases are detection noise, not demolition.
- Shareable state: `?chg=flip|grew|dens&cy=<year>&cs=<election kind or source>`; `?layer=chg_flip|chg_grew|chg_dens` also works.

## Links to and from Transit Reach (`transit_reach_link`)

Every feature has one home: neighbourhood-first work lives here, station- and line-first work lives in Transit Reach, and each side shows at most one number and a link to the other. `transit_reach_link` is available wherever `reach` is. The neighbourhood profile (`mod-trlink.js`) gets one line: "Transit coverage in Transit Reach", opening `https://torehan06.github.io/transit-reach/#city=<id>&at=<lon>,<lat>&bb=<w,s,e,n>&nm=<name>&nb=<unit id>&lang=<xx>&mode=<m>&from=atlas`, and the share of the city's residents within 800 m on foot of a station, read from the `check` block of `reach/v1/<id>/manifest.json` (the reference values of Transit Reach's published curves, so both sites print the same figure for a city). It is the city's number, not the neighbourhood's: the shared dataset has no per-cell positions, so a per-neighbourhood figure would be an invention.

The other direction: `<slug>/?at=<lon>,<lat>&lang=<xx>&mode=<m>` selects the neighbourhood whose polygon contains the point (`AtlasDeepLink.unitAt`); `#<unit id>` still wins when both are given. Outside every polygon nothing is selected and the default view loads. All the link building is in `site/ui/deeplink.js` (no DOM; tested by `pipeline/deeplink_test.mjs`, a CI step).

City ids are in `data/reach-cities.json`: `map` (Atlas slug to reach and Transit Reach id where they differ, e.g. `newyork` to `new-york`) and `atlas` (the cities that have an Atlas page). Transit Reach keeps a copy and its CI compares it with this file. A city in only one of the two products gets no link.
