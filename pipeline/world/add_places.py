"""Merge reviewed places that OpenStreetMap lacks (data/places_added.json) into the place snapshots.

Each entry names its city, the place's name and directory kind, and a location taken from an OSM object
(normally the building of the published address), recorded in "location". The entry joins the unit that
contains its point, using the rule directory.py uses. The merge is idempotent, and directory.py applies the
same entries when it rebuilds a city, so they survive a regenerated snapshot. Optional "wiki" and
"wikidata" keys add those links. Drop an entry once OSM has
the place.

Usage: python3 add_places.py
"""
import gzip
import json

import shapely

from directory import CATEGORIES, units
from wcommon import ROOT

SNAP = ROOT / "data/snapshots"
ADDED = ROOT / "data/places_added.json"
KINDS = {k for values in CATEGORIES.values() for k in values}


def entries(slug=None):
    rows = json.loads(ADDED.read_text(encoding="utf-8"))
    for e in rows:
        if e["kind"] not in KINDS:
            raise ValueError(f"{e['name']}: unknown kind {e['kind']}")
        if not e.get("location"):
            raise ValueError(f"{e['name']}: no location source")
    return [e for e in rows if slug is None or e["city"] == slug]


def apply(slug, places, unit_rows=None):
    """Add this city's entries to {unit: [rows]} in place; return how many were new."""
    todo = entries(slug)
    if not todo:
        return 0
    unit_rows = unit_rows or units(slug)
    tree = shapely.STRtree([r["geometry"] for r in unit_rows])
    added = 0
    for e in todo:
        hits = tree.query(shapely.Point(e["lon"], e["lat"]), predicate="within")
        if len(hits) != 1:
            raise ValueError(f"{e['name']}: point is in {len(hits)} units of {slug}")
        row = [e["name"], e["kind"], round(e["lat"], 6), round(e["lon"], 6)]
        links = [e.get("wiki"), e.get("wikidata")] if e.get("wikidata") else [e["wiki"]] if e.get("wiki") else []
        rows = places.setdefault(unit_rows[hits[0]]["id"], [])
        if not any(r[:4] == row for r in rows):
            rows.append(row + links)
            rows.sort(key=lambda r: (r[0], r[1], r[2], r[3]))
            added += 1
    return added


def main():
    for slug in sorted({e["city"] for e in entries()}):
        path = SNAP / slug / "places.json.gz"
        places = json.loads(gzip.open(path).read())
        n = apply(slug, places)
        if n:
            text = json.dumps(places, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            path.write_bytes(gzip.compress(text.encode(), mtime=0))
        print(slug, n, "added", flush=True)


if __name__ == "__main__":
    main()
