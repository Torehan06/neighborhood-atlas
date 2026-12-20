"""Build per-unit named places from local OSM PBF extracts. Run with city slugs."""
import gzip
import json
import os
import re
import sys
from pathlib import Path
from collections import defaultdict

import osmium
import shapely
from shapely.geometry import shape

from wcommon import ROOT, load_units

RAW = ROOT / "data/raw/directory"
_out = os.environ.get("ATLAS_OUT_DIR")
SITE = (Path(_out) if Path(_out).is_absolute() else ROOT / _out) if _out else ROOT / "dist"  # built atlas.json
SNAP = ROOT / "data/snapshots"
HOBBY_SHOPS = frozenset("""
    video_games games hobby model toys comics anime collector trading_cards
    craft art_supplies fabric wool yarn music musical_instrument sheet_music
""".split())
# Reviewed Wikipedia sitelinks on the location's Wikidata item, never brand:wikidata.
SHOP_ARTICLES = {
    "Q6843074": "en:Midtown Comics",
    "Q125055635": "ja:Nintendo TOKYO",
    "Q125055846": "ja:Nintendo OSAKA",
}
CATEGORIES = {
    "amenity": "restaurant cafe bar pub fast_food library cinema theatre arts_centre school university pharmacy clinic hospital marketplace community_centre ice_cream food_court biergarten music_venue nightclub events_venue planetarium college language_school music_school kindergarten social_centre place_of_worship townhall post_office".split(),
    "historic": "castle fort ruins archaeological_site monument memorial palace city_gate".split(),
    "tourism": "museum gallery attraction zoo aquarium theme_park artwork viewpoint hotel hostel".split(),
    "leisure": "park sports_centre garden nature_reserve playground stadium fitness_centre water_park swimming_pool ice_rink bowling_alley".split(),
    "shop": "books supermarket bakery pastry confectionery coffee tea deli greengrocer seafood cheese chocolate mall department_store convenience".split() + sorted(HOBBY_SHOPS),
}


def units(slug):
    if slug != "ankara":
        return load_units(slug)
    features = json.loads((SITE / "atlas.json").read_text())["mahalle"]["features"]
    return [dict(f["properties"], geometry=shapely.make_valid(shape(f["geometry"]))) for f in features]


def objects(slug, fields, hobbies_only=False):
    """Use a shop supplement for cities whose original extract omitted hobby shops."""
    source = {"astana": "almaty", "shymkent": "almaty"}.get(slug, slug)
    path = RAW / f"{source}-filtered.osm.pbf"
    if not path.exists():
        path = ROOT / "data/raw/world" / slug / "city.osm.pbf"
        if slug == "istanbul":
            path = ROOT / "data/raw/world/pbf/Istanbul-metro.osm.pbf"
    supplement = RAW / "shops" / f"{source}.osm.pbf"
    # Prefer a current extract covering every category over legacy partial caches.
    complete = RAW / "complete" / f"{source}.osm.pbf"
    paths = [complete if complete.exists() else path]
    supplemented = not complete.exists() and supplement.exists()
    if supplemented:
        paths = [supplement] if hobbies_only else [path, supplement]
    for current in paths:
        stream = osmium.FileProcessor(current).with_locations().with_areas().with_filter(
            osmium.filter.KeyFilter(*fields))
        for obj in stream:
            if not (obj.is_node() or obj.is_area()):
                continue
            kind = next((obj.tags[k] for k, values in CATEGORIES.items() if obj.tags.get(k) in values), None)
            if not kind or (hobbies_only and kind not in HOBBY_SHOPS):
                continue
            if supplemented and (current == supplement) != (kind in HOBBY_SHOPS):
                continue
            yield obj, kind


def listings(slug, hobbies_only=False):
    rows = units(slug)
    tree = shapely.STRtree([r["geometry"] for r in rows])
    out = defaultdict(dict)
    factory = osmium.geom.WKBFactory()
    for obj, kind in objects(slug, ("name",), hobbies_only):
        if obj.is_node():
            pt = shapely.Point(obj.lon, obj.lat)
        else:
            try:
                pt = shapely.from_wkb(factory.create_multipolygon(obj)).representative_point()
            except (RuntimeError, shapely.errors.GEOSException):
                continue
        hits = tree.query(pt, predicate="within")
        if len(hits) != 1:
            continue
        key = rows[hits[0]]["id"]
        name = obj.tags["name"].strip()
        if not name:
            continue
        row = [name, kind, round(pt.y, 6), round(pt.x, 6)]
        article = obj.tags.get("wikipedia")
        item = obj.tags.get("wikidata", "")
        if not re.fullmatch(r"[a-z-]+:.+", article or ""):
            article = None
        if not article and kind in HOBBY_SHOPS:
            article = SHOP_ARTICLES.get(item)
        if article:
            row.append(article)
        if re.fullmatch(r"Q[1-9][0-9]*", item):
            if not article:
                row.append(None)
            row.append(item)
        identity = (name.casefold(), kind, round(pt.y, 4), round(pt.x, 4))
        previous = out[key].get(identity)
        if not previous or (bool(article), len(row)) > (bool(previous[4:5] and previous[4]), len(previous)):
            out[key][identity] = row
    return {k: sorted(v.values()) for k, v in out.items()}, len(rows)


def build(slug):
    from add_places import apply
    data, total = listings(slug)
    if not data:
        raise ValueError(f"No matches in {slug}")
    apply(slug, data)  # reviewed places OSM lacks (data/places_added.json)
    text = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    (SNAP / slug / "places.json.gz").write_bytes(gzip.compress(text.encode(), mtime=0))
    print(slug, len(data), total, sum(map(len, data.values())), flush=True)


if __name__ == "__main__":
    for slug in sys.argv[1:]:
        build(slug)
