"""Canada: Elections Canada poll-by-poll results spread over the city's units by area.

  federal 2021 (2013 representation order) and 2025 (2023 order): official poll results ("pollresults_resultatsbureau<province>.zip")
  with the matching polling-division boundaries (Elections Canada / Natural Resources Canada). Defines canada(c, U) for w_elections.main().
"""
import csv, io, re, sys, zipfile
from collections import defaultdict
import numpy as np, shapely
from pyproj import Transformer
from wcommon import ROOT, get

CA = {"User-Agent": "neighborhood-atlas data pipeline"}
EC = "https://www.elections.ca/res/"
FED = [  # id, label, date, results zip, boundary zip, boundary url
    ("fed21", "2021 federal election", 2021.72, "pr2021_35.zip", "PD_CA_2021_EN.zip",
     EC + "rep/off/ovr2021app/53/data_donnees/pollresults_resultatsbureau35.zip",
     "https://ftp.maps.canada.ca/pub/elections_elections/Electoral-districts_Circonscription-electorale/Elections_Canada_2021/PD_CA_2021_EN.zip"),
    ("fed25", "2025 federal election", 2025.32, "pr2025_35.zip", "PD_2025_SHP.zip",
     "https://www.elections.ca/res/rep/off/ovrGE45/62/data_donnees/pollresults_resultatsbureau35.zip",
     EC + "cir/mapsCorner/vector/PollingDivisionBoundaries_2025_SHP.zip"),
]
PARTY = {"Liberal": "Liberal", "Conservative": "Conservative", "NDP-New Democratic Party": "NDP", "Green Party": "Green",
         "People's Party - PPC": "PPC", "Bloc Québécois": "Bloc"}
COL = {"Liberal": "#d71920", "Conservative": "#1a4782", "NDP": "#f37021", "Green": "#3d9b35", "Bloc": "#33b2cc", "PPC": "#4b306a", "Other": "#999999"}


def _base(s):
    m = re.match(r"\s*(\d+)", s or ""); return int(m.group(1)) if m else None


def _polls(zpath, fed):
    """{poll string: {"rej", "el", "void", "merge", "v": {party: votes}}} for one electoral district."""
    z = zipfile.ZipFile(zpath); name = next(n for n in z.namelist() if n.endswith(f"{fed}.csv"))
    rd = csv.reader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig")); h = next(rd)
    ix = lambda p: next(i for i, x in enumerate(h) if x.startswith(p))
    ip, iv, inp, im, ir, ie, ia, ic = ix("Polling"), ix("Void"), ix("No Poll"), next(i for i, x in enumerate(h) if x.startswith(("Combined", "Merge"))), \
        next(i for i, x in enumerate(h) if x.startswith("Rejected")), next(i for i, x in enumerate(h) if x.startswith("Electors")), \
        ix("Political Affiliation Name_English"), len(h) - 1
    P = {}
    for r in rd:
        if len(r) < len(h): continue
        d = P.setdefault(r[ip].strip(), {"rej": int(r[ir] or 0), "el": int(r[ie] or 0), "void": "Y" in (r[iv], r[inp]),
                                         "merge": _base(r[im]), "name": r[ip + 1], "v": defaultdict(int)})
        d["v"][PARTY.get(r[ia], "Other")] += int(r[ic] or 0)
    return P


def _federal(U, raw, spec, tr_ug):
    eid, label, date, rz, bz, rurl, burl = spec
    A = get(rurl, raw / rz, headers=CA); B = get(burl, raw / bz, headers=CA)
    from adapters import read_shp
    ug, ids, tree, hull = tr_ug
    shp = read_shp(str(B), enc="utf-8", keep=lambda r: r["FED_NUM"].startswith("35"))
    byed = defaultdict(list)
    for r, g in shp:
        if g is not None and not g.is_empty: byed[r["FED_NUM"]].append((r, g))
    del shp
    # electoral districts that overlap the city
    eds = {}
    for ed, L in byed.items():
        a = sum(g.area for _, g in L); ov = sum(g.intersection(hull).area for _, g in L if g.intersects(hull))
        if ov / a > 0.05: eds[ed] = ov / a
    acc = defaultdict(lambda: defaultdict(float)); rv = defaultdict(lambda: [0.0, 0.0])
    off = defaultdict(lambda: defaultdict(float)); tot = defaultdict(float)   # official sums over mostly-Toronto ridings
    cov = {"adv_unplaced": 0, "polls_noshape": 0, "polls": 0}; edtot = {}
    for ed, frac in sorted(eds.items()):
        P = _polls(A, ed); L = byed[ed]
        shapes = defaultdict(list); advof = defaultdict(set)
        for r, g in L:
            shapes[int(r["PD_NUM"])].append(g); advof[int(r["ADV_POLL_N"] or 0)].add(int(r["PD_NUM"]))
        # merged polls: votes of "No. x" cover the merged ones too; share them over the members by electors
        reg = {k: v for k, v in P.items() if _base(k) in shapes and not k.startswith("S/R")}
        grp = defaultdict(list); par = {}
        for k, v in reg.items(): par[_base(k)] = _base(k)
        def find(x):
            while par.get(x, x) != x: x = par[x]
            return x
        for k, v in reg.items():
            if v["merge"] in par and not v["void"]: par[find(_base(k))] = find(v["merge"])
        cell = defaultdict(lambda: {"el": 0, "v": defaultdict(float), "rej": 0})    # per polling division base number
        for k, v in reg.items():
            cell[_base(k)]["el"] += v["el"]
        for k, v in reg.items():
            if v["void"] and not any(v["v"].values()): continue
            if any(v["v"].values()) or v["rej"]: grp[find(_base(k))].append(k)
        for rt, ks in grp.items():
            members = [b for b in {_base(k) for k in reg} if find(b) == rt and b in shapes]
            w = np.array([cell[b]["el"] for b in members], float)
            w = w / w.sum() if w.sum() > 0 else np.full(len(members), 1 / len(members))
            for k in ks:
                v = reg[k]
                for b, wi in zip(members, w):
                    cell[b]["rej"] += wi * v["rej"]
                    for p, n in v["v"].items(): cell[b]["v"][p] += wi * n
        # advance polls: spread over the polling divisions they serve (the ADV_POLL_N of the boundary file), by electors
        for k, v in P.items():
            b = _base(k)
            if k.startswith("S/R") or b is None or b in shapes or not (b in advof and b >= 600): continue
            if not any(v["v"].values()): continue
            serves = [d for d in advof[b] if d in cell]
            if not serves: cov["adv_unplaced"] += sum(v["v"].values()); continue
            w = np.array([cell[d]["el"] for d in serves], float)
            w = w / w.sum() if w.sum() > 0 else np.full(len(serves), 1 / len(serves))
            for d, wi in zip(serves, w):
                cell[d]["rej"] += wi * v["rej"]
                for p, n in v["v"].items(): cell[d]["v"][p] += wi * n
        # to units by area overlap
        for b, c in cell.items():
            cov["polls"] += 1
            g = shapely.make_valid(shapely.union_all(shapes[b])); a = g.area
            if a <= 0: continue
            for j in tree.query(g, predicate="intersects"):
                w = g.intersection(ug[j]).area / a
                if w <= 0: continue
                u = ids[j]; rv[u][0] += w * c["el"]; rv[u][1] += w * (sum(c["v"].values()) + c["rej"])
                for p, n in c["v"].items(): acc[u][p] += w * n
        # official sums
        ot = defaultdict(float)
        for k, v in P.items():
            for p, n in v["v"].items(): ot[p] += n
        edtot[ed] = (frac, dict(ot), sum(sum(c["v"].values()) for c in cell.values()), {p: sum(c["v"].get(p, 0) for c in cell.values()) for p in COL})
    return acc, rv, edtot, cov


def canada(c, U):
    raw = ROOT / "data" / "raw" / "world" / "ca_votes"; raw.mkdir(parents=True, exist_ok=True)
    tr = Transformer.from_crs(4326, 3347, always_xy=True)
    proj = lambda g: shapely.transform(g, lambda a: np.column_stack(tr.transform(a[:, 0], a[:, 1])))
    ids = [u["id"] for u in U]; ug = [shapely.make_valid(proj(u["geometry"])) for u in U]
    ctx = (ug, ids, shapely.STRtree(ug), shapely.union_all(ug))
    E, M = [], defaultdict(dict)
    for spec in FED:
        acc, rv, edtot, cov = _federal(U, raw, spec, ctx)
        E.append({"id": spec[0], "label": spec[1], "kind": "fed", "date": spec[2]})
        for uid, d in acc.items():
            t = sum(d.values())
            if t >= 100 and rv[uid][0] > 0:
                M[uid][spec[0]] = [round(100 * rv[uid][1] / rv[uid][0], 1), round(rv[uid][0]),
                                   {k: round(100 * x / t, 1) for k, x in sorted(d.items(), key=lambda kv: -kv[1]) if x > 0}]
        # report: unit totals against official riding totals
        T = defaultdict(float)
        for d in acc.values():
            for p, n in d.items(): T[p] += n
        mostly = {e: v for e, v in edtot.items() if v[0] >= 0.5}
        off = defaultdict(float); placed = defaultdict(float)
        for e, (fr, ot, pl, plp) in mostly.items():
            for p, n in ot.items(): off[p] += n
            for p, n in plp.items(): placed[p] += n
        so, st, sp = sum(off.values()), sum(T.values()), sum(placed.values())
        print(f"  {spec[0]}: {len(edtot)} ridings touch the city ({len(mostly)} mostly inside); {cov}")
        print(f"    official valid votes in mostly-inside ridings {so:,.0f}; polls+advance placed {sp:,.0f} ({100 * sp / so:.1f}%); in units {st:,.0f}")
        for p in COL:
            if off.get(p) or T.get(p): print(f"    {p:13s} official {100 * off.get(p, 0) / so:5.1f}%  units {100 * T.get(p, 0) / st:5.1f}%   votes {off.get(p, 0):>9,.0f} / {T.get(p, 0):>9,.0f}")
    g = lambda m, e, p: m[e][2].get(p, 0) if e in m else None
    D = {}
    for uid, m in M.items():
        l25, l21 = g(m, "fed25", "Liberal"), g(m, "fed21", "Liberal")
        D[uid] = {"lib25": l25, "libchg": round(l25 - l21, 1) if l25 is not None and l21 is not None else None}
    ids2 = [e["id"] for e in E]
    return {"elections": E, "colors": COL,
            "series": [{"n": p, "c": COL[p], "ids": ids2, "parties": [p]} for p in ("Liberal", "Conservative", "NDP", "Green", "PPC")],
            "series_note": "share of valid votes in the federal general elections",
            "derived": [{"id": "lib25", "label": "Liberal share, 2025", "fmt": "pct"},
                        {"id": "libchg", "label": "Change in the Liberal vote 2021→25", "fmt": "pp", "div": 10}],
            "m": dict(M), "d": D,
            "source": ("Elections Canada official poll-by-poll results (2021 on the 2013 representation order, 2025 on the 2023 order) with Elections "
                       "Canada's polling-division boundaries for the same order, spread over neighbourhoods by area; ridings that touch the city only. "
                       "Advance-poll votes are shared among the polling divisions each advance poll serves (the advance-poll number in the boundary file), "
                       "in proportion to their electors on the list; polls merged for counting are shared the same way. Mobile polls and special-ballot "
                       "(mail and out-of-riding) votes have no place and are left out, so turnout (ballots cast over electors on the list) is "
                       "lower than the official figure. Shares are of valid votes.")}
