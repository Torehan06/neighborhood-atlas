"""Elsewhere: every populated neighbourhood of every city on one landscape, arranged by likeness instead of geography.

  python3 pipeline/elsewhere.py [--site dist] [--front-door]      reads   <site>/cities.json, <site>/*/{map,metrics,change}.json
                                                                  writes  <site>/elsewhere/data/{index.json,values.bin,shapes.bin,steps.bin,growth.bin}
                                                                  copies  site/elsewhere/* -> <site>/elsewhere/

Runs after 03_build.py and world/w_build.py, on their output. Needs only numpy; seeded, so the same input gives the same landscape.
--front-door also makes Elsewhere the site's home page and moves the previous home page (the list of cities) to /cities/.

1. MEASURES. Twelve measures that are made the same way in all cities (MEASURES below). No census fields: they differ by country.
   Units differ enormously in size (a Madrid census section is ~0.04 km2, a Chicago community area ~7 km2), so a unit's own density or
   green share is not comparable. Each area measure is therefore averaged over the unit and its neighbours with a Gaussian of SIGMA_KM,
   weighted by land area or by residents. Big units are barely changed; small ones describe the few blocks around them.
2. LIKENESS. Each measure is transformed (log / sqrt where skewed), standardised with every city counting equally, clipped, and weighted.
   Distance is the weighted root mean square difference over the measures both places have.
3. LANDSCAPE. Places are assigned to cells of a hexagonal grid so that every cell is as close as possible to the average of the cells around
   it, with that neighbourhood shrinking from the whole map to the adjacent cells (a self-sorting map, solved by pairwise swaps). The grid
   has more cells than places. The spare cells go to the frame and to the lines where the landscape changes most abruptly, so inland water
   marks a break in likeness.
"""
import argparse, json, math, shutil
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "site" / "elsewhere"
RES_MIN = 200           # residents, the same floor as the twins in w_build.py
MIN_MEASURES = 8        # a place with fewer cannot be compared fairly
SIGMA_KM = 0.35
COLS, ROWS = 168, 122   # 20,496 cells
CLIP = 2.6
LIVELY, DAILY = ("food", "cafe", "bar"), ("grocery", "pharmacy", "school", "health", "bank")
NULL = 65535

# id, transform, weight in the distance, what it is averaged over, stored value = raw * scale + offset
MEASURES = [
    ("density", "log", 1.15, "area", 0.5, 0),     # residents per km2
    ("height", "log", 1.0, "area", 100, 0),       # mean building height, m (GHS-BUILT-H 2018)
    ("cover", "lin", 0.9, "area", 100, 0),        # share of ground built on, % (GHS-BUILT-S 2020)
    ("green", "sqrt", 0.9, "area", 100, 0),       # public green space, % of area (OSM)
    ("streets", "sqrt", 0.7, "area", 10, 0),      # street intersections per km2 (OSM)
    ("lively", "log", 0.9, None, 1, 0),           # places to eat and drink within 800 m (OSM + Overture)
    ("daily", "log", 0.6, None, 1, 0),            # everyday places within 800 m
    ("rail", "lin", 0.8, "pop", 100, 0),          # residents within 800 m of a station, %
    ("road", "sqrt", 0.4, "pop", 100, 0),         # residents within 100 m of a main road, %
    ("slope", "log", 0.6, "pop", 100, 0),         # degrees
    ("old", "lin", 0.6, "area", 100, 0),          # share of today's built-up surface that already existed in 1975, %
    ("heat", "lin", 0.4, "area", 100, 3000),      # summer surface temperature against the city mean, C
]
IDS = [m[0] for m in MEASURES]
W = np.array([m[2] for m in MEASURES]); W = W / W.sum()


def fwd(v, kind):
    return np.log1p(np.maximum(v, 0)) if kind == "log" else np.sqrt(np.maximum(v, 0)) if kind == "sqrt" else v


def centroid(polys, scale, origin):
    """Area-weighted centroid of the outer rings, and those rings in degrees."""
    rings, A, X, Y = [], 0, 0, 0
    for poly in polys:
        f = np.array(poly[0], float).reshape(-1, 2)
        p = np.cumsum(f, 0) / scale + origin
        q = np.roll(p, -1, 0); o = p.mean(0)
        c = (p[:, 0] - o[0]) * (q[:, 1] - o[1]) - (q[:, 0] - o[0]) * (p[:, 1] - o[1]); a = c.sum() / 2
        if abs(a) < 1e-14: continue
        cx = o[0] + ((p[:, 0] + q[:, 0] - 2 * o[0]) * c).sum() / (6 * a); cy = o[1] + ((p[:, 1] + q[:, 1] - 2 * o[1]) * c).sum() / (6 * a)
        A += abs(a); X += cx * abs(a); Y += cy * abs(a); rings.append((abs(a), p))
    if not rings: return None
    rings.sort(key=lambda r: -r[0])
    return X / A, Y / A, [r for r in rings if r[0] > 0.04 * rings[0][0]][:4]


def load(site):
    cities = json.loads((site / "cities.json").read_text(encoding="utf-8"))["cities"]
    U, meta = [], []
    for ci, c in enumerate(sorted(cities, key=lambda c: c["slug"])):
        d = site / c["slug"]
        m = json.loads((d / "map.json").read_text(encoding="utf-8")); M = json.loads((d / "metrics.json").read_text(encoding="utf-8"))
        B = (json.loads((d / "change.json").read_text(encoding="utf-8")).get("built") or {}).get("u", {})
        u, g = m["u"], m["geom"]; minpass = m["city"].get("heat_min_passes") or 3
        meta.append({"slug": c["slug"], "name": c["name"], "country": c["country"], "groups": m["groups"], "lat": c["lat"], "lon": c["lon"]})
        en = {}                                               # romanised names, where the city has them
        if c["country"] in ("Japan", "Kazakhstan"):
            for f in json.loads((d / "atlas.json").read_text(encoding="utf-8"))["units"]["features"]:
                if f["properties"].get("en"): en[f["properties"]["id"]] = f["properties"]["en"]
        rows = []
        for i, uid in enumerate(u["id"]):
            x = M.get(uid) or {}; mm = x.get("m") or {}; land = x.get("land") or {}; near = mm.get("poi_near"); b = B.get(uid)
            cen = centroid(g["g"][i], g["scale"], np.array(g["origin"], float))
            if cen is None: continue
            pop, area = u["pop"][i] or 0, u["area_km2"][i] or 0
            rows.append({"city": ci, "id": uid, "name": u["name"][i], "en": en.get(uid), "g": u["g"][i], "pop": pop, "area": area, "lon": cen[0], "lat": cen[1],
                         "rings": cen[2], "keep": bool(u["res"][i]) and pop >= RES_MIN, "fp": mm.get("fp_med"), "built": b[1:] if b and b[-1] > 2000 else None,
                         "v": [pop / area if area else None, (x.get("ht") or {}).get("m"), 100 * b[-1] / b[0] if b and b[0] else None,
                               mm.get("green_pct"), mm.get("inter_km2"), sum(near.get(k, 0) or 0 for k in LIVELY) if near else None,
                               sum(near.get(k, 0) or 0 for k in DAILY) if near else None, mm.get("rail800"),
                               (x.get("hazard") or mm).get("road100"), land.get("slope"), 100 * min(1, b[1] / b[-1]) if b and b[-1] > 2000 else None,
                               land.get("heat") if (land.get("passes") or 0) >= minpass else None]})
        # surroundings: Gaussian average over the unit itself and its neighbours in the same city
        V = np.array([[np.nan if v is None else v for v in r["v"]] for r in rows], float)
        lat0 = math.radians(np.mean([r["lat"] for r in rows]))
        P = np.array([[r["lon"] * 111.32 * math.cos(lat0), r["lat"] * 110.57] for r in rows])
        K = np.exp(-((P[:, None] - P[None]) ** 2).sum(-1) / (2 * SIGMA_KM ** 2)); K[K < 0.01] = 0
        wa = np.array([max(r["area"], 1e-4) for r in rows]); wp = np.array([max(r["pop"], 1) for r in rows])
        S = V.copy()
        for j, (_, _, _, over, _, _) in enumerate(MEASURES):
            if not over: continue
            ok = ~np.isnan(V[:, j]); k = K[:, ok] * (wa if over == "area" else wp)[ok]
            den = k.sum(1); S[:, j] = np.where(ok & (den > 0), (k @ V[ok, j]) / np.maximum(den, 1e-12), np.nan)
        for r, s in zip(rows, S): r["v"] = s
        U += [r for r in rows if r["keep"]]
        print(f"{c['slug']}: {sum(r['keep'] for r in rows)} of {len(rows)} places")
    return meta, U


def standardise(V, city):
    """Every city has the same total weight in the mean and spread, so cities cut into thousands of small units do not set the scale."""
    cw = 1 / np.bincount(city)[city]; T = np.empty_like(V); stats = []
    for j, m in enumerate(MEASURES):
        t = fwd(V[:, j], m[1]); ok = ~np.isnan(t); w = cw[ok] / cw[ok].sum()
        mu = (w * t[ok]).sum(); sd = math.sqrt((w * (t[ok] - mu) ** 2).sum()); stats.append((mu, sd)); T[:, j] = np.clip((t - mu) / sd, -CLIP, CLIP)
    return T, stats


def hex_xy(c, r): return c + 0.5 * (r & 1), r * math.sqrt(3) / 2


def blur(F, mask, rad):
    """Three box passes of a (rows, cols, k) field, normalised by the mask."""
    def box(A, r, ax):
        n = A.shape[ax]; c = np.cumsum(np.concatenate([np.zeros_like(np.take(A, [0], ax)), A], ax), ax, dtype=np.float64)
        i = np.arange(n); return (np.take(c, np.minimum(i + r + 1, n), ax) - np.take(c, np.maximum(i - r, 0), ax))
    X = np.concatenate([F * mask[..., None], mask[..., None].astype(float)], -1); r = max(1, int(round(rad / 1.6)))
    for _ in range(3):
        X = box(box(X, r, 0), r, 1); X /= (2 * r + 1) ** 2
    return X[..., :-1] / np.maximum(X[..., -1:], 1e-9), X[..., -1]


def footpaths(Z, H, w, city, near=6, far=8):
    """For walks: each place's `near` closest places anywhere and `far` closest in other cities, (n, near + far) indices."""
    n = len(Z); X = Z * np.sqrt(w); q = (X ** 2).sum(1); out = np.empty((n, near + far), np.uint16)
    for s in range(0, n, 1500):
        i = np.arange(s, min(n, s + 1500)); D = q[i, None] + q[None] - 2 * X[i] @ X.T; D[np.arange(len(i)), i] = np.inf
        out[i, :near] = np.argsort(np.where(D <= np.partition(D, near, 1)[:, [near]], D, np.inf), 1, kind="stable")[:, :near]
        D[city[i, None] == city[None]] = np.inf
        out[i, near:] = np.argsort(np.where(D <= np.partition(D, far, 1)[:, [far]], D, np.inf), 1, kind="stable")[:, :far]
    return out


def landscape(Z, seed=7):
    """Cell index of every place. Swaps are accepted only if they lower the total misfit, so the result is a local optimum."""
    n, k = Z.shape; N = COLS * ROWS; rng = np.random.default_rng(seed)
    r, c = np.divmod(np.arange(N), COLS); x, y = hex_xy(c, r)
    X = Z * np.sqrt(W * k)                                    # so that plain squared distance is the weighted one
    vec = np.linalg.eigh(np.cov(X.T))[1][:, ::-1]; vec = vec * np.sign(vec[np.abs(vec).argmax(0), np.arange(k)])
    pos = (X - X.mean(0)) @ vec[:, :2]                        # start from the first two principal axes
    e = ((x - x.mean()) / x.max() * 2) ** 2 + ((y - y.mean()) / y.max() * 2) ** 2
    edge = np.minimum.reduce([x, x.max() - x, y, y.max() - y])

    def lay(land, pos):
        """Pour the places into the land cells, keeping their left-right and then top-bottom order."""
        cell = np.empty(n, int); by_x = land[np.argsort(x[land], kind="stable")]; by_p = np.argsort(pos[:, 0], kind="stable")
        for s in range(0, n, 200):
            cells, items = by_x[s:s + 200], by_p[s:s + 200]
            cell[items[np.argsort(pos[items, 1], kind="stable")]] = cells[np.argsort(y[cells], kind="stable")]
        return cell

    def sort(cell, rad, rounds):
        at = np.full(N, -1); at[cell] = np.arange(n); land = at >= 0; F = np.zeros((N, k)); F[cell] = X; L = np.sort(cell)
        while rad >= 0.9:
            T = blur(F.reshape(ROWS, COLS, k), land.reshape(ROWS, COLS).astype(float), rad)[0].reshape(N, k); reach = max(3, int(rad * 2))
            for _ in range(rounds):
                a = rng.permutation(L)[: n // 2]
                cc, rr = c[a] + rng.integers(-reach, reach + 1, len(a)), r[a] + rng.integers(-reach, reach + 1, len(a))
                ok = (cc >= 0) & (cc < COLS) & (rr >= 0) & (rr < ROWS); a = a[ok]; b = rr[ok] * COLS + cc[ok]; ok = land[b]; a, b = a[ok], b[ok]
                first = np.full(N, N, int); idx = np.arange(len(a)); np.minimum.at(first, a, idx); np.minimum.at(first, b, idx)
                ok = (first[a] == idx) & (first[b] == idx); a, b = a[ok], b[ok]
                s = ((F[a] - F[b]) * (T[a] - T[b])).sum(1) < -1e-9; a, b = a[s], b[s]      # the swap lowers |F-T|^2 summed over both cells
                at[a], at[b] = at[b].copy(), at[a].copy(); F[a], F[b] = F[b].copy(), F[a].copy()
            rad *= 0.86
        out = np.empty(n, int); out[at[L]] = L
        return out, F, land

    def faults(F, land):
        """How abruptly the landscape changes around each cell, smoothed over a few cells and spread over the water as well."""
        m = land.reshape(ROWS, COLS).astype(float); T = blur(F.reshape(ROWS, COLS, k), m, 2.0)[0]; g = np.zeros((ROWS, COLS))
        g[:, 1:-1] += ((T[:, 2:] - T[:, :-2]) ** 2).sum(-1); g[1:-1] += ((T[2:] - T[:-2]) ** 2).sum(-1)
        ok = m.copy(); ok[[0, -1]] = 0; ok[:, [0, -1]] = 0
        for ax in (0, 1):
            for d in (1, -1): ok *= np.roll(m, d, ax)
        g = blur(np.sqrt(g)[..., None], ok, 1.6)[0][..., 0].ravel(); on = ok.ravel() > 0
        z = (g - g[on].mean()) / g[on].std(); return np.where(blur(g.reshape(ROWS, COLS, 1), ok, 1.6)[1].ravel() > 1e-3, z, 0.0)

    cell, F, land = sort(lay(np.sort(np.argsort(e, kind="stable")[:n]), pos), 40.0, 60)
    for step in (0.9, 1.3):                                  # flood the fault lines, move the places onto what is left, sort again
        height = -step * np.clip(faults(F, land), -1.5, 4) - 3.4 * np.maximum(0, e - 0.62) - 6.0 * np.exp(-edge / 1.6)
        dry = np.sort(np.argsort(-height, kind="stable")[:n]); pos = np.stack([x[cell], y[cell]], 1)
        cell, F, land = sort(lay(dry, pos), 9.0, 60)
    return cell


def kmeans(X, k, w, seed=3):
    rng = np.random.default_rng(seed); C = X[rng.choice(len(X), 1)]
    for _ in range(k - 1):
        d = ((X[:, None] - C[None]) ** 2).sum(-1).min(1) * w; C = np.vstack([C, X[np.searchsorted(np.cumsum(d) / d.sum(), rng.random())]])
    for _ in range(60):
        l = ((X[:, None] - C[None]) ** 2).sum(-1).argmin(1)
        C = np.array([np.average(X[l == i], 0, w[l == i]) if (l == i).any() else C[i] for i in range(k)])
    return l, C


# What each kind of place is called, with the standardised profile it was named from (order of MEASURES). Names follow the profile, not the
# cluster number, so they stay put when the data is refreshed. A profile that drifts too far from every name stops the build.
KINDS = {
    "Old quarters on the rails": [0.2, 0.3, 0.4, 0.0, -0.1, 0.5, 0.5, 0.8, 0.4, -0.3, 0.6, 0.3],
    "New ground": [-0.2, -0.6, 0.0, -1.2, -0.6, -1.7, -1.6, -1.2, -0.8, -0.2, -1.7, 0.4],
    "Stacked hillsides": [0.7, 0.3, 0.1, -0.4, 1.0, -0.1, -0.1, -0.8, -0.3, 1.6, -0.4, -0.2],
    "The fine mesh": [0.8, 0.3, 1.1, -0.5, 1.6, 0.2, 0.1, 0.3, 0.4, -0.4, 0.6, 0.5],
    "The open edge": [-1.9, -2.1, -1.9, -1.3, -1.5, -2.3, -2.4, -1.2, -1.2, 0.0, -1.9, 0.2],
    "The full city": [0.9, 1.3, 0.9, 0.0, 0.6, 1.1, 0.9, 1.0, 0.7, 0.0, 0.7, -0.1],
    "Leafy suburbs": [-0.6, -0.3, -0.5, 0.9, -0.5, -0.1, 0.0, -0.8, -0.1, 0.4, -0.1, -0.3],
    "Houses in the park": [-1.4, -1.4, -1.7, 2.0, -1.1, -0.4, -0.3, -0.5, -0.4, 0.2, -0.8, -0.6],
    "Far from the train": [-0.2, -0.1, 0.4, -0.4, -0.4, 0.1, 0.2, -0.9, -0.1, -0.5, 0.5, 0.3],
    "Quiet stops on the line": [-0.3, -0.4, -0.7, 0.1, -0.5, -0.3, -0.2, 0.7, -0.6, -0.5, -0.3, -0.1],
    "Scattered outskirts": [-1.3, -1.8, -1.9, -0.8, -0.9, -0.6, -0.7, -1.1, -0.5, 0.4, -1.4, -0.7],
    "Park-side city": [0.4, 0.4, -0.2, 1.4, 0.0, 0.3, 0.3, 0.8, 0.0, 0.0, 0.3, -0.1],
}


def name_kinds(C):
    P = np.array(list(KINDS.values())); D = np.sqrt((W * (C[:, None] - P[None]) ** 2).sum(-1)); out = [None] * len(C)
    for _ in range(len(C)):
        i, j = np.unravel_index(D.argmin(), D.shape)
        if D[i, j] > 0.35: raise SystemExit(f"kind {i} no longer matches any name in KINDS (closest: {list(KINDS)[j]}, {D[i, j]:.2f}); look at the profiles and rename")
        out[i] = list(KINDS)[j]; D[i] = np.inf; D[:, j] = np.inf
    return out


def labels(cell, lab, names):
    """Where to write the name of each kind: the middle of its largest solid area."""
    out = []
    for i, nm in enumerate(names):
        F = np.zeros(COLS * ROWS); F[cell[lab == i]] = 1
        for rad in (7.0, 3.5):
            B = blur(F.reshape(ROWS, COLS, 1), np.ones((ROWS, COLS)), rad)[0][..., 0]
            if B.max() > 0.5: break
        r, c = np.unravel_index(B.argmax(), B.shape); x, y = hex_xy(c, r); out.append([nm, round(float(x), 1), round(float(y), 1), int((lab == i).sum())])
    return out


def outline(rings, lat, pts=22):
    """The place's own outline, scaled into a unit box around its centre: up to `pts` vertices in the biggest ring, fewer in small ones."""
    k = math.cos(math.radians(lat)); A = np.vstack([r for _, r in rings]) * [k, 1]; lo, hi = A.min(0), A.max(0); mid = (lo + hi) / 2; s = (hi - lo).max() / 2 or 1
    out = []
    for a, ring in rings:
        p = (ring * [k, 1] - mid) / s; q = max(4, int(pts * math.sqrt(a / rings[0][0])))
        while len(p) > q:                                       # Visvalingam: drop the vertex that changes the shape least
            l, n = np.roll(p, 1, 0), np.roll(p, -1, 0)
            t = np.abs((p[:, 0] - l[:, 0]) * (n[:, 1] - l[:, 1]) - (n[:, 0] - l[:, 0]) * (p[:, 1] - l[:, 1])); drop = max(1, (len(p) - q) // 6)
            p = np.delete(p, np.argsort(t, kind="stable")[:drop], 0)
        out.append(np.round(p * 120).astype(np.int8))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--site", default="dist"); ap.add_argument("--front-door", action="store_true"); a = ap.parse_args()
    site = Path(a.site); site = site if site.is_absolute() else ROOT / site
    meta, U = load(site)
    few = [r for r in U if np.isnan(r["v"]).sum() > len(MEASURES) - MIN_MEASURES]
    if few: print(f"left out, fewer than {MIN_MEASURES} of {len(MEASURES)} measures: {len(few)} places"); U = [r for r in U if np.isnan(r["v"]).sum() <= len(MEASURES) - MIN_MEASURES]
    V = np.array([r["v"] for r in U]); city = np.array([r["city"] for r in U]); n = len(U)
    Z, stats = standardise(V, city); have = ~np.isnan(Z); Z0 = np.where(have, Z, 0.0)

    # nearest place in every other city; distance from every city, comparable whatever its number of units
    nc = len(meta); best = np.zeros((n, nc), np.float32); arg = np.zeros((n, nc), int); fair = np.zeros((n, nc), np.float32)
    H = have.astype(np.float32); Zf = Z0.astype(np.float32); w = W.astype(np.float32)
    for c in range(nc):
        J = np.nonzero(city == c)[0]; q = max(1, int(round(0.06 * len(J))) - 1)
        for s in range(0, n, 1500):
            i = slice(s, s + 1500); num = np.zeros((min(n, s + 1500) - s, len(J)), np.float32); den = num.copy()
            for f in range(len(W)):
                h = H[i, f, None] * H[J, f][None]; num += w[f] * h * (Zf[i, f, None] - Zf[J, f][None]) ** 2; den += w[f] * h
            D = np.sqrt(num / np.maximum(den, 1e-6)); own = J[None] == np.arange(s, min(n, s + 1500))[:, None]; D[own] = 9
            best[i, c] = D.min(1); arg[i, c] = J[D.argmin(1)]; fair[i, c] = np.partition(D, q, 1)[:, q]
    other = best.copy(); other[np.arange(n), city] = 9; twin = arg[np.arange(n), other.argmin(1)]; lone = other.min(1)
    steps = footpaths(Zf, H, w, city)
    fair[np.arange(n), city] = 9; kin = fair.argmin(1)
    K = np.zeros((nc, nc)); np.add.at(K, (city, kin), 1); K /= K.sum(1, keepdims=True)

    cell = landscape(Z0)
    X = Z0 * np.sqrt(W * len(W)); cw = 1 / np.bincount(city)[city]
    lab, C = kmeans(X, 12, cw); C = C / np.sqrt(W * len(W))

    names = name_kinds(C)

    out = site / "elsewhere"; (out / "data").mkdir(parents=True, exist_ok=True)
    if SRC.exists():
        for f in SRC.iterdir():
            to = out / f.name
            if f.is_file() and not f.name.startswith(".") and not to.is_symlink(): shutil.copyfile(f, to)      # links are for working on the page
    E = np.full((len(MEASURES), n), NULL, np.uint16)
    for j, m in enumerate(MEASURES):
        ok = ~np.isnan(V[:, j]); E[j, ok] = np.clip(np.round(V[ok, j] * m[4] + m[5]), 0, NULL - 1)
    fp = np.array([min(65534, r["fp"]) if r["fp"] else 0 for r in U], np.uint16)
    pop = np.array([r["pop"] for r in U], np.uint32)
    ll = np.array([[r["lat"], r["lon"]] for r in U], np.float32).T
    # little endian: pop u32, lat f32, lon f32, then u16 blocks of n: measures, footprint, cell, twin, distance to the twin * 10000
    (out / "data" / "values.bin").write_bytes(pop.astype("<u4").tobytes() + ll.astype("<f4").tobytes() + E.astype("<u2").tobytes() + fp.astype("<u2").tobytes()
        + cell.astype("<u2").tobytes() + twin.astype("<u2").tobytes() + np.round(lone * 10000).astype("<u2").tobytes())
    heads, body = [], []
    for r in U:
        o = outline(r["rings"], r["lat"]); heads.append(len(o)); heads += [len(p) for p in o]; body += o
    hb = np.array(heads, np.uint8).tobytes()
    (out / "data" / "shapes.bin").write_bytes(np.array([len(hb)], "<u4").tobytes() + hb + np.concatenate(body).astype(np.int8).tobytes())
    (out / "data" / "steps.bin").write_bytes(steps.astype("<u2").tobytes())
    # built-up surface at each satellite epoch as a share of 2020: u8 blocks of n per epoch, 0..250, 255 = not measured
    B = np.array([r["built"] or [np.nan] * 10 for r in U], float).T; share = np.clip(B / B[-1], 0, 1)
    (out / "data" / "growth.bin").write_bytes(np.where(np.isnan(share), 255, np.round(np.nan_to_num(share) * 250)).astype(np.uint8).tobytes())
    grown = [[round(float(np.nansum(B[e, city == c]) / np.nansum(B[-1, city == c])), 3) for e in range(10)] for c in range(nc)]
    index = {"v": 1, "epochs": list(range(1975, 2021, 5)), "grown": grown, "steps": steps.shape[1], "n": n, "cols": COLS, "rows": ROWS, "clip": CLIP,
             "measures": [{"id": m[0], "t": m[1], "w": round(float(w), 5), "scale": m[4], "off": m[5], "mu": round(s[0], 5), "sd": round(s[1], 5)} for m, s, w in zip(MEASURES, stats, W)],
             "cities": meta, "count": np.bincount(city).tolist(), "kin": np.round(K, 3).tolist(),
             "lone": [round(float(q), 4) for q in np.percentile(lone, [50, 90, 97, 99])],
             "kinds": {"name": names, "centre": np.round(C, 2).tolist(), "of": "".join(chr(97 + int(l)) for l in lab)},
             "id": [r["id"] for r in U], "name": [r["name"] for r in U], "g": [r["g"] for r in U],
             "en": {i: r["en"] for i, r in enumerate(U) if r["en"] and r["en"] != r["name"]}, "labels": labels(cell, lab, names)}
    (out / "data" / "index.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    if a.front_door:
        home = site / "index.html"; old = home.read_text(encoding="utf-8")
        if "data-elsewhere" not in old:       # the previous home page keeps working one level down
            (site / "cities" / "index.html").write_text(old.replace("<head>", '<head><base href="../">', 1).replace('href="#', 'href="cities/#'), encoding="utf-8")
        page = (SRC / "index.html").read_text(encoding="utf-8")
        home.write_text(page.replace('href="style.css"', 'href="elsewhere/style.css"').replace('src="app.js"', 'src="elsewhere/app.js"'), encoding="utf-8")

    # report
    G = np.full(COLS * ROWS, -1); G[cell] = np.arange(n); r, c = np.divmod(cell, COLS); ds = []
    for dc in (1,):
        j = np.where(c + dc < COLS, G[np.minimum(cell + dc, COLS * ROWS - 1)], -1); ok = j >= 0; ds.append(np.sqrt((W * (Z0[ok] - Z0[j[ok]]) ** 2).sum(1)))
    rnd = np.random.default_rng(1).permutation(n)
    print(f"{n} places. Mean distance: adjacent cells {np.concatenate(ds).mean():.2f}, random pairs {np.sqrt((W * (Z0 - Z0[rnd]) ** 2).sum(1)).mean():.2f}, best match in another city {lone.mean():.2f}")
    print("kinds:"); print("     " + " ".join(f"{i[:6]:>6}" for i in IDS))
    for i in range(len(C)): print(f"{chr(97 + i)} {int((lab == i).sum()):5d}", " ".join(f"{v:6.1f}" for v in C[i]), "|", ", ".join(f"{meta[q]['name']} {np.mean(lab[city == q] == i):.0%}" for q in np.argsort([-np.mean(lab[city == q] == i) for q in range(nc)])[:4]))
    for i in range(nc): print(meta[i]["name"], "reads most like", ", ".join(f"{meta[q]['name']} {K[i, q]:.0%}" for q in np.argsort(-K[i])[:3]))


if __name__ == "__main__": main()
