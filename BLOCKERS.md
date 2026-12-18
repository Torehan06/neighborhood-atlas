# Blockers

Items from [ROADMAP.md](ROADMAP.md) that cannot ship as specified, with the specific reason and what shipped instead. Empty means nothing is blocked.

## Data that does not exist in a usable, comparable form (hidden, never invented)

- **Rent and building age outside Ankara.** Candidate open sources exist per country (NYC PLUTO, Amsterdam BAG, Spanish Catastro, US county assessor files, ACS B25064 median rent) but each needs its own download, licence check and join to neighbourhood boundaries; none is committed to the repository yet. Shown only where the data exists (Ankara); hidden elsewhere.
- **Groceries and parks in the 15/30/45-minute reach outside Ankara.** The repository has point data for food shops and parks only for Ankara. Area and population reach ship for every city with reach data; the food and park rows are hidden elsewhere until per-city OSM points are added to the build.
- **Archetypes v2 local categories for Turkish and Kazakh cities.** No open neighbourhood-level census categories exist for them; archetypes there use the measured inputs only.
- **Change view, "grew" for world cities.** Only one census vintage is committed, so "grew" uses the GHSL built-up history and population growth is not shown. **"Flipped"** is hidden for the 6 cities without a comparable election series.
- **Deep link numbers are city-level.** `reach-data-v1` has no per-cell coordinates in the index, so the Atlas → Transit Reach link shows the city figure; a per-place figure needs dataset v2.
- **Ankara commute.** Ankara shows the reach-engine number next to its existing modelled commute times, labelled; the model stays because it covers buses that are not in the shared dataset.

## Needs the owner

- **Refresh PRs opened by Actions.** GitHub refuses PR creation from workflows (HTTP 403) until the owner enables Settings → Actions → General → "Allow GitHub Actions to create and approve pull requests". Until then the refresh job pushes its branch and the PR is opened by hand (as for #114).
- **Refresh PR #114** is held by the anomaly gate (a large swing in one Ankara access metric). It needs a human look before merging, which is the gate working as designed.
- **Brand family name.** The shared header uses the placeholder "Open City Tools"; the final name is the owner's call.

## Other

- **Transit Reach UI language.** Transit Reach is English-only; deep links carry `lang` and the Atlas side honours it.
- **What-if editor coverage.** The full editor (network walk + 30-minute reach) runs in the 29 cities of the shared reach dataset. The other 229 Transit Reach cities keep the older "Sketch a line" estimate, labelled as such, until the dataset is extended.
- **Leftover branch `data/ankara-heights`** (all-null heights, superseded) could not be deleted from this environment; safe to delete.
