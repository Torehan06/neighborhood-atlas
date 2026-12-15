"""Build per-unit named places from local OSM PBF extracts. Run with city slugs."""
import json
import sys
import re
from collections import defaultdict

import osmium
import shapely
from shapely.geometry import shape

from wcommon import ROOT, load_units

RAW = ROOT / "data/raw/directory"
SITE = ROOT / "site"
CATEGORIES = {
    "amenity": "restaurant cafe bar pub fast_food library cinema theatre arts_centre school university pharmacy clinic hospital marketplace community_centre ice_cream food_court biergarten music_venue nightclub events_venue planetarium college language_school music_school kindergarten social_centre place_of_worship townhall post_office".split(),
    "historic": "castle fort ruins archaeological_site monument memorial palace city_gate".split(),
    "tourism": "museum gallery attraction zoo aquarium theme_park artwork viewpoint hotel hostel".split(),
    "leisure": "park sports_centre garden nature_reserve playground stadium fitness_centre water_park swimming_pool ice_rink bowling_alley".split(),
    "shop": "books supermarket bakery pastry confectionery coffee tea deli greengrocer seafood cheese chocolate mall department_store convenience".split(),
}


def units(slug):
    if slug != "ankara":
        return load_units(slug)
    features = json.loads((SITE / "atlas.json").read_text())["mahalle"]["features"]
    return [dict(f["properties"], geometry=shapely.make_valid(shape(f["geometry"]))) for f in features]


def build(slug):
    source = {"astana": "almaty", "shymkent": "almaty"}.get(slug, slug)
    path = RAW / f"{source}-filtered.osm.pbf"
    if not path.exists():
        path = ROOT / "data/raw/world" / slug / "city.osm.pbf"
        if slug == "istanbul":
            path = ROOT / "data/raw/world/pbf/Istanbul-metro.osm.pbf"
    rows = units(slug)
    tree = shapely.STRtree([r["geometry"] for r in rows])
    out = defaultdict(dict)
    factory = osmium.geom.WKBFactory()
    stream = osmium.FileProcessor(path).with_locations().with_areas().with_filter(osmium.filter.KeyFilter("name"))
    for obj in stream:
        if not (obj.is_node() or obj.is_area()):
            continue
        kind = next((obj.tags[k] for k, values in CATEGORIES.items() if obj.tags.get(k) in values), None)
        if not kind:
            continue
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
    if not out:
        raise ValueError(f"No matches in {path}")
    data = {k: sorted(v.values()) for k, v in out.items()}
    (SITE / slug / "places.json").write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
    print(slug, len(data), len(rows), sum(map(len, data.values())), flush=True)


if __name__ == "__main__":
    for slug in sys.argv[1:]:
        build(slug)
