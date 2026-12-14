"""Snapshot the OpenStreetMap data the atlas uses into data/osm/ (committed, ODbL).

Run by hand, or monthly by .github/workflows/refresh-osm.yml. Normal builds never call
Overpass; they use the committed snapshot.

Writes:
  data/osm/rail_routes.json     route / route_master relations for Ankara rail + cable car, with member geometry
  data/osm/rail_stations.json   station nodes/ways (railway|public_transport|aerialway=station, + construction)
  data/osm/rail_construction.json  railway=construction ways (lines being built)
  data/osm/admin_boundaries.json.gz  OSM admin_level 6-10 boundaries near the rail network (for the station check)
  data/osm/buildings.csv.gz     one row per building way/relation: lat,lon,building:levels (centre point)
  data/osm/meta.json            Overpass endpoint, OSM base timestamp, query text

Usage: python3 fetch_osm.py [overpass-endpoint]
"""
import csv, gzip, io, json, sys, time
import requests
from common import ROOT

OSM = ROOT / "data" / "osm"; OSM.mkdir(parents=True, exist_ok=True)
OVERPASS = sys.argv[1] if len(sys.argv) > 1 else "https://overpass-api.de/api/interpreter"
# south,west,north,east: covers all nine districts (polygon bounds 39.25–40.22 N, 32.23–33.17 E)
BBOX = "39.24,32.23,40.22,33.18"
RAIL_BBOX = "39.70,32.45,40.10,33.10"   # where Ankara's urban rail actually runs
HDR = {"User-Agent": "neighborhood-atlas/1.0 (Ankara mahalle atlas pipeline)"}
meta = {"endpoint": OVERPASS, "queries": {}}


def post(name, ql, fmt="json"):
    meta["queries"][name] = ql
    for attempt in range(5):
        try:
            r = requests.post(OVERPASS, data={"data": ql}, headers=HDR, timeout=900)
            if r.status_code in (429, 504):
                raise requests.HTTPError(f"{r.status_code} {r.reason}")
            r.raise_for_status()
            if fmt == "json":
                j = r.json()
                if j.get("remark"):
                    raise RuntimeError(f"Overpass remark: {j['remark']}")
                meta["osm_base"] = j.get("osm3s", {}).get("timestamp_osm_base")
                return j
            return r.text
        except (requests.RequestException, RuntimeError) as ex:
            wait = 30 * (attempt + 1)
            print(f"  {name}: {ex}; retrying in {wait}s", file=sys.stderr)
            time.sleep(wait)
    sys.exit(f"Overpass failed for {name}")


def save(obj, name):
    json.dump(obj, open(OSM / name, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)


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

# 3. track under construction (M5 Dikimevi–Natoyolu and anything else being built)
con = post("construction", f"""[out:json][timeout:300];
(way["railway"="construction"]({RAIL_BBOX});
 way["construction:railway"]({RAIL_BBOX});
 way["railway"="proposed"]({RAIL_BBOX}););
out tags geom;""")
save(con, "rail_construction.json")
print("construction ways:", len(con["elements"]))

# 4. OSM's own admin boundaries around the rail network: an independent source for check_stations.py
adm = post("admin", f"""[out:json][timeout:600];
relation["boundary"="administrative"]["admin_level"~"^(6|7|8|9|10)$"]({RAIL_BBOX});
out tags geom;""")
with gzip.GzipFile(OSM / "admin_boundaries.json.gz", "wb", mtime=0) as f:
    f.write(json.dumps(adm, ensure_ascii=False, sort_keys=True).encode("utf-8"))
print("admin relations:", len(adm["elements"]))

# 5. buildings: centre point + building:levels, as compact gzipped CSV
txt = post("buildings", f"""[out:csv(::type,::id,::lat,::lon,"building:levels";true;",")][timeout:900][maxsize:2000000000];
(way["building"]({BBOX});relation["building"]({BBOX}););
out center;""", fmt="csv")
rows = list(csv.reader(io.StringIO(txt)))
hdr, rows = rows[0], [r for r in rows[1:] if len(r) == 5 and r[2]]
buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n")
w.writerow(["type", "id", "lat", "lon", "levels"])
for t, i, la, lo, lv in sorted(rows, key=lambda r: (r[0], int(r[1]))):
    w.writerow([t[0], i, f"{float(la):.5f}", f"{float(lo):.5f}", lv])
with gzip.GzipFile(OSM / "buildings.csv.gz", "wb", mtime=0) as f:
    f.write(buf.getvalue().encode("utf-8"))
print("buildings:", len(rows), "with building:levels:", sum(1 for r in rows if r[4]))

meta["fetched"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
save(meta, "meta.json")
