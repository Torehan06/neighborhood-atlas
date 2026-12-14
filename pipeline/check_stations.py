"""Check that every station in data/rail.json sits inside the mahalle it really belongs to.

"Really belongs to" is taken from a second, independent boundary source: OpenStreetMap's own
admin_level=8 mahalle boundaries (data/osm/admin_boundaries.json.gz). For each station we find
the ABB polygon that contains it (the polygon the atlas uses) and the OSM mahalle that contains
it, and require the two to name the same mahalle in the same district.

Exit status 1 if any station is outside every ABB polygon or lands in a different mahalle.
"""
import gzip, json, sys
from shapely.geometry import shape, Point, LineString, Polygon
from shapely.ops import polygonize, unary_union
from shapely.strtree import STRtree
from common import *

MAH_LEVEL = "8"
DIST_LEVEL = "6"


def osm_polygons(rel):
    """Assemble a (multi)polygon from a relation fetched with `out geom`."""
    outer, inner = [], []
    for m in rel.get("members", []):
        if m["type"] != "way" or "geometry" not in m:
            continue
        ls = LineString([(p["lon"], p["lat"]) for p in m["geometry"] if p])
        (inner if m.get("role") == "inner" else outer).append(ls)
    polys = list(polygonize(unary_union(outer)))
    if not polys:
        return None
    g = unary_union(polys)
    if inner:
        holes = unary_union(list(polygonize(unary_union(inner))))
        g = g.difference(holes)
    return g


def clean(name):
    return norm(name or "")


adm = json.load(gzip.open(ROOT / "data" / "osm" / "admin_boundaries.json.gz", "rt", encoding="utf-8"))
mah, dist = [], []
for e in adm["elements"]:
    t = e.get("tags", {})
    lvl = t.get("admin_level")
    if lvl not in (MAH_LEVEL, DIST_LEVEL):
        continue
    g = shape(e["geojson"]) if "geojson" in e else osm_polygons(e)
    if g is None or g.is_empty:
        continue
    (mah if lvl == MAH_LEVEL else dist).append((t.get("name", ""), g))
mah_tree = STRtree([g for _, g in mah]); dist_tree = STRtree([g for _, g in dist])

def osm_at(pt, items, tree):
    hits = [items[i][0] for i in tree.query(pt, predicate="within")]
    return hits[0] if len(hits) == 1 else (hits or [None])[0] if hits else None

base = load_json(BUILD / "base.json")
geoms = [shape(r["geometry"]) for r in base]
tree = STRtree(geoms)

rail = load_json(ROOT / "data" / "rail.json")
seen, rows, bad = set(), [], 0
for L in rail["lines"]:
    for name, la, lo in L["stations"]:
        key = (name, round(la, 4), round(lo, 4))
        if key in seen:
            continue
        seen.add(key)
        p = Point(lo, la)
        idx = [i for i in tree.query(p, predicate="within")]
        abb = base[idx[0]] if idx else None
        o_mah = osm_at(p, mah, mah_tree)
        o_dist = osm_at(p, dist, dist_tree)
        if abb is None:
            ok, why = False, "outside every ABB polygon"
        elif o_mah is None:
            ok, why = False, "no OSM mahalle boundary here"
        else:
            same_m = clean(abb["name"]) == clean(o_mah) or clean(abb["key"]) == clean(o_mah)
            same_d = o_dist is None or clean(abb["district"]) == clean(o_dist)
            ok = same_m and same_d
            why = "" if ok else f"OSM says {o_mah} ({o_dist})"
        bad += not ok
        rows.append((L["id"], name, la, lo, f"{abb['district']}/{abb['name']}" if abb else "-",
                     f"{o_dist}/{o_mah}" if o_mah else "-", "ok" if ok else "FAIL", why))

w = [max(len(str(r[i])) for r in rows) for i in range(8)]
print(f"{'line':4} {'station':{w[1]}} {'lat':>8} {'lon':>8}  {'ABB polygon (atlas)':{w[4]}}  {'OSM admin boundary':{w[5]}}  result")
for r in rows:
    print(f"{r[0]:4} {r[1]:{w[1]}} {r[2]:8.5f} {r[3]:8.5f}  {r[4]:{w[4]}}  {r[5]:{w[5]}}  {r[6]} {r[7]}")
print(f"\n{len(rows)} stations, {len(rows) - bad} inside the right mahalle, {bad} not")
sys.exit(1 if bad else 0)
