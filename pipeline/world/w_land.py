"""Height, slope (on a bare-earth estimate: 21x21 minimum, then 5x5 mean) and summer surface heat per unit, as for Ankara (fetch_terrain.py, fetch_heat.py).

  python3 w_land.py <slug>     (needs w_osm.py first)  ->  data/world/<slug>/land.csv

Copernicus GLO-30 DEM tiles (cached in data/raw/dem); slope on a ~150 m smoothed surface. Landsat 8/9 Collection 2
surface temperature from clear summer passes 2023-25 (Microsoft Planetary Computer, anonymous token), read tile by
tile with HTTP range requests; clouds, shadow, cirrus and water masked with QA_PIXEL; a unit counts in a pass when half
of its residents are under clear sky; anomaly = unit mean minus the population-weighted city mean of that pass.
"""
import csv, json, math, sys
from collections import defaultdict
import numpy as np, requests, shapely
from pyproj import Transformer
from wcommon import city, data_dir, load_units, residents, projector, ROOT, get
import tiff

DEM_URL = "https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_{t}_DEM/Copernicus_DSM_COG_10_{t}_DEM.tif"
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
CLOUD_BITS = (1 << 0) | (1 << 1) | (1 << 2) | (1 << 3) | (1 << 4) | (1 << 7)

def box(a, k):
    a = np.pad(a, k // 2, mode="edge"); cs = np.pad(np.cumsum(np.cumsum(a, 0), 1), ((1, 0), (1, 0)))
    return (cs[k:, k:] - cs[:-k, k:] - cs[k:, :-k] + cs[:-k, :-k]) / (k * k)

def ground(a, k):
    """Rough bare-earth surface from the GLO-30 surface model: the lowest value in a k x k window (21 x 21, about 630 m), which
    removes buildings, tower clusters and tree stands narrower than the window, so towers don't read as hills."""
    from numpy.lib.stride_tricks import sliding_window_view as sw
    p = np.pad(a, k // 2, mode="edge")
    return sw(sw(p, k, axis=0).min(-1), k, axis=1).min(-1)

class DEM:
    def __init__(self, lons, lats):
        self.t = {}
        cache = ROOT / "data" / "raw" / "dem"; cache.mkdir(parents=True, exist_ok=True)
        for la in range(int(math.floor(lats.min())), int(math.floor(lats.max())) + 1):
            for lo in range(int(math.floor(lons.min())), int(math.floor(lons.max())) + 1):
                name = f"{'N' if la >= 0 else 'S'}{abs(la):02d}_00_{'E' if lo >= 0 else 'W'}{abs(lo):03d}_00"
                a, (x0, dx, y0, dy), _, _ = tiff.read(get(DEM_URL.format(t=name), cache / f"{name}.tif"))
                lat_c = y0 + (np.arange(a.shape[0]) + 0.5) * dy
                sm = box(ground(a.astype(np.float64), 21), 5); gy, gx = np.gradient(sm)
                slope = 100 * np.hypot(gx / (abs(dx) * 111320.0 * np.cos(np.radians(lat_c))[:, None]), gy / (abs(dy) * 110574.0))
                self.t[(la, lo)] = (a.astype(np.float32), slope.astype(np.float32), x0, dx, y0, dy)
    def sample(self, lon, lat):
        el, sl = np.full(len(lon), np.nan), np.full(len(lon), np.nan)
        for (la, lo), (a, s, x0, dx, y0, dy) in self.t.items():
            m = (np.floor(lat) == la) & (np.floor(lon) == lo)
            r = np.clip(((lat[m] - y0) / dy).astype(int), 0, a.shape[0] - 1); c = np.clip(((lon[m] - x0) / dx).astype(int), 0, a.shape[1] - 1)
            el[m], sl[m] = a[r, c], s[r, c]
        return el, sl

def area_grid(c, U, step=60):
    xy = projector(c); back = Transformer.from_crs(c["epsg"], 4326, always_xy=True)
    lon, lat, own = [], [], []
    for i, u in enumerate(U):
        g = shapely.transform(u["geometry"], lambda p: xy(p[:, 0], p[:, 1]))
        x0, y0, x1, y1 = g.bounds
        X, Y = np.meshgrid(np.arange(x0 + step / 2, x1, step), np.arange(y0 + step / 2, y1, step))
        m = shapely.contains_xy(g, X, Y)
        if not m.any(): p = g.representative_point(); X, Y, m = np.array([[p.x]]), np.array([[p.y]]), np.array([[True]])
        a, b = back.transform(X[m], Y[m]); lon.append(np.asarray(a)); lat.append(np.asarray(b)); own.append(np.full(m.sum(), i))
    return np.concatenate(lon), np.concatenate(lat), np.concatenate(own)

def passes(c, area):
    tok = requests.get("https://planetarycomputer.microsoft.com/api/sas/v1/token/landsat-c2-l2", timeout=60).json()["token"]
    feats = []
    import calendar
    for y in (2023, 2024, 2025):
        for m in c["summer"]:
            yy = y + 1 if c["summer"][0] > m else y         # e.g. Dec 2023 - Feb 2024
            if yy > 2025: continue
            last = calendar.monthrange(yy, int(m))[1]
            q = {"collections": ["landsat-c2-l2"], "bbox": list(area.bounds), "datetime": f"{yy}-{m}-01T00:00:00Z/{yy}-{m}-{last}T23:59:59Z",
                 "query": {"eo:cloud_cover": {"lt": 25}, "platform": {"in": ["landsat-8", "landsat-9"]}}, "limit": 200}
            feats += requests.post(STAC, json=q, timeout=120).json()["features"]
    by = defaultdict(list)
    for f in feats: by[f["properties"]["datetime"][:10]].append(f)
    cand = []
    for d, fs in by.items():
        cov = area.intersection(shapely.union_all([shapely.geometry.shape(f["geometry"]) for f in fs])).area / area.area
        if cov >= 0.98: cand.append((np.mean([f["properties"]["eo:cloud_cover"] for f in fs]), d, fs))
    cand.sort(key=lambda x: (x[0], x[1]))
    return cand, tok

def main(slug):
    c = city(slug); U = load_units(slug); n = len(U)
    R = residents(c, U)
    glon, glat, gown = area_grid(c, U)
    dem = DEM(np.concatenate([R["lon"], glon]), np.concatenate([R["lat"], glat]))
    r_el, r_sl = dem.sample(R["lon"], R["lat"]); a_el, a_sl = dem.sample(glon, glat)
    wavg = lambda v, w, own: np.bincount(own, weights=v * w, minlength=n) / np.maximum(np.bincount(own, weights=w, minlength=n), 1e-12)
    elev, slope = wavg(r_el, R["w"], R["own"]), wavg(r_sl, R["w"], R["own"])
    slope_a = wavg(a_sl, np.ones(len(a_sl)), gown)
    relief = np.zeros(n)
    order = np.argsort(gown, kind="stable"); bounds = np.searchsorted(gown[order], np.arange(n + 1))
    for i in range(n):
        v = a_el[order[bounds[i]:bounds[i + 1]]]; relief[i] = np.percentile(v, 90) - np.percentile(v, 10) if len(v) else 0
    if "--terrain-only" in sys.argv:                  # keep the heat columns already computed
        old = {r["id"]: r for r in csv.DictReader(open(data_dir(slug) / "land.csv"))}
        rows = [[u["id"], round(float(elev[i])), round(float(slope[i]), 1), round(float(slope_a[i]), 1), round(float(relief[i])),
                 old[u["id"]]["lst_c"], old[u["id"]]["heat"], old[u["id"]]["passes"]] for i, u in enumerate(U)]
        with open(data_dir(slug) / "land.csv", "w", newline="") as fh:
            w = csv.writer(fh, lineterminator="\n"); w.writerow(["id", "elev_m", "slope", "slope_area", "relief_m", "lst_c", "heat", "passes"]); w.writerows(sorted(rows))
        print(f"{slug}: terrain updated"); return
    # summer heat
    area = shapely.union_all([u["geometry"] for u in U])
    cand, tok = passes(c, area)
    pop = np.array([u["pop"] or 0 for u in U], float)
    s = requests.Session(); s.headers["User-Agent"] = "neighborhood-atlas data pipeline"
    T, A, used, scenes = [], [], [], []
    # A pass counts when this share of units is clear. 0.8 everywhere, except cities whose summers are too cloudy for that
    # (cities.json `heat_min_cover`): there the covered units get a reading and the rest stay blank, and the build flags the heat
    # layer as partial (land_heat.json -> atlas city meta `heat_partial` -> manifest and a warning in the UI).
    min_cover = c.get("heat_min_cover", 0.8)
    for cc, d, fs in cand:
        if len(used) >= 7: break
        t = np.full(len(R["lon"]), np.nan)
        for f in fs:
            epsg = f["properties"].get("proj:epsg") or int(str(f["properties"].get("proj:code", "EPSG:0")).split(":")[1])
            tr = Transformer.from_crs(4326, epsg, always_xy=True)
            px, py = tr.transform(R["lon"], R["lat"])
            todo = np.isnan(t)
            if not todo.any(): break
            xs, ys = px[todo], py[todo]
            try:
                st = tiff.read_window(f["assets"]["lwir11"]["href"] + "?" + tok, xs.min() - 100, ys.min() - 100, xs.max() + 100, ys.max() + 100, s)
                qa = tiff.read_window(f["assets"]["qa_pixel"]["href"] + "?" + tok, xs.min() - 100, ys.min() - 100, xs.max() + 100, ys.max() + 100, s)
            except Exception as e:
                print("  skip", f["id"], e); continue
            if st is None: continue
            (a, (x0, dx, y0, dy), _), (q, *_) = st, qa
            r = ((ys - y0) / dy).astype(int); cl = ((xs - x0) / dx).astype(int)
            ok = (r >= 0) & (r < a.shape[0]) & (cl >= 0) & (cl < a.shape[1])
            v = np.full(len(xs), np.nan)
            vv = a[r[ok], cl[ok]].astype(float); qq = q[r[ok], cl[ok]].astype(int)
            good = (vv > 0) & ((qq & CLOUD_BITS) == 0)
            tmp = np.where(good, vv * 0.00341802 + 149.0 - 273.15, np.nan); v[ok] = tmp
            idx = np.where(todo)[0]; t[idx] = np.where(np.isnan(t[idx]), v, t[idx])
        g = ~np.isnan(t)
        cov = np.bincount(R["own"][g], weights=R["w"][g], minlength=n)
        m = np.where(cov >= 0.5, np.bincount(R["own"][g], weights=R["w"][g] * t[g], minlength=n) / np.maximum(cov, 1e-12), np.nan)
        if np.isfinite(m).mean() < min_cover:
            print(f"  {d}: only {np.isfinite(m).mean():.0%} of units clear, skipped"); continue
        cm = np.nansum(m * pop) / pop[np.isfinite(m)].sum()
        T.append(m); A.append(m - cm); used.append(d); scenes += [f["id"] for f in fs]
        print(f"  {d}: {np.isfinite(m).sum()} units clear, city mean {cm:.1f} °C")
    T, A = np.array(T), np.array(A)
    rows = []
    for i, u in enumerate(U):
        k = int(np.isfinite(T[:, i]).sum()) if len(T) else 0
        rows.append([u["id"], round(float(elev[i])), round(float(slope[i]), 1), round(float(slope_a[i]), 1), round(float(relief[i])),
                     round(float(np.nanmean(T[:, i])), 1) if k else "", round(float(np.nanmean(A[:, i])), 1) if k else "", k])
    with open(data_dir(slug) / "land.csv", "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n"); w.writerow(["id", "elev_m", "slope", "slope_area", "relief_m", "lst_c", "heat", "passes"]); w.writerows(sorted(rows))
    (data_dir(slug) / "land_passes.txt").write_text("\n".join(used) + "\n")
    if "heat_min_cover" in c:
        got = np.array([r[7] > 0 for r in rows]); full = np.array([r[7] >= 3 for r in rows])
        info = {"min_pass_cover": min_cover, "units": n, "units_with_heat": int(got.sum()), "units_shown": int(full.sum()),
                "share_units_shown": round(float(full.mean()), 3), "share_residents_shown": round(float(pop[full].sum() / max(pop.sum(), 1)), 3),
                "passes": used, "scenes": sorted(scenes)}
        (data_dir(slug) / "land_heat.json").write_text(json.dumps(info, indent=1, sort_keys=True) + "\n")
    print(f"{slug}: land rows {len(rows)}, heat passes {used}")

if __name__ == "__main__":
    main(sys.argv[1])
