"""Elevation and slope per mahalle from the Copernicus GLO-30 DEM (30 m, public on AWS, free to use with attribution).

Writes data/terrain/terrain.csv: id, elev_m (mean height where people live), slope_res (mean slope where people
live, %, on a ~150 m smoothed surface), slope_area (mean slope over the whole mahalle, %), relief_m (90th minus 10th percentile height in the mahalle).
"Where people live" = residential-looking OSM buildings weighted by footprint area; the whole mahalle where there are
fewer than 20 of them. The tiles (~160 MB) are cached in data/raw/dem/, which is not committed.
"""
import csv, gzip, math
from pathlib import Path
import numpy as np, requests, shapely
from shapely.geometry import shape
from common import ROOT, load_json, BUILD
import tiff

CACHE = ROOT / "data" / "raw" / "dem"; CACHE.mkdir(parents=True, exist_ok=True)
OUT = ROOT / "data" / "terrain"; OUT.mkdir(parents=True, exist_ok=True)
URL = "https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_{t}_DEM/Copernicus_DSM_COG_10_{t}_DEM.tif"
NONRES = {"industrial", "warehouse", "commercial", "retail", "office", "mosque", "school", "university", "hospital",
          "garage", "garages", "shed", "roof", "service", "public", "government", "train_station", "parking",
          "greenhouse", "barn", "farm_auxiliary", "ruins", "hotel", "military", "prison", "construction", "factory"}

def tile(lat, lon):
    name = f"N{lat:02d}_00_E{lon:03d}_00"; p = CACHE / f"{name}.tif"
    if not p.exists() or p.stat().st_size < 1_000_000:
        r = requests.get(URL.format(t=name), timeout=600); r.raise_for_status(); p.write_bytes(r.content)
    return tiff.read(p)

# mosaic N39-N40 x E032-E033 (the atlas spans 39.25-40.22 N, 32.23-33.17 E)
T = {(la, lo): tile(la, lo) for la in (39, 40) for lo in (32, 33)}
n = T[(39, 32)][0].shape[0]
dem = np.zeros((2 * n, 2 * n), np.float32)
for (la, lo), (a, g, nd, _) in T.items():
    r0 = (40 - la) * n; c0 = (lo - 32) * n
    dem[r0:r0 + n, c0:c0 + n] = a
X0, Y0, D = 32.0, 41.0, 1 / n                       # top-left corner of the mosaic, pixel size in degrees
lat_c = Y0 - (np.arange(2 * n) + 0.5) * D
dy = D * 110_574.0
dx = D * 111_320.0 * np.cos(np.radians(lat_c))[:, None]
def box(a, k):                                         # k x k moving average (edges use what is available)
    a = np.pad(a, k // 2, mode="edge"); c = np.cumsum(np.cumsum(a, 0), 1)
    c = np.pad(c, ((1, 0), (1, 0)))
    return (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)
# GLO-30 is a surface model (it sees buildings); slope is taken on a ~150 m average so it measures hills, not rooftops
smooth = box(dem.astype(np.float64), 5)
gy, gx = np.gradient(smooth)
slope = 100 * np.hypot(gx / dx, gy / dy)              # percent

def sample(arr, lon, lat):
    r = np.clip(((Y0 - lat) / D).astype(int), 0, arr.shape[0] - 1); c = np.clip(((lon - X0) / D).astype(int), 0, arr.shape[1] - 1)
    return arr[r, c]

base = load_json(BUILD / "base.json")
geoms = [shape(r["geometry"]) for r in base]
tree = shapely.STRtree(geoms)
with gzip.open(ROOT / "data" / "osm" / "buildings.csv.gz", "rt", encoding="utf-8") as fh:
    B = [r for r in csv.DictReader(fh) if r.get("building", "") not in NONRES and 30 <= float(r["area"] or 0) <= 20000]
b_lon = np.array([float(r["lon"]) for r in B]); b_lat = np.array([float(r["lat"]) for r in B]); b_w = np.array([float(r["area"]) for r in B])
pi, gi = tree.query(shapely.points(b_lon, b_lat), predicate="within")
own = np.full(len(B), -1); own[pi] = gi
b_el, b_sl = sample(dem, b_lon, b_lat), sample(slope, b_lon, b_lat)

rows = []
for i, (r, g) in enumerate(zip(base, geoms)):
    minx, miny, maxx, maxy = g.bounds
    c0, c1 = int((minx - X0) / D), int((maxx - X0) / D) + 1; r0, r1 = int((Y0 - maxy) / D), int((Y0 - miny) / D) + 1
    cx = X0 + (np.arange(c0, c1) + 0.5) * D; cy = Y0 - (np.arange(r0, r1) + 0.5) * D
    CX, CY = np.meshgrid(cx, cy)
    m = shapely.contains_xy(g, CX, CY)
    if not m.any():
        p = g.representative_point(); el_a = sample(dem, np.array([p.x]), np.array([p.y])); sl_a = sample(slope, np.array([p.x]), np.array([p.y]))
    else:
        el_a = dem[r0:r1, c0:c1][m]; sl_a = slope[r0:r1, c0:c1][m]
    mb = own == i
    if mb.sum() >= 20:
        w = b_w[mb]; el_r = float(np.average(b_el[mb], weights=w)); sl_r = float(np.average(b_sl[mb], weights=w))
    else:
        el_r, sl_r = float(el_a.mean()), float(sl_a.mean())
    rows.append([r["id"], round(el_r), round(sl_r, 1), round(float(sl_a.mean()), 1), round(float(np.percentile(el_a, 90) - np.percentile(el_a, 10)))])
rows.sort()
with open(OUT / "terrain.csv", "w", newline="") as fh:
    w = csv.writer(fh, lineterminator="\n"); w.writerow(["id", "elev_m", "slope_res", "slope_area", "relief_m"]); w.writerows(rows)
print("terrain rows:", len(rows))
