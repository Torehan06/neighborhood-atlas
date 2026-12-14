"""Snapshot Overture Maps places for the nine districts into data/overture/places.csv.gz.

OSM's shops and services are thin in Ankara (about 2,500 places to eat mapped for 5.2 million people). Overture's
places (Meta, Microsoft, Foursquare, AllThePlaces; CDLA-Permissive-2.0 / Apache-2.0 / CC0) are far fuller, though
noisier, so 04_details.py counts each amenity group from both sources and keeps the higher count.

Needs the `overturemaps` package (pip install overturemaps); builds only read the committed snapshot.
  python3 fetch_overture.py [--parquet already-downloaded.parquet]
"""
import argparse, csv, gzip, io, json, subprocess, sys, tempfile, time
from pathlib import Path

import pyarrow.parquet as pq
import shapely
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "overture"
MIN_CONF = 0.5          # Overture's own confidence score; below this many entries are stale or misplaced


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parquet", help="use this GeoParquet instead of downloading")
    a = ap.parse_args()
    base = json.load(open(ROOT / "data" / "build" / "base.json", encoding="utf-8"))
    area = shapely.union_all([shape(r["geometry"]) for r in base])
    bbox = ",".join(f"{x:.4f}" for x in area.bounds)
    release = None
    with tempfile.TemporaryDirectory() as tmp:
        path = a.parquet
        if not path:
            path = str(Path(tmp) / "places.parquet")
            subprocess.run(["overturemaps", "download", f"--bbox={bbox}", "-f", "geoparquet", "--type=place", "-o", path], check=True)
            state = Path(path + ".state")
            if state.exists(): release = json.load(open(state)).get("last_release")
        elif Path(path + ".state").exists():
            release = json.load(open(path + ".state")).get("last_release")
        t = pq.read_table(path, columns=["geometry", "confidence", "operating_status", "basic_category", "taxonomy"]).to_pylist()
    shapely.prepare(area)
    geoms = shapely.from_wkb([r["geometry"] for r in t])
    inside = shapely.contains(area, geoms)
    rows = []
    for r, g, ok in zip(t, geoms, inside):
        if not ok or (r["confidence"] or 0) < MIN_CONF or r["operating_status"] == "permanently_closed": continue
        tx = r["taxonomy"] or {}
        h = tx.get("hierarchy") or []
        rows.append((f"{g.y:.5f}", f"{g.x:.5f}", h[0] if h else "", r["basic_category"] or "", tx.get("primary") or "",
                     f"{r['confidence']:.2f}"))
    rows.sort()
    OUT.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n")
    w.writerow(["lat", "lon", "root", "basic", "primary", "conf"]); w.writerows(rows)
    with gzip.GzipFile(OUT / "places.csv.gz", "wb", mtime=0) as fh:
        fh.write(buf.getvalue().encode("utf-8"))
    json.dump({"release": release, "fetched": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "bbox": bbox,
               "min_confidence": MIN_CONF, "rows": len(rows), "downloaded": len(t)}, open(OUT / "meta.json", "w"), indent=1)
    print(f"Overture places: {len(rows):,} kept of {len(t):,} (inside the nine districts, confidence ≥ {MIN_CONF}, not closed); release {release}")


if __name__ == "__main__":
    main()
