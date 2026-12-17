# Shared reach dataset on this site

The Atlas serves the Transit Reach reach dataset (per-city walk graph, station and line files and GHSL population
cells; spec in `docs/reach-data.md` of Torehan06/transit-reach) and the engine that computes with it, so the Atlas
and Transit Reach report the same numbers for the same place.

| What | URL |
| --- | --- |
| Index of cities | `/reach/v1/index.json` |
| One city | `/reach/v1/<city>/{manifest,stations,lines}.json`, `walk.bin`, `pop.bin` (each file's sha256 is in `manifest.json`) |
| Engine (ES module, no dependencies) | `/ui/reach-engine.js` |

Both are on the same origin as the site, and `torehan06.github.io` is also Transit Reach's origin, so a page of either
site can fetch them without CORS.

## How it gets into the site

`pipeline/fetch_reach.py` runs in `build-deploy.yml` after the build and its checks. It downloads the assets of the release
named in `data/reach-data.lock.json` (`reach-data-v<N>.tar` and `reach-engine.js`), refuses to continue unless each one
hashes to the pinned sha256, unpacks `reach/` into `dist/` after checking every city file against its manifest, and copies
the engine to `dist/ui/reach-engine.js`. It also prints the resulting site size and fails above 900 MB (GitHub Pages
allows 1 GB).

Versions are immutable: any change to the numbers is a new release (`reach-data-v2`, ...) and a new `reach/v2/` folder, so
old URLs keep working while pages move over.

## Updating the pin

```sh
python3 pipeline/fetch_reach.py --pin reach-data-v2 > data/reach-data.lock.json   # downloads, hashes, prints the lock
```

Commit the lock file; the next build installs exactly those bytes.

## Using it from a page

```js
import { loadCity } from './ui/reach-engine.js';   // see packages/reach-engine/README.md in Transit Reach
// loadCity fetches stations, lines, walk.bin and pop.bin of one city from a base URL such as '/reach/v1/' and verifies them
```

The engine API (`loadCity`, `parseCity`, `ReachCity.coverage`, `reachFrom`, `walkFrom`) is documented in Transit Reach's
`packages/reach-engine/README.md`. Run it in a Web Worker for large cities.
