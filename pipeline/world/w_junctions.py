"""Street junctions per km2 of built-up area, for one or more cities (Ankara: "ankara").

  python3 w_junctions.py <slug> [more ...]     ->  data/walk/<slug>.json: jn (junctions), built (km2), jd (junctions per km2)

Junctions: walknet.py. Built-up area: ESA WorldCover 2021 (10 m land cover from Sentinel-1/2). A pixel is built-up when at least
BUILT_SHARE of the land within BUILT_R metres of it is in the class "built-up" (buildings, roads and other sealed ground), so gardens,
courtyards and street trees count, and fields, woods, large parks and water do not. Junctions are counted on the same land they are
divided by: a field-track crossing outside the built-up area is neither in the count nor in the area.
A unit with less than MIN_KM2 of built-up land gets no value.
"""
import math, sys, time
from pathlib import Path
import numpy as np, osmium, requests, shapely
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import tiff, walknet
from walk_units import setup, pbf, owner, save

URL = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{t}_Map.tif"
BUILT, WATER, PX = 50, 80, 1 / 12000            # class codes; pixel size in degrees
BUILT_SHARE, BUILT_R, MIN_KM2 = 0.25, 100, 0.01


def landcover(x0, y0, x1, y1):
    """WorldCover classes over a lon/lat box: (array, lon of the left edge, lat of the top edge)."""
    c0, r0 = math.floor((x0 + 180) / PX), math.floor((90 - y1) / PX)
    out = np.zeros((math.ceil((90 - y0) / PX) - r0, math.ceil((x1 + 180) / PX) - c0), np.uint8); s = requests.Session()
    for la in range(math.floor(y0 / 3) * 3, math.ceil(y1 / 3) * 3, 3):
        for lo in range(math.floor(x0 / 3) * 3, math.ceil(x1 / 3) * 3, 3):
            t = f"{'N' if la >= 0 else 'S'}{abs(la):02d}{'E' if lo >= 0 else 'W'}{abs(lo):03d}"
            e = PX / 4; bx = (max(x0, lo) + e, max(y0, la) + e, min(x1, lo + 3) - e, min(y1, la + 3) - e)
            r = s.head(URL.format(t=t), timeout=60)
            if r.status_code == 404: continue                                                 # no land in this tile
            a, (ax, dx, ay, _), _ = tiff.read_window(URL.format(t=t), *bx, session=s)
            c, q = round((ax + 180) / PX) - c0, round((90 - ay) / PX) - r0
            sr, sc = max(0, -q), max(0, -c); dr, dc = max(0, q), max(0, c)
            h, w = min(a.shape[0] - sr, out.shape[0] - dr), min(a.shape[1] - sc, out.shape[1] - dc)
            out[dr:dr + h, dc:dc + w] = np.maximum(out[dr:dr + h, dc:dc + w], a[sr:sr + h, sc:sc + w])
    return out, c0 * PX - 180, 90 - r0 * PX


def disc_sum(M, ry, half):
    """Sum of M over a disc: rows -ry..ry, half[k] columns either side in row k."""
    H, W = M.shape; C = np.zeros((H, W + 1), np.int32); np.cumsum(M, axis=1, out=C[:, 1:]); out = np.zeros((H, W), np.int16)
    for h in sorted(set(half)):
        row = np.empty((H, W), np.int16)                     # sum of the columns within h of each column
        row[:, :W - h] = C[:, h + 1:]; row[:, W - h:] = C[:, W:]; row[:, h + 1:] -= C[:, 1:W - h].astype(np.int16)
        for k in range(-ry, ry + 1):
            if half[k + ry] == h: a, b = max(0, -k), min(H, H - k); out[a:b] += row[a + k:b + k]
    return out


def built_mask(A, lat, share=BUILT_SHARE, r=BUILT_R):
    """Which pixels are built-up land (see the module text); shares are of land, so a shore is not diluted by water."""
    my = 110574 * PX; mx = 111320 * PX * math.cos(math.radians(lat)); ry = int(r // my)
    half = [int(math.sqrt(max(r * r - (k * my) ** 2, 0)) // mx) for k in range(-ry, ry + 1)]
    land = (A != WATER) & (A != 0)
    n = disc_sum(land.astype(np.uint8), ry, half); b = disc_sum((A == BUILT).astype(np.uint8), ry, half)
    return land & (b >= share * np.maximum(n, 1))


def built_km2(mask, left, top, geoms):
    """Built-up km2 inside each lon/lat polygon, by pixel centres."""
    out = np.zeros(len(geoms))
    for i, g in enumerate(geoms):
        x0, y0, x1, y1 = g.bounds
        c0, c1 = max(0, int((x0 - left) / PX)), min(mask.shape[1], int((x1 - left) / PX) + 1)
        r0, r1 = max(0, int((top - y1) / PX)), min(mask.shape[0], int((top - y0) / PX) + 1)
        rr, cc = np.nonzero(mask[r0:r1, c0:c1])
        if not len(rr): continue
        lon, lat = left + (c0 + cc + .5) * PX, top - (r0 + rr + .5) * PX; shapely.prepare(g); ok = shapely.contains_xy(g, lon, lat)
        out[i] = (111320 * PX * np.cos(np.radians(lat[ok])) * 110574 * PX).sum() / 1e6
    return out


def osm_date(path):
    with osmium.io.Reader(str(path), osmium.osm.NOTHING) as r: return r.header().get("osmosis_replication_timestamp")[:10]


def main(slug):
    t0 = time.time(); c, U, xy, polys = setup(slug); G = [u["geometry"] for u in U]; pad = 0.004
    x0, y0, x1, y1 = shapely.total_bounds(G)
    A, left, top = landcover(x0 - pad, y0 - pad, x1 + pad, y1 + pad); mask = built_mask(A, (y0 + y1) / 2)
    km2 = built_km2(mask, left, top, G)
    J = walknet.junctions(walknet.read_ways(pbf(slug), xy)); own = owner(J, polys)
    from pyproj import Transformer
    lon, lat = Transformer.from_crs(c["epsg"], 4326, always_xy=True).transform(J[:, 0], J[:, 1])
    rr, cc = np.floor((top - lat) / PX).astype(int), np.floor((lon - left) / PX).astype(int)
    ok = (own >= 0) & (rr >= 0) & (rr < mask.shape[0]) & (cc >= 0) & (cc < mask.shape[1]); ok[ok] = mask[rr[ok], cc[ok]]
    jn = np.bincount(own[ok], minlength=len(U)); every = np.bincount(own[own >= 0], minlength=len(U))
    val = {u["id"]: {"jn": int(jn[i]), "jn_all": int(every[i]), "built": round(float(km2[i]), 3),
                     "jd": int(round(jn[i] / km2[i])) if km2[i] >= MIN_KM2 else None} for i, u in enumerate(U)}
    save(slug, {"osm": osm_date(pbf(slug)) , "built": "ESA WorldCover 2021 v200"}, val)
    print(f"{slug}: {len(U)} units, {jn.sum():,} junctions on {km2.sum():.0f} km2 of built-up land ({every.sum():,} on all land); "
          f"{sum(v['jd'] is None for v in val.values())} units without a value; {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    for s in sys.argv[1:]: main(s)
