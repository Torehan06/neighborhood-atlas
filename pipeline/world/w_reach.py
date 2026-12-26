"""How many places an average resident can reach on a 10-minute walk, for one or more cities (Ankara: "ankara").

  python3 w_reach.py <slug> [more ...]      (needs numba)  ->  data/walk/<slug>.json: reach {food, cafe, bar, grocery, shops}

For every spot where people live (wcommon.residents: residential-looking OpenStreetMap buildings by floor area, the same rule in every
city; an untyped building that is itself tagged as a shop, school, office or the like is not a home) we walk outwards along the street network to WALK_M metres and count the places reached; a neighbourhood's figure is the mean over
its residents. Places outside the neighbourhood, or outside the city, count like any other.

The network is everything open to people on foot (walkable()): streets, sidewalks, crossings, footpaths, stairs, service roads and tracks;
not motorways, private roads or ways signed against walking. A home and a place each join it at the nearest point, and that short
straight stretch is part of the 800 m. Pieces of network shorter than ISLAND_M in all, cut off from the rest, are ignored.

Categories are the atlas's own (w_measure.GROUPS and OV). As in the atlas's other counts, OpenStreetMap and Overture Maps are counted
separately and the higher figure is kept, never the sum. A neighbourhood gets no value when its homes are hardly mapped: fewer than
MIN_HOMES of them, and less than MIN_FLOOR m2 of floor area per resident (a small block of large apartment buildings passes).
"""
import csv, gzip, io, json, sys, time
import numpy as np, shapely
from walk_units import setup, pbf, owner, save, raw_dir
import walknet
from wcommon import NONRES, residents, write_gz
from w_measure import GROUPS, OV

KINDS = ("food", "cafe", "bar", "grocery", "shops")
WALK_M, ISLAND_M = 800, 2000
MIN_HOMES, MIN_FLOOR = 20, 10     # mapped homes in a neighbourhood, or m2 of mapped floor area per resident
NOT_A_HOME = ("amenity", "shop", "office", "tourism", "leisure", "healthcare", "craft", "industrial")
WALK_ROADS = walknet.ROADS | {r + "_link" for r in ("trunk", "primary", "secondary", "tertiary")} | \
    {"road", "service", "track", "pedestrian", "footway", "path", "steps", "cycleway", "bridleway"}


def walkable(t):
    return (t.get("highway") in WALK_ROADS and not walknet.closed(t) and t.get("motorroad") != "yes" and t.get("indoor") != "yes"
            and t.get("foot") not in ("no", "use_sidepath"))


def network(ways):
    """(edge ends, polylines in metres, number of nodes), without the small cut-off pieces."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    ix, ends, lines = {}, [], []
    for _, a, b, L in walknet.split_at_shared([w for w in ways if walkable(w[0])]):
        ends.append((ix.setdefault(a, len(ix)), ix.setdefault(b, len(ix)))); lines.append(L)
    ends = np.array(ends); size = np.array([walknet.length(L) for L in lines])
    lab = connected_components(coo_matrix((np.ones(len(ends)), ends.T), (len(ix), len(ix))), directed=False)[1][ends[:, 0]]
    keep = np.bincount(lab, weights=size)[lab] >= ISLAND_M
    return ends[keep], [L for L, k in zip(lines, keep) if k], len(ix)


def snap(P, lines, tree):
    """Nearest edge of each point, metres along it, metres to it."""
    pts = shapely.points(P); (qi, e), off = tree.query_nearest(pts, return_distance=True, all_matches=False)
    return e, shapely.line_locate_point(lines[e], pts[qi]), off


def counter():
    import numba as nb

    @nb.njit(cache=True)
    def push(hd, hn, m, d, n):
        i = m
        while i > 0:
            p = (i - 1) >> 1
            if hd[p] <= d: break
            hd[i] = hd[p]; hn[i] = hn[p]; i = p
        hd[i] = d; hn[i] = n
        return m + 1

    @nb.njit(cache=True)
    def pop(hd, hn, m):
        m -= 1; d = hd[m]; n = hn[m]; i = 0
        while True:
            c = 2 * i + 1
            if c >= m: break
            if c + 1 < m and hd[c + 1] < hd[c]: c += 1
            if hd[c] >= d: break
            hd[i] = hd[c]; hn[i] = hn[c]; i = c
        hd[i] = d; hn[i] = n
        return m

    @nb.njit(parallel=True, cache=True)
    def run(ea, eb, el, start, nbr, nedge, pstart, ppos, poff, pbits, oe, opos, ooff, limit, nbits, threads):
        N = len(start) - 1; out = np.zeros((len(oe), nbits), np.int32)
        for w in nb.prange(threads):
            dist = np.full(N, np.inf); hd = np.empty(1 << 20); hn = np.empty(1 << 20, np.int64); seen = np.empty(N, np.int64)
            stamp = np.full(len(el), -1)
            for o in range(w, len(oe), threads):
                m = 0; ns = 0; e0 = oe[o]
                for n, d in ((ea[e0], ooff[o] + opos[o]), (eb[e0], ooff[o] + el[e0] - opos[o])):
                    if d <= limit and d < dist[n]:
                        if dist[n] == np.inf: seen[ns] = n; ns += 1
                        dist[n] = d; m = push(hd, hn, m, d, n)
                while m:
                    d = hd[0]; u = hn[0]; m = pop(hd, hn, m)
                    if d > dist[u]: continue
                    for k in range(start[u], start[u + 1]):
                        v = nbr[k]; q = d + el[nedge[k]]
                        if q <= limit and q < dist[v]:
                            if dist[v] == np.inf: seen[ns] = v; ns += 1
                            dist[v] = q; m = push(hd, hn, m, q, v)
                for s in range(-1, ns):                       # the home's own edge first, then every edge at a reached node
                    lo, hi = (0, 1) if s < 0 else (start[seen[s]], start[seen[s] + 1])
                    for k in range(lo, hi):
                        e = e0 if s < 0 else nedge[k]
                        if stamp[e] == o: continue
                        stamp[e] = o
                        for p in range(pstart[e], pstart[e + 1]):
                            r = min(dist[ea[e]] + ppos[p], dist[eb[e]] + el[e] - ppos[p])
                            if e == e0: r = min(r, ooff[o] + abs(ppos[p] - opos[o]))
                            if r + poff[p] <= limit:
                                for b in range(nbits):
                                    if (pbits[p] >> b) & 1: out[o, b] += 1
                for s in range(ns): dist[seen[s]] = np.inf
        return out
    return run


def reach_counts(ends, lines, n_nodes, homes, places, bits, nbits, limit=WALK_M):
    """For each home, how many places of each kind (a bit mask per place) are within `limit` metres on foot."""
    import numba as nb
    geo = shapely.linestrings(np.vstack(lines), indices=np.repeat(np.arange(len(lines)), [len(L) for L in lines])); tree = shapely.STRtree(geo)
    el = shapely.length(geo); pe, pp, po = snap(places, geo, tree); he, hp, ho = snap(homes, geo, tree)
    k = np.argsort(pe, kind="stable"); pstart = np.searchsorted(pe[k], np.arange(len(el) + 1))
    src = np.concatenate([ends[:, 0], ends[:, 1]]); dst = np.concatenate([ends[:, 1], ends[:, 0]]); j = np.argsort(src, kind="stable")
    start = np.searchsorted(src[j], np.arange(n_nodes + 1))
    return counter()(ends[:, 0].astype(np.int64), ends[:, 1].astype(np.int64), el, start, dst[j].astype(np.int64), np.tile(np.arange(len(el)), 2)[j],
                     pstart, pp[k], po[k], bits[k].astype(np.int64), he.astype(np.int64), hp, ho, float(limit), nbits, nb.get_num_threads())


def read_osm(slug, box, xy):
    """Buildings that may be homes (written to homes.npz for wcommon.residents) and places, from the extract."""
    import osmium
    wkb = osmium.geom.WKBFactory(); x0, y0, x1, y1 = box; B, shapes, P, at = [], [], [], []
    for o in osmium.FileProcessor(str(pbf(slug))).with_areas().with_filter(osmium.filter.KeyFilter("amenity", "shop", "building")):
        t = o.tags
        if isinstance(o, osmium.osm.Node): g = wkb.create_point(o) if o.location.valid() else None
        elif isinstance(o, osmium.osm.Area):
            try: g = wkb.create_multipolygon(o)
            except RuntimeError: continue                     # broken outline
        else: continue
        if g is None: continue
        kind = t.get("building")
        if isinstance(o, osmium.osm.Area) and kind not in (None, "no"):
            if kind == "yes" and any(t.get(k) not in (None, "no") for k in NOT_A_HOME): kind = "commercial"       # an untyped building that is itself a mall, school, office ...
            try: lv = float(t.get("building:levels", "").split(";")[0])
            except ValueError: lv = np.nan
            B.append((lv if 0 < lv < 200 else np.nan, kind)); shapes.append(g)
        for k in ("amenity", "shop"):                         # the atlas's rule: a feature counts under its first key
            v = t.get(k)
            if v and v not in ("no", "yes", "vacant"): P.append((k, v)); at.append(g); break
    G = shapely.from_wkb(shapes); C = shapely.get_coordinates(shapely.centroid(G))
    area = shapely.area(shapely.transform(G, lambda p: xy(p[:, 0], p[:, 1]))); d = raw_dir(slug) / "osm"; d.mkdir(exist_ok=True)
    np.savez_compressed(d / "homes.npz", lat=C[:, 1], lon=C[:, 0], area=area, lv=np.array([b[0] for b in B]), kind=np.array([b[1] for b in B]))
    Q = shapely.get_coordinates(shapely.centroid(shapely.from_wkb(at))); k = (Q[:, 0] >= x0) & (Q[:, 0] <= x1) & (Q[:, 1] >= y0) & (Q[:, 1] <= y1)
    return xy(Q[k, 0], Q[k, 1]), [p for p, i in zip(P, k) if i]


def read_overture(slug, box, xy):
    """Overture places, w_overture.py's filter, but reaching far enough past the city limits for an 800 m walk."""
    f = raw_dir(slug) / "places-walk.csv.gz"
    if not f.exists():
        import pyarrow.parquet as pq
        t = pq.read_table(raw_dir(slug) / "places-walk.parquet", columns=["geometry", "confidence", "operating_status", "basic_category", "taxonomy"]).to_pylist()
        rows = []
        for r, g in zip(t, shapely.from_wkb([r["geometry"] for r in t])):
            if (r["confidence"] or 0) < 0.5 or r["operating_status"] == "permanently_closed": continue
            tx = r["taxonomy"] or {}; h = tx.get("hierarchy") or []
            rows.append((f"{g.y:.5f}", f"{g.x:.5f}", h[0] if h else "", r["basic_category"] or "", tx.get("primary") or ""))
        rows.sort(); b = io.StringIO(); w = csv.writer(b, lineterminator="\n"); w.writerow(["lat", "lon", "root", "basic", "primary"]); w.writerows(rows)
        write_gz(f, b.getvalue())
    x0, y0, x1, y1 = box
    with gzip.open(f, "rt", encoding="utf-8") as fh: R = [r for r in csv.DictReader(fh) if x0 <= float(r["lon"]) <= x1 and y0 <= float(r["lat"]) <= y1]
    return xy([float(r["lon"]) for r in R], [float(r["lat"]) for r in R]), R


def main(slug):
    from w_junctions import osm_date
    t0 = time.time(); c, U, xy, polys = setup(slug); x0, y0, x1, y1 = shapely.total_bounds([u["geometry"] for u in U])
    k = 0.018; box = (x0 - k, y0 - k, x1 + k, y1 + k)
    OP, okv = read_osm(slug, box, xy); VP, orow = read_overture(slug, box, xy)
    bits = np.concatenate([[sum(int(bool(GROUPS[g](*kv))) << i for i, g in enumerate(KINDS)) for kv in okv],
                           [sum(int(bool(OV[g](r))) << (i + len(KINDS)) for i, g in enumerate(KINDS)) for r in orow]]).astype(np.int64)
    P = np.vstack([OP, VP]); P, bits = P[bits > 0], bits[bits > 0]
    b = np.load(raw_dir(slug) / "osm" / "homes.npz"); home = np.array([q not in NONRES for q in b["kind"]]) & (b["area"] >= 30) & (b["area"] <= 20000)
    n_home = np.bincount((o := owner(xy(b["lon"][home], b["lat"][home]), polys))[o >= 0], minlength=len(U))
    R = residents(c, U, buildings="homes.npz", min_homes=1); H = np.column_stack([R["x"], R["y"]])
    print(f"{slug}: {len(H):,} home cells, {len(P):,} places, read in {time.time() - t0:.0f}s", flush=True)
    ends, lines, n = network(walknet.read_ways(pbf(slug), xy))
    N = reach_counts(ends, lines, n, H, P, bits, 2 * len(KINDS))
    M = np.column_stack([np.bincount(R["own"], weights=R["w"] * N[:, j], minlength=len(U)) for j in range(N.shape[1])]); q = len(KINDS)
    best = np.maximum(M[:, :q], M[:, q:]); val, none = {}, 0
    for i, u in enumerate(U):
        ok = u["pop"] > 0 and n_home[i] > 0 and (n_home[i] >= MIN_HOMES or R["floor"][i] >= MIN_FLOOR * u["pop"]); none += not ok
        val[u["id"]] = {"reach": {g: int(round(best[i, j])) for j, g in enumerate(KINDS)} if ok else None}
    save(slug, {"osm": osm_date(pbf(slug)), "overture": "2026-12-16.0"}, val)
    print(f"{slug}: {len(ends):,} network edges; {none} of {len(U)} units without a value; {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    for s in sys.argv[1:]: main(s)
