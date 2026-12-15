"""Netherlands: Tweede Kamer results per stembureau (Gemeente Amsterdam, Onderzoek en Statistiek), spread over buurten.

Stembureaus have no outlines, so each postcode with a stembureau becomes a point (PDOK Locatieserver centroid), the points are
turned into Voronoi cells inside the city, and a cell's votes go to the buurten it overlaps in proportion to the population
that overlaps (buurt population x share of the buurt's area inside the cell). Turnout is left empty: people may vote at any
stembureau in the city, so votes cast at one stembureau over the people called to it says nothing about that area.
"""
import json
from collections import defaultdict
from wcommon import ROOT, get

A = {"User-Agent": "neighborhood-atlas data pipeline"}
B = "https://cms.onderzoek-en-statistiek.nl/uploads/"
FILES = {"tk21": ("2021_verkiezingen_20tweede_20kamer_stembureaus_20en_20wijken_915d8f0a7f.xlsx", "2021 Tweede Kamer", 2021.2),
         "tk23": ("2023_tweede_kamer_verkiezingen_stembureaus_wijk_6373e2fa90.xlsx", "2023 Tweede Kamer", 2023.9),
         "tk25": ("2025_tweede_kamerverkiezingen_stembureaus_wijk_3e0bc13b3b.xlsx", "2025 Tweede Kamer", 2025.83)}
PARTIES = ["PVV", "GL-PvdA", "VVD", "NSC", "D66", "BBB", "CDA", "SP", "PvdD", "Volt", "DENK", "JA21", "FvD", "Other"]
COL = {"PVV": "#4f86e8", "GL-PvdA": "#e0344b", "VVD": "#f58a1f", "NSC": "#e0b82e", "D66": "#3fb950", "BBB": "#a6c936",
       "CDA": "#1f8a78", "SP": "#ff7a59", "PvdD": "#7bbf6a", "Volt": "#9a6be0", "DENK": "#25c4c4", "JA21": "#7f9ad8",
       "FvD": "#b0495c", "Other": "#999999"}


def party(n):
    n = n.lower()
    if "groenlinks" in n or "partij van de arbeid" in n: return "GL-PvdA"
    for k, v in (("pvv", "PVV"), ("vvd", "VVD"), ("nieuw sociaal", "NSC"), ("d66", "D66"), ("bbb", "BBB"), ("cda", "CDA"),
                 ("sp (socialistische", "SP"), ("partij voor de dieren", "PvdD"), ("volt", "Volt"), ("denk", "DENK"),
                 ("ja21", "JA21"), ("forum voor democratie", "FvD")):
        if n.startswith(k) or (k == "pvv" and "pvv" in n): return v
    return "Other"


def netherlands(c, U):
    import numpy as np, shapely
    from pyproj import Transformer
    from shapely.geometry import MultiPoint, Point
    from xlsx import read_xlsx
    raw = ROOT / "data" / "raw" / "world" / "nl_votes"; raw.mkdir(parents=True, exist_ok=True)
    tr = Transformer.from_crs(4326, 28992, always_xy=True)
    proj = lambda g: shapely.transform(g, lambda a: np.column_stack(tr.transform(a[:, 0], a[:, 1])))
    ids = [u["id"] for u in U]; ug = [proj(u["geometry"]) for u in U]; pop = np.array([float(u.get("pop") or 0) for u in U])
    tree = shapely.STRtree(ug); area = np.array([g.area for g in ug]); city = shapely.union_all(ug)
    gem = c["nl"]["gm"][2:]
    # postcode -> point
    gc = raw / "postcodes.json"; cache = json.loads(gc.read_text()) if gc.exists() else {}
    def locate(pc):
        if pc not in cache:
            r = get(f"https://api.pdok.nl/bzk/locatieserver/search/v3_1/free?q=postcode:{pc}&fq=type:postcode&rows=5&fl=postcode,gemeentecode,centroide_ll",
                    headers=A).json()["response"]["docs"]
            d = next((x for x in r if x.get("gemeentecode") == gem), None)
            cache[pc] = [float(v) for v in d["centroide_ll"][6:-1].split()] if d else None
        return cache[pc]
    E, M, notes = [], defaultdict(dict), {}
    for eid, (fn, label, date) in FILES.items():
        rows = read_xlsx(get(B + fn, raw / (eid + ".xlsx"), headers=A))
        hi = next(i for i, r in enumerate(rows) if r and any(str(x or "").lower() == "postcode" for x in r))
        h = [str(x or "") for x in rows[hi]]; lh = [x.lower() for x in h]
        ipc, ig = lh.index("postcode"), lh.index("geldige stembiljetten"); p0 = lh.index("aangetroffen stembiljetten") + 1
        pm = [party(x) for x in h[p0:]]
        by = defaultdict(lambda: defaultdict(float))                      # postcode -> party -> votes
        loose = defaultdict(float)                                        # postal and mobile stembureaus: no postcode
        for r in rows[hi + 1:]:
            if len(r) <= ig or not r[ig] or "Totaal" in [str(x) for x in r[:3]]: continue
            pc = str(r[ipc] or "").replace(" ", "").upper() if len(r) > ipc else ""
            for k, v in zip(pm, r[p0:]):
                if v not in (None, ""): (by[pc] if pc else loose)[k] += float(v)
        pts = {pc: locate(pc) for pc in by}
        miss = [pc for pc, p in pts.items() if p is None]
        for pc in miss:
            for k, v in by[pc].items(): loose[k] += v
        pts = {pc: tuple(tr.transform(*p)) for pc, p in pts.items() if p}
        keys = list(pts)
        cells = shapely.voronoi_polygons(MultiPoint([pts[k] for k in keys]), extend_to=city.envelope.buffer(2000))
        cells = list(cells.geoms)
        acc = defaultdict(lambda: defaultdict(float)); lost = 0.0
        for k in keys:
            cell = next(g for g in cells if g.contains(Point(pts[k])) or g.distance(Point(pts[k])) < 1e-6)
            cell = cell.intersection(city)
            hits = tree.query(cell, predicate="intersects"); w = {}
            for j in hits:
                a = cell.intersection(ug[j]).area
                if a > 0: w[j] = a
            if not w: lost += sum(by[k].values()); continue
            wp = {j: a / area[j] * pop[j] for j, a in w.items()}
            if sum(wp.values()) <= 0: wp = w
            t = sum(wp.values())
            for j, x in wp.items():
                for pn, v in by[k].items(): acc[ids[j]][pn] += v * x / t
        placed = sum(sum(by[k].values()) for k in keys); nl = sum(loose.values())
        # postal, mobile and unplaceable stembureaus: the city-wide shares, in proportion to each unit's placed votes
        cw = defaultdict(float)
        for d in acc.values():
            for k, v in d.items(): cw[k] += v
        pt = sum(cw.values()); un = {u: sum(d.values()) for u, d in acc.items()}
        for u, d in acc.items():
            for k in list(cw): d[k] += nl * un[u] / pt * cw[k] / pt
        notes[eid] = (f"{len(keys)} postcodes / {placed:,.0f} votes placed, {nl:,.0f} votes at postal/mobile/unfound stembureaus "
                      f"given city-wide shares ({len(miss)} postcodes not found), {lost:,.0f} votes outside buurten; "
                      f"placed party totals {dict((k, round(v)) for k, v in sorted(cw.items(), key=lambda t: -t[1])[:3])}")
        E.append({"id": eid, "label": label, "kind": "tk", "date": date})
        for uid, d in acc.items():
            t = sum(d.values())
            if t >= 30: M[uid][eid] = [None, None, {k: round(100 * d[k] / t, 1) for k in PARTIES if d.get(k)}]
    gc.write_text(json.dumps(cache))
    for e, s in notes.items(): print("  ", e, s)
    g = lambda m, e, p: m[e][2].get(p, 0.0) if e in m else None
    D = {}
    for u, m in M.items():
        a, b = g(m, "tk25", "GL-PvdA"), g(m, "tk23", "GL-PvdA")
        D[u] = {"pvv25": g(m, "tk25", "PVV"), "gl_chg": round(a - b, 1) if a is not None and b is not None else None}
    ids_ = list(FILES)
    return {"elections": E, "colors": COL,
            "series": [{"n": p, "c": COL[p], "ids": ids_, "parties": [p]} for p in ("GL-PvdA", "D66", "VVD", "PVV", "DENK", "Volt", "PvdD", "SP")],
            "series_note": "share of valid votes, Tweede Kamer elections (GroenLinks and PvdA added together in 2021)",
            "derived": [{"id": "pvv25", "label": "PVV share, 2025", "fmt": "pct"},
                        {"id": "gl_chg", "label": "Change in GL-PvdA share, 2023→25", "fmt": "pp", "div": 10}],
            "m": dict(M), "d": D,
            "source": "Gemeente Amsterdam, Onderzoek en Statistiek: Tweede Kamer results per stembureau (from the Kiesraad's counts), placed by "
                      "postcode (PDOK Locatieserver): each postcode with a stembureau is a point, the points make Voronoi cells inside the city, "
                      "and a cell's votes go to the buurten it overlaps in proportion to their population. Shares are of valid votes. No turnout: "
                      "voters may use any stembureau in Amsterdam, so votes over people called to one stembureau do not describe its neighbourhood."}
