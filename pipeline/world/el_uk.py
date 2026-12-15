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
PARTIES = ["Labour", "Conservative", "Lib Dem", "Green", "Reform UK", "Other"]
COL = {"Labour": "#e4003b", "Conservative": "#3b78d8", "Lib Dem": "#faa61a", "Green": "#02a95b", "Reform UK": "#12b6cf", "Other": "#999999"}


def party(h):
    """Party of a candidate or list header."""
    h = h.lower()
    if "reform" in h: return "Reform UK"
    if "labour" in h: return "Labour"
    if "conservative" in h: return "Conservative"
    if "liberal democrats" in h: return "Lib Dem"
    if "green party" in h: return "Green"
    return "Other"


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
    # ---- ward -> unit weights by area
    wts = []
    for w in W21:
        g = w["geom"]; a = {}
        for j in tree.query(g, predicate="intersects"):
            x = g.intersection(ug[j]).area
            if x > 0: a[j] = x
        t = sum(a.values())
        wts.append([(j, x / t) for j, x in a.items()] if t else [])
    # ---- assemble
    E = [("mayor21", "Mayor of London 2021 (first preferences)", "mayor", 2021.34), ("lw21", "London Assembly 2021 (London-wide list)", "assembly", 2021.35),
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
        print(f"  {eid}: placed good {t['_good']:,.0f} vs official {og:,.0f}; ballots {t['_ball']:,.0f} vs {ob:,.0f}; electorate {t['_elec']:,.0f} vs {oe:,.0f}; "
              "party votes placed/official: " + ", ".join(f"{p} {t[p]:,.0f}/{ov.get(p, 0):,.0f}" for p in PARTIES))
    # ---- derived layers
    g = lambda m, e, p: m[e][2].get(p, 0.0) if e in m else None
    D = {}
    for u, m in M.items():
        a, b = g(m, "mayor21", "Labour"), g(m, "mayor24", "Labour")
        D[u] = {"khan24": b, "lab_chg": round(b - a, 1) if a is not None and b is not None else None}
    E_ = [{"id": a, "label": b, "kind": k, "date": t} for a, b, k, t in E]
    mayor = ["mayor21", "mayor24"]
    return {"elections": E_, "colors": COL,
            "series": [{"n": p, "c": COL[p], "ids": mayor, "parties": [p]} for p in ("Labour", "Conservative", "Lib Dem", "Green")] +
                      [{"n": "Reform UK (Assembly list)", "c": COL["Reform UK"], "dash": 1, "ids": ["lw21", "lw24"], "parties": ["Reform UK"]}],
            "series_note": "Mayor of London first preferences (Reform UK: London-wide Assembly list, it stood no mayoral candidate in 2021); 2024 is by Assembly constituency",
            "derived": [{"id": "khan24", "label": "Khan first-preference share 2024 (Assembly-constituency level)", "fmt": "pct"},
                        {"id": "lab_chg", "label": "Change in Labour mayoral vote 2021→24 (2021 by ward, 2024 by constituency)", "fmt": "pp", "div": 10}],
            "m": dict(M), "d": D,
            "source": "London Elects (Greater London Returning Officer): Mayor of London and London Assembly results. 2021 by ward, with the borough "
                      "postal votes shared among each borough's wards by electorate; 2024 only by Assembly constituency (no ward counts were published). "
                      "Ward boundaries: ONS Open Geography, December 2020 (BGC). Wards and MSOAs do not nest, so results are split among MSOAs by "
                      "overlapping area (EPSG:27700). Turnout is ballots including rejected over electorate; shares are of valid votes. "
                      "Candidates are grouped by party: Khan, Labour; Hall (2024) and Bailey (2021), Conservative."}
