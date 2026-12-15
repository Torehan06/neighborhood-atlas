"""United Kingdom (London): Mayor of London and London Assembly (London-wide list) results, spread over MSOAs by area.

Sources (London Elects, the Greater London Returning Officer's site):
  2021  "2021 London Elects - Ward Level Data Release.xlsx": every ward, plus one postal-vote line per borough. Wards are matched to
        the ONS ward boundaries as at December 2020 (Open Geography Portal, BGC), the set in use on 6 May 2021.
  2024  "GLA Election May 2024 Results Summary.xlsx". London Elects did not publish ward or borough counts for 2024, only the 14 Assembly
        constituencies (and the London total), so 2024 is at constituency level: every ward in a constituency gets that constituency's
        shares, and its electorate is the 2021 ward electorate scaled to the 2024 constituency electorate.

Postal votes: 2021 postal votes are counted per borough. They are shared among the borough's wards in proportion to each ward's electorate and
added to the ward's votes in person, so the London totals match the official ones. Turnout = ballots (including rejected) / electorate.

Placement: ward results are split among the MSOAs a ward overlaps by overlapping area in EPSG:27700; the 2021 City of London polling groups
(which are not wards) are treated as one area. Wards and MSOAs do not nest, so this is an approximation.
"""
import difflib, re
from collections import Counter, defaultdict
from urllib.parse import urlencode
import json
import numpy as np, shapely
from pyproj import Transformer
from shapely.geometry import shape
from wcommon import ROOT, get
from xlsx import read_xlsx

A = {"User-Agent": "neighborhood-atlas data pipeline"}
RAW = ROOT / "data" / "raw" / "world" / "uk_votes"
RAW.mkdir(parents=True, exist_ok=True)
LE = "https://www.londonelects.org.uk/sites/default/files/"
WARDS = ("https://services1.arcgis.com/ESMARspQHYMw9BZ9/ArcGIS/rest/services/Wards_Dec_2020_UK_BGC_2022/FeatureServer/0/query?" +
         urlencode({"where": "WD20CD LIKE 'E05%'", "geometry": "500000,150000,565000,205000", "geometryType": "esriGeometryEnvelope",
                    "inSR": 27700, "spatialRel": "esriSpatialRelIntersects", "outFields": "WD20CD,WD20NM", "outSR": 27700,
                    "f": "geojson", "resultRecordCount": 2000}))
PARTIES = ["Labour", "Conservative", "Lib Dem", "Green", "Reform UK", "UKIP", "Independent", "Remain", "Leave", "Other"]
COL = {"Labour": "#e4003b", "Conservative": "#3b78d8", "Lib Dem": "#faa61a", "Green": "#02a95b", "Reform UK": "#12b6cf",
       "UKIP": "#70147a", "Independent": "#c9302c", "Remain": "#1c6dd0", "Leave": "#e67e22", "Other": "#999999"}


def party(h):
    """Party of a candidate or list header."""
    h = (h or "").lower()
    if "reform" in h: return "Reform UK"
    if "ukip" in h or "uk independence" in h: return "UKIP"
    if "labour" in h or " - lab" in h: return "Labour"
    if "conservative" in h or " - con" in h: return "Conservative"
    if "liberal democrat" in h or " - ld" in h: return "Lib Dem"
    if "green" in h or " - gre" in h: return "Green"
    if "livingstone" in h and "independent" in h: return "Independent"
    return "Other"


def _match_ward(b, w_raw, byb):
    cand = byb.get(b, {})
    n = norm(w_raw)
    if n in cand: return n
    m = difflib.get_close_matches(n, list(cand), 1, 0.78)
    return m[0] if m else None


def _borough_alias(b):
    return {"hammersmith and fulham": "hammersmith and fulham", "city and county of the city of london": "city of london"}.get(b, b)


def norm(s):
    s = re.sub(r" [A-Z]{2}$", "", s.strip())                                # borough count codes: "Abbey AB", "Town AN"
    s = re.sub(r"(?i)[ -]+(camden|merton)$", "", s)                           # "Kilburn - Camden", "Graveney Merton"
    s = s.lower().replace("&", "and").replace("`", "").replace("’", "").replace("'", "")
    s = re.sub(r"\bward\b", "", s); s = re.sub(r"[^a-z0-9 ]", " ", s); s = re.sub(r"\bst\b", "saint", s)
    return " ".join(s.split())


def cons(s):
    return norm(s.replace("&", "and"))


def uk(c, U):
    ids = [u["id"] for u in U]
    tr = Transformer.from_crs(4326, 27700, always_xy=True)
    ug = [shapely.make_valid(shapely.transform(u["geometry"], lambda a: np.column_stack(tr.transform(a[:, 0], a[:, 1])))) for u in U]
    tree = shapely.STRtree(ug)
    grp = [u.get("group") for u in U]
    # ---- ward polygons, and the borough each belongs to (most overlap with that borough's MSOAs)
    W = json.load(open(get(WARDS, RAW / "wards_dec2020.geojson", headers=A)))["features"]
    wg = [shapely.make_valid(shape(f["geometry"])) for f in W]
    wname = [norm(f["properties"]["WD20NM"]) for f in W]
    wb = []
    for g in wg:
        o = Counter()
        for j in tree.query(g, predicate="intersects"): o[norm(grp[j])] += g.intersection(ug[j]).area
        wb.append(o.most_common(1)[0][0] if o else None)
    byb = defaultdict(lambda: defaultdict(list))
    for i, b in enumerate(wb):
        if b: byb[b][wname[i]].append(i)
    # ---- 2021 ward rows
    rows = read_xlsx(get(LE + "2021-05/2021%20London%20Elects%20-%20Ward%20Level%20Data%20Release.xlsx", RAW / "ward_level_2021.xlsx", headers=A), 2)
    off = rows[-1]                                                           # the file's own London totals line
    hdr = rows[1]
    num = lambda r, i: float(r[i] or 0) if i < len(r) else 0.0
    mayor_cols = [(i, party(hdr[i])) for i in range(5, 25)]
    lw_cols = [(i, party(hdr[i])) for i in range(58, 76)]
    ward_rows = [r for r in rows[2:] if len(r) > 4 and r[2] == "Ward"]
    postal = {norm(r[0]): r for r in rows[2:] if len(r) > 4 and r[2] == "Postal"}

    def votes(r):
        out = {}
        for k, cols, good, ball in (("mayor", mayor_cols, 25, 32), ("lw", lw_cols, 76, 83)):
            v = defaultdict(float)
            for i, p in cols: v[p] += num(r, i)
            out[k] = (dict(v), num(r, good), num(r, ball))
        return out

    # ---- match every ward row to a ward polygon (City of London: one area from all its polygons)
    W21, miss = [], []
    for r in ward_rows:
        b = norm(r[0].replace("&", "and"))
        if b == "city of london":
            geom = shapely.union_all([wg[i] for i in range(len(W)) if wb[i] == b]); idx = ("city",)
        else:
            cand = byb[b]; n = norm(r[1])
            if n not in cand:
                m = difflib.get_close_matches(n, list(cand), 1, 0.8)
                if not m: miss.append((r[0], r[1])); continue
                n = m[0]
            i = cand[n][0]; geom = wg[i]; idx = (i,)
        W21.append({"b": b, "name": r[1], "cons": cons(r[3]), "elec": num(r, 4), "geom": geom, "key": idx, "v": votes(r)})
    if miss: print("  unmatched ward rows:", miss)
    # the City's polling groups share one area: merge them into one record
    city = [w for w in W21 if w["b"] == "city of london"]
    if city:
        W21 = [w for w in W21 if w["b"] != "city of london"]
        m = dict(city[0]); m["elec"] = sum(w["elec"] for w in city); m["name"] = "City of London"
        m["v"] = {k: ({p: sum(w["v"][k][0].get(p, 0) for w in city) for p in PARTIES}, sum(w["v"][k][1] for w in city),
                      sum(w["v"][k][2] for w in city)) for k in ("mayor", "lw")}
        W21.append(m)
    keys = [w["key"] for w in W21]
    assert len(set(keys)) == len(keys), "two result rows on one ward"
    # ---- postal votes, shared by electorate within each borough
    by_b = defaultdict(list)
    for w in W21: by_b[w["b"]].append(w)
    for b, ws in by_b.items():
        p = postal.get(b)
        if not p: continue
        pv, pe = votes(p), num(p, 4); te = sum(w["elec"] for w in ws)
        for w in ws:
            f = w["elec"] / te
            w["elec"] += pe * f
            w["v"] = {k: ({q: w["v"][k][0].get(q, 0) + pv[k][0].get(q, 0) * f for q in PARTIES},
                          w["v"][k][1] + pv[k][1] * f, w["v"][k][2] + pv[k][2] * f) for k in ("mayor", "lw")}
    # ---- 2024: constituency results onto the same wards
    s24 = RAW / "results_summary_2024.xlsx"
    get(LE + "2024-06/GLA%20Election%20May%202024%20Results%20Summary.xlsx", s24, headers=A)

    def sheet(n):
        r = read_xlsx(s24, n); h = next(x for x in r if x and x[0] == "Constituency"); k = r.index(h)
        out = {}
        for x in r[k + 1:]:
            if not x or not x[0]: continue
            out[cons(x[0]) if x[0] != "TOTAL" else "total"] = x
        return h, out
    R24 = {}
    for k, n in (("mayor", 2), ("lw", 5)):
        h, d = sheet(n)
        g = next(i for i, v in enumerate(h) if v and v.startswith("Total Number of Good"))
        pc = [(i, party(h[i])) for i in range(1, g)]
        R24[k] = {}
        for cn, x in d.items():
            v = defaultdict(float)
            for i, p in pc: v[p] += num(x, i)
            R24[k][cn] = (dict(v), num(x, g), num(x, h.index("TOTAL BALLOTS COUNTED")), num(x, h.index("TOTAL ELECTORATE")))
    cons_elec21 = defaultdict(float)
    for w in W21: cons_elec21[w["cons"]] += w["elec"]
    # ---- ward -> unit weights by area (both by dec-2020 ward key AND helper for arbitrary ward map)
    wts = []
    ward_idx_map = {}
    for w_i, w in enumerate(W21):
        g = w["geom"]; a = {}
        for j in tree.query(g, predicate="intersects"):
            x = g.intersection(ug[j]).area
            if x > 0: a[j] = x
        t = sum(a.values())
        w_wt = [(j, x / t) for j, x in a.items()] if t else []
        wts.append(w_wt)
        for k in w["key"]:
            if isinstance(k, int): ward_idx_map[k] = w_wt
    for i in range(len(wg)):
        if i not in ward_idx_map:
            g = wg[i]; a = {}
            for j in tree.query(g, predicate="intersects"):
                x = g.intersection(ug[j]).area
                if x > 0: a[j] = x
            t = sum(a.values())
            ward_idx_map[i] = [(j, x / t) for j, x in a.items()] if t else []
    borough_units = defaultdict(list)
    for j, bnm in enumerate(grp):
        borough_units[norm(bnm)].append((j, ug[j].area))

    def spread_ward_rows(ward_votes, borough_fallback=True):
        """ward_votes: list of (borough_norm, ward_name_raw, party_dict, ballots_or_None, elec_or_None)"""
        acc = defaultdict(lambda: defaultdict(float))
        by_b_unmatched = defaultdict(list)
        matched_b_total = defaultdict(float)
        matched_rows = defaultdict(list)
        for b, wraw, vmap, ball, elec in ward_votes:
            b = _borough_alias(b)
            n = _match_ward(b, wraw, byb) if "postal" not in wraw.lower() else None
            if n and b != "city of london":
                wi = byb[b][n][0]
                gtot = sum(vmap.values())
                matched_b_total[b] += gtot
                matched_rows[b].append((wi, vmap, ball, elec))
            elif b == "city of london" and "postal" not in wraw.lower():
                city_is = [i for i, bb in enumerate(wb) if bb == "city of london"]
                ca = sum(wg[i].area for i in city_is)
                if ca > 0:
                    for i in city_is:
                        f = wg[i].area / ca
                        matched_rows[b].append((i, {p: val * f for p, val in vmap.items()}, ball * f if ball else None, elec * f if elec else None))
                    matched_b_total[b] += sum(vmap.values())
            else:
                by_b_unmatched[b].append((vmap, ball, elec))
        # apportion postal / renamed-ward leftovers over that borough's matched wards by vote volume
        for b, items in by_b_unmatched.items():
            mrows = matched_rows.get(b)
            mtot = matched_b_total.get(b, 0.0)
            if mrows and mtot > 0:
                for vmap, ball, elec in items:
                    for wi, mv, mb, me in mrows:
                        f = sum(mv.values()) / mtot
                        for p, val in vmap.items(): mv[p] = mv.get(p, 0.0) + val * f
                        if mb is not None and ball is not None: mb += ball * f
                        if me is not None and elec is not None: me += elec * f
            elif borough_fallback and b in borough_units:
                bu = borough_units[b]; ba = sum(a for _, a in bu)
                for vmap, ball, elec in items:
                    for j, a in bu:
                        f = a / ba; ua = acc[ids[j]]
                        for p, val in vmap.items(): ua[p] += val * f
                        if ball is not None: ua["_ball"] += ball * f
                        if elec is not None: ua["_elec"] += elec * f
        for b, mrows in matched_rows.items():
            for wi, vmap, ball, elec in mrows:
                for j, s in ward_idx_map[wi]:
                    ua = acc[ids[j]]
                    for p, val in vmap.items(): ua[p] += val * s
                    if ball is not None: ua["_ball"] += ball * s
                    if elec is not None: ua["_elec"] += elec * s
        return acc

    def record_acc(eid, acc, min_votes=50):
        for uid, a in acc.items():
            good = sum(a.get(p, 0.0) for p in PARTIES)
            if good < min_votes: continue
            sh = {p: round(100 * a[p] / good, 1) for p in PARTIES if a.get(p, 0.0) > 0}
            if a.get("_elec", 0.0) > 0 and a.get("_ball", 0.0) > 0:
                M[uid][eid] = [round(100 * a["_ball"] / a["_elec"], 1), round(a["_elec"]), sh]
            else:
                M[uid][eid] = [None, None, sh]

    # ---- assemble 2021 and 2024
    E = [("mayor21", "Mayor of London 2021 (first preferences)", "mayor", 2021.34),
         ("lw21", "London Assembly 2021 (London-wide list)", "assembly", 2021.35),
         ("mayor24", "Mayor of London 2024 (first preferences, by Assembly constituency)", "mayor", 2024.34),
         ("lw24", "London Assembly 2024 (London-wide list, by Assembly constituency)", "assembly", 2024.35)]
    M = defaultdict(dict); chk = {}
    for eid, label, kind, date in E:
        k = "mayor" if kind == "mayor" else "lw"; y = eid[-2:]
        acc = defaultdict(lambda: defaultdict(float)); tot = defaultdict(float)
        for w, ww in zip(W21, wts):
            if y == "21":
                v, good, ball = w["v"][k]; elec = w["elec"]
            else:
                cv, cgood, cball, celec = R24[k][w["cons"]]; f = w["elec"] / cons_elec21[w["cons"]]
                v = {p: cv.get(p, 0) * f for p in PARTIES}; good, ball, elec = cgood * f, cball * f, celec * f
            if not good or not elec: continue
            vals = {p: v.get(p, 0.0) for p in PARTIES}
            for p in PARTIES: tot[p] += vals[p]
            tot["_good"] += good; tot["_ball"] += ball; tot["_elec"] += elec
            for j, s in ww:
                a = acc[ids[j]]
                for p in PARTIES: a[p] += vals[p] * s
                a["_good"] += good * s; a["_ball"] += ball * s; a["_elec"] += elec * s
        chk[eid] = tot
        for uid, a in acc.items():
            if a["_good"] >= 50 and a["_elec"] > 0:
                M[uid][eid] = [round(100 * a["_ball"] / a["_elec"], 1), round(a["_elec"]),
                               {p: round(100 * a[p] / a["_good"], 1) for p in PARTIES if a[p]}]

    # ---- historical London Elects: 2000 (constituency), 2004, 2008, 2012, 2016 + EU Ref 2016
    from xls import read_xls
    # 2000 Mayor (by Assembly constituency)
    wb00 = read_xls(get(LE + "2019-10/2000%20Mayoral%20results.xls", RAW / "uk00_m.xls", headers=A))
    r00 = {}
    for sh_nm, rows00 in wb00.items():
        if sh_nm == "Overall London result": continue
        vmap = defaultdict(float)
        for x in rows00[4:]:
            if not x or not x[0] or "total" in str(x[0]).lower() or "majority" in str(x[0]).lower(): continue
            try: v = float(x[3] or 0)
            except (ValueError, TypeError): continue
            if v > 0: vmap[party(f"{x[0]} {x[1] or ''}")] += v
        if vmap: r00[cons(sh_nm)] = dict(vmap)
    acc00 = defaultdict(lambda: defaultdict(float))
    for w, ww in zip(W21, wts):
        cv = r00.get(w["cons"])
        if not cv: continue
        f = w["elec"] / cons_elec21[w["cons"]]
        for j, s in ww:
            ua = acc00[ids[j]]
            for p, val in cv.items(): ua[p] += val * f * s
    record_acc("mayor00", acc00)
    E.append(("mayor00", "Mayor of London 2000 (first preferences, by Assembly constituency)", "mayor", 2000.34))

    # 2004 Mayor, Assembly & European Parliament (ward-level)
    r04 = read_xls(get(LE + "2019-10/Detailed%20technical%20data%20-%20Votes%20by%20ward.xls", RAW / "uk04.xls", headers=A))["2004"]
    h04 = [str(x or "") for x in r04[2]]
    w04 = {"mayor04": [], "lw04": [], "eu04": []}
    cols04 = {"mayor04": [(i, party(h04[i])) for i in range(3, 13)],
              "lw04": [(i, party(h04[i])) for i in range(34, 44)],
              "eu04": [(i, party(h04[i])) for i in range(50, 59)]}
    for x in r04[3:]:
        if not x or not x[1] or not x[2]: continue
        b = norm(str(x[1])); wnm = str(x[2])
        if "total" in wnm.lower(): continue
        for eid, pcs in cols04.items():
            vmap = defaultdict(float)
            for i, p in pcs: vmap[p] += num(x, i)
            if sum(vmap.values()) > 0: w04[eid].append((b, wnm, dict(vmap), None, None))
    for eid, label, kind, dt in (("mayor04", "Mayor of London 2004 (first preferences)", "mayor", 2004.44),
                                 ("lw04", "London Assembly 2004 (London-wide list)", "assembly", 2004.44),
                                 ("eu04", "2004 European Parliament", "euro", 2004.44)):
        record_acc(eid, spread_ward_rows(w04[eid]))
        E.append((eid, label, kind, dt))

    # 2008 & 2012 (constituency sheets with bottom Key table)
    def parse_keyed_xls(path, mayor_range, lw_range, lw_key_hdr):
        wb = read_xls(path); wm, wl = [], []
        for sh_nm, rows_k in wb.items():
            if sh_nm == "Introduction": continue
            m_key, l_key = {}, {}; sec = None
            for x in rows_k:
                if not x or x[0] is None: continue
                s0 = str(x[0]).strip()
                if "mayoral candidate" in s0.lower(): sec = "m"; continue
                if lw_key_hdr in s0.lower(): sec = "l"; continue
                if "constituency member" in s0.lower(): sec = None; continue
                if sec in ("m", "l") and isinstance(x[0], (int, float)) and len(x) > 1 and x[1]:
                    (m_key if sec == "m" else l_key)[int(x[0])] = party(str(x[1]))
            for x in rows_k[3:]:
                if not x or len(x) < 3 or not x[0] or not x[1] or "total" in str(x[0]).lower() or "total" in str(x[1]).lower(): continue
                b = norm(str(x[0])); wnm = str(x[1])
                vm = defaultdict(float)
                for idx, ci in enumerate(mayor_range, 1): vm[m_key.get(idx, "Other")] += num(x, ci)
                vl = defaultdict(float)
                for idx, ci in enumerate(lw_range, 1): vl[l_key.get(idx, "Other")] += num(x, ci)
                if sum(vm.values()) > 0: wm.append((b, wnm, dict(vm), None, None))
                if sum(vl.values()) > 0: wl.append((b, wnm, dict(vl), None, None))
        return wm, wl

    m08, l08 = parse_keyed_xls(get(LE + "2019-10/2008%20Ward%20level%20data.xls", RAW / "uk08.xls", headers=A),
                               range(2, 12), range(35, 49), "london member candidates")
    record_acc("mayor08", spread_ward_rows(m08)); E.append(("mayor08", "Mayor of London 2008 (first preferences)", "mayor", 2008.34))
    record_acc("lw08", spread_ward_rows(l08)); E.append(("lw08", "London Assembly 2008 (London-wide list)", "assembly", 2008.34))

    m12, l12 = parse_keyed_xls(get(LE + "2019-09/FINAL%20ward%20level%20data%202012.xls", RAW / "uk12.xls", headers=A),
                               range(2, 9), range(28, 41), "london member")
    record_acc("mayor12", spread_ward_rows(m12)); E.append(("mayor12", "Mayor of London 2012 (first preferences)", "mayor", 2012.34))
    record_acc("lw12", spread_ward_rows(l12)); E.append(("lw12", "London Assembly 2012 (London-wide list)", "assembly", 2012.34))

    # 2016 (XLSX with Keys sheet 15 + Turnout sheet 1)
    p16v = get(LE + "2019-09/Borough%20%26%20Ward%20Level%20Voting%20Data_0.xlsx", RAW / "uk16_v.xlsx", headers=A)
    p16t = get(LE + "2019-09/Borough%20%26%20Ward%20Level%20Turnout_4.xlsx", RAW / "uk16_t.xlsx", headers=A)
    k16 = {"m": {}, "l": {}}
    for kr in read_xlsx(p16v, 15)[1:]:
        if not kr or len(kr) < 5: continue
        ct = str(kr[4] or "").strip().lower(); nm = f"{kr[1] or ''} {kr[2] or ''} {kr[3] or ''}"
        if "london mayor" in ct: k16["m"][int(kr[0])] = party(nm)
        elif "london-wide" in ct: k16["l"][int(kr[0])] = party(nm)
    t16 = {}
    for tr_r in read_xlsx(p16t, 1)[2:]:
        if tr_r and len(tr_r) >= 13 and tr_r[0] and tr_r[1]:
            t16[(norm(str(tr_r[0])), norm(str(tr_r[1])))] = (num(tr_r, 4), num(tr_r, 7), num(tr_r, 12))
    m16, l16 = [], []
    for si in range(1, 15):
        for xr in read_xlsx(p16v, si)[3:]:
            if not xr or len(xr) < 3 or not xr[0] or not xr[1] or "total" in str(xr[0]).lower() or "total" in str(xr[1]).lower(): continue
            b = norm(str(xr[0])); wnm = str(xr[1])
            mb, lb, el = t16.get((b, norm(wnm)), (None, None, None))
            vm = defaultdict(float)
            for idx, ci in enumerate(range(2, 14), 1): vm[k16["m"].get(idx, "Other")] += num(xr, ci)
            vl = defaultdict(float)
            for idx, ci in enumerate(range(38, 50), 1): vl[k16["l"].get(idx, "Other")] += num(xr, ci)
            if sum(vm.values()) > 0: m16.append((b, wnm, dict(vm), mb, el))
            if sum(vl.values()) > 0: l16.append((b, wnm, dict(vl), lb, el))
    record_acc("mayor16", spread_ward_rows(m16)); E.append(("mayor16", "Mayor of London 2016 (first preferences)", "mayor", 2016.35))
    record_acc("lw16", spread_ward_rows(l16)); E.append(("lw16", "London Assembly 2016 (London-wide list)", "assembly", 2016.35))

    # 2016 EU Referendum (borough-level official Remain / Leave)
    import csv
    ref_p = get("https://data.london.gov.uk/download/2y548/52dccf67-a2ab-4f43-a6ba-894aaeef169e/EU-referendum-result-data.csv",
                RAW / "euref16.csv", headers=A)
    ref_b = {}
    for rr in csv.DictReader(open(ref_p, encoding="utf-8-sig")):
        if rr.get("Region") == "London":
            ref_b[norm(rr["Area"])] = (float(rr["Remain"]), float(rr["Leave"]), float(rr["Votes_Cast"]), float(rr["Electorate"]))
    for uid, bnm in zip(ids, grp):
        bn = norm(bnm)
        if bn in ref_b:
            rm, lv, vc, el = ref_b[bn]; t = rm + lv
            M[uid]["eu_ref16"] = [round(100 * vc / el, 1), None, {"Remain": round(100 * rm / t, 1), "Leave": round(100 * lv / t, 1)}]
    E.append(("eu_ref16", "2016 EU referendum (Remain / Leave, by borough)", "ref", 2016.48))

    # ---- checks against the official London totals
    off_m = {p: 0.0 for p in PARTIES}
    for i, p in mayor_cols: off_m[p] += num(off, i)
    off_l = {p: 0.0 for p in PARTIES}
    for i, p in lw_cols: off_l[p] += num(off, i)
    off21 = {"mayor21": (off_m, num(off, 25), num(off, 32), num(off, 4)), "lw21": (off_l, num(off, 76), num(off, 83), num(off, 4))}
    for kk, e in (("mayor", "mayor24"), ("lw", "lw24")):
        cv, g_, b_, el_ = R24[kk]["total"]; off21[e] = (cv, g_, b_, el_)
    for eid, t in chk.items():
        ov, og, ob, oe = off21[eid]
        print(f"  {eid}: placed good {t['_good']:,.0f} vs official {og:,.0f}; ballots {t['_ball']:,.0f} vs {ob:,.0f}; electorate {t['_elec']:,.0f} vs {oe:,.0f}")
    # ---- derived layers
    E.sort(key=lambda e: e[3])
    g = lambda m, e, p: m[e][2].get(p, 0.0) if e in m else None
    D = {}
    for u, m in M.items():
        a, b = g(m, "mayor21", "Labour"), g(m, "mayor24", "Labour")
        D[u] = {"khan24": b,
                "lab_chg": round(b - a, 1) if a is not None and b is not None else None,
                "eu16_rem": g(m, "eu_ref16", "Remain")}
    E_ = [{"id": a, "label": b, "kind": k, "date": t} for a, b, k, t in E]
    mayor = [e["id"] for e in E_ if e["kind"] == "mayor"]
    lw = [e["id"] for e in E_ if e["kind"] == "assembly"]
    return {"elections": E_, "colors": COL,
            "series": [{"n": p, "c": COL[p], "ids": mayor, "parties": [p]} for p in ("Labour", "Conservative", "Lib Dem", "Green")] +
                      [{"n": "UKIP (Assembly list)", "c": COL["UKIP"], "dash": 1, "ids": [x for x in lw if x in ("lw04", "lw08", "lw12", "lw16")], "parties": ["UKIP"]},
                       {"n": "Reform UK (Assembly list)", "c": COL["Reform UK"], "dash": 1, "ids": ["lw21", "lw24"], "parties": ["Reform UK"]}],
            "series_note": "Mayor of London first preferences (UKIP/Reform UK: London-wide Assembly list; 2000 & 2024 are by Assembly constituency)",
            "derived": [{"id": "khan24", "label": "Khan first-preference share 2024 (Assembly-constituency level)", "fmt": "pct"},
                        {"id": "lab_chg", "label": "Change in Labour mayoral vote 2021→24 (2021 by ward, 2024 by constituency)", "fmt": "pp", "div": 10},
                        {"id": "eu16_rem", "label": "Remain vote in the 2016 EU referendum (by borough)", "fmt": "pct"}],
            "m": dict(M), "d": D,
            "source": "London Elects (Greater London Returning Officer): Mayor of London and London Assembly results (2000–2024; 2004–2021 by ward, "
                      "2000 and 2024 by Assembly constituency, plus 2004 European Parliament by ward) and 2016 EU Referendum results by borough (London "
                      "Datastore). Ward boundaries: ONS December 2020 (BGC), split over MSOAs by overlapping area (EPSG:27700). Postal and unmatched "
                      "renamed wards are apportioned within their borough. Turnout is shown where electorate is published at the matching level."}
