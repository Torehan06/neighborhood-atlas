"""Shared inputs of the two walking measures (w_junctions.py, w_reach.py): the same rules for every city, Ankara included.

Raw files, not committed, one folder per city, data/raw/world/<slug>/:
  city.osm.pbf          the OpenStreetMap planet cut to the city's bounds plus 0.03 degrees (osmium extract -b ... -s simple)
  places-walk.parquet   Overture Maps places in the same box
docs/walking.md says where both come from. Results: data/walk/<slug>.json, {"sources": {...}, "units": {id: {...}}}."""
import json
from pathlib import Path
import numpy as np, shapely
from shapely.geometry import shape
from wcommon import city, load_units, projector, raw_dir, ROOT, CITIES

ALL = sorted([*CITIES, "ankara"])


def setup(slug):
    """City settings, units (id, pop, res, lon/lat geometry), projection to metres, and the units in metres."""
    if slug == "ankara":
        c = {"slug": "ankara", "epsg": 32636}
        base = json.load(open(ROOT / "data" / "build" / "base.json", encoding="utf-8"))       # 01_base.py
        U = [{"id": r["id"], "name": r["name"], "pop": r["pop2023"] or 0, "geometry": shapely.make_valid(shape(r["geometry"]))} for r in base]
    else:
        c = city(slug); U = load_units(slug)
    xy = projector(c)
    return c, U, xy, [shapely.make_valid(shapely.transform(u["geometry"], lambda p: xy(p[:, 0], p[:, 1]))) for u in U]


def pbf(slug): return raw_dir(slug) / "city.osm.pbf"


def owner(P, polys):
    """Index of the polygon that holds each point, -1 outside all of them. A point on a shared border goes to one side only."""
    o = np.full(len(P), -1)
    if len(P):
        pi, gi = shapely.STRtree(polys).query(shapely.points(P), predicate="intersects"); o[pi[::-1]] = gi[::-1]
    return o


def save(slug, key_sources, values):
    """Merge one measure into data/walk/<slug>.json, leaving the other measure as it is."""
    d = ROOT / "data" / "walk"; d.mkdir(parents=True, exist_ok=True); f = d / f"{slug}.json"
    doc = json.load(open(f, encoding="utf-8")) if f.exists() else {"sources": {}, "units": {}}
    doc["sources"].update(key_sources)
    for i, v in values.items(): doc["units"].setdefault(i, {}).update(v)
    f.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
