# Experience Modes: Discover and Advanced

Neighborhood Atlas provides two distinct, persistent experience modes across the atlas (`Home`, city maps, `Places`, and the `Lab` workspace):

- **Discover** (default for first-time visitors): Organizes exploration around everyday questions — what a neighborhood is like, how well connected it is without a car, who lives there, how it compares with other areas in the same city, and what makes it distinctive.
- **Advanced**: Preserves the full analytical toolkit (`metrics.json` distributions, rankings, correlation lab, statistical comparisons, and exports).

Both modes share the same underlying data and canonical metric definitions.

## Shared Metric Parity

- `site/ui/metrics.js` (`AtlasMetrics`) defines a single canonical normalization and threshold layer across Ankara and all 28 world cities (`read`, `lenses`, `lensForLayer`, `coreBenchmarks`, `walkBand`, `densityBand`, `heatBand`, `everydayProfile`, `distinctiveTraits`, `citySpotlights`, `vibeSpec`, `filterVibes`, `districtSummaries`, `compareSummary`).
- `site/ui/discover.js` and `site/ui/discover.css` build the Discover lenses strip, plain-language legend, 5-axis everyday profile, **Highlights** spotlights and multi-select Vibe Finder, and visual **Compare** side-by-side experience on top of those shared definitions.
- `site/ui/stats.mjs` and `site/ui/lab.mjs` continue powering the Advanced workspace without altering statistical behavior.

## Mode Switch, State, and Orthogonality

- Managed centrally in `site/ui/boot.js` (`AtlasBoot.getMode`, `AtlasBoot.setMode`) and mounted on `[data-mode-switch]` by `site/ui/ui.js`.
- Default state for new visitors is `discover`. Choice is saved in `localStorage` under `atlas-mode` and synchronized across tabs via `storage` events.
- `?mode=discover` or `?mode=advanced` seeds the initial mode cleanly without affecting other preferences.
- Mode is orthogonal to language (`?lang=`, all 26 locales including RTL `ar` and `fa`), theme (`dark`/`light`), and UI generation (`?ui=classic` / `?ui=new`).
- Switching between Discover and Advanced preserves the active city, selected neighborhood (`#unit`), and comparison pair (`?cmp=`), including city ↔ `ui/lab.html` transitions.

## Lazy Loading and Payload Budgets

In Discover mode, city pages load the core map (`map.json`) and core neighborhood view without eagerly downloading `metrics.json`, `elections.json`, `twins/`, `lab.*`, `stats.mjs`, or `plot.mjs`. Heavy datasets are loaded lazily on demand (for example, when switching to a metric-backed lens or opening Highlights / civic details / Advanced).

## Verification

- `node pipeline/discover_check.mjs`: Validates `AtlasMetrics` parity, spotlights, vibes, districts, and `compareSummary` across all 16,966 units in 29 cities against `dist/`.
- `node pipeline/mode_browser.mjs --site dist`: Launches headless Chrome via CDP against a local HTTP server for `dist/` and tests Desktop (`1280x850`) and Mobile (`375x812`) across Home, Places, Lab, RTL/theme/classic orthogonality, and all 29 cities (lazy-load invariant, Discover Story/Highlights/Compare flows, and Discover ↔ Advanced preservation with zero errors and zero horizontal overflow).
- `node pipeline/measure_payloads.mjs --site dist`: Enforces per-city startup compressed payload budgets and verifies zero eager analytical asset requests in Discover startup.
