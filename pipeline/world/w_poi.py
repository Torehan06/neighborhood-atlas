"""Food-shop and park points for the reach feature, for one world city (the same definitions as pipeline/reach_poi.py for Ankara).

  python3 w_poi.py <slug>     (after w_osm.py)   ->  data/world/<slug>/reach-poi.json

"grocery": OpenStreetMap shops supermarket, convenience, greengrocer, bakery, butcher, deli, grocery, dairy, pastry.
"park": OpenStreetMap public green areas (park, garden, playground, recreation ground, dog park, village green, nature
reserve; not private or no-access) of at least 1,000 m2; each park is its representative point plus 12 evenly spaced points on
its outline, and counts as reached when any of them is. Only OpenStreetMap is used for the world cities (Ankara also merges
Overture Maps places), so the counts are as complete as OpenStreetMap is in that city; nothing is added or estimated.
"""
import csv, json, sys
import numpy as np, shapely
from shapely.geometry import MultiPolygon
from wcommon import city, data_dir, raw_dir, read_gz, ROOT

PARK_MIN_M2, RING_PTS = 1000, 12
OSM_G = {"supermarket", "convenience", "greengrocer", "bakery", "butcher", "deli", "grocery", "dairy", "pastry"}


def main(slug):
    osm = raw_dir(slug) / "osm"
    rows = csv.DictReader(read_gz(osm / "pois.csv.gz").splitlines())
    groc = sorted({(round(float(r["lon"]), 5), round(float(r["lat"]), 5)) for r in rows if r["cat"].startswith("shop:") and r["cat"][5:] in OSM_G})
    green = [shapely.from_wkb(h) for h in json.loads(read_gz(osm / "green.wkb.json.gz"))]
    lat0 = float(np.mean([p[1] for p in groc])) if groc else city(slug)["centre"][1]
    kx, ky = 111320 * np.cos(np.radians(lat0)), 110540.0
    parks = []
    for g in green:
        g = shapely.make_valid(g)
        gm = shapely.transform(g, lambda c: np.column_stack([c[:, 0] * kx, c[:, 1] * ky]))
        if gm.area < PARK_MIN_M2: continue
        polys = list(g.geoms) if isinstance(g, MultiPolygon) else [g] if g.geom_type == "Polygon" else [x for x in getattr(g, "geoms", []) if x.geom_type == "Polygon"]
        pts = []
        for pg in polys:
            pts.append(pg.representative_point())
            ring = pg.exterior
            if ring.length: pts += [ring.interpolate(i / RING_PTS, normalized=True) for i in range(RING_PTS)]
        if pts: parks.append(sorted({(round(p.x, 5), round(p.y, 5)) for p in pts}))
    parks.sort()
    out = {"v": 1, "grocery": [list(p) for p in groc], "park": [[list(p) for p in ps] for ps in parks],
           "src": {"grocery": "OpenStreetMap shops", "park": "OpenStreetMap public green areas of 1,000 m2 or more"}}
    (data_dir(slug) / "reach-poi.json").write_text(json.dumps(out, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    print(f"{slug}: {len(groc):,} food shops, {len(parks):,} parks")


if __name__ == "__main__":
    main(sys.argv[1])
