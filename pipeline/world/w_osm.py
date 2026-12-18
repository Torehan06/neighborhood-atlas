"""OSM layers for one city, read from a Geofabrik extract (data/raw/world/pbf/), into data/raw/world/<slug>/osm/
(not committed: w_measure.py turns them into the committed per-unit numbers).

  python3 w_osm.py <slug>

Same definitions as the Ankara pipeline (fetch_osm.py): points of interest, public green, street intersections,
main roads, plus rail/subway/tram stations, bus stops, buildings and named places (for English names in Tokyo).
"""
import csv, gzip, io, json, re, subprocess, sys
from pathlib import Path
import numpy as np, osmium, shapely
from shapely.geometry import shape
from wcommon import city, raw_dir, load_units, ROOT, write_gz

POI_KEYS = ("amenity", "shop", "leisure", "tourism", "healthcare")
GREEN = {("leisure", "park"), ("leisure", "garden"), ("leisure", "playground"), ("leisure", "recreation_ground"),
         ("leisure", "dog_park"), ("landuse", "recreation_ground"), ("landuse", "village_green"), ("leisure", "nature_reserve")}
STREETS = {"trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "pedestrian"}
MAJOR = ("motorway", "trunk", "primary")
RAIL_KINDS = {"subway", "light_rail", "train", "monorail", "tram"}


def centroid(o):
    xs = ys = n = 0
    for ring in o.outer_rings():
        for nd in ring:
            if nd.location.valid(): xs += nd.lon; ys += nd.lat; n += 1
    return (ys / n, xs / n) if n else None


def ring_area(ring):
    pts = [(nd.lon, nd.lat) for nd in ring if nd.location.valid()]
    if len(pts) < 3: return 0.0
    k = np.cos(np.radians(pts[0][1])) * 111320.0; a = 0.0
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]): a += (x1 * k) * (y2 * 110540.0) - (x2 * k) * (y1 * 110540.0)
    return abs(a) / 2


def station_kind(t):
    if t.get("railway") == "tram_stop": return "tram"
    if t.get("railway") not in ("station", "halt") and t.get("public_transport") != "station": return None
    if t.get("disused") or t.get("abandoned") or t.get("construction") or t.get("railway") in ("disused", "proposed"): return None
    st = t.get("station")
    if st in ("subway", "light_rail", "monorail", "tram"): return st
    if st in ("funicular", "miniature"): return None
    if t.get("railway") in ("station", "halt"): return "train" if t.get("subway") != "yes" else "subway"
    if any(t.get(k) == "yes" for k in ("subway", "train", "light_rail", "monorail", "tram")):
        return next(k for k in ("subway", "train", "light_rail", "monorail", "tram") if t.get(k) == "yes")
    return None


YEAR = re.compile(r"(?<!\d)(1[0-9]{3}|20[0-2][0-9])(?!\d)")


def build_year(t):
    """Year a building was built, from its start_date (or building:year) tag: the first four-digit year, nan when untagged or a
    century or other range that names no year (e.g. C19)."""
    for k in ("start_date", "building:year", "year_of_construction"):
        v = t.get(k)
        if v:
            m = YEAR.search(v)
            if m and not v.upper().startswith("C"): return float(m.group(1))
    return np.nan


def main(slug):
    c = city(slug); U = load_units(slug)
    area = shapely.union_all([u["geometry"] for u in U]); w, s, e, n = area.bounds; pad = 0.015
    out = raw_dir(slug) / "osm"; out.mkdir(exist_ok=True)
    small = raw_dir(slug) / "city.osm.pbf"
    if not small.exists():
        big = ROOT / "data" / "raw" / "world" / "pbf" / (c.get("pbf_file") or Path(c["pbf"]).name); big.parent.mkdir(parents=True, exist_ok=True)
        if not big.exists():
            subprocess.run(["curl", "-fsSL", "--retry", "5", "--retry-all-errors", "-A", "neighborhood-atlas data pipeline", "-o", str(big) + ".part", c["pbf"]], check=True)
            Path(str(big) + ".part").rename(big)
        hb = subprocess.run(["osmium", "fileinfo", "-g", "header.boxes", str(big)], capture_output=True, text=True).stdout.strip()
        if hb:
            x0, y0, x1, y1 = (float(v) for v in hb.strip("()").replace(")", "").replace("(", "").split(",")[:4])
            if x0 > w or y0 > s or x1 < e or y1 < n:
                sys.exit(f"{slug}: extract {Path(big).name} covers {hb}, not the whole city ({w:.3f},{s:.3f},{e:.3f},{n:.3f})")
        subprocess.run(["osmium", "extract", "--overwrite", "-s", "smart", "-b", f"{w - pad},{s - pad},{e + pad},{n + pad}",
                        str(big), "-o", str(small)], check=True)
        if not c.get("keep_pbf"): big.unlink()          # regional extracts are large; the clipped copy is enough
    inside = lambda la, lo: s - pad <= la <= n + pad and w - pad <= lo <= e + pad
    gj = osmium.geom.GeoJSONFactory()
    pois, green, stations, bus, places = {}, [], [], [], []
    B_lat, B_lon, B_area, B_lv, B_kind, B_yr = [], [], [], [], [], []
    keys = osmium.filter.KeyFilter(*POI_KEYS, "landuse", "building", "railway", "public_transport", "highway", "place", "station")
    for o in osmium.FileProcessor(str(small)).with_areas().with_filter(keys):
        t = o.tags
        if isinstance(o, osmium.osm.Node):
            if not o.location.valid(): continue
            la, lo, oid = o.location.lat, o.location.lon, f"n{o.id}"
        elif isinstance(o, osmium.osm.Area):
            p = centroid(o)
            if p is None: continue
            la, lo = p; oid = f"{'w' if o.from_way() else 'r'}{o.orig_id()}"
        else:
            continue
        if not inside(la, lo): continue
        if isinstance(o, osmium.osm.Area) and t.get("building") and t.get("building") != "no":
            a = 0.0
            for ring in o.outer_rings():
                a += ring_area(ring)
                for inner in o.inner_rings(ring): a -= ring_area(inner)
            try: lv = float(t.get("building:levels", "").split(";")[0])
            except ValueError: lv = np.nan
            B_lat.append(la); B_lon.append(lo); B_area.append(max(a, 0)); B_lv.append(lv if 0 < lv < 200 else np.nan)
            B_kind.append(t.get("building"))
            B_yr.append(build_year(t))
        for k in POI_KEYS:
            v = t.get(k)
            if v and v not in ("no", "yes", "vacant"):
                pois[oid] = (la, lo, f"{k}:{v}"); break
        sk = station_kind(t)
        if sk: stations.append((la, lo, t.get("name:en") or t.get("name") or "", sk, oid))
        if isinstance(o, osmium.osm.Node):
            if t.get("highway") == "bus_stop" or (t.get("public_transport") == "platform" and t.get("bus") == "yes"):
                bus.append((la, lo))
            if t.get("place") in ("suburb", "quarter", "neighbourhood", "city_block") and t.get("name"):
                places.append({"lat": round(la, 5), "lon": round(lo, 5), "place": t.get("place"), "name": t.get("name"),
                               "en": t.get("name:en") or t.get("name:ja-Latn") or t.get("name:ja_rm") or ""})
        if isinstance(o, osmium.osm.Area) and t.get("access") not in ("private", "no") and \
                any((k, t.get(k)) in GREEN for k in ("leisure", "landuse")):
            try: g = shape(json.loads(gj.create_multipolygon(o))).simplify(0.00003, preserve_topology=True)
            except Exception: continue
            if not g.is_empty: green.append((oid, g))
    deg, loc, roads = {}, {}, []
    for wy in osmium.FileProcessor(str(small), osmium.osm.NODE | osmium.osm.WAY).with_locations().with_filter(osmium.filter.KeyFilter("highway")):
        if not wy.is_way(): continue
        hw = wy.tags.get("highway")
        if hw in MAJOR:
            pts = [[round(nd.lon, 5), round(nd.lat, 5)] for nd in wy.nodes if nd.location.valid()]
            if len(pts) >= 2: roads.append(pts)
        if hw not in STREETS or wy.tags.get("area") == "yes": continue
        nds = list(wy.nodes)
        for i, nd in enumerate(nds):
            deg[nd.ref] = deg.get(nd.ref, 0) + (1 if i in (0, len(nds) - 1) else 2)
            if deg[nd.ref] >= 3 and nd.ref not in loc and nd.location.valid(): loc[nd.ref] = (nd.lat, nd.lon)
    inter = np.array(sorted((la, lo) for nid, (la, lo) in loc.items() if inside(la, lo)))
    buf = io.StringIO(); wr = csv.writer(buf, lineterminator="\n"); wr.writerow(["lat", "lon", "cat"])
    wr.writerows((f"{la:.5f}", f"{lo:.5f}", cat) for _, (la, lo, cat) in sorted(pois.items()))
    write_gz(out / "pois.csv.gz", buf.getvalue())
    np.savez_compressed(out / "buildings.npz", lat=np.array(B_lat), lon=np.array(B_lon), area=np.array(B_area),
                        lv=np.array(B_lv), kind=np.array(B_kind), yr=np.array(B_yr))
    np.savez_compressed(out / "points.npz", inter=inter, bus=np.array(bus))
    green.sort(key=lambda x: x[0])
    write_gz(out / "green.wkb.json.gz", json.dumps([shapely.to_wkb(g, hex=True) for _, g in green]))
    write_gz(out / "roads.json.gz", json.dumps(roads))
    json.dump({"stations": sorted(stations), "places": places}, open(out / "named.json", "w", encoding="utf-8"), ensure_ascii=False)
    print(f"{slug}: {len(B_lat):,} buildings, {len(pois):,} POIs, {len(green):,} green areas, {len(inter):,} intersections, "
          f"{len(stations):,} station points, {len(bus):,} bus stops, {len(roads):,} main-road ways, {len(places):,} places")


if __name__ == "__main__":
    main(sys.argv[1])
