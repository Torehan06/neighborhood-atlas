"""Snapshot two official Ankara Büyükşehir Belediyesi (ABB) GIS layers into data/abb/.

  ego_stops.csv.gz   every EGO bus stop (baskentcbs kentrehberi/ego_kent_Rehberi, layer 8 "OTOBÜS DURAKLARI")
  bina_donemi.csv    buildings per mahalle by the earthquake code they were built under
                     (planaski deprem/ilceMahalleRapor, layer 2 "MAHALLE")

Builds read the committed snapshot and never call ABB. Run this by hand (or from refresh-osm.yml) to refresh it.
The mahalle rows carry a point inside the matching ABB MAKS polygon from data/raw, so 04_details.py can join them
spatially exactly as it does OSM data.
"""
import csv, gzip, io, json, sys, time
from pathlib import Path

import requests
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "abb"
STOPS = "https://baskentcbs.ankara.bel.tr/server/rest/services/kentrehberi/ego_kent_Rehberi/MapServer/8/query"
BINA = "https://planaski.ankara.bel.tr/webgis/rest/services/deprem/ilceMahalleRapor/MapServer/2/query"
BINA_FIELDS = ["toplambina", "y98Oncesi", "y98eGore", "y2007Oncesi", "y2007yeGore", "y2018eGore"]
UA = {"User-Agent": "neighborhood-atlas data pipeline"}


def query_all(url, fields, geometry):
    rows, off = [], 0
    while True:
        for attempt in range(4):
            try:
                r = requests.get(url, params={"where": "1=1", "outFields": ",".join(fields), "returnGeometry": str(geometry).lower(),
                                              "outSR": 4326, "orderByFields": "objectid" if geometry else "KIMLIKNO",
                                              "resultOffset": off, "resultRecordCount": 1000, "f": "json"}, headers=UA, timeout=90)
                r.raise_for_status()
                d = r.json()
                if "error" in d: raise RuntimeError(d["error"])
                break
            except Exception as e:
                if attempt == 3: raise
                print("  retry:", e, file=sys.stderr); time.sleep(5 * (attempt + 1))
        rows += d["features"]; off += len(d["features"])
        if not d.get("exceededTransferLimit") or not d["features"]:
            return rows


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    stops = query_all(STOPS, ["objectid", "durak_no", "durak_adi"], True)
    seen, out = set(), []
    for f in stops:
        a, g = f["attributes"], f.get("geometry") or {}
        if g.get("x") is None: continue
        key = (a["durak_no"], round(g["y"], 5), round(g["x"], 5))
        if key in seen: continue
        seen.add(key); out.append((a["durak_no"] or "", f"{g['y']:.5f}", f"{g['x']:.5f}", (a["durak_adi"] or "").strip()))
    out.sort()
    buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n"); w.writerow(["durak_no", "lat", "lon", "name"]); w.writerows(out)
    with gzip.GzipFile(OUT / "ego_stops.csv.gz", "wb", mtime=0) as fh:
        fh.write(buf.getvalue().encode("utf-8"))
    print(f"EGO stops: {len(out)} (of {len(stops)} records)")

    polys = json.load(open(ROOT / "data" / "raw" / "ankara-mahalle-sinirlari.geojson", encoding="utf-8"))["features"]
    pt = {}
    for f in polys:
        p = shape(f["geometry"]).representative_point()
        pt[f["properties"]["kimlikno"]] = (round(p.y, 5), round(p.x, 5))
    bina = query_all(BINA, ["KIMLIKNO", "AD"] + BINA_FIELDS, False)
    rows, miss = [], 0
    for f in bina:
        a = f["attributes"]
        if a["KIMLIKNO"] not in pt: miss += 1; continue
        la, lo = pt[a["KIMLIKNO"]]
        rows.append([a["KIMLIKNO"], a["AD"], la, lo] + [a[k] if a[k] is not None else 0 for k in BINA_FIELDS])
    rows.sort()
    with open(OUT / "bina_donemi.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n"); w.writerow(["kimlikno", "ad", "lat", "lon"] + BINA_FIELDS); w.writerows(rows)
    print(f"building-code rows: {len(rows)} ({miss} without a polygon)")
    json.dump({"fetched": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "stops": STOPS, "buildings": BINA},
              open(OUT / "meta.json", "w"), indent=1)


if __name__ == "__main__":
    main()
