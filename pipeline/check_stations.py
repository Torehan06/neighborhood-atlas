"""Check that every station in data/rail.json sits inside an official mahalle polygon.

The official ABB (Şeffaf Ankara) mahalle layer the atlas uses is the ground truth: a station
belongs to the ABB polygon that contains it. OpenStreetMap's admin boundaries
(data/osm/admin_boundaries.json.gz) are a second opinion. Where OSM puts a station in another
mahalle, usually because it stands on a border road that the two sources draw a few metres
apart, the station is listed with its distance to the official border, but that is not a failure.

Exit status 1 if a station is outside every official polygon, or if OSM puts it in a different
district (a gross error in the station position that no border drift explains).
"""
import gzip, json, sys
from shapely.geometry import shape, Point, LineString, Polygon
from shapely.ops import polygonize, unary_union
from shapely.strtree import STRtree
from pyproj import Transformer
from shapely.ops import transform
from common import *

to_m = Transformer.from_crs(4326, 32636, always_xy=True).transform   # UTM 36N, metres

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
seen, rows, bad, differ = set(), [], 0, 0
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
        why = ""
        if abb is None:
            ok, why = False, "outside every official polygon"
        elif o_dist is not None and clean(abb["district"]) != clean(o_dist):
            ok, why = False, f"OSM puts it in another district: {o_dist}"
        else:
            ok = True
            if o_mah is None:
                why = "note: no OSM mahalle boundary here"
            elif not (clean(abb["name"]) == clean(o_mah) or clean(abb["key"]) == clean(o_mah)):
                edge = transform(to_m, geoms[idx[0]]).boundary.distance(transform(to_m, p))
                why = f"note: OSM says {o_mah}; {edge:.0f} m from the official border"
                differ += 1
        bad += not ok
        rows.append((L["id"], name, la, lo, f"{abb['district']}/{abb['name']}" if abb else "-",
                     f"{o_dist}/{o_mah}" if o_mah else "-", "ok" if ok else "FAIL", why))

w = [max(len(str(r[i])) for r in rows) for i in range(8)]
print(f"{'line':4} {'station':{w[1]}} {'lat':>8} {'lon':>8}  {'official (ABB) mahalle':{w[4]}}  {'OSM admin boundary':{w[5]}}  result")
for r in rows:
    print(f"{r[0]:4} {r[1]:{w[1]}} {r[2]:8.5f} {r[3]:8.5f}  {r[4]:{w[4]}}  {r[5]:{w[5]}}  {r[6]} {r[7]}")
print(f"\n{len(rows)} stations: {len(rows) - bad} inside an official mahalle polygon, {bad} failed; "
      f"OSM puts {differ} of them in a different mahalle (noted above, not a failure)")
sys.exit(1 if bad else 0)
