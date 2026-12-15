"""Sweden: Riksdag results per valdistrikt (Valmyndigheten), spread over RegSO areas by area in SWEREF 99 TM (EPSG:3006).

2022 districts come with the valdistrikt map Valmyndigheten publishes for that election (Stockholm county), 2018 districts with the
2018 map (all of Sweden, shapefile). "Uppsamlingsdistrikt" (collection districts for votes that cannot be tied to a place) have no
outline and are left out.
"""
import io, json, struct, zipfile
from collections import defaultdict
from wcommon import ROOT, get

A = {"User-Agent": "neighborhood-atlas data pipeline"}
PARTIES = ["S", "M", "SD", "V", "C", "KD", "MP", "L", "FI", "Other"]
COL = {"S": "#ee3b4b", "M": "#52bdec", "SD": "#e6d52b", "V": "#a8263a", "C": "#2fa84f", "KD": "#3b7fc4", "MP": "#83cf39",
       "L": "#4a9ae0", "FI": "#d42b8e", "Other": "#999999"}
P22 = {"Moderaterna": "M", "Arbetarepartiet-Socialdemokraterna": "S", "Centerpartiet": "C", "Vänsterpartiet": "V",
       "Miljöpartiet de gröna": "MP", "Kristdemokraterna": "KD", "Sverigedemokraterna": "SD",
       "Liberalerna (tidigare Folkpartiet)": "L", "Liberalerna": "L", "Feministiskt initiativ": "FI"}
KOM = ("0180", "0183", "0184")
V22 = "https://www.val.se/download/"
HIST = "https://historik.val.se/val/"

SE_GEO = {
    "14": (HIST + "ep2014/statistik/gis/valgeografi_valdistrikt.zip", "vd14.zip", "shp", "VD"),
    "18": (HIST + "val2018/statistik/2018_valgeografi_valdistrikt.zip", "vd18.zip", "shp", "VD"),
    "19": (HIST + "ep2019/statistik/ep2019_alla_valdistrikt.zip", "vd19.zip", "shp", "VD"),
    "22": (V22 + "18.162047b519a91d053311a201/1662820378259/valdistrikt-stockholms-lan.zip", "vd_sthlm.zip", "json", "Lkfv"),
    "24": (V22 + "18.162047b519a91d053311b7f6/1760947975598/valdistrikt-stockholms-lan-eu-val-2024.zip", "vd24_eu.zip", "json", "Lkfv"),
    "26": (V22 + "18.332cf48819bd61ac15138a3/1785490318728/valdistrikt-stockholm-lan-2026.zip", "vd26.zip", "json", "Valdistriktskod"),
}

SE_ELEC = [
    ("rd10", "2010 Riksdag", "rd", 2010.71, "14", "wide10", HIST + "val2010/statistik/slutligt_valresultat_valdistrikt_R.xls", "rd10.xls"),
    ("rf10", "2010 County council (Landsting)", "rf", 2010.71, "14", "wide10", HIST + "val2010/statistik/slutligt_valresultat_valdistrikt_L.xls", "rf10.xls"),
    ("kf10", "2010 Municipal council (Kommun)", "kf", 2010.71, "14", "wide10", HIST + "val2010/statistik/slutligt_valresultat_valdistrikt_K_antal.xls", "kf10.xls"),
    ("ep14", "2014 European Parliament", "ep", 2014.39, "14", "wide14", HIST + "ep2014/statistik/ep2014_valresultat_per_valdistrikt.xls", "ep14.xls"),
    ("rd14", "2014 Riksdag", "rd", 2014.70, "14", "wide14", HIST + "val2014/statistik/2014_riksdagsval_per_valdistrikt.xls", "rd14.xls"),
    ("rf14", "2014 County council (Landsting)", "rf", 2014.70, "14", "wide14", HIST + "val2014/statistik/2014_landstingsval_per_valdistrikt.xls", "rf14.xls"),
    ("kf14", "2014 Municipal council (Kommun)", "kf", 2014.70, "14", "wide14", HIST + "val2014/statistik/2014_kommunval_per_valdistrikt.xlsx", "kf14.xlsx"),
    ("rd18", "2018 Riksdag", "rd", 2018.69, "18", "wide18", HIST + "val2018/statistik/2018_R_per_valdistrikt.xlsx", "rd18.xlsx"),
    ("rf18", "2018 Region council (Landsting)", "rf", 2018.69, "18", "wide18", HIST + "val2018/statistik/2018_L_per_valdistrikt.xlsx", "rf18.xlsx"),
    ("kf18", "2018 Municipal council (Kommun)", "kf", 2018.69, "18", "wide18", HIST + "val2018/statistik/2018_K_per_valdistrikt.xlsx", "kf18.xlsx"),
    ("ep19", "2019 European Parliament", "ep", 2019.40, "19", "wide18", HIST + "ep2019/statistik/ep2019_rostfordelning_per_valdistrikt.xlsx", "ep19.xlsx"),
    ("rd22", "2022 Riksdag", "rd", 2022.69, "22", "tall", V22 + "18.162047b519a91d0533118f4b/1764336897948/Roster-per-distrikt-slutligt-antal-roster-inklusive-totalt-valdeltagande-riksdagsvalet-2022.xlsx", "rd22.xlsx"),
    ("rf22", "2022 Region council (Region Stockholm)", "rf", 2022.69, "22", "tall", V22 + "18.162047b519a91d0533118f4d/1764336772618/roster-per-distrikt-slutligt-antal-roster-inklusive-totalt-valdeltagande-regionval-2022.xlsx", "rf22.xlsx"),
    ("kf22", "2022 Municipal council (Kommun)", "kf", 2022.69, "22", "tall", V22 + "18.162047b519a91d0533118f4e/1764337121617/roster-per-distrikt-slutligt-antal-roster-inklusive-totalt-valdeltagande-kommunval-2022.xlsx", "kf22.xlsx"),
    ("ep24", "2024 European Parliament", "ep", 2024.44, "24", "tall", V22 + "18.162047b519a91d05331178aa/1718718968853/slutligt-valresultat-europaparlamentet-2024-vallokalernas-rostrakning.xlsx", "ep24.xlsx"),
    ("rd26", "2026 Riksdag", "rd", 2026.70, "26", "tall", V22 + "18.7faaad3f1a0b0c300e458a/1790069872234/roster-per-distrikt-slutligt-antal-roster-inklusive-totalt-valdeltagande-riksdagsvalet-2026.xlsx", "rd26.xlsx"),
    ("rf26", "2026 Region council (Region Stockholm)", "rf", 2026.70, "26", "tall", V22 + "18.7faaad3f1a0b0c300e4183a/1791371611110/roster-per-distrikt-slutligt-antal-roster-inklusive-totalt-valdeltagande-regionvalen-2026.xlsx", "rf26.xlsx"),
    ("kf26", "2026 Municipal council (Kommun)", "kf", 2026.70, "26", "tall", V22 + "18.70e610f1a1abb5e3c818/1793892152055/roster-per-distrikt-slutligt-antal-roster-inklusive-totalt-valdeltagande-kommunvalen-2026.xlsx", "kf26.xlsx"),
]


def read_shp(data, keep):
    """Polygons of a shapefile (bytes) whose record index is in keep(i) -> {i: shapely geometry}; no attributes."""
    import shapely
    from shapely.geometry import Polygon
    out, o, i = {}, 100, 0
    while o + 8 <= len(data):
        n = struct.unpack(">i", data[o + 4:o + 8])[0] * 2; rec = data[o + 8:o + 8 + n]; o += 8 + n
        if keep(i) and struct.unpack("<i", rec[:4])[0] == 5:
            np_, npt = struct.unpack("<ii", rec[36:44])
            parts = list(struct.unpack(f"<{np_}i", rec[44:44 + 4 * np_])) + [npt]
            pts = struct.unpack(f"<{2 * npt}d", rec[44 + 4 * np_:44 + 4 * np_ + 16 * npt])
            rings = [[(pts[2 * k], pts[2 * k + 1]) for k in range(parts[p], parts[p + 1])] for p in range(np_)]
            outers, holes = [], []
            for r in rings:
                a = sum(r[k][0] * r[k + 1][1] - r[k + 1][0] * r[k][1] for k in range(len(r) - 1))
                (outers if a < 0 else holes).append(Polygon(r))        # shapefile outer rings run clockwise
            g = shapely.union_all([shapely.make_valid(p) for p in outers])
            if holes: g = g.difference(shapely.union_all([shapely.make_valid(p) for p in holes]))
            out[i] = g
        i += 1
    return out


def read_dbf(data):
    n, hl, rl = struct.unpack("<xxxxIHH", data[:12]); f, o = [], 32
    while data[o] != 13: f.append((data[o:o + 11].split(b"\0")[0].decode(), data[o + 16])); o += 32
    rows = []
    for k in range(n):
        r = data[hl + k * rl + 1:hl + (k + 1) * rl + 1]; d, p = {}, 0
        for nm, ln in f: d[nm] = r[p:p + ln].decode("utf-8", "replace").strip(); p += ln
        rows.append(d)
    return rows


def _fnum(v):
    if v in (None, ""): return 0.0
    if isinstance(v, (int, float)): return float(v)
    return float(str(v).replace(" ", "").replace("\xa0", "").replace(",", ".") or 0)


def _read_wide_hist(path):
    from xls import read_xls
    from xlsx import read_xlsx
    rows = next(iter(read_xls(path).values())) if path.suffix == ".xls" else read_xlsx(path, 1)
    hi = next(i for i, r in enumerate(rows[:10]) if r and str(r[0] or "").strip().upper() in ("LAN", "LÄN"))
    h = [str(x or "").strip() for x in rows[hi]]
    i_lan, i_kom = 0, 1
    i_vd = next(i for i, x in enumerate(h) if x.upper() in ("VALDIST", "VALDISTRIKT"))
    p_cols = {}
    for code, col_names in (("M", ("M tal", "M")), ("C", ("C tal", "C")), ("L", ("FP tal", "FP", "L tal", "L")),
                            ("KD", ("KD tal", "KD")), ("S", ("S tal", "S")), ("V", ("V tal", "V")),
                            ("MP", ("MP tal", "MP")), ("SD", ("SD tal", "SD")), ("FI", ("FI tal", "FI"))):
        for cn in col_names:
            if cn in h: p_cols[code] = h.index(cn); break
    i_val = h.index("Rost Giltiga")
    i_vot = h.index("Rostande")
    i_reg = h.index("Rostb")
    out = {}
    for r in rows[hi + 1:]:
        if not r or r[i_lan] in (None, ""): continue
        try:
            code = f"{int(float(r[i_lan])):02d}{int(float(r[i_kom])):02d}{int(float(r[i_vd])):04d}"
        except (ValueError, TypeError):
            continue
        if code[:4] not in KOM: continue
        out[code] = {"v": {k: _fnum(r[j]) for k, j in p_cols.items()}, "valid": _fnum(r[i_val]),
                     "voters": _fnum(r[i_vot]), "reg": _fnum(r[i_reg])}
    return out


def _read_wide18(path):
    from xlsx import read_xlsx
    rows = read_xlsx(path, 2)
    hi = next(i for i, r in enumerate(rows[:6]) if r and str(r[0] or "").strip() == "LÄNSKOD")
    h = [str(x or "").strip() for x in rows[hi]]
    ix = {k: h.index(k) for k in h if k}
    p_keys = [k for k in ("S", "M", "SD", "V", "C", "KD", "MP", "L", "FI") if k in ix]
    out = {}
    for r in rows[hi + 1:]:
        if not r or r[ix["LÄNSKOD"]] in (None, ""): continue
        code = f"{int(_fnum(r[ix['LÄNSKOD']])):02d}{int(_fnum(r[ix['KOMMUNKOD']])):02d}{int(_fnum(r[ix['VALDISTRIKTSKOD']])):04d}"
        if code[:4] not in KOM: continue
        out[code] = {"v": {k: _fnum(r[ix[k]]) for k in p_keys}, "valid": _fnum(r[ix["RÖSTER GILTIGA"]]),
                     "voters": _fnum(r[ix["RÖSTANDE"]]), "reg": _fnum(r[ix["RÖSTBERÄTTIGADE"]])}
    return out


def _read_tall(path):
    from xlsx import read_xlsx
    rows = read_xlsx(path, 2)
    h = [str(x or "").strip() for x in rows[0]]
    i_kom = next((i for i, x in enumerate(h) if x in ("Kommun", "Kommunnamn")), None)
    i_kod = h.index("Valdistriktskod")
    i_p = next(i for i, x in enumerate(h) if x in ("Parti", "Parti/kategori"))
    i_v = h.index("Röster")
    i_r = h.index("Röstberättigade")
    i_g = h.index("Summa giltiga röster") if "Summa giltiga röster" in h else None
    d = defaultdict(lambda: {"v": defaultdict(float), "valid": 0.0, "voters": 0.0, "reg": 0.0, "sum_all": 0.0})
    for r in rows[1:]:
        if not r or len(r) <= i_r: continue
        code = str(r[i_kod] or "").strip()
        if code[:4] not in KOM and (i_kom is None or str(r[i_kom] or "").strip() not in ("Stockholm", "Solna", "Sundbyberg")):
            continue
        p = str(r[i_p] or "").strip(); n = _fnum(r[i_v]); reg = _fnum(r[i_r]); e = d[code]
        if reg > e["reg"]: e["reg"] = reg
        if i_g is not None and len(r) > i_g and _fnum(r[i_g]) > e["valid"]: e["valid"] = _fnum(r[i_g])
        if p in P22:
            e["v"][P22[p]] += n; e["sum_all"] += n
        elif p == "Summa giltiga röster":
            e["valid"] = n
        elif p == "Valdeltagande":
            e["voters"] = n
        elif p in ("Ogiltiga valsedlar", "Blanka valsedlar", "Ogiltiga", "Blanka"):
            e["voters"] += n
        else:
            e["sum_all"] += n
    out = {}
    for code, e in d.items():
        if e["valid"] <= 0 and e["sum_all"] > 0: e["valid"] = e["sum_all"]
        if e["voters"] <= 0 and e["valid"] > 0: e["voters"] = e["valid"] + e["voters"]
        out[code] = e
    return out


def sweden(c, U):
    import numpy as np, shapely
    from pyproj import Transformer
    from shapely.geometry import shape
    raw = ROOT / "data" / "raw" / "world" / "se_votes"; raw.mkdir(parents=True, exist_ok=True)
    tr = Transformer.from_crs(4326, 3006, always_xy=True)
    ids = [u["id"] for u in U]
    ug = [shapely.transform(u["geometry"], lambda a: np.column_stack(tr.transform(a[:, 0], a[:, 1]))) for u in U]
    tree = shapely.STRtree(ug)
    def weights(g):
        g = shapely.make_valid(g); w = {}
        for j in tree.query(g, predicate="intersects"):
            a = g.intersection(ug[j]).area
            if a > 0: w[j] = a
        t = sum(w.values())
        return [(j, a / t) for j, a in w.items()] if t else []
    W = {}
    for gk, (url, fn, gtype, field) in SE_GEO.items():
        z = zipfile.ZipFile(get(url, raw / fn, headers=A))
        if gtype == "json":
            polys = {f["properties"][field]: shape(f["geometry"])
                     for f in json.load(z.open(z.namelist()[0]))["features"]
                     if f["properties"][field][:4] in KOM}
        else:
            dbf_name = next(n for n in z.namelist() if n.endswith(".dbf"))
            shp_name = next(n for n in z.namelist() if n.endswith(".shp"))
            dbf = read_dbf(z.read(dbf_name))
            want = {i for i, r in enumerate(dbf) if r[field][:4] in KOM}
            shp = read_shp(z.read(shp_name), want.__contains__)
            polys = {dbf[i][field]: g for i, g in shp.items()}
        W[gk] = {k: weights(g) for k, g in polys.items()}
    R = {}
    for eid, label, kind, date, gk, fmt, url, fn in SE_ELEC:
        p = get(url, raw / fn, headers=A)
        if fmt in ("wide10", "wide14"): R[eid] = _read_wide_hist(p)
        elif fmt == "wide18": R[eid] = _read_wide18(p)
        else: R[eid] = _read_tall(p)
    E, M, check = [], defaultdict(dict), {}
    for eid, label, kind, date, gk, fmt, url, fn in SE_ELEC:
        acc = defaultdict(lambda: defaultdict(float)); used = skipped = 0; city = defaultdict(float)
        wg = W[gk]
        extra, base = defaultdict(float), defaultdict(float)
        for code, e in R[eid].items():
            if wg.get(code): base[code[:4]] += e["voters"]
            else: extra[code[:4]] += e["voters"]
        fac = {k: 1 + extra[k] / base[k] for k in base if base[k]}
        for code, e in R[eid].items():
            w = wg.get(code)
            if not w or not e["valid"]: skipped += e["valid"]; continue
            used += e["valid"]
            vals = {k: e["v"].get(k, 0.0) for k in PARTIES[:-1]}; vals["Other"] = max(e["valid"] - sum(vals.values()), 0.0)
            for k, v in vals.items(): city[k] += v
            city["_valid"] += e["valid"]; city["_voters"] += e["voters"] * fac.get(code[:4], 1); city["_reg"] += e["reg"]
            for j, s in w:
                a = acc[ids[j]]
                for k, v in vals.items(): a[k] += v * s
                a["_voters"] += e["voters"] * fac.get(code[:4], 1) * s; a["_reg"] += e["reg"] * s
        check[eid] = (used, skipped, dict(city))
        E.append({"id": eid, "label": label, "kind": kind, "date": date})
        for uid, a in acc.items():
            t = sum(a[k] for k in PARTIES)
            if t >= 100 and a["_reg"] > 0:
                M[uid][eid] = [round(100 * a["_voters"] / a["_reg"], 1), round(a["_reg"]), {k: round(100 * a[k] / t, 1) for k in PARTIES if a[k]}]
    for eid, (used, skipped, city) in check.items():
        if city.get("_valid"):
            print(f"  {eid}: {used:,.0f} placed, {skipped:,.0f} unplaced; S {100*city['S']/city['_valid']:.1f}, M {100*city['M']/city['_valid']:.1f}, SD {100*city['SD']/city['_valid']:.1f}")
    E.sort(key=lambda e: e["date"])
    g = lambda m, e, ks: round(sum(m[e][2].get(k, 0) for k in ks), 1) if e in m else None
    D = {u: {"rg26": g(m, "rd26", ("S", "V", "MP")),
             "sd_chg": round(g(m, "rd26", ("SD",)) - g(m, "rd18", ("SD",)), 1) if "rd26" in m and "rd18" in m else None} for u, m in M.items()}
    ids_ = [e["id"] for e in E if e["kind"] == "rd"]
    return {"elections": E, "colors": COL,
            "series": [{"n": p, "c": COL[p], "ids": ids_, "parties": [p]} for p in ("S", "M", "SD", "V", "C", "KD", "MP", "L")],
            "series_note": "share of valid votes, Riksdag elections",
            "derived": [{"id": "rg26", "label": "Red-green bloc (S + V + MP) share, 2026", "fmt": "pct"},
                        {"id": "sd_chg", "label": "Sweden Democrats (SD), change 2018→26", "fmt": "pp", "div": 5}],
            "m": dict(M), "d": D,
            "source": "Valmyndigheten (Swedish Election Authority): final election results per valdistrikt (2010–2026 across Riksdag, "
                      "Region/Landsting, Kommun, and European Parliament), with matching valdistrikt maps (2014–2026), spread over RegSO "
                      "areas by overlapping area (SWEREF 99 TM). Votes in collection districts (uppsamlingsdistrikt), which have no outline, "
                      "are added back to turnout in proportion to each municipality's districts; shares are of valid votes."}
