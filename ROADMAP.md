# Roadmap: next version of Neighborhood Atlas and Transit Reach

Checklist for the current run. Each item ships as small PRs merged to `main` on green CI, then gets checked on the live site on desktop and mobile. A ticked box means merged, deployed and verified live; the PR and a live URL go next to it. Anything blocked is logged in [BLOCKERS.md](BLOCKERS.md) with the specific reason.

Order: template unification lands before any new city-page feature, so nothing is built twice. The shared dataset and reach engine land before the features that report reach numbers.

## Atlas

- [ ] **One city template with a capability manifest.** `pipeline/world/city.html` becomes the only city page; `site/ankara/index.html` is retired and `/ankara/` is generated like every other city, from a rich manifest. No visible regressions, proven by base-vs-head screenshot diffs on desktop and mobile.
- [ ] **CI parity test.** If a city's manifest says it has the data for a feature and the feature does not render, the build fails.
- [ ] **Feature parity in both directions, where real data supports it.** Building-height skyline for all cities; twins for Ankara; rent, building age and the rest wherever a real source exists. What a city lacks is hidden, never invented.
- [ ] **Archetypes v2** from measured inputs, with local categories where they make sense, validated against Ankara's existing archetypes.
- [ ] **15/30/45-minute reach** by walking + rail from any point: area, population, groceries, parks. Also supplies commute times for every city.
- [ ] **"Where should I live?"**: work or campus + max commute + vibes, returns ranked neighbourhoods.
- [ ] **Change view**: year slider showing what flipped, grew and densified, using only historical data that exists.
- [ ] **Scheduled OSM refresh opens a PR with a human-readable data diff**; anomalies (big metric swings, vanished stations) block it from merging.

## Transit Reach

- [ ] **What-if transit editor**: draw a line, drop stations, see the change in residents within 800 m and within 30 minutes.

## Both

- [ ] **Deep links both ways** (neighbourhood → its transit coverage, station → its neighbourhood profile), preserving city, location and language.
- [ ] **One shared, versioned dataset and reach engine** for stations, lines, walk graph and population, so the two apps never report different numbers for the same place.
- [ ] **Last: one shared brand, header and city picker**, with Neighborhoods and Transit as separate products. Every feature has one home: neighbourhood-first in Atlas, station/line-first in Transit Reach; the other app shows at most a number and a link.

## Design decisions

- **Capability manifest.** The build writes `<city>/manifest.json`: for each feature, whether the city has the data, and its source. The template renders a feature only when the manifest says it is available. Ankara is a city with a rich manifest, not a separate page.
- **Shared dataset.** Transit Reach's pipeline already builds stations, lines, street-network walk distances and a GHSL 100 m population grid for every city. It becomes the single versioned source (`reach-data-vN`, published as a GitHub Release with checksums) together with one reach engine (an ES module). Atlas pins a version and checksum and uses the same engine, so any transit-coverage number shown in either app comes from the same data and code. Official neighbourhood statistics (TÜİK, census) stay the source for profile populations; transit-coverage numbers are labelled with the shared dataset as their source.
- **No new cost.** Everything stays static on GitHub Pages; heavy data builds run in GitHub Actions on these public repositories.
