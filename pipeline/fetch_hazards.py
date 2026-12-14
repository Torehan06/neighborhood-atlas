"""Hazard snapshots from Ankara Büyükşehir's public GIS servers.

data/abb/faults.json.gz      active faults (MTA diri fay map, served by ABB planaski 'deprem/diriFay'), wider Ankara box
data/abb/flood_calls.csv.gz  fire-brigade flood callouts (su baskını), ABB baskentcbs 'hidroloji_analizi' layer 0:
                             year, district, mahalle as recorded, lat/lon when recorded
"""
import csv, gzip, json, sys, time
import requests
from common import ROOT

OUT = ROOT / "data" / "abb"; OUT.mkdir(parents=True, exist_ok=True)
FAULTS = "https://planaski.ankara.bel.tr/webgis/rest/services/deprem/diriFay/MapServer/0/query"
FLOOD = "https://baskentcbs.ankara.bel.tr/server/rest/services/hidroloji_analizi/Ankara_Hidroloji_Analizi/MapServer/0/query"

def get(url, params, tries=4):
    for i in range(tries):
        try:
            r = requests.get(url, params=params, headers={"User-Agent": "neighborhood-atlas data pipeline"}, timeout=120)
            r.raise_for_status(); return r.json()
        except Exception as e:
            if i == tries - 1: raise
            print("retry", e, file=sys.stderr); time.sleep(5 * (i + 1))

f = get(FAULTS, {"where": "1=1", "geometry": "31.5,39.0,34.0,40.8", "geometryType": "esriGeometryEnvelope", "inSR": 4326,
                 "spatialRel": "esriSpatialRelIntersects", "outFields": "objectid", "outSR": 4326, "f": "geojson"})
lines = sorted([[[round(c[0], 5), round(c[1], 5)] for c in ft["geometry"]["coordinates"]] for ft in f["features"]
                if ft.get("geometry") and ft["geometry"]["type"] == "LineString"])
with gzip.open(OUT / "faults.json.gz", "wt") as fh: json.dump(lines, fh, separators=(",", ":"))
print("fault segments:", len(lines))

rows, off = [], 0
while True:
    d = get(FLOOD, {"where": "1=1", "outFields": "yil,ilce_db,mahalle_db,enlem,boylam", "orderByFields": "objectid",
                    "resultOffset": off, "resultRecordCount": 2000, "returnGeometry": "true", "outSR": 4326, "f": "json"})
    fs = d.get("features", [])
    for ft in fs:
        a, g = ft["attributes"], ft.get("geometry") or {}
        try: lon, lat = float(g.get("x")), float(g.get("y"))
        except (TypeError, ValueError): lon = lat = None
        if lon is not None and not (31 < lon < 35 and 39 < lat < 41): lon = lat = None    # NaN or junk positions
        rows.append([(a.get("yil") or "").strip(), (a.get("ilce_db") or "").strip(), (a.get("mahalle_db") or "").strip(),
                     round(lat, 5) if lat else "", round(lon, 5) if lon else ""])
    off += len(fs)
    if not fs or not d.get("exceededTransferLimit"): break
rows.sort(key=lambda r: [str(x) for x in r])
with gzip.open(OUT / "flood_calls.csv.gz", "wt", newline="") as fh:
    w = csv.writer(fh); w.writerow(["year", "district", "mahalle", "lat", "lon"]); w.writerows(rows)
print("flood callouts:", len(rows))
