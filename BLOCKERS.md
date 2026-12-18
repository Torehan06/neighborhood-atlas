# Blockers

Items from [ROADMAP.md](ROADMAP.md) that cannot ship as specified, with the specific reason and what shipped instead. Empty means nothing is blocked.

## Data that does not exist in a usable, comparable form (hidden, never invented)

- **Rent outside Ankara.** Real per-neighbourhood rent exists and is shown for the 7 US cities (ACS median gross rent), Toronto (census median shelter cost of rented dwellings, rent plus utilities), Melbourne and Sydney (census median weekly rent). Hidden, with the reason, in: Amsterdam (CBS publishes home value, not rent), London (ONS rents are borough-level only), Paris (only regulatory reference rents, not market rents), Tokyo and Osaka (census small areas give tenure shares, not rent), Madrid, Milan and Stockholm (no open per-neighbourhood rent table found; Milan's OMI quotes are by valuation zone, not by neighbourhood), Barcelona and Berlin (their open-data portals answer automated requests with 403, so nothing could be fetched), Adana, Bursa, Istanbul, Izmir, Almaty, Astana, Shymkent and Mexico City (no open per-neighbourhood rent table was found).
- **Building age outside Ankara.** Shown for 7 US cities (ACS year structure built), Toronto (census period of construction), Paris (INSEE census 2021 period of construction), London (VOA Council Tax build period, all 1,002 MSOAs), and Amsterdam and Los Angeles (OpenStreetMap start_date, where at least half of a neighbourhood's residential buildings carry a year; in the other cities fewer than 3% of buildings do, so OSM cannot answer). Hidden in Adana, Almaty, Astana, Barcelona, Berlin, Bursa, Istanbul, Izmir, Madrid, Melbourne, Mexico City, Milan, Osaka, Shymkent, Stockholm (SCB publishes period of construction by municipality only), Sydney and Tokyo: no open per-neighbourhood table was found. The satellite built-up history (GHS-BUILT-S) exists for all 29 cities and is in the Change view; it measures when land was built over, not when buildings were built, so it is not used as building age.
- **Groceries and parks in the 15/30/45-minute reach.** Now available in all 29 cities from OpenStreetMap (Ankara also merges Overture places). Counts are as complete as OpenStreetMap is in each city, which is thinner in the Kazakh cities and Mexico City.
- **Archetypes v2 local categories for Turkish and Kazakh cities.** No open neighbourhood-level census categories exist for them; archetypes there use the measured inputs only.
- **Change view, "grew" for world cities.** Only one census vintage is committed, so "grew" uses the GHSL built-up history and population growth is not shown. **"Flipped"** is hidden for the 6 cities without a comparable election series.
- **Deep link numbers are city-level.** `reach-data-v1` has no per-cell coordinates in the index, so the Atlas → Transit Reach link shows the city figure; a per-place figure needs dataset v2.
- **Ankara commute.** Ankara shows the reach-engine number next to its existing modelled commute times, both labelled with their source; the two are different methods, so they can differ.

## Needs the owner

- **Refresh PRs opened by Actions.** GitHub refuses PR creation from workflows (HTTP 403) until the owner enables Settings → Actions → General → "Allow GitHub Actions to create and approve pull requests". Until then the refresh job pushes its branch and the PR is opened by hand (as for #114).
- **Refresh PR #114** is held by the anomaly gate (a large swing in one Ankara access metric). It needs a human look before merging, which is the gate working as designed.

## Other

- **Transit Reach UI language.** Transit Reach is English-only; deep links carry `lang` and the Atlas side honours it.
- **What-if editor coverage.** The full editor (network walk + 30-minute reach) runs in the 29 cities of the shared reach dataset. The other 229 Transit Reach cities keep the older "Sketch a line" estimate, labelled as such, until the dataset is extended.
- **Leftover branch `data/ankara-heights`** (all-null heights, superseded) could not be deleted from this environment; safe to delete.
