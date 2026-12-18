# Shared product strip and city picker

The Neighborhood Atlas and Transit Reach share one small module: a header strip (family mark, a product switcher
"Neighborhoods | Transit") and one city picker (search, grouped by continent, keyboard). Each app keeps its own body and its own
features; nothing moves between them.

| File | What |
| --- | --- |
| `site/shared/brand/v1/brand.js` | The module: `Brand.mount(host, cfg)`, `Brand.continentOf`, `Brand.group`, `Brand.fold`. No dependencies, no network, no storage. |
| `site/shared/brand/v1/brand.css` | Styles, all prefixed `brand-`. Colours come from the host page's variables, so each app keeps its dark and light themes. |
| `site/ui/brand-atlas.js` | The Atlas wiring: cities from `cities.json`, labels from the locale files, the link to Transit Reach for the current city, neighbourhood, language and mode. |

Published at `https://torehan06.github.io/neighborhood-atlas/shared/brand/v1/`. A version is immutable: a change that is not backwards
compatible is `v2` next to it.

## How Transit Reach gets it: a vendored copy with a sync check

Transit Reach keeps byte-identical copies in `src/shared/brand/` and bundles them. Its test (`tests/brand.test.mjs`) fetches the
published `v1` files from the Atlas's main branch and fails when they differ. Chosen over loading the file from the Atlas at run time
with an integrity hash because:

- Transit Reach works with no second origin: no extra request before the strip can draw, nothing breaks if the Atlas site is being redeployed, and local development is offline-safe;
- a pinned `integrity` hash makes every module change a lock-step edit of two repositories anyway, and a mismatch there leaves Transit Reach without a header, where a mismatch in the copy fails CI before it ships;
- the module is about 12 kB, so the copy costs nothing.

## Behaviour (the same in both apps)

- The current product is not a link. The other product is a link only when it has the current city (`cfg.href.<product>()` returns a URL); otherwise it is not shown. The link is read when it is used (hover, focus, touch, context menu), so it always carries the place the visitor is looking at now, with city, language and mode.
- The picker: a button with the current city; a panel with a search box that ignores case and accents (Turkish dotless i included) and matches the city name, country and alternative names; cities grouped by continent (the continent names follow the page language through `Intl`), then by country and name; Arrow keys, Home and End, Enter, Escape; on phones the panel spans the screen width under the strip. The Atlas lists its 29 cities with a footer link "More cities in Transit Reach"; Transit Reach lists all of its cities with a footer link to the Atlas.
- The continent of a city is one rule, `Brand.continentOf`, the table Transit Reach already used for its picker; `tests/brand.test.mjs` there checks it against `src/regions.ts` for every city.

## Family name

The family name is the constant `FAMILY` in `brand.js` ("Open City Tools"). It is a placeholder for the owner to rename; the strip and
nothing else uses it.
