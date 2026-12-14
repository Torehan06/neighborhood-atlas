"""Per-mahalle building:levels stats from the committed OSM snapshot.

Inputs : data/build/base.json, data/osm/buildings.csv.gz
Output : data/build/osm_levels.json   {mahalle id: {n, tagged, p50, p90}}
         data/osm/coverage.md         per-district coverage table (pasted into README)
02_features.py swaps the hand-estimated floors for p50/p90 where tagged >= MIN_TAGGED.
"""
import csv, gzip
import numpy as np
from shapely import points, contains_xy
from shapely.geometry import shape
from shapely.strtree import STRtree
from common import *

MIN_TAGGED = 30
OSM = ROOT / "data" / "osm"

base = load_json(BUILD / "base.json")
geoms = [shape(r["geometry"]) for r in base]
tree = STRtree(geoms)

lat, lon, lv = [], [], []
with gzip.open(OSM / "buildings.csv.gz", "rt", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        lat.append(float(row["lat"])); lon.append(float(row["lon"]))
        try:
            v = float(row["levels"].split(";")[0].replace(",", ".")) if row["levels"] else np.nan
        except ValueError:
            v = np.nan
        lv.append(v if 0 < v < 100 else np.nan)   # drop 0 / garbage values
lat, lon, lv = np.array(lat), np.array(lon), np.array(lv)

owner = np.full(len(lat), -1)
pi, gi = tree.query(points(lon, lat), predicate="within")
owner[pi] = gi          # a point lies in at most one polygon (ABB layer is a partition)

out, dist = {}, {}
for i, r in enumerate(base):
    m = owner == i
    v = lv[m]; v = v[~np.isnan(v)]
    out[r["id"]] = {"n": int(m.sum()), "tagged": int(len(v)),
                    "p50": float(np.median(v)) if len(v) else None,
                    "p90": float(np.percentile(v, 90)) if len(v) else None}
    d = dist.setdefault(r["district"], {"mah": 0, "used": 0, "n": 0, "tagged": 0})
    d["mah"] += 1; d["n"] += out[r["id"]]["n"]; d["tagged"] += len(v)
    d["used"] += len(v) >= MIN_TAGGED
dump_json(out, BUILD / "osm_levels.json")

lines = ["| District | Mahalle | Using OSM floors | OSM buildings | With `building:levels` | Tagged share |",
         "|---|---:|---:|---:|---:|---:|"]
tot = {"mah": 0, "used": 0, "n": 0, "tagged": 0}
for dname in DISTRICTS:
    d = dist[dname]
    for k in tot: tot[k] += d[k]
    lines.append(f"| {dname} | {d['mah']} | {d['used']} | {d['n']:,} | {d['tagged']:,} | {100 * d['tagged'] / max(d['n'], 1):.0f}% |")
lines.append(f"| **Total** | **{tot['mah']}** | **{tot['used']}** | **{tot['n']:,}** | **{tot['tagged']:,}** | **{100 * tot['tagged'] / max(tot['n'], 1):.0f}%** |")
(OSM / "coverage.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))

# keep the README table in step with the data
readme = ROOT / "README.md"
txt = readme.read_text(encoding="utf-8")
a, b = "<!-- coverage:start -->", "<!-- coverage:end -->"
if a in txt and b in txt:
    head, rest = txt.split(a, 1); tail = rest.split(b, 1)[1]
    readme.write_text(f"{head}{a}\n" + "\n".join(lines) + f"\n{b}{tail}", encoding="utf-8")
