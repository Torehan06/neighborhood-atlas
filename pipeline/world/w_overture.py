"""Overture places for one city -> data/raw/world/<slug>/places.csv.gz (not committed). Same filter as Ankara:
confidence >= 0.5, not permanently closed, inside the city's units.   python3 w_overture.py <slug>"""
import csv, io, json, subprocess, sys
from pathlib import Path
import pyarrow.parquet as pq, shapely
from wcommon import city, raw_dir, load_units, write_gz, ROOT

def main(slug):
    U = load_units(slug); area = shapely.union_all([u["geometry"] for u in U]).buffer(0.006)
    raw = raw_dir(slug); pqf = raw / "places.parquet"
    if not pqf.exists():
        bbox = ",".join(f"{x:.4f}" for x in area.bounds)
        subprocess.run([str(ROOT / ".venv" / "bin" / "overturemaps"), "download", f"--bbox={bbox}", "-f", "geoparquet", "--type=place", "-o", str(pqf)], check=True)
    release = json.load(open(str(pqf) + ".state")).get("last_release") if Path(str(pqf) + ".state").exists() else None
    t = pq.read_table(pqf, columns=["geometry", "confidence", "operating_status", "basic_category", "taxonomy"]).to_pylist()
    shapely.prepare(area)
    geoms = shapely.from_wkb([r["geometry"] for r in t]); ok = shapely.contains(area, geoms)
    rows = []
    for r, g, k in zip(t, geoms, ok):
        if not k or (r["confidence"] or 0) < 0.5 or r["operating_status"] == "permanently_closed": continue
        tx = r["taxonomy"] or {}; h = tx.get("hierarchy") or []
        rows.append((f"{g.y:.5f}", f"{g.x:.5f}", h[0] if h else "", r["basic_category"] or "", tx.get("primary") or ""))
    rows.sort()
    buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n"); w.writerow(["lat", "lon", "root", "basic", "primary"]); w.writerows(rows)
    write_gz(raw / "places.csv.gz", buf.getvalue())
    json.dump({"release": release, "rows": len(rows)}, open(raw / "places_meta.json", "w"))
    print(f"{slug}: {len(rows):,} Overture places kept of {len(t):,}; release {release}")
    pqf.unlink()

if __name__ == "__main__":
    main(sys.argv[1])
