"""Snapshot the OpenStreetMap data the atlas uses into data/osm/ (committed, ODbL).

Run by hand, or monthly by .github/workflows/refresh-osm.yml. Normal builds never call
Overpass; they use the committed snapshot.

Writes:
  data/osm/rail_routes.json     route / route_master relations for Ankara rail + cable car, with member geometry
  data/osm/rail_stations.json   station nodes/ways (railway|public_transport|aerialway=station, + construction)
  data/osm/rail_construction.json  railway=construction ways (lines being built)
  data/osm/rail_aerialway.json  aerialway ways (cable car track; the Şentepe line has no route relation)
  data/osm/admin_boundaries.json.gz  OSM admin_level 6-10 boundaries (for the station check); from the
                                extract with --pbf, else from Overpass
  data/osm/buildings.csv.gz     one row per building way/relation: lat,lon,building:levels (centre point).
                                Whole-area building queries overload the public Overpass server (and its
                                usage policy asks you not to), so with --pbf this reads a Geofabrik extract
                                (same OSM data, as a file) instead; without --pbf it falls back to tiled
                                Overpass queries.
  data/osm/meta.json            Overpass endpoint, OSM base timestamp, query text

Usage: python3 fetch_osm.py [--only SECTION ...] [--endpoint URL ...] [--pbf ankara.osm.pbf]
Sections: routes stations construction aerialway admin buildings (default: all).
With several endpoints, a failed request moves on to the next one.
"""
import argparse, csv, gzip, io, json, pathlib, sys, time
import requests
from common import ROOT

OSM = ROOT / "data" / "osm"; OSM.mkdir(parents=True, exist_ok=True)
ap = argparse.ArgumentParser()
SECTIONS = ["routes", "stations", "construction", "aerialway", "admin", "buildings"]
ap.add_argument("--only", nargs="+", choices=SECTIONS, default=SECTIONS)
ap.add_argument("--pbf", help="OSM extract covering BBOX; buildings are read from it instead of Overpass")
ap.add_argument("--endpoint", action="append",
                default=None, help="Overpass interpreter URL (repeatable; default overpass-api.de)")
args = ap.parse_args()
ENDPOINTS = args.endpoint or ["https://overpass-api.de/api/interpreter"]
# south,west,north,east: covers all nine districts (polygon bounds 39.25–40.22 N, 32.23–33.17 E)
BBOX = (39.24, 32.23, 40.22, 33.18)
RAIL_BBOX = "39.70,32.45,40.10,33.10"   # where Ankara's urban rail actually runs
HDR = {"User-Agent": "neighborhood-atlas/1.0 (Ankara mahalle atlas pipeline)"}
meta_p = OSM / "meta.json"
meta = json.load(open(meta_p, encoding="utf-8")) if meta_p.exists() else {}
meta.setdefault("queries", {})
meta["endpoints"] = ENDPOINTS


class Failed(Exception):
    pass


def post(name, ql, fmt="json", tries=6, record=True):
    if record:
        meta["queries"][name] = ql
    for attempt in range(tries):
        url = ENDPOINTS[attempt % len(ENDPOINTS)]
        try:
            r = requests.post(url, data={"data": ql}, headers=HDR, timeout=400)
            if r.status_code in (429, 502, 503, 504):
                raise requests.HTTPError(f"{r.status_code} {r.reason}")
            r.raise_for_status()
            if fmt == "json":
                j = r.json()
                if j.get("remark"):
                    raise RuntimeError(f"Overpass remark: {j['remark']}")
                ts = j.get("osm3s", {}).get("timestamp_osm_base")
                meta.setdefault("osm_base_by_section", {})[name] = ts
                if name != "admin":   # osm_base dates the rail data that rail.json cites
                    meta["osm_base"] = ts
                return j
            if not r.text.startswith("@type"):
                raise RuntimeError(f"not Overpass CSV: {r.text[:60]!r}")
            return r.text
        except (requests.RequestException, RuntimeError, ValueError) as ex:
            wait = min(20 * (attempt + 1), 90)
            print(f"  {name} @ {url.split('/')[2]}: {ex}; retrying in {wait}s", file=sys.stderr, flush=True)
            time.sleep(wait)
    raise Failed(name)


def save(obj, name):
    json.dump(obj, open(OSM / name, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)


def fetch_routes():
    # 1. candidate route relations (tags only), then full geometry for the urban ones
    cands = post("route_candidates", f"""[out:json][timeout:300];
    (relation["type"="route"]["route"~"^(subway|light_rail|train|aerialway|monorail|tram)$"]({RAIL_BBOX});
     relation["type"="route_master"]["route_master"~"^(subway|light_rail|train|aerialway|monorail|tram)$"]({RAIL_BBOX}););
    out tags;""")["elements"]

    def urban(e):
        t = e.get("tags", {})
        kind = t.get("route") or t.get("route_master")
        if kind != "train":
            return True
        # keep Başkentray only, not intercity / high-speed trains that pass through
        txt = " ".join(t.get(k, "") for k in ("name", "network", "ref", "service", "operator")).lower()
        return "başkentray" in txt or "baskentray" in txt or t.get("service") == "commuter"

    keep = sorted(e["id"] for e in cands if urban(e))
    print("route relations:", len(cands), "candidates,", len(keep), "kept")
    routes = post("routes", f"[out:json][timeout:600];relation(id:{','.join(map(str, keep))});out body geom;")
    routes["candidates"] = [{"id": e["id"], "tags": e.get("tags", {})} for e in cands]
    save(routes, "rail_routes.json")


def fetch_stations():
    # 2. stations (incl. stations under construction), with centre for station areas
    st = post("stations", f"""[out:json][timeout:300];
    (nwr["railway"="station"]({RAIL_BBOX});
     nwr["public_transport"="station"]({RAIL_BBOX});
     nwr["aerialway"="station"]({RAIL_BBOX});
     nwr["construction:railway"="station"]({RAIL_BBOX});
     nwr["railway"="construction"]["construction"="station"]({RAIL_BBOX});
     relation["public_transport"="stop_area"]({RAIL_BBOX}););
    out center tags;""")
    save(st, "rail_stations.json")
    print("stations:", len(st["elements"]))


def fetch_construction():
    # 3. track under construction (M5 Dikimevi–Natoyolu and anything else being built)
    con = post("construction", f"""[out:json][timeout:300];
    (way["railway"="construction"]({RAIL_BBOX});
     way["construction:railway"]({RAIL_BBOX});
     way["railway"="proposed"]({RAIL_BBOX}););
    out tags geom;""")
    save(con, "rail_construction.json")
    print("construction ways:", len(con["elements"]))


def fetch_aerialway():
    aw = post("aerialway", f"""[out:json][timeout:300];
    (way[~"aerialway"~"^(cable_car|gondola|mixed_lift)$"]({RAIL_BBOX}););
    out tags geom;""")   # any key with "aerialway" in it: lifecycle-prefixed lines included
    save(aw, "rail_aerialway.json")
    print("aerialway ways:", len(aw["elements"]))


def fetch_admin():
    # 4. OSM's own admin boundaries around the rail network: an independent source for check_stations.py
    adm = post("admin", f"""[out:json][timeout:600];
    relation["boundary"="administrative"]["admin_level"~"^(6|7|8|9|10)$"]({RAIL_BBOX});
    out geom;""")   # not "out tags geom": for relations that drops the members, and with them the shapes
    with gzip.GzipFile(OSM / "admin_boundaries.json.gz", "wb", mtime=0) as f:
        f.write(json.dumps(adm, ensure_ascii=False, sort_keys=True).encode("utf-8"))
    print("admin relations:", len(adm["elements"]))


BQ = """[out:csv(::type,::id,::lat,::lon,"building:levels",::count;true;",")][timeout:180][maxsize:1073741824];
(way["building"]({s},{w},{n},{e});relation["building"]({s},{w},{n},{e}););
out center;out count;"""


def tile(s, w, n, e, out, depth=0):
    """Fetch one bbox; on failure or an incomplete answer, split it in four."""
    try:
        txt = post(f"buildings {s:.3f},{w:.3f}", BQ.format(s=s, w=w, n=n, e=e), fmt="csv",
                   tries=2 if depth < 3 else 5, record=False)
        rows = list(csv.reader(io.StringIO(txt)))[1:]
        cnt = [r for r in rows if r and r[0] == "count"]
        if not cnt:
            raise Failed("no count row: answer was cut off")
        rows = [r for r in rows if len(r) >= 5 and r[0] in ("way", "relation") and r[2]]
        exp = int(cnt[0][5]) if len(cnt[0]) > 5 and cnt[0][5].isdigit() else len(rows)
        if len(rows) != exp:
            raise Failed(f"got {len(rows)} rows, count says {exp}")
        for r in rows:
            out[(r[0][0], int(r[1]))] = (r[2], r[3], r[4])
        print(f"  tile {s:.3f},{w:.3f},{n:.3f},{e:.3f}: {len(rows)} buildings", flush=True)
        time.sleep(2)
    except Failed as ex:
        if depth >= 4:
            raise
        print(f"  tile {s:.3f},{w:.3f}: {ex}; splitting", file=sys.stderr, flush=True)
        ms, mw = (s + n) / 2, (w + e) / 2
        for q in ((s, w, ms, mw), (s, mw, ms, e), (ms, w, n, mw), (ms, mw, n, e)):
            tile(*q, out, depth + 1)


def write_buildings(out):
    buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n")
    w.writerow(["type", "id", "lat", "lon", "levels"])
    for (t, i), (la, lo, lv) in sorted(out.items()):
        w.writerow([t, i, f"{float(la):.5f}", f"{float(lo):.5f}", lv])
    with gzip.GzipFile(OSM / "buildings.csv.gz", "wb", mtime=0) as f:
        f.write(buf.getvalue().encode("utf-8"))
    print("buildings:", len(out), "with building:levels:", sum(1 for v in out.values() if v[2]))


def admin_from_pbf(path):
    """Admin boundaries (levels 6-10) as GeoJSON polygons, from an extract made with
    `osmium extract -s smart` so boundary relations crossing the bbox stay complete."""
    import osmium
    gj = osmium.geom.GeoJSONFactory()
    els = []
    fp = osmium.FileProcessor(path).with_areas().with_filter(osmium.filter.TagFilter(("boundary", "administrative")))
    for o in fp:
        if not isinstance(o, osmium.osm.Area) or o.from_way():
            continue
        lvl = o.tags.get("admin_level")
        if lvl not in ("6", "7", "8", "9", "10"):
            continue
        try:
            geom = json.loads(gj.create_multipolygon(o))
        except Exception as ex:   # broken boundary relation in OSM: skip it, say so
            print(f"  admin relation {o.orig_id()} ({o.tags.get('name')}): {ex}", file=sys.stderr)
            continue
        els.append({"type": "relation", "id": o.orig_id(), "tags": dict(o.tags), "geojson": geom})
    els.sort(key=lambda e: e["id"])
    with gzip.GzipFile(OSM / "admin_boundaries.json.gz", "wb", mtime=0) as f:
        f.write(json.dumps({"elements": els}, ensure_ascii=False, sort_keys=True).encode("utf-8"))
    meta["admin_source"] = f"extract {pathlib.Path(path).name} (osmium areas)"
    print("admin relations:", len(els))


def buildings_from_pbf(path):
    import osmium
    s0, w0, n0, e0 = BBOX
    out = {}
    fp = osmium.FileProcessor(path).with_areas().with_filter(osmium.filter.KeyFilter("building"))
    for o in fp:
        if not isinstance(o, osmium.osm.Area) or not o.tags.get("building") or o.tags.get("building") == "no":
            continue
        xs = ys = n = 0
        for ring in o.outer_rings():
            for nd in ring:
                if nd.location.valid():
                    xs += nd.lon; ys += nd.lat; n += 1
        if not n:
            continue
        la, lo = ys / n, xs / n
        if not (s0 <= la <= n0 and w0 <= lo <= e0):
            continue
        out[("w" if o.from_way() else "r", o.orig_id())] = (la, lo, o.tags.get("building:levels", ""))
    meta["buildings_source"] = f"Geofabrik extract {pathlib.Path(path).name} (osmium), clipped to {BBOX}"
    write_buildings(out)


def fetch_buildings(step=0.2):
    meta["queries"]["buildings"] = BQ + f"\n-- run per tile of {step} degrees over {BBOX}, split on failure"
    out = {}
    s0, w0, n0, e0 = BBOX
    la = s0
    while la < n0:
        lo = w0
        while lo < e0:
            tile(la, lo, min(la + step, n0), min(lo + step, e0), out)
            lo += step
        la += step
    meta["buildings_source"] = f"Overpass, tiles of {step} degrees"
    write_buildings(out)


failed = []
try:
    for sec in args.only:
        try:
            if sec == "buildings":
                buildings_from_pbf(args.pbf) if args.pbf else fetch_buildings()
            elif sec == "admin" and args.pbf:
                admin_from_pbf(args.pbf)
            else:
                globals()[f"fetch_{sec}"]()
        except Failed as ex:
            print(f"section {sec} failed: {ex}", file=sys.stderr)
            failed.append(sec)
finally:
    meta["fetched"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    save(meta, "meta.json")
if failed:
    sys.exit(f"failed sections: {failed}")
