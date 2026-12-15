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
NL_SPECS = [
    ("gr06", "2006_gemeenteraad_stembureaus_23888703df.xls", "2006 Gemeenteraad", "gr", 2006.18),
    ("tk06", "2006_tweedekamer_stembureaus_0f543f671a.xls", "2006 Tweede Kamer", "tk", 2006.89),
    ("ps07", "2007_provincialestaten_stembureaus_0097993792.xls", "2007 Provinciale Staten", "ps", 2007.18),
    ("ep09", "2009_europeesparlement_stembureaus_a54e9f1cb0.xls", "2009 European Parliament", "ep", 2009.42),
    ("gr10", "2010_gemeenteraad_stembureaus_d385a45e0d.xlsx", "2010 Gemeenteraad", "gr", 2010.17),
    ("tk10", "2010_tweedekamer_stembureaus_6c41152091.xlsx", "2010 Tweede Kamer", "tk", 2010.44),
    ("ps11", "2011_verkiezing_ps_stembureaus_1e488acb70.xls", "2011 Provinciale Staten", "ps", 2011.17),
    ("tk12", "2012_tweedekamer_stembureaus_31ab8e1169.xlsx", "2012 Tweede Kamer", "tk", 2012.70),
    ("gr14", "2014_gemeenteraad_stembureaus_e7ef53407d.xlsx", "2014 Gemeenteraad", "gr", 2014.21),
    ("ep14", "2014_ep_stembureaus_f0847499db.xlsx", "2014 European Parliament", "ep", 2014.39),
    ("ps15", "2015_verkiezing_ps_stembureaus_0f7099e578.xlsx", "2015 Provinciale Staten", "ps", 2015.21),
    ("ref16", "2016_definitieve_uitslag_referendum_per_stembureau_be4d86e9e7.xlsx", "2016 EU-Ukraine referendum", "ref", 2016.26),
    ("tk17", "2017_verkiezing_tk_stembureaus_fab4c4f628.xlsx", "2017 Tweede Kamer", "tk", 2017.20),
    ("gr18", "2018_gemeenteraad_stembureaus_wijken_f432d734e0.xlsx", "2018 Gemeenteraad", "gr", 2018.22),
    ("ps19", "2019_verkiezingen_20ps_20stembureau_0864a8ba78.xlsx", "2019 Provinciale Staten", "ps", 2019.22),
    ("ep19", "2019_verkiezingen_ep_stembureau_70b4c2cf84.xlsx", "2019 European Parliament", "ep", 2019.39),
    ("tk21", "2021_verkiezingen_20tweede_20kamer_stembureaus_20en_20wijken_915d8f0a7f.xlsx", "2021 Tweede Kamer", "tk", 2021.21),
    ("gr22", "2022_gemeenteraadsverkiezingen_stembureaus_wijk_1138ba7b51.xlsx", "2022 Gemeenteraad", "gr", 2022.20),
    ("ps23", "2023_provinciale_verkiezingen_stembureaus_wijk_a9aedb2fe4.xlsx", "2023 Provinciale Staten", "ps", 2023.20),
    ("tk23", "2023_tweede_kamer_verkiezingen_stembureaus_wijk_6373e2fa90.xlsx", "2023 Tweede Kamer", "tk", 2023.89),
    ("ep24", "2024_europese_parlementsverkiezingen_stembureaus_wijk_0d55771a91.xlsx", "2024 European Parliament", "ep", 2024.43),
    ("ref24", "2024_referendum_hoofdgroenstructuur_stembureaus_wijk_ec6490e534.xlsx", "2024 Hoofdgroenstructuur referendum", "ref", 2024.43),
    ("tk25", "2025_tweede_kamerverkiezingen_stembureaus_wijk_3e0bc13b3b.xlsx", "2025 Tweede Kamer", "tk", 2025.83),
    ("gr26", "2026_gemeenteraadsverkiezingen_stembureaus_wijk_3f102847cd.xlsx", "2026 Gemeenteraad", "gr", 2026.21),
]
PARTIES = ["PVV", "GL-PvdA", "GL", "PvdA", "VVD", "NSC", "D66", "BBB", "CDA", "SP", "PvdD", "Volt", "DENK", "JA21", "FvD", "Yes", "No", "Other"]
COL = {"PVV": "#4f86e8", "GL-PvdA": "#e0344b", "GL": "#4eb848", "PvdA": "#df1c2f", "VVD": "#f58a1f", "NSC": "#e0b82e",
       "D66": "#3fb950", "BBB": "#a6c936", "CDA": "#1f8a78", "SP": "#ff7a59", "PvdD": "#7bbf6a", "Volt": "#9a6be0",
       "DENK": "#25c4c4", "JA21": "#7f9ad8", "FvD": "#b0495c", "Yes": "#2e9e4f", "No": "#c0392b", "Other": "#999999"}
META_PRE = ("stembureau", "adres", "locatie", "stemdistrict", "nummer", "nr.", "bureau", "code", "sbnr", "postcode",
            "wijk", "gebied", "stadsdeel", "opgeroepenen", "kiesge", "geldige", "totaal", "uitgebrachte",
            "stemmen", "blanco", "ongeldig", "opkomst", "opk", "aantal", "aangetroffen", "opmerking")
META_EXACT = {"nr", "sd", "std", "bc", "kg"}


def party(n, kind="tk"):
    n = n.strip().lower()
    if kind == "ref":
        if n == "voor": return "Yes"
        if n == "tegen": return "No"
        return None
    if not n or n in META_EXACT or any(n.startswith(m) for m in META_PRE): return None
    if "groenlinks" in n and ("pvda" in n or "partij van de arbeid" in n or "p.v.d.a" in n): return "GL-PvdA"
    if "groenlinks" in n or n in ("gl", "grlinks", "groenlin"): return "GL"
    if "partij van de arbeid" in n or "pvda" in n or "p.v.d.a" in n: return "PvdA"
    if n == "pvv" or "partij voor de vrijheid" in n or n.startswith(("pvv ", "pvv(")): return "PVV"
    if n == "vvd" or n.startswith("vvd"): return "VVD"
    if "d66" in n or "democraten 66" in n: return "D66"
    if n == "cda" or n.startswith("cda"): return "CDA"
    if n == "sp" or n.startswith(("sp (", "sp ")): return "SP"
    if "partij voor de dieren" in n or n in ("pvdd", "pvvd"): return "PvdD"
    if "volt" in n: return "Volt"
    if "denk" in n: return "DENK"
    if "ja21" in n: return "JA21"
    if "forum voor democratie" in n or n == "fvd": return "FvD"
    if "nieuw sociaal" in n or n == "nsc": return "NSC"
    if "boerburgerbeweging" in n or n == "bbb": return "BBB"
    return "Other"


def netherlands(c, U):
    import re, pathlib
    import numpy as np, shapely
    from pyproj import Transformer
    from shapely.geometry import MultiPoint, Point
    from xlsx import read_xlsx
    from xls import read_xls
    raw = ROOT / "data" / "raw" / "world" / "nl_votes"; raw.mkdir(parents=True, exist_ok=True)
    tr = Transformer.from_crs(4326, 28992, always_xy=True)
    proj = lambda g: shapely.transform(g, lambda a: np.column_stack(tr.transform(a[:, 0], a[:, 1])))
    ids = [u["id"] for u in U]; ug = [proj(u["geometry"]) for u in U]; pop = np.array([float(u.get("pop") or 0) for u in U])
    tree = shapely.STRtree(ug); area = np.array([g.area for g in ug]); city = shapely.union_all(ug)
    gem = c["nl"]["gm"][2:]
    gc = raw / "postcodes.json"; pcache = json.loads(gc.read_text()) if gc.exists() else {}
    ac = raw / "addresses.json"; acache = json.loads(ac.read_text()) if ac.exists() else {}
    def locate_pc(pc):
        if pc not in pcache:
            r = get(f"https://api.pdok.nl/bzk/locatieserver/search/v3_1/free?q=postcode:{pc}&fq=type:postcode&rows=5&fl=postcode,gemeentecode,centroide_ll",
                    headers=A).json()["response"]["docs"]
            d = next((x for x in r if x.get("gemeentecode") == gem), None)
            pcache[pc] = [float(v) for v in d["centroide_ll"][6:-1].split()] if d else None
        return pcache[pc]
    venue_pts = {}
    def locate_addr(addr):
        key = re.sub(r"\s+", " ", re.sub(r"^\d+\s+", "", addr.strip())).strip()
        if not key or "mobiel" in key.lower() or "briefstem" in key.lower(): return None
        kl = key.lower()
        if kl in venue_pts: return venue_pts[kl]
        for vk, vpt in venue_pts.items():
            if len(vk) >= 6 and (vk in kl or kl in vk): return vpt
        if key not in acache or acache[key] is None:
            q_list = [key]
            m = re.search(r"([A-Za-zÀ-ÿ\-\.' ]+\s+\d+[a-zA-Z]?)$", key)
            if m and m.group(1).strip() != key: q_list.append(m.group(1).strip())
            pt = None
            for q in q_list:
                r = get(f"https://api.pdok.nl/bzk/locatieserver/search/v3_1/free",
                        params={"q": q, "fq": f"gemeentecode:{gem}", "rows": 1, "fl": "centroide_ll"},
                        headers=A).json()["response"]["docs"]
                if r and r[0].get("centroide_ll"):
                    pt = [float(v) for v in r[0]["centroide_ll"][6:-1].split()]
                    break
            acache[key] = pt
        return acache[key]
    # Pre-seed venue_pts from postcode-bearing elections (run latest first? Keep chronological output, pre-pass venue map)
    for eid, fn, _, _, _ in NL_SPECS:
        ext = pathlib.Path(fn).suffix
        p = get(B + fn, raw / (eid + ext), headers=A)
        if ext == ".xls": continue
        rows = read_xlsx(p)
        hi = next(i for i, r in enumerate(rows[:10]) if r and any(str(x or "").strip().lower() in
             ("postcode", "adres stembureau", "adres bureau", "stembureau", "stembureaus", "locatie", "adres") for x in r))
        lh = [str(x or "").strip().lower() for x in rows[hi]]
        if "postcode" not in lh: continue
        ipc = lh.index("postcode")
        ist = next((lh.index(k) for k in ("stembureau", "adres", "locatie") if k in lh), None)
        if ist is None: continue
        for r in rows[hi + 1:]:
            if not r or len(r) <= max(ipc, ist): continue
            pc = str(r[ipc] or "").replace(" ", "").upper()
            st_nm = re.sub(r"\s+", " ", re.sub(r"^\d+\s+", "", str(r[ist] or "").strip())).strip().lower()
            if pc and st_nm and pc in pcache and pcache[pc]:
                venue_pts.setdefault(st_nm, pcache[pc])
    E, M, notes = [], defaultdict(dict), {}
    for eid, fn, label, kind, date in NL_SPECS:
        ext = pathlib.Path(fn).suffix
        p = get(B + fn, raw / (eid + ext), headers=A)
        rows = next(iter(read_xls(p).values())) if ext == ".xls" else read_xlsx(p)
        hi = next(i for i, r in enumerate(rows[:10]) if r and any(str(x or "").strip().lower() in
             ("postcode", "adres stembureau", "adres bureau", "stembureau", "stembureaus", "locatie", "adres") for x in r))
        h = [str(x or "").strip() for x in rows[hi]]; lh = [x.lower() for x in h]
        ipc = lh.index("postcode") if "postcode" in lh else None
        iad = next((lh.index(k) for k in ("adres", "adres stembureau", "adres bureau", "locatie", "stembureau", "stembureaus") if k in lh), 0)
        pcols = [(idx, party(x, kind)) for idx, x in enumerate(h)]
        pcols = [(idx, pk) for idx, pk in pcols if pk is not None]
        by = defaultdict(lambda: defaultdict(float))                      # loc_key -> party -> votes
        loose = defaultdict(float)
        for r in rows[hi + 1:]:
            if not r or not r[0]: continue
            s0 = str(r[0] or "").strip().lower()
            if s0 in ("amsterdam", "amsterdam totaal", "totaal", "eindtotaal") or any("totaal" in str(x or "").lower() for x in r[:3]): continue
            pc = str(r[ipc] or "").replace(" ", "").upper() if ipc is not None and len(r) > ipc else ""
            ad = str(r[iad] or "").strip() if len(r) > iad else ""
            if pc: lk = ("pc", pc)
            elif ad: lk = ("ad", re.sub(r"\s+", " ", re.sub(r"^\d+\s+", "", ad)).strip())
            else: lk = None
            row_tot = 0.0; rv = defaultdict(float)
            for idx, pk in pcols:
                if idx < len(r) and r[idx] not in (None, ""):
                    try: val = float(r[idx])
                    except (ValueError, TypeError): continue
                    if val > 0: rv[pk] += val; row_tot += val
            if row_tot <= 0: continue
            tgt = by[lk] if lk else loose
            for pk, val in rv.items(): tgt[pk] += val
        pts = {k: (locate_pc(k[1]) if k[0] == "pc" else locate_addr(k[1])) for k in by}
        miss = [k for k, pt in pts.items() if pt is None]
        for k in miss:
            for pk, v in by[k].items(): loose[pk] += v
        # group identical coordinates into shared Voronoi sites
        coord_sites = defaultdict(lambda: defaultdict(float))
        for k, pt in pts.items():
            if not pt: continue
            xy_pt = tr.transform(*pt)
            ck = (round(float(xy_pt[0]), 1), round(float(xy_pt[1]), 1))
            for pk, v in by[k].items(): coord_sites[ck][pk] += v
        keys = list(coord_sites)
        if len(keys) < 4:
            print(f"  {eid}: only {len(keys)} located sites, skipping")
            continue
        cells = list(shapely.voronoi_polygons(MultiPoint(keys), extend_to=city.envelope.buffer(2000)).geoms)
        pt_tree = shapely.STRtree([Point(k) for k in keys])
        acc = defaultdict(lambda: defaultdict(float)); lost = 0.0
        for cell in cells:
            c_idx = [j for j in pt_tree.query(cell, predicate="intersects") if Point(keys[j]).within(cell.buffer(0.05))]
            if not c_idx: continue
            k = keys[c_idx[0]]
            cell_c = cell.intersection(city)
            hits = tree.query(cell_c, predicate="intersects"); w = {}
            for j in hits:
                a = cell_c.intersection(ug[j]).area
                if a > 0: w[j] = a
            if not w: lost += sum(coord_sites[k].values()); continue
            wp = {j: a / area[j] * pop[j] for j, a in w.items()}
            if sum(wp.values()) <= 0: wp = w
            t = sum(wp.values())
            for j, x in wp.items():
                for pn, v in coord_sites[k].items(): acc[ids[j]][pn] += v * x / t
        placed = sum(sum(coord_sites[k].values()) for k in keys); nl = sum(loose.values())
        cw = defaultdict(float)
        for d in acc.values():
            for pk, v in d.items(): cw[pk] += v
        pt_sum = sum(cw.values()); un = {u: sum(d.values()) for u, d in acc.items()}
        if pt_sum > 0 and nl > 0:
            for u, d in acc.items():
                for pk in list(cw): d[pk] += nl * un[u] / pt_sum * cw[pk] / pt_sum
        notes[eid] = (f"{len(keys)} sites / {placed:,.0f} votes placed, {nl:,.0f} unplaced ({len(miss)} locs missed)")
        E.append({"id": eid, "label": label, "kind": kind, "date": date})
        for uid, d in acc.items():
            t = sum(d.values())
            if t >= 30: M[uid][eid] = [None, None, {k: round(100 * d[k] / t, 1) for k in PARTIES if d.get(k)}]
    gc.write_text(json.dumps(pcache)); ac.write_text(json.dumps(acache))
    for e, s in notes.items(): print("  ", e, s)
    E.sort(key=lambda e: e["date"])
    g = lambda m, e, p: m[e][2].get(p, 0.0) if e in m else None
    D = {}
    for u, m in M.items():
        a, b = g(m, "tk25", "GL-PvdA"), g(m, "tk23", "GL-PvdA")
        D[u] = {"pvv25": g(m, "tk25", "PVV"), "gl_chg": round(a - b, 1) if a is not None and b is not None else None}
    ids_ = [e["id"] for e in E if e["kind"] == "tk"]
    return {"elections": E, "colors": COL,
            "series": [{"n": "GL-PvdA", "c": COL["GL-PvdA"], "ids": ids_, "parties": ["GL-PvdA", "GL", "PvdA"]}] +
                      [{"n": p, "c": COL[p], "ids": ids_, "parties": [p]} for p in ("D66", "VVD", "PVV", "DENK", "Volt", "PvdD", "SP")],
            "series_note": "share of valid votes, Tweede Kamer elections (GroenLinks and PvdA shown separately when on separate lists, summed in the series)",
            "derived": [{"id": "pvv25", "label": "PVV share, 2025", "fmt": "pct"},
                        {"id": "gl_chg", "label": "Change in GL-PvdA share, 2023→25", "fmt": "pp", "div": 10}],
            "m": dict(M), "d": D,
            "source": "Gemeente Amsterdam, Onderzoek en Statistiek: stembureau results (2006–2026 across Tweede Kamer, Gemeenteraad, Provinciale Staten, "
                      "European Parliament, and the 2016 and 2024 referendums), placed by postcode or address via PDOK Locatieserver; points form "
                      "Voronoi cells inside the city apportioned to buurten by population density. Shares are of valid votes; no turnout because "
                      "voters may cast ballots at any polling station in the municipality."}
