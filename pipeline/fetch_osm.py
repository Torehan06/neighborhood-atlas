"""Optional upgrade: replace hand-entered rail and hand-estimated floors with OpenStreetMap.

Needs network access to an Overpass API. Writes:
  data/build/osm_rail.json    stations (name, lat, lon, railway/station tags) inside the 9 districts
  data/build/osm_levels.json  per-mahalle building:levels stats {id: {n, tagged, p50, p90}}
02_features.py uses osm_levels.json (when present) to replace estimated floors where at least
30 buildings in a mahalle carry building:levels.
"""
import json, sys, time, requests
import numpy as np
from shapely.geometry import shape, Point
from shapely.strtree import STRtree
from common import *

OVERPASS = sys.argv[1] if len(sys.argv) > 1 else "https://overpass-api.de/api/interpreter"
BBOX = "39.62,32.45,40.10,33.20"

def q(body):
    r = requests.post(OVERPASS, data={"data": f"[out:json][timeout:600];{body}"}, timeout=900)
    r.raise_for_status(); return r.json()["elements"]

st = q(f'(node["railway"="station"]({BBOX});node["public_transport"="station"]({BBOX});node["aerialway"="station"]({BBOX}););out;')
dump_json([{"name": e.get("tags", {}).get("name"), "lat": e["lat"], "lon": e["lon"], "tags": e.get("tags", {})} for e in st],
          BUILD / "osm_rail.json")
print("stations:", len(st))

base = load_json(BUILD / "base.json")
geoms = [shape(r["geometry"]) for r in base]; tree = STRtree(geoms)
stats = {r["id"]: {"n": 0, "lv": []} for r in base}
els = q(f'way["building"]({BBOX});out center tags;')
for e in els:
    c = e.get("center");
    if not c: continue
    p = Point(c["lon"], c["lat"])
    for i in tree.query(p):
        if geoms[i].contains(p):
            s = stats[base[i]["id"]]; s["n"] += 1
            lv = e.get("tags", {}).get("building:levels")
            try:
                if lv: s["lv"].append(float(str(lv).split(";")[0]))
            except ValueError: pass
            break
out = {k: {"n": v["n"], "tagged": len(v["lv"]),
           "p50": float(np.median(v["lv"])) if v["lv"] else None,
           "p90": float(np.percentile(v["lv"], 90)) if v["lv"] else None} for k, v in stats.items()}
dump_json(out, BUILD / "osm_levels.json")
print("buildings:", len(els), "with levels:", sum(v["tagged"] for v in out.values()))
