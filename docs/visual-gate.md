# Screenshot gate

Pull requests build the base commit and the PR head, then `pipeline/visual/shots.mjs` screenshots five cities (one rich-manifest city plus four world cities) at 1366x900 and 390x844 in seven states: Discover first load, a profile, an Advanced layer with legend, Explore, compare (Discover and Advanced) and the light theme. External hosts (tiles, analytics, fonts) are blocked, Leaflet is served from `node_modules`, animations are frozen and `Math.random` is seeded, so identical builds give identical pixels.

The `visual-diff` job writes a per-state table to the job summary, uploads base, head and diff images as the `visual-diff` artifact, and fails when a state changes by more than 0.02% of its pixels. For a deliberate visual change put the line `visual-change: intended` in the PR description and re-run the job.

Locally: `cd pipeline/visual && npm ci && node shots.mjs capture --site ../../dist --out out/a` (set `CHROME_PATH` if Chrome is not at `/usr/bin/google-chrome`), then `node shots.mjs diff --a out/a --b out/b --out out/d`.
