"""The walkable street network of one city, read from an OpenStreetMap extract, and its real junctions.

Used by w_junctions.py (junctions per km2 of built-up area) and w_reach.py (places within a 10-minute walk). One set of rules for every
city, Ankara included.

Junctions are counted on *streets*: public roads (motorways, slip roads and car-only roads left out), pedestrian streets, alleys,
footpaths and stairs. A street stands for its own sidewalks, so a sidewalk or crossing mapped as a line of its own is dropped, whether it
is tagged as one or merely runs along a road (`alongside`). What is left is cleaned in this order:
  1. a footpath that ended on a dropped sidewalk is joined to the road behind it (SNAP_M), as it would be where no sidewalk is mapped;
  2. footpaths and stairs that lead nowhere (building entrances, garden paths) are removed: they connect nothing;
  3. points that belong to one junction are merged: the ring of a roundabout, the edge of a small square, points within MERGE_M of
     each other, and the two carriageways of a divided road (DUAL_M);
  4. what remains is a junction when streets leave it in three or more directions. Two lines leaving side by side (the carriageways of a
     divided road) are one direction.
"""
import math
from collections import defaultdict
import numpy as np, shapely

ROADS = {"trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street"}
PATHS = {"footway", "path", "steps"}
NOT_A_STREET = {"sidewalk", "crossing", "traffic_island", "access_aisle", "link"}      # footway=* / path=*
HALF_WIDTH = {"trunk": 20, "primary": 20, "secondary": 20, "tertiary": 15}             # a sidewalk is this close to its road's centre line, m
SIDE_M, SIDE_SHARE, SIDE_DEG = 10, 0.75, 25     # other roads; share of the path's length; largest angle between path and road
SNAP_M, MERGE_M, DUAL_M, SQUARE_M = 25, 15, 40, 150
ARM_FROM, ARM_TO, ARM_DEG = 15, 45, 30          # direction of an arm: from 15 to 45 m along it; closer than 30 degrees is one direction
YES = {"yes", "designated", "permissive", "public", "destination"}


def closed(t):
    """No public access on foot."""
    return t.get("foot") not in YES and (t.get("access") in ("private", "no") or t.get("foot") == "private")


def read_ways(pbf, xy):
    """Every highway=* way: (tags, node ids, coordinates in metres). Nodes outside the extract are cut off."""
    import osmium
    out = []
    for w in osmium.FileProcessor(str(pbf), osmium.osm.NODE | osmium.osm.WAY).with_locations().with_filter(osmium.filter.KeyFilter("highway")):
        if not w.is_way(): continue
        nd = [(n.ref, n.lon, n.lat) for n in w.nodes if n.location.valid()]
        if w.tags.get("oneway") == "-1": nd.reverse()                                       # so that one-way always runs along the line
        if len(nd) >= 2: out.append((dict(w.tags), [n[0] for n in nd], [n[1] for n in nd], [n[2] for n in nd]))
    n = np.cumsum([0] + [len(o[1]) for o in out])
    P = xy(np.concatenate([o[2] for o in out]), np.concatenate([o[3] for o in out]))
    return [(t, ids, P[a:b]) for (t, ids, _, _), a, b in zip(out, n[:-1], n[1:])]


def street_kind(t):
    """'road', 'pedestrian', 'path', 'square' (a pedestrian area), 'side' (a tagged sidewalk or crossing) or None."""
    hw = t.get("highway")
    if closed(t) or t.get("motorroad") == "yes" or t.get("indoor") == "yes": return None
    if hw in ("pedestrian", "footway") and t.get("area") == "yes": return "square"
    if t.get("area") == "yes": return None
    if hw in ROADS or (hw == "service" and t.get("service") == "alley"): return "road"
    if hw == "pedestrian": return "pedestrian"
    if hw in PATHS:
        if t.get("footway") in NOT_A_STREET or t.get("path") in NOT_A_STREET: return "side"
        return None if t.get("foot") == "no" else "path"
    return None


FLIP = {False: False, True: "back", "back": True}      # one-way flag of an edge whose polyline is reversed


class Graph:
    """Undirected multigraph. An edge is (node, node, polyline in metres, kind, one-way: False, True or "back")."""
    def __init__(self): self.pos, self.adj, self.edges, self._id = {}, defaultdict(set), {}, 0
    def add(self, a, b, line, kind, oneway=False):
        self._id += 1; self.edges[self._id] = (a, b, line, kind, oneway); self.adj[a].add(self._id); self.adj[b].add(self._id)
        self.pos[a], self.pos[b] = line[0], line[-1]; return self._id
    def drop(self, e):
        a, b = self.edges.pop(e)[:2]; self.adj[a].discard(e); self.adj[b].discard(e)
    def degree(self, n): return sum(2 if self.edges[e][0] == self.edges[e][1] else 1 for e in self.adj[n])


def split_at_shared(ways):
    """Cut ways where they meet: yields (way index, node id a, node id b, polyline)."""
    use = defaultdict(int)
    for _, ids, _ in ways:
        for i, n in enumerate(ids): use[n] += 2 if i in (0, len(ids) - 1) else 1
    for k, (_, ids, P) in enumerate(ways):
        s = 0
        for i in range(1, len(ids)):
            if i == len(ids) - 1 or use[ids[i]] >= 2:
                yield k, ids[s], ids[i], P[s:i + 1]; s = i


def length(L): return float(np.hypot(*np.diff(L, axis=0).T).sum())


def sample(L, step):
    """Points every `step` metres along a polyline, and the line's direction (degrees, 0-180) there."""
    d = np.hypot(*np.diff(L, axis=0).T); c = np.concatenate([[0], np.cumsum(d)])
    if c[-1] == 0: return L[:1], np.zeros(1)
    s = np.linspace(0, c[-1], max(2, int(c[-1] // step) + 1)); s = (s[:-1] + s[1:]) / 2
    k = np.clip(np.searchsorted(c, s, side="right") - 1, 0, len(d) - 1)
    v = L[k + 1] - L[k]
    return np.column_stack([np.interp(s, c, L[:, 0]), np.interp(s, c, L[:, 1])]), np.degrees(np.arctan2(v[:, 1], v[:, 0])) % 180


def alongside(lines, road_seg, road_deg, road_w):
    """For each path line: does it run along a road, close enough to be that road's sidewalk?"""
    if not lines or not len(road_seg): return np.zeros(len(lines), bool)
    S = [sample(L, 5) for L in lines]
    own = np.repeat(np.arange(len(S)), [len(s[0]) for s in S]); P = np.vstack([s[0] for s in S]); A = np.concatenate([s[1] for s in S])
    qi, ri = shapely.STRtree(road_seg).query(shapely.points(P), predicate="dwithin", distance=max(HALF_WIDTH.values()))
    d = shapely.distance(shapely.points(P[qi]), road_seg[ri]); da = np.abs(A[qi] - road_deg[ri]); da = np.minimum(da, 180 - da)
    ok = np.zeros(len(P), bool); ok[qi[(d <= road_w[ri]) & (da <= SIDE_DEG)]] = True
    return np.bincount(own, weights=ok, minlength=len(S)) / np.bincount(own, minlength=len(S)) >= SIDE_SHARE


def street_graph(ways):
    kinds = [street_kind(t) for t, _, _ in ways]
    use = [(w, k) for w, k in zip(ways, kinds) if k in ("road", "pedestrian", "path", "side")]
    pieces = [(a, b, L, use[k][1], use[k][0][0]) for k, a, b, L in split_at_shared([w for w, _ in use])]
    seg, deg, wid = [], [], []
    for a, b, L, k, t in pieces:
        if k != "road": continue
        v = np.diff(L, axis=0); m = np.hypot(v[:, 0], v[:, 1]) > 0
        seg += list(shapely.linestrings(np.stack([L[:-1][m], L[1:][m]], axis=1))); deg += list(np.degrees(np.arctan2(v[m, 1], v[m, 0])) % 180)
        wid += [HALF_WIDTH.get(t.get("highway"), SIDE_M)] * int(m.sum())
    seg, deg, wid = np.array(seg, object), np.array(deg), np.array(wid, float)
    paths = [i for i, p in enumerate(pieces) if p[3] == "path" and p[4].get("highway") != "steps"]
    side = np.array([p[3] == "side" for p in pieces]); side[paths] |= alongside([pieces[i][2] for i in paths], seg, deg, wid)
    G = Graph(); touched = set()
    for p, s in zip(pieces, side):
        a, b, L, k, t = p
        if s: touched |= {a, b}; continue
        G.add(a, b, L, k, t.get("oneway") in ("yes", "-1", "1") or t.get("junction") == "roundabout")
    # 1. paths that ended on a dropped sidewalk join the road behind it
    loose = [n for n in touched if n in G.pos and G.adj[n] and all(G.edges[e][3] == "path" for e in G.adj[n])]
    road = [(e, shapely.LineString(v[2])) for e, v in G.edges.items() if v[3] != "path"]
    if loose and road:
        P = shapely.points(np.array([G.pos[n] for n in loose])); rl = np.array([r[1] for r in road], object)
        (qi, ri), d = shapely.STRtree(rl).query_nearest(P, max_distance=SNAP_M, return_distance=True, all_matches=False)
        cuts = defaultdict(list)
        for q, r in zip(qi, ri): cuts[road[r][0]].append((float(rl[r].project(P[q])), loose[q]))
        for e, cs in cuts.items():
            a, b, L, k, ow = G.edges[e]; G.drop(e); c = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(L, axis=0).T))])
            last_n, last_s = a, 0.0
            for j, (s, n) in enumerate(sorted(cs, key=lambda x: x[0])):
                q = np.array([np.interp(s, c, L[:, 0]), np.interp(s, c, L[:, 1])]); m = ("cut", e, j)
                inner = L[(c > last_s) & (c < s)]
                G.add(last_n, m, np.vstack([G.pos[last_n] if last_n != a else L[0], inner, q]), k, ow)
                G.add(n, m, np.vstack([G.pos[n], q]), "path"); last_n, last_s = m, s
            G.add(last_n, b, np.vstack([G.pos[last_n], L[c > last_s] if last_s < c[-1] else L[-1:]]), k, ow)
    # 2. paths that lead nowhere
    stack = [n for n in list(G.adj) if G.degree(n) == 1]
    while stack:
        n = stack.pop()
        if G.degree(n) != 1: continue
        e = next(iter(G.adj[n])); a, b, _, k, _ = G.edges[e]
        if k != "path": continue
        G.drop(e); o = b if a == n else a
        if G.degree(o) == 1: stack.append(o)
    # join the pieces of one street: nodes where only two ends meet are not junctions
    for n in list(G.adj):
        if len(G.adj[n]) != 2: continue
        e, f = G.adj[n]; a, b, L, k, o = G.edges[e]; c, d, M, k2, o2 = G.edges[f]
        if a == b or c == d: continue
        if a == n: a, b, L, o = b, a, L[::-1], FLIP[o]
        if d == n: c, d, M, o2 = d, c, M[::-1], FLIP[o2]
        G.drop(e); G.drop(f); G.add(a, d, np.vstack([L, M[1:]]), k if k == k2 else ("road" if "road" in (k, k2) else k), o if o == o2 else False)
    return G


def heading(L, a=ARM_FROM, b=ARM_TO):
    """Direction (degrees, 0-360) of a polyline between a and b metres from its start; short lines use what they have."""
    c = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(L, axis=0).T))])
    b = min(b, c[-1]); a = min(a, b / 2)
    p = [np.array([np.interp(s, c, L[:, 0]), np.interp(s, c, L[:, 1])]) for s in (a, b)]; v = p[1] - p[0]
    return math.degrees(math.atan2(v[1], v[0])) % 360


def turn(a, b): return abs((a - b + 180) % 360 - 180)


def directions(h):
    """How many different directions there are in a list of headings: neighbours closer than ARM_DEG are one."""
    h = sorted(h)
    if len(h) < 2: return len(h)
    return max(1, sum((h[(i + 1) % len(h)] - h[i]) % 360 >= ARM_DEG for i in range(len(h))))


def junctions(ways):
    """Coordinates (n x 2, metres) of the real junctions."""
    G = street_graph(ways)
    nodes = [n for n in G.adj if G.degree(n) >= 3]; ix = {n: i for i, n in enumerate(nodes)}; par = list(range(len(nodes)))
    def find(i):
        while par[i] != i: par[i] = par[par[i]]; i = par[i]
        return i
    def join(i, j): par[find(i)] = find(j)
    # one ring = one junction; a small square is one junction too
    for t, ids, P in ways:
        ring = t.get("junction") in ("roundabout", "circular") or street_kind(t) == "square"
        if ring and max(np.ptp(P[:, 0]), np.ptp(P[:, 1])) <= SQUARE_M:
            on = [ix[n] for n in ids if n in ix]
            for i in on[1:]: join(on[0], i)
    if not nodes: return np.zeros((0, 2))
    P = np.array([G.pos[n] for n in nodes]); pts = shapely.points(P)
    for i, j in shapely.STRtree(pts).query(pts, predicate="dwithin", distance=MERGE_M).T:
        if i < j: join(i, j)
    # the two carriageways of a divided road: opposite one-way roads joined by a short link
    ow = defaultdict(list)
    for e, (a, b, L, k, o) in G.edges.items():
        if not o or k != "road": continue
        at_a, at_b = heading(L, 0, 30), (heading(L[::-1], 0, 30) + 180) % 360               # direction of the line at each end
        for n, h in ((a, at_a), (b, at_b)):
            if n in ix: ow[n].append((h + 180) % 360 if o == "back" else h)
    for a, b, L, k, o in G.edges.values():
        if a in ow and b in ow and a != b and length(L) <= DUAL_M and any(turn(x, y) >= 150 for x in ow[a] for y in ow[b]): join(ix[a], ix[b])
    arms = defaultdict(list)
    for a, b, L, _, _ in G.edges.values():
        ia, ib = ix.get(a), ix.get(b)
        ra, rb = (None if ia is None else find(ia)), (None if ib is None else find(ib))
        if ra is not None and ra == rb and length(L) <= SQUARE_M: continue                  # inside the junction
        if ra is not None: arms[ra].append(heading(L))
        if rb is not None: arms[rb].append(heading(L[::-1]))
    mem = defaultdict(list)
    for i in range(len(nodes)): mem[find(i)].append(i)
    return np.array([P[m].mean(0) for r, m in sorted(mem.items()) if directions(arms[r]) >= 3]).reshape(-1, 2)
