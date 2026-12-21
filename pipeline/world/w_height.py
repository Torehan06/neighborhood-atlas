"""Building heights per unit, for one city.

  python3 w_height.py <slug>     (after w_osm.py)  ->  data/world/<slug>/heights.json

Two sources, kept apart so the page can say which one it shows:
  osm   residential buildings tagged with building:levels (the w_measure rule: at least 20 tagged and 30% of them),
        median and 90th percentile of the tagged levels
  ghsl  GHS-BUILT-H 2018 (EU JRC, R2023A): average net building height of every built 100 m cell (3 arc-second grid)
        whose centre lies in the unit; median and 90th percentile, in metres

heights.json: {unit id: [osm_typ, osm_p90, ghsl_med_m, ghsl_p90_m, ghsl_cells]}  (null where a source has too little)
"""
import io, json, sys, zipfile
from pathlib import Path
import numpy as np, shapely
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import tiff
from wcommon import city, data_dir, raw_dir, load_units, get, ROOT, NONRES

GHSL = ("https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/GHS_BUILT_H_GLOBE_R2023A/"
        "GHS_BUILT_H_ANBH_E2018_GLOBE_R2023A_4326_3ss/V1-0/tiles/GHS_BUILT_H_ANBH_E2018_GLOBE_R2023A_4326_3ss_V1_0_R{r}_C{c}.zip")
TOP, LEFT, STEP = 89.09958337888406, -180.00791676310129, 10.0     # tile grid of the 3 arc-second product (10° tiles)


def ghsl_window(x0, y0, x1, y1, url=GHSL):
    """Mosaic of a GHSL 3 arc-second grid (building height by default) over a lon/lat box: (array, lon of col 0 centre, lat of row 0 centre, step)."""
    d = 1 / 1200
    W, H = int(round((x1 - x0) / d)) + 2, int(round((y1 - y0) / d)) + 2
    out = np.zeros((H, W), np.float32)
    gx0 = LEFT + np.floor((x0 - LEFT) / d) * d; gy0 = TOP - np.floor((TOP - y1) / d) * d    # snap to the grid
    for r in range(int((TOP - y1) // STEP) + 1, int((TOP - y0) // STEP) + 2):
        for c in range(int((x0 - LEFT) // STEP) + 1, int((x1 - LEFT) // STEP) + 2):
            name = f"R{r}_C{c}"; z = ROOT / "data" / "raw" / "world" / "ghsl" / Path(url.format(r=r, c=c)).name
            z.parent.mkdir(parents=True, exist_ok=True)
            try: get(url.format(r=r, c=c), z)
            except Exception as e: print(f"  no GHSL tile {name} ({e})"); continue
            zf = zipfile.ZipFile(z); buf = zf.read(next(n for n in zf.namelist() if n.endswith(".tif")))
            w = tiff.window_from_bytes(buf, x0 - d, y0 - d, x1 + d, y1 + d)
            if w is None: continue
            a, (ax0, dx, ay0, dy), _ = w
            co = int(round((ax0 - gx0) / d)); ro = int(round((gy0 - ay0) / d))
            rs0, cs0 = max(0, -ro), max(0, -co)
            rd0, cd0 = max(0, ro), max(0, co)
            nr, nc = min(a.shape[0] - rs0, H - rd0), min(a.shape[1] - cs0, W - cd0)
            if nr > 0 and nc > 0:
                out[rd0:rd0 + nr, cd0:cd0 + nc] = np.maximum(out[rd0:rd0 + nr, cd0:cd0 + nc], a[rs0:rs0 + nr, cs0:cs0 + nc])
    return out, gx0 + d / 2, gy0 - d / 2, d


def main(slug):
    c = city(slug); U = load_units(slug)
    geoms = [u["geometry"] for u in U]; ids = [u["id"] for u in U]; n = len(U)
    x0, y0, x1, y1 = shapely.total_bounds(geoms)
    A, cx0, cy0, d = ghsl_window(x0, y0, x1, y1)
    rr, cc = np.nonzero(A > 0)
    lon, lat, h = cx0 + cc * d, cy0 - rr * d, A[rr, cc].astype(float)
    tree = shapely.STRtree(geoms)
    pi, gi = tree.query(shapely.points(lon, lat), predicate="within")
    own = np.full(len(h), -1); own[pi] = gi
    b = np.load(raw_dir(slug) / "osm" / "buildings.npz")
    bi, bg = tree.query(shapely.points(b["lon"], b["lat"]), predicate="within")
    bo = np.full(len(b["lat"]), -1); bo[bi] = bg
    bres = np.array([k not in NONRES for k in b["kind"]]) & (b["area"] >= 30) & (b["area"] <= 20000)
    out, n_osm, n_gh = {}, 0, 0
    for i in range(n):
        lv = b["lv"][(bo == i) & bres]; t = lv[np.isfinite(lv)]
        osm = [round(float(np.median(t)), 1), round(float(np.percentile(t, 90)), 1)] if len(t) >= 20 and len(t) >= 0.3 * len(lv) else [None, None]
        hv = h[own == i]
        gh = [round(float(np.median(hv)), 1), round(float(np.percentile(hv, 90)), 1), int(len(hv))] if len(hv) >= 3 else [None, None, int(len(hv))]
        n_osm += osm[0] is not None; n_gh += gh[0] is not None
        out[ids[i]] = osm + gh
    json.dump(out, open(data_dir(slug) / "heights.json", "w"), separators=(",", ":"))
    both = [(v[0], v[2]) for v in out.values() if v[0] is not None and v[2] is not None]
    ratio = f"; where both exist, median metres per OSM floor {np.median([g / o for o, g in both]):.2f} over {len(both)} units" if len(both) >= 10 else ""
    print(f"{slug}: {n} units, OSM floors {n_osm}, GHSL heights {n_gh}{ratio}")


def main_ankara():
    """Ankara's units come from data/build/base.json (pipeline/01_base.py), not from a world city folder. Only the GHSL source is
    computed here (the OSM and estimated floors of the Ankara page are separate); same rule as main(): >= 3 built cells per unit.
    -> data/ankara/heights.json {unit id: [ghsl_med_m, ghsl_p90_m, ghsl_cells]}"""
    from shapely.geometry import shape
    base = json.load(open(ROOT / "data" / "build" / "base.json", encoding="utf-8"))
    ids = [r["id"] for r in base]; geoms = [shapely.make_valid(shape(r["geometry"])) for r in base]
    x0, y0, x1, y1 = shapely.total_bounds(geoms)
    A, cx0, cy0, d = ghsl_window(x0, y0, x1, y1)
    rr, cc = np.nonzero(A > 0)
    lon, lat, h = cx0 + cc * d, cy0 - rr * d, A[rr, cc].astype(float)
    tree = shapely.STRtree(geoms)
    pi, gi = tree.query(shapely.points(lon, lat), predicate="within")
    own = np.full(len(h), -1); own[pi] = gi
    out, n_gh = {}, 0
    for i, uid in enumerate(ids):
        hv = h[own == i]
        gh = [round(float(np.median(hv)), 1), round(float(np.percentile(hv, 90)), 1), int(len(hv))] if len(hv) >= 3 else [None, None, int(len(hv))]
        n_gh += gh[0] is not None; out[uid] = gh
    dst = ROOT / "data" / "ankara"; dst.mkdir(exist_ok=True)
    json.dump(out, open(dst / "heights.json", "w"), separators=(",", ":"), sort_keys=True)
    print(f"ankara: {len(ids)} units, GHSL heights {n_gh}")
    if n_gh == 0: sys.exit("no GHSL heights for Ankara: tile download failed")


if __name__ == "__main__":
    for s in sys.argv[1:]: main_ankara() if s == "--ankara" else main(s)
