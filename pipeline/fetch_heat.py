"""Summer land-surface temperature per mahalle from Landsat 8/9 Collection 2 Level-2 (USGS, public domain),
read from Microsoft Planetary Computer's open catalogue (anonymous access token, no account).

Seven clear July-August passes over 2023-2025 (WRS path 177, rows 032+033, ~11:30 local time). For every pass,
clouds, cloud shadow, cirrus and water are masked with QA_PIXEL, each mahalle gets the mean surface temperature where
people live (residential-looking OSM buildings, weighted by footprint; the whole mahalle if it has fewer than 20),
and the anomaly against the population-weighted city mean of that pass. Writes data/heat/heat.csv:
id, lst_c (mean of the passes, °C), anomaly_c (vs city, °C), passes (how many passes had a clear view).
Surface temperature is how hot roofs, roads and ground get, not the air temperature people feel.
"""
import csv, gzip
import numpy as np, requests, shapely
from shapely.geometry import shape
from pyproj import Transformer
from common import ROOT, load_json, BUILD
import tiff

DATES = ["20230806", "20230822", "20240808", "20240816", "20250710", "20250726", "20250811"]
ROWS = ["032", "033"]
CACHE = ROOT / "data" / "raw" / "landsat"; CACHE.mkdir(parents=True, exist_ok=True)
OUT = ROOT / "data" / "heat"; OUT.mkdir(parents=True, exist_ok=True)
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
NONRES = {"industrial", "warehouse", "commercial", "retail", "office", "mosque", "school", "university", "hospital",
          "garage", "garages", "shed", "roof", "service", "public", "government", "train_station", "parking",
          "greenhouse", "barn", "farm_auxiliary", "ruins", "hotel", "military", "prison", "construction", "factory"}

token = requests.get("https://planetarycomputer.microsoft.com/api/sas/v1/token/landsat-c2-l2", timeout=60).json()["token"]

def item(date, row):
    q = {"collections": ["landsat-c2-l2"], "query": {"landsat:wrs_path": {"eq": "177"}, "landsat:wrs_row": {"eq": row}},
         "datetime": f"{date[:4]}-{date[4:6]}-{date[6:]}T00:00:00Z/{date[:4]}-{date[4:6]}-{date[6:]}T23:59:59Z", "limit": 5}
    fs = requests.post(STAC, json=q, timeout=60).json()["features"]
    fs = [f for f in fs if f["id"].startswith(("LC08", "LC09"))]
    return fs[0] if fs else None

def band(it, key):
    p = CACHE / f"{it['id']}_{key}.tif"
    if not p.exists() or p.stat().st_size < 100_000:
        r = requests.get(it["assets"][key]["href"] + "?" + token, timeout=900); r.raise_for_status(); p.write_bytes(r.content)
    return tiff.read(p)

base = load_json(BUILD / "base.json")
geoms = [shape(r["geometry"]) for r in base]
pop = np.array([r["pop2023"] or 0 for r in base], float)
to_utm = Transformer.from_crs(4326, 32636, always_xy=True)
tree = shapely.STRtree(geoms)
with gzip.open(ROOT / "data" / "osm" / "buildings.csv.gz", "rt", encoding="utf-8") as fh:
    B = [r for r in csv.DictReader(fh) if r.get("building", "") not in NONRES and 30 <= float(r["area"] or 0) <= 20000]
b_lon = np.array([float(r["lon"]) for r in B]); b_lat = np.array([float(r["lat"]) for r in B]); b_w = np.array([float(r["area"]) for r in B])
pi, gi = tree.query(shapely.points(b_lon, b_lat), predicate="within")
own = np.full(len(B), -1); own[pi] = gi
bx, by = to_utm.transform(b_lon, b_lat)
use_b = np.bincount(own[own >= 0], minlength=len(base)) >= 20
# a 60 m grid of points over each mahalle without enough buildings
gx, gy, gown = [], [], []
for i, g in enumerate(geoms):
    if use_b[i]: continue
    gu = shapely.transform(g, lambda c: np.column_stack(to_utm.transform(c[:, 0], c[:, 1])))
    minx, miny, maxx, maxy = gu.bounds
    X, Y = np.meshgrid(np.arange(minx + 30, maxx, 60), np.arange(miny + 30, maxy, 60))
    m = shapely.contains_xy(gu, X, Y)
    if not m.any(): c = gu.representative_point(); X, Y, m = np.array([[c.x]]), np.array([[c.y]]), np.array([[True]])
    gx.append(X[m]); gy.append(Y[m]); gown.append(np.full(m.sum(), i))
PX = np.concatenate([bx[use_b[np.maximum(own, 0)] & (own >= 0)]] + gx)
PY = np.concatenate([by[use_b[np.maximum(own, 0)] & (own >= 0)]] + gy)
PO = np.concatenate([own[use_b[np.maximum(own, 0)] & (own >= 0)]] + gown)
PW = np.concatenate([b_w[use_b[np.maximum(own, 0)] & (own >= 0)]] + [np.ones(len(x)) for x in gx])

temps, anoms = [], []
for date in DATES:
    t = np.full(len(PX), np.nan)
    for row in ROWS:
        it = item(date, row)
        if it is None: continue
        st, (x0, dx, y0, dy), _, _ = band(it, "lwir11"); qa, *_ = band(it, "qa_pixel")
        r = ((PY - y0) / dy).astype(int); c = ((PX - x0) / dx).astype(int)
        ok = (r >= 0) & (r < st.shape[0]) & (c >= 0) & (c < st.shape[1]) & np.isnan(t)
        v = st[r[ok], c[ok]].astype(float); q = qa[r[ok], c[ok]].astype(int)
        bad = (v == 0) | ((q & (1 << 0 | 1 << 1 | 1 << 2 | 1 << 3 | 1 << 4 | 1 << 7)) != 0)
        k = np.where(ok)[0]
        t[k[~bad]] = v[~bad] * 0.00341802 + 149.0 - 273.15
    good = ~np.isnan(t)
    sw = np.bincount(PO[good], weights=PW[good] * t[good], minlength=len(base)); ww = np.bincount(PO[good], weights=PW[good], minlength=len(base))
    cov = np.bincount(PO[good], weights=PW[good], minlength=len(base)) / np.maximum(np.bincount(PO, weights=PW, minlength=len(base)), 1e-9)
    m = np.where((ww > 0) & (cov >= 0.5), sw / np.maximum(ww, 1e-9), np.nan)   # need a clear view of half the mahalle
    city = np.nansum(m * pop) / pop[~np.isnan(m)].sum()
    temps.append(m); anoms.append(m - city)
    print(f"{date}: {np.isfinite(m).sum()} mahalle clear, city mean {city:.1f} °C")
T, A = np.array(temps), np.array(anoms)
rows = []
for i, r in enumerate(base):
    n = int(np.isfinite(T[:, i]).sum())
    rows.append([r["id"], round(float(np.nanmean(T[:, i])), 1) if n else "", round(float(np.nanmean(A[:, i])), 1) if n else "", n])
rows.sort()
with open(OUT / "heat.csv", "w", newline="") as fh:
    w = csv.writer(fh, lineterminator="\n"); w.writerow(["id", "lst_c", "anomaly_c", "passes"]); w.writerows(rows)
print("heat rows:", len(rows), "with data:", sum(1 for r in rows if r[3]))
