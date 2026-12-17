"""Point data for the reach feature: food shops and parks of the Ankara atlas, as points a street-network reach can test.

  python3 reach_poi.py <out-dir>   ->  <out-dir>/reach-poi.json   (called by 03_build.py)

Same definitions as the atlas amenity counts (04_details.py): "grocery" is the atlas's grocery group (OSM shops: supermarket,
convenience, greengrocer, bakery, butcher, deli, grocery, dairy, pastry; Overture places of the same kinds, kept unless an
OSM shop lies within 25 m or an Overture one already kept does). "park" is an OSM public green area (park, garden,
playground, recreation ground, ...) of at least 1,000 m2, the same cut as the atlas's park distance; each park is up to 13
points (its representative point and 12 evenly spaced points on its outline) and counts as reached when any of them is.
Cities without committed point data have no such file, and the page hides those rows.
"""
import csv, gzip, json, sys
from pathlib import Path
import numpy as np
from shapely.geometry import shape, MultiPolygon
from shapely import STRtree
import shapely

ROOT = Path(__file__).resolve().parent.parent
MERGE_M, PARK_MIN_M2, RING_PTS = 25, 1000, 12
NOT_GROCERY = {"liquor_store", "tobacco_shop", "vitamin_and_supplement_store"}
GROCER_EATS = {"bakery", "delicatessen", "cheese_shop"}
OSM_G = {"supermarket", "convenience", "greengrocer", "bakery", "butcher", "deli", "grocery", "dairy", "pastry"}


def ov_grocery(r):
    return (r["basic"] == "food_and_beverage_store" and r["primary"] not in NOT_GROCERY) or r["basic"] == "convenience_store" or r["primary"] in GROCER_EATS


def main(out_dir):
    with gzip.open(ROOT / "data" / "osm" / "pois.csv.gz", "rt", encoding="utf-8") as f:
        osm = [(float(r["lon"]), float(r["lat"])) for r in csv.DictReader(f) if r["cat"].startswith("shop:") and r["cat"][5:] in OSM_G]
    with gzip.open(ROOT / "data" / "overture" / "places.csv.gz", "rt", encoding="utf-8") as f:
        ov = [(float(r["lon"]), float(r["lat"])) for r in csv.DictReader(f) if ov_grocery(r)]
    lat0 = np.mean([p[1] for p in osm]) if osm else 39.9
    kx, ky = 111320 * np.cos(np.radians(lat0)), 110540.0
    m = lambda p: (p[0] * kx, p[1] * ky)
    kept = list(osm)
    tree = STRtree(shapely.points([m(p) for p in osm])) if osm else None
    extra = []
    for p in ov:
        x, y = m(p)
        if tree is not None and len(tree.query(shapely.Point(x, y).buffer(MERGE_M))): continue
        if any((x - a) ** 2 + (y - b) ** 2 < MERGE_M ** 2 for a, b in (m(q) for q in extra)): continue
        extra.append(p)
    groc = sorted({(round(p[0], 5), round(p[1], 5)) for p in kept + extra})
    green = json.load(gzip.open(ROOT / "data" / "osm" / "green.json.gz", "rt", encoding="utf-8"))["features"]
    parks = []
    for ft in green:
        g = shapely.make_valid(shape(ft["geometry"]))
        gm = shapely.transform(g, lambda c: np.column_stack([c[:, 0] * kx, c[:, 1] * ky]))
        if gm.area < PARK_MIN_M2: continue
        polys = list(g.geoms) if isinstance(g, MultiPolygon) else [g] if g.geom_type == "Polygon" else [x for x in getattr(g, "geoms", []) if x.geom_type == "Polygon"]
        pts = []
        for pg in polys:
            pts.append(pg.representative_point())
            ring = pg.exterior
            if ring.length:
                pts += [ring.interpolate(i / RING_PTS, normalized=True) for i in range(RING_PTS)]
        if pts: parks.append(sorted({(round(p.x, 5), round(p.y, 5)) for p in pts}))
    parks.sort()
    out = {"v": 1, "grocery": [list(p) for p in groc], "park": [[list(p) for p in ps] for ps in parks],
           "src": {"grocery": "OpenStreetMap shops + Overture Maps places", "park": "OpenStreetMap public green areas of 1,000 m2 or more"}}
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    (Path(out_dir) / "reach-poi.json").write_text(json.dumps(out, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    print(f"reach-poi.json: {len(groc):,} food shops, {len(parks):,} parks")


if __name__ == "__main__":
    main(sys.argv[1])
