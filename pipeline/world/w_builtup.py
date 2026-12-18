"""Built-up surface per unit and epoch, from GHS-BUILT-S (EU JRC, GHSL R2023A), for the Change view.

  python3 pipeline/world/w_builtup.py <slug|--ankara> [more ...]  ->  data/change/builtup/<slug>.json

GHS-BUILT-S gives the built-up surface (m2) inside every 3 arc-second cell (about 90 m), for the epochs 1975, 1980 ... 2020 (these are
measured or detected from imagery; the 2025 and 2030 epochs are projections and are NOT used). A cell belongs to the unit that contains its
centre, the same rule as the GHS-BUILT-H heights (w_height.py). Per unit we keep:
  a   area in m2 of the cells whose centre lies in the unit (the built share's denominator; approximate, by cell size at that latitude)
  b   built-up surface in m2 for each epoch, in the order of `epochs`
Only the epochs that exist are written, never interpolated. Shares and densification are computed by the build (pipeline/world/change.py).
"""
import json, math, sys, zipfile
from pathlib import Path
import numpy as np, shapely
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import tiff
from wcommon import city, load_units, get, ROOT
from w_height import TOP, LEFT, STEP

EPOCHS = [1975, 1980, 1985, 1990, 1995, 2000, 2005, 2010, 2015, 2020]
URL = ("https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/GHS_BUILT_S_GLOBE_R2023A/GHS_BUILT_S_E{y}_GLOBE_R2023A_4326_3ss/V1-0/tiles/"
       "GHS_BUILT_S_E{y}_GLOBE_R2023A_4326_3ss_V1_0_R{{r}}_C{{c}}.zip")
D = 1 / 1200
NODATA = 60000            # the product's nodata (65535) and anything above a cell's own area are not built-up surface


def window(x0, y0, x1, y1, year):
    W, H = int(round((x1 - x0) / D)) + 2, int(round((y1 - y0) / D)) + 2
    out = np.zeros((H, W), np.float32)
    gx0 = LEFT + np.floor((x0 - LEFT) / D) * D; gy0 = TOP - np.floor((TOP - y1) / D) * D
    url = URL.format(y=year); used = []
    for r in range(int((TOP - y1) // STEP) + 1, int((TOP - y0) // STEP) + 2):
        for c in range(int((x0 - LEFT) // STEP) + 1, int((x1 - LEFT) // STEP) + 2):
            u = url.format(r=r, c=c); z = ROOT / "data" / "raw" / "world" / "ghsl" / Path(u).name
            z.parent.mkdir(parents=True, exist_ok=True)
            get(u, z)           # a missing tile must stop the run: an epoch with a hole is not an epoch
            used.append(z)
            buf = zipfile.ZipFile(z).read(next(n for n in zipfile.ZipFile(z).namelist() if n.endswith(".tif")))
            w = tiff.window_from_bytes(buf, x0 - D, y0 - D, x1 + D, y1 + D)
            if w is None: continue
            a, (ax0, dx, ay0, dy), _ = w
            a = np.where(a > NODATA, 0, a)
            co = int(round((ax0 - gx0) / D)); ro = int(round((gy0 - ay0) / D))
            rs0, cs0, rd0, cd0 = max(0, -ro), max(0, -co), max(0, ro), max(0, co)
            nr, nc = min(a.shape[0] - rs0, H - rd0), min(a.shape[1] - cs0, W - cd0)
            if nr > 0 and nc > 0:
                out[rd0:rd0 + nr, cd0:cd0 + nc] = np.maximum(out[rd0:rd0 + nr, cd0:cd0 + nc], a[rs0:rs0 + nr, cs0:cs0 + nc])
    return out, gx0 + D / 2, gy0 - D / 2, used


def units_of(slug):
    if slug == "ankara":
        from shapely.geometry import shape
        base = json.load(open(ROOT / "data" / "build" / "base.json", encoding="utf-8"))
        return [r["id"] for r in base], [shapely.make_valid(shape(r["geometry"])) for r in base]
    U = load_units(slug)
    return [u["id"] for u in U], [u["geometry"] for u in U]


def run(slug):
    ids, geoms = units_of(slug)
    x0, y0, x1, y1 = shapely.total_bounds(geoms)
    tree = shapely.STRtree(geoms)
    own = None; res = {i: [] for i in ids}; area = None; tiles = set()
    for y in EPOCHS:
        A, cx0, cy0, _ = window(x0, y0, x1, y1, y)
        if own is None:
            H, W = A.shape
            lon = cx0 + np.arange(W) * D; lat = cy0 - np.arange(H) * D
            LON, LAT = np.meshgrid(lon, lat)
            pi, gi = tree.query(shapely.points(LON.ravel(), LAT.ravel()), predicate="within")
            own = np.full(H * W, -1); own[pi] = gi
            cell = (111320 * D * np.cos(np.radians(LAT.ravel()))) * (110574 * D)      # m2 of one cell at that latitude
            ok = own >= 0
            area = np.bincount(own[ok], weights=cell[ok], minlength=len(ids))
        ok = own >= 0
        s = np.bincount(own[ok], weights=A.ravel()[ok], minlength=len(ids))
        for k, i in enumerate(ids): res[i].append(int(round(s[k])))
        print(f"  {slug} {y}: built {s.sum() / 1e6:.1f} km2 of {area.sum() / 1e6:.0f} km2")
    out = {"epochs": EPOCHS, "units": {i: {"a": int(round(area[k])), "b": res[i]} for k, i in enumerate(ids)}}
    d = ROOT / "data" / "change" / "builtup"; d.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(d / f"{slug}.json", "w"), separators=(",", ":"), sort_keys=True)
    # the raw tiles of this city are large and shared by nobody else in this job: free the disk
    print(f"{slug}: {len(ids)} units, {len(EPOCHS)} epochs")


if __name__ == "__main__":
    for s in sys.argv[1:]: run(s.lstrip("-") if s.startswith("--") else s)
