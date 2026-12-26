"""Shared helpers for the world-city atlas (pipeline/world/). One folder of committed inputs per city: data/world/<slug>/."""
import csv, gzip, io, json, sys, time
from pathlib import Path
import numpy as np, shapely, requests

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent))           # pipeline/ (tiff.py)
CITIES = json.load(open(HERE / "cities.json", encoding="utf-8"))
UA = {"User-Agent": "neighborhood-atlas data pipeline"}


def city(slug):
    if slug not in CITIES: sys.exit(f"unknown city {slug}; known: {', '.join(CITIES)}")
    c = {**CITIES[slug], "slug": slug}
    if "epsg" not in c:                              # UTM zone of the centre
        lon, lat = c["centre"]; c["epsg"] = (32600 if lat >= 0 else 32700) + int((lon + 180) // 6) + 1
    c.setdefault("summer", ["06", "07", "08"] if c["centre"][1] >= 0 else ["12", "01", "02"])
    return c


def data_dir(slug):
    d = ROOT / "data" / "world" / slug; d.mkdir(parents=True, exist_ok=True); return d


def raw_dir(slug):
    d = ROOT / "data" / "raw" / "world" / slug; d.mkdir(parents=True, exist_ok=True); return d


def get(url, path=None, tries=5, timeout=600, **kw):
    """GET with retries; with path, cache the body there and return the path."""
    if path is not None and Path(path).exists() and Path(path).stat().st_size > 0: return Path(path)
    for k in range(tries):
        try:
            r = requests.get(url, timeout=timeout, **{**kw, "headers": {**UA, **kw.get("headers", {})}}); r.raise_for_status()
            if path is None: return r
            Path(path).write_bytes(r.content); return Path(path)
        except Exception as e:
            if k == tries - 1: raise
            print("retry", url[:90], e); time.sleep(5 * (k + 1))


def write_gz(path, text):
    with gzip.GzipFile(path, "wb", mtime=0) as f: f.write(text.encode("utf-8"))


def read_gz(path):
    with gzip.open(path, "rt", encoding="utf-8") as f: return f.read()


def rnd(c, n=5):
    return [round(c[0], n), round(c[1], n)] if isinstance(c[0], (int, float)) else [rnd(x, n) for x in c]


def polygonal(g):
    """Only the polygon parts of a geometry (make_valid can leave stray lines or points)."""
    g = shapely.make_valid(g)
    if g.geom_type in ("Polygon", "MultiPolygon"): return g
    parts = [q for q in shapely.get_parts(g) if q.geom_type in ("Polygon", "MultiPolygon")]
    return shapely.union_all(parts) if parts else shapely.Polygon()


def save_units(slug, feats, meta):
    """feats: dicts with id, name, group, pop, res (has residents), local {...}, geometry (shapely, lon/lat)."""
    from shapely.geometry import mapping
    out = []
    for f in sorted(feats, key=lambda f: f["id"]):
        f["local"] = {k: (None if v is None or (isinstance(v, float) and v != v) else v) for k, v in f.get("local", {}).items()}
        g = polygonal(shapely.set_precision(polygonal(f.pop("geometry")).simplify(0.00004, preserve_topology=True), 1e-5))
        out.append({"type": "Feature", "properties": f, "geometry": {**mapping(g), "coordinates": rnd(mapping(g)["coordinates"])}})
    write_gz(data_dir(slug) / "units.geojson.gz", json.dumps({"type": "FeatureCollection", "features": out}, ensure_ascii=False, separators=(",", ":")))
    json.dump(meta, open(data_dir(slug) / "meta.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{slug}: {len(out)} units, {sum(f['properties']['pop'] or 0 for f in out):,} residents")


def load_units(slug):
    from shapely.geometry import shape
    fc = json.loads(read_gz(data_dir(slug) / "units.geojson.gz"))
    import shapely
    return [{**f["properties"], "geometry": shapely.make_valid(shape(f["geometry"]))} for f in fc["features"]]


def median_from_bins(edges, counts):
    """Median of a histogram: bin i runs from edges[i] to edges[i+1] (len(edges) == len(counts) + 1), linear inside a bin."""
    c = np.asarray(counts, float); tot = c.sum()
    if tot <= 0: return None
    cum = np.cumsum(c); k = int(np.searchsorted(cum, tot / 2))
    before = cum[k - 1] if k else 0
    return edges[k] + (tot / 2 - before) / c[k] * (edges[k + 1] - edges[k]) if c[k] else edges[k]


def pct(a, b):
    return round(100 * a / b, 1) if b else None


NONRES = set("""industrial warehouse commercial retail office mosque church cathedral chapel temple shrine synagogue religious
school university college kindergarten hospital clinic garage garages shed roof hangar service transformer_tower kiosk
stadium sports_hall sports_centre grandstand public civic government train_station transportation parking greenhouse barn
stable cowshed farm_auxiliary ruins toilets hotel fire_station police military prison bunker water_tower silo storage_tank
tent container carport bridge gatehouse pavilion construction manufacture factory supermarket boathouse museum""".split())


def projector(c):
    from pyproj import Transformer
    tr = Transformer.from_crs(4326, c["epsg"], always_xy=True)
    return lambda lon, lat: np.column_stack(tr.transform(np.asarray(lon, float), np.asarray(lat, float)))


def residents(c, U, cell=25.0, buildings="buildings.npz", min_homes=20):
    """Where people live: residential-looking OSM buildings weighted by floor area (footprint x floors; untagged floors
    take the unit's, else the city's, median), pooled into 25 m cells. Units with fewer than min_homes such buildings get a
    50 m grid instead. Returns lon, lat, x, y (metres), own (unit index), w (share of the unit, sums to 1 per unit), floor (m2 per unit; grid units: cells)."""
    import shapely
    xy = projector(c)
    b = np.load(raw_dir(c["slug"]) / "osm" / buildings, allow_pickle=False)
    res = np.array([k not in NONRES for k in b["kind"]]) & (b["area"] >= 30) & (b["area"] <= 20000)
    lon, lat, area, lv = b["lon"][res], b["lat"][res], b["area"][res], b["lv"][res]
    tree = shapely.STRtree([u["geometry"] for u in U])
    pi, gi = tree.query(shapely.points(lon, lat), predicate="within")
    own = np.full(len(lon), -1); own[pi] = gi
    city_lv = float(np.nanmedian(lv)) if np.isfinite(lv).sum() >= 50 else 2.0
    lv_eff = lv.copy()
    for i in range(len(U)):
        m = own == i
        tagged = lv[m][np.isfinite(lv[m])]
        lv_eff[m & ~np.isfinite(lv)] = float(np.median(tagged)) if len(tagged) >= 10 else city_lv
    w = area * np.clip(lv_eff, 1, 80)
    keep = own >= 0
    lon, lat, own, w = lon[keep], lat[keep], own[keep], w[keep]
    n_b = np.bincount(own, minlength=len(U))
    few = n_b < min_homes
    lon, lat, own, w = lon[~few[own]], lat[~few[own]], own[~few[own]], w[~few[own]]
    G = [(lon, lat, own, w)]
    from pyproj import Transformer
    back = Transformer.from_crs(c["epsg"], 4326, always_xy=True)
    for i in np.where(few)[0]:
        g = shapely.transform(U[i]["geometry"], lambda p: xy(p[:, 0], p[:, 1]))
        x0, y0, x1, y1 = g.bounds
        X, Y = np.meshgrid(np.arange(x0 + 25, x1, 50), np.arange(y0 + 25, y1, 50))
        m = shapely.contains_xy(g, X, Y)
        if not m.any(): p = g.representative_point(); X, Y, m = np.array([[p.x]]), np.array([[p.y]]), np.array([[True]])
        glon, glat = back.transform(X[m], Y[m])
        G.append((np.asarray(glon), np.asarray(glat), np.full(m.sum(), i), np.ones(m.sum())))
    lon, lat, own, w = (np.concatenate([g[k] for g in G]) for k in range(4))
    P = xy(lon, lat)
    key = np.column_stack([own, np.floor(P[:, 0] / cell), np.floor(P[:, 1] / cell)]).astype(np.int64)
    uk, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel()
    W = np.bincount(inv, weights=w)
    f = lambda v: np.bincount(inv, weights=v * w) / W
    out = {"lon": f(lon), "lat": f(lat), "own": uk[:, 0].astype(int), "w": W}
    tot = np.bincount(out["own"], weights=out["w"], minlength=len(U))
    out["w"] = out["w"] / tot[out["own"]]; out["floor"] = tot
    P = xy(out["lon"], out["lat"]); out["x"], out["y"] = P[:, 0], P[:, 1]
    return out
