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
COMIC_BOOKS = frozenset({"comic", "comics", "manga"})
SITE_MAX_SPAN = 0.02  # ~2 km cap so multi-campus/regional site relations are skipped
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


def classify(tags):
    """Map OSM tags to a directory category, refining common subtags."""
    kind = next((tags[k] for k, values in CATEGORIES.items() if tags.get(k) in values), None)
    if kind == "castle" and tags.get("castle_type") == "palace":
        return "palace"
    if kind == "books":
        parts = {v.strip().lower() for v in tags.get("books", "").split(";") if v.strip()}
        if parts and parts <= COMIC_BOOKS:
            return "comics"
    return kind


def extract_paths(slug, hobbies_only=False):
    """Return (paths, supplemented) for a city's local OSM PBF extract(s)."""
    source = {"astana": "almaty", "shymkent": "almaty"}.get(slug, slug)
    path = RAW / f"{source}-filtered.osm.pbf"
    if not path.exists():
        path = ROOT / "data/raw/world" / slug / "city.osm.pbf"
        if slug == "istanbul":
            path = ROOT / "data/raw/world/pbf/Istanbul-metro.osm.pbf"
    supplement = RAW / "shops" / f"{source}.osm.pbf"
    # Prefer a current extract covering every category over legacy partial caches.
    complete = RAW / "complete" / f"{slug}.osm.pbf"
    if not complete.exists():
        complete = RAW / "complete" / f"{source}.osm.pbf"
    paths = [complete if complete.exists() else path]
    supplemented = not complete.exists() and supplement.exists()
    if supplemented:
        paths = [supplement] if hobbies_only else [path, supplement]
    return paths, supplemented, supplement


def units(slug):
    if slug != "ankara":
        return load_units(slug)
    features = json.loads((SITE / "atlas.json").read_text())["mahalle"]["features"]
    return [dict(f["properties"], geometry=shapely.make_valid(shape(f["geometry"]))) for f in features]


def objects(slug, fields, hobbies_only=False):
    """Use a shop supplement for cities whose original extract omitted hobby shops."""
    paths, supplemented, supplement = extract_paths(slug, hobbies_only)
    for current in paths:
        stream = osmium.FileProcessor(current).with_locations().with_areas().with_filter(
            osmium.filter.KeyFilter(*fields))
        for obj in stream:
            if not (obj.is_node() or obj.is_area()):
                continue
            kind = classify(obj.tags)
            if not kind or (hobbies_only and kind not in HOBBY_SHOPS):
                continue
            if supplemented and (current == supplement) != (obj.tags.get("shop") in HOBBY_SHOPS):
                continue
            yield obj, kind


def site_relations(slug, hobbies_only=False):
    """Yield (point, tags, kind) for compact type=site relations (e.g. aquariums, palaces)."""
    paths, supplemented, supplement = extract_paths(slug, hobbies_only)
    for current in paths:
        candidates = []
        needed_nodes, needed_ways = set(), set()
        for obj in osmium.FileProcessor(current).with_filter(osmium.filter.KeyFilter("name")):
            if not obj.is_relation() or obj.tags.get("type") != "site":
                continue
            kind = classify(obj.tags)
            if not kind or (hobbies_only and kind not in HOBBY_SHOPS):
                continue
            if supplemented and (current == supplement) != (obj.tags.get("shop") in HOBBY_SHOPS):
                continue
            nodes = [m.ref for m in obj.members if m.type == "n"]
            ways = [m.ref for m in obj.members if m.type == "w"]
            if not nodes and not ways:
                continue
            needed_nodes.update(nodes)
            needed_ways.update(ways)
            candidates.append((dict(obj.tags), kind, nodes, ways))
        if not candidates:
            continue
        way_nodes = {}
        if needed_ways:
            for w in osmium.FileProcessor(current).with_filter(osmium.filter.EntityFilter(osmium.osm.WAY)):
                if w.id in needed_ways:
                    refs = [n.ref for n in w.nodes]
                    way_nodes[w.id] = refs
                    needed_nodes.update(refs)
        node_coords = {}
        if needed_nodes:
            for n in osmium.FileProcessor(current).with_filter(osmium.filter.EntityFilter(osmium.osm.NODE)):
                if n.id in needed_nodes and n.location.valid():
                    node_coords[n.id] = (n.location.lon, n.location.lat)
        for tags, kind, nodes, ways in candidates:
            pts = [node_coords[r] for r in nodes if r in node_coords]
            for wid in ways:
                pts.extend(node_coords[r] for r in way_nodes.get(wid, ()) if r in node_coords)
            if not pts:
                continue
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            if max(max(xs) - min(xs), max(ys) - min(ys)) > SITE_MAX_SPAN:
                continue
            yield shapely.Point(sum(xs) / len(xs), sum(ys) / len(ys)), tags, kind


def format_row(name, kind, pt, tags):
    row = [name, kind, round(pt.y, 6), round(pt.x, 6)]
    article = tags.get("wikipedia")
    item = tags.get("wikidata", "")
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
    return row, article, item


def listings(slug, hobbies_only=False):
    rows = units(slug)
    tree = shapely.STRtree([r["geometry"] for r in rows])
    out = defaultdict(dict)
    seen_name_kind = set()
    seen_qids = set()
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
        row, article, item = format_row(name, kind, pt, obj.tags)
        identity = (name.casefold(), kind, round(pt.y, 4), round(pt.x, 4))
        previous = out[key].get(identity)
        if not previous or (bool(article), len(row)) > (bool(previous[4:5] and previous[4]), len(previous)):
            out[key][identity] = row
        seen_name_kind.add((name.casefold(), kind))
        if re.fullmatch(r"Q[1-9][0-9]*", item):
            seen_qids.add(item)
    for pt, tags, kind in site_relations(slug, hobbies_only):
        name = tags["name"].strip()
        if not name or (name.casefold(), kind) in seen_name_kind:
            continue
        item = tags.get("wikidata", "")
        if re.fullmatch(r"Q[1-9][0-9]*", item) and item in seen_qids:
            continue
        hits = tree.query(pt, predicate="within")
        if len(hits) != 1:
            continue
        key = rows[hits[0]]["id"]
        row, article, _ = format_row(name, kind, pt, tags)
        identity = (name.casefold(), kind, round(pt.y, 4), round(pt.x, 4))
        if identity not in out[key]:
            out[key][identity] = row
            seen_name_kind.add((name.casefold(), kind))
            if re.fullmatch(r"Q[1-9][0-9]*", item):
                seen_qids.add(item)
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
