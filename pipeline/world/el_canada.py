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
FED = [  # id, label, date, results zip, boundary zip, results url, boundary url
    ("fed15", "2015 federal election", 2015.80, "pr2015_35.zip", "PD_CA_2021_EN.zip",
     EC + "rep/off/ovr2015app/41/data_donnees/pollresults_resultatsbureau35.zip",
     "https://ftp.maps.canada.ca/pub/elections_elections/Electoral-districts_Circonscription-electorale/Elections_Canada_2021/PD_CA_2021_EN.zip"),
    ("fed19", "2019 federal election", 2019.80, "pr2019_35.zip", "PD_CA_2021_EN.zip",
     EC + "rep/off/ovr2019app/51/data_donnees/pollresults_resultatsbureau35.zip",
     "https://ftp.maps.canada.ca/pub/elections_elections/Electoral-districts_Circonscription-electorale/Elections_Canada_2021/PD_CA_2021_EN.zip"),
    ("fed21", "2021 federal election", 2021.72, "pr2021_35.zip", "PD_CA_2021_EN.zip",
     EC + "rep/off/ovr2021app/53/data_donnees/pollresults_resultatsbureau35.zip",
     "https://ftp.maps.canada.ca/pub/elections_elections/Electoral-districts_Circonscription-electorale/Elections_Canada_2021/PD_CA_2021_EN.zip"),
    ("fed25", "2025 federal election", 2025.32, "pr2025_35.zip", "PD_2025_SHP.zip",
     "https://www.elections.ca/res/rep/off/ovrGE45/62/data_donnees/pollresults_resultatsbureau35.zip",
     EC + "cir/mapsCorner/vector/PollingDivisionBoundaries_2025_SHP.zip"),
]
TOR_MUNI = [  # id, label, date, workbook filename, voting subdivisions CSV filename
    ("tor10", "2010 mayoral election", 2010.81, "2010_Toronto_Poll_by_Poll_Mayor.xls", "vs_2010.csv"),
    ("tor14", "2014 mayoral election", 2014.81, "MAYOR.xls", "vs_2014.csv"),
    ("tor18", "2018 mayoral election", 2018.80, "2018_Toronto_Poll_By_Poll_Mayor.xlsx", "vs_2018.csv"),
    ("tor22", "2022 mayoral election", 2022.81, "tor_2022_mayor.xlsx", "vs_2022.csv"),
    ("tor23", "2023 mayoral by-election", 2023.48, "tor_2023_mayor.xlsx", "vs_2023.csv"),
    ("tor26", "2026 mayoral election", 2026.81, "tor_2026_mayor.xlsx", "vs_2026.csv"),
]
PARTY = {"Liberal": "Liberal", "Conservative": "Conservative", "NDP-New Democratic Party": "NDP", "Green Party": "Green",
         "People's Party - PPC": "PPC", "Bloc Québécois": "Bloc"}
COL = {"Liberal": "#d71920", "Conservative": "#3b6fc9", "NDP": "#f37021", "Green": "#3d9b35", "Bloc": "#33b2cc", "PPC": "#7a55b0",
       "Olivia Chow": "#e6550d", "John Tory": "#2171b5", "Brad Bradford": "#3182bd", "Ana Bailão": "#d94801",
       "Rob Ford": "#1c4f9c", "Doug Ford": "#2b5c9e", "George Smitherman": "#d6232e", "Joe Pantalone": "#f37021",
       "Jennifer Keesmaat": "#8856a7", "Faith Goldy": "#54278f", "Saron Gebresellassi": "#31a354",
       "Gil Penalosa": "#2ca25f", "Chloe-Marie Brown": "#756bb1", "Mark Saunders": "#4a6fa5",
       "Anthony Furey": "#636363", "Josh Matlow": "#d95f02", "Mitzie Hunter": "#c51b8a",
       "Other": "#999999"}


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


def _federal(U, raw, spec, tr_ug, shp_cache):
    eid, label, date, rz, bz, rurl, burl = spec
    A = get(rurl, raw / rz, headers=CA)
    if bz not in shp_cache:
        B = get(burl, raw / bz, headers=CA)
        from adapters import read_shp
        ug, ids, tree, hull = tr_ug
        shp = read_shp(str(B), enc="utf-8", keep=lambda r: r["FED_NUM"].startswith("35"))
        byed = defaultdict(list)
        for r, g in shp:
            if g is not None and not g.is_empty: byed[r["FED_NUM"]].append((r, g))
        shp_cache[bz] = byed
    else:
        ug, ids, tree, hull = tr_ug
        byed = shp_cache[bz]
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


def _read_all_xlsx(path):
    import xml.etree.ElementTree as ET
    NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    z = zipfile.ZipFile(path)
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
            shared.append("".join(t.text or "" for t in si.iter("{%s}t" % NS["m"])))
    def col_idx(ref):
        n = 0
        for ch in re.match(r"[A-Z]+", ref).group(): n = n * 26 + ord(ch) - 64
        return n - 1
    out = {}
    for name in sorted((n for n in z.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n)),
                       key=lambda n: int(re.search(r"(\d+)", n).group(1))):
        rows = []
        for row in ET.fromstring(z.read(name)).iter("{%s}row" % NS["m"]):
            d = {}
            for c in row.findall("m:c", NS):
                v = c.find("m:v", NS); t = c.get("t")
                if t == "inlineStr": val = "".join(x.text or "" for x in c.iter("{%s}t" % NS["m"]))
                elif v is None: continue
                elif t == "s": val = shared[int(v.text)]
                else: val = v.text
                d[col_idx(c.get("r"))] = val
            if d: rows.append([d.get(i) for i in range(max(d) + 1)])
        if rows: out[name] = rows
    return out


def _cand_name(raw_name):
    parts = re.sub(r"\s+", " ", raw_name.strip()).split()
    if len(parts) < 2: return raw_name.strip().title()
    return f"{parts[-1].title()} {' '.join(p.title() for p in parts[:-1])}"


def _toronto_municipal(raw, spec, tr_ug, proj):
    import json
    from shapely.geometry import shape
    from xls import read_xls
    eid, label, date, wb_name, vs_name = spec
    wb_path = raw / wb_name; vs_path = raw / vs_name
    if not wb_path.exists() or not vs_path.exists():
        print(f"  {eid}: missing {wb_name} or {vs_name}, skipping")
        return None
    polys = {}
    csv.field_size_limit(min(sys.maxsize, 10_000_000))
    for r in csv.DictReader(open(vs_path, encoding="utf-8-sig")):
        code = (r.get("AREA_LONG_CODE") or r.get("AREA_SHORT_CODE") or "").strip()
        if not code or not r.get("geometry"): continue
        g = shapely.make_valid(proj(shape(json.loads(r["geometry"]))))
        if g.is_empty or g.area <= 0: continue
        try: vc = float(r.get("VOTER_COUNT") or 0)
        except ValueError: vc = 0.0
        polys[code] = (g, vc)
    wb = read_xls(wb_path) if wb_path.suffix == ".xls" else _read_all_xlsx(wb_path)
    ward_matched = defaultdict(list)
    for code, (g, vc) in polys.items():
        if len(code) >= 5 and code[:2].isdigit():
            ward_matched[int(code[:2])].append((code, vc if vc > 0 else g.area))
    sub_votes = defaultdict(lambda: defaultdict(float))  # (ward, code_or_none) -> {cand: votes}
    ward_adv = defaultdict(lambda: defaultdict(float))   # ward -> {cand: votes}
    city_tot = defaultdict(float)
    for _, rows in wb.items():
        ward = None; cols = None
        for r in rows:
            s0 = str(r[0] or "").strip()
            m = re.search(r"Ward:?\s*(\d+)", s0, re.I)
            if m and "total" not in s0.lower() and ward is None:
                ward = int(m.group(1))
            elif s0.lower() == "subdivision" and ward is not None:
                cols = []
                for idx, val in enumerate(r[1:], 1):
                    sv = str(val or "").strip()
                    if not sv or sv.lower() == "total": continue
                    try:
                        sub_num = int(float(sv))
                        cols.append((idx, f"{ward:02d}{sub_num:03d}"))
                    except ValueError:
                        continue
            elif s0.lower() in ("mayor", "") or "total" in s0.lower() or cols is None:
                continue
            else:
                cname = _cand_name(s0)
                for idx, code in cols:
                    if idx >= len(r) or r[idx] in (None, ""): continue
                    try: v = float(r[idx])
                    except (ValueError, TypeError): continue
                    if v <= 0: continue
                    city_tot[cname] += v
                    if code in polys:
                        sub_votes[code][cname] += v
                    else:
                        ward_adv[ward][cname] += v
    tot_all = sum(city_tot.values())
    if tot_all <= 0: return None
    keep = {c for c, v in city_tot.items() if v / tot_all >= 0.02}
    # apportion ward-level advance/mail/special polls over that ward's matched subdivisions
    for w, d in ward_adv.items():
        targets = ward_matched.get(w)
        if not targets: continue
        tw = sum(wt for _, wt in targets)
        for code, wt in targets:
            frac = wt / tw
            for cname, v in d.items():
                sub_votes[code][cname] += frac * v
    ug, ids, tree, _ = tr_ug
    acc = defaultdict(lambda: defaultdict(float))
    for code, d in sub_votes.items():
        g, _ = polys[code]; a = g.area
        if a <= 0: continue
        grouped = defaultdict(float)
        for cname, v in d.items():
            grouped[cname if cname in keep else "Other"] += v
        for j in tree.query(g, predicate="intersects"):
            w = g.intersection(ug[j]).area / a
            if w <= 0: continue
            u = ids[j]
            for k, v in grouped.items():
                acc[u][k] += w * v
    print(f"  {eid}: {tot_all:,.0f} votes across {len(sub_votes)} polygons; top="
          f"{[(c, round(100 * v / tot_all, 1)) for c, v in sorted(city_tot.items(), key=lambda kv: -kv[1])[:4]]}")
    return acc


def canada(c, U):
    raw = ROOT / "data" / "raw" / "world" / "ca_votes"; raw.mkdir(parents=True, exist_ok=True)
    tr = Transformer.from_crs(4326, 3347, always_xy=True)
    proj = lambda g: shapely.transform(g, lambda a: np.column_stack(tr.transform(a[:, 0], a[:, 1])))
    ids = [u["id"] for u in U]; ug = [shapely.make_valid(proj(u["geometry"])) for u in U]
    ctx = (ug, ids, shapely.STRtree(ug), shapely.union_all(ug))
    E, M = [], defaultdict(dict)
    shp_cache = {}
    for spec in FED:
        acc, rv, edtot, cov = _federal(U, raw, spec, ctx, shp_cache)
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
        for p in ("Liberal", "Conservative", "NDP", "Green", "Bloc", "PPC", "Other"):
            if off.get(p) or T.get(p): print(f"    {p:13s} official {100 * off.get(p, 0) / so:5.1f}%  units {100 * T.get(p, 0) / st:5.1f}%   votes {off.get(p, 0):>9,.0f} / {T.get(p, 0):>9,.0f}")
    for spec in TOR_MUNI:
        acc = _toronto_municipal(raw, spec, ctx, proj)
        if not acc: continue
        E.append({"id": spec[0], "label": spec[1], "kind": "mayor", "date": spec[2]})
        for uid, d in acc.items():
            t = sum(d.values())
            if t >= 50:
                M[uid][spec[0]] = [None, None, {k: round(100 * x / t, 1) for k, x in sorted(d.items(), key=lambda kv: -kv[1]) if x > 0}]
    E.sort(key=lambda e: e["date"])
    g = lambda m, e, p: m[e][2].get(p, 0) if e in m else None
    D = {}
    for uid, m in M.items():
        l25, l21 = g(m, "fed25", "Liberal"), g(m, "fed21", "Liberal")
        D[uid] = {"lib25": l25, "libchg": round(l25 - l21, 1) if l25 is not None and l21 is not None else None}
    ids2 = [e["id"] for e in E if e["kind"] == "fed"]
    return {"elections": E, "colors": COL,
            "series": [{"n": p, "c": COL[p], "ids": ids2, "parties": [p]} for p in ("Liberal", "Conservative", "NDP", "Green", "PPC")],
            "series_note": "share of valid votes in the federal general elections",
            "derived": [{"id": "lib25", "label": "Liberal share, 2025", "fmt": "pct"},
                        {"id": "libchg", "label": "Change in the Liberal vote 2021→25", "fmt": "pp", "div": 10}],
            "m": dict(M), "d": D,
            "source": ("Elections Canada official poll-by-poll results (2015–2021 on the 2013 representation order, 2025 on the 2023 order) with Elections "
                       "Canada's polling-division boundaries for the same order, spread over neighbourhoods by area; ridings that touch the city only. "
                       "Advance-poll votes are shared among the polling divisions each advance poll serves, in proportion to electors on the list; merged polls "
                       "are shared the same way. City of Toronto mayoral poll-by-poll results (2010–2026) use Toronto Open Data voting-subdivision boundaries "
                       "(advance, mail-in, and long-term-care subdivisions apportioned across their ward by voter count). Shares are of valid votes.")}
