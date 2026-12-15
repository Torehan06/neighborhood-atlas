"""Sweden: Riksdag results per valdistrikt (Valmyndigheten), spread over RegSO areas by area in SWEREF 99 TM (EPSG:3006).

2022 districts come with the valdistrikt map Valmyndigheten publishes for that election (Stockholm county), 2018 districts with the
2018 map (all of Sweden, shapefile). "Uppsamlingsdistrikt" (collection districts for votes that cannot be tied to a place) have no
outline and are left out.
"""
import io, json, struct, zipfile
from collections import defaultdict
from wcommon import ROOT, get

A = {"User-Agent": "neighborhood-atlas data pipeline"}
V22 = "https://www.val.se/download/"
PARTIES = ["S", "M", "SD", "V", "C", "KD", "MP", "L", "Other"]
COL = {"S": "#ee3b4b", "M": "#52bdec", "SD": "#e6d52b", "V": "#a8263a", "C": "#2fa84f", "KD": "#3b7fc4", "MP": "#83cf39",
       "L": "#4a9ae0", "Other": "#999999"}
P22 = {"Moderaterna": "M", "Arbetarepartiet-Socialdemokraterna": "S", "Centerpartiet": "C", "Vänsterpartiet": "V",
       "Miljöpartiet de gröna": "MP", "Kristdemokraterna": "KD", "Sverigedemokraterna": "SD", "Liberalerna (tidigare Folkpartiet)": "L"}
KOM = ("0180", "0183", "0184")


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


def sweden(c, U):
    import numpy as np, shapely
    from pyproj import Transformer
    from shapely.geometry import shape
    from xlsx import read_xlsx
    raw = ROOT / "data" / "raw" / "world" / "se_votes"; raw.mkdir(parents=True, exist_ok=True)
    tr = Transformer.from_crs(4326, 3006, always_xy=True)
    ids = [u["id"] for u in U]
    ug = [shapely.transform(u["geometry"], lambda a: np.column_stack(tr.transform(a[:, 0], a[:, 1]))) for u in U]
    tree = shapely.STRtree(ug)
    # ---- districts: code -> polygon
    z = zipfile.ZipFile(get(V22 + "18.162047b519a91d053311a201/1662820378259/valdistrikt-stockholms-lan.zip", raw / "vd_sthlm.zip", headers=A))
    g22 = {f["properties"]["Lkfv"]: shape(f["geometry"]) for f in json.load(z.open(z.namelist()[0]))["features"] if f["properties"]["Lkfv"][:4] in KOM}
    z = zipfile.ZipFile(get("https://historik.val.se/val/val2018/statistik/2018_valgeografi_valdistrikt.zip", raw / "vd18.zip", headers=A))
    dbf = read_dbf(z.read("alla_valdistrikt.dbf"))
    want = {i for i, r in enumerate(dbf) if r["KOM"] in KOM}
    shp = read_shp(z.read("alla_valdistrikt.shp"), want.__contains__)
    g18 = {dbf[i]["VD"]: g for i, g in shp.items()}
    # ---- area weights: district code -> [(unit index, share)]
    def weights(g):
        g = shapely.make_valid(g); w = {}
        for j in tree.query(g, predicate="intersects"):
            a = g.intersection(ug[j]).area
            if a > 0: w[j] = a
        t = sum(w.values())
        return [(j, a / t) for j, a in w.items()] if t else []
    W = {22: {k: weights(g) for k, g in g22.items()}, 18: {k: weights(g) for k, g in g18.items()}}
    # ---- results: year -> district code -> (votes by group, valid, voters, registered)
    R = {}
    rows = read_xlsx(get(V22 + "18.162047b519a91d0533118f4b/1764336897948/Roster-per-distrikt-slutligt-antal-roster-inklusive-totalt-valdeltagande-riksdagsvalet-2022.xlsx",
                         raw / "rd22.xlsx", headers=A), 2)
    d = defaultdict(lambda: {"v": defaultdict(float), "valid": 0.0, "voters": 0.0, "reg": 0.0})
    for r in rows[1:]:
        if r[4] not in ("Stockholm", "Solna", "Sundbyberg"): continue
        code, p = r[5].strip(), r[9].strip(); n = float(r[10]); e = d[code]
        if p in P22: e["v"][P22[p]] += n
        elif p == "Summa giltiga röster": e["valid"] = n
        elif p == "Valdeltagande": e["voters"] = n; e["reg"] = float(r[11])
    R[22] = dict(d)
    rows = read_xlsx(get("https://historik.val.se/val/val2018/statistik/2018_R_per_valdistrikt.xlsx", raw / "rd18.xlsx", headers=A), 2)
    h = rows[0]; ix = {k: h.index(k) for k in h}; d = {}
    num = lambda r, k: float(r[ix[k]] or 0)
    for r in rows[1:]:
        code = r[ix["LÄNSKOD"]].zfill(2) + r[ix["KOMMUNKOD"]].zfill(2) + r[ix["VALDISTRIKTSKOD"]].zfill(4)
        if code[:4] not in KOM: continue
        d[code] = {"v": {k: num(r, k) for k in ("S", "M", "SD", "V", "C", "KD", "MP", "L")}, "valid": num(r, "RÖSTER GILTIGA"),
                   "voters": num(r, "RÖSTANDE"), "reg": num(r, "RÖSTBERÄTTIGADE")}
    R[18] = d
    # ---- spread
    E, M, check = [], defaultdict(dict), {}
    for y, eid, label, date in ((18, "rd18", "2018 Riksdag", 2018.69), (22, "rd22", "2022 Riksdag", 2022.69)):
        acc = defaultdict(lambda: defaultdict(float)); used = skipped = 0; city = defaultdict(float)
        # voters at collection districts have no place: for turnout only, add them to their municipality's districts pro rata
        extra, base = defaultdict(float), defaultdict(float)
        for code, e in R[y].items():
            if W[y].get(code): base[code[:4]] += e["voters"]
            else: extra[code[:4]] += e["voters"]
        fac = {k: 1 + extra[k] / base[k] for k in base if base[k]}
        for code, e in R[y].items():
            w = W[y].get(code)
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
        E.append({"id": eid, "label": label, "kind": "rd", "date": date})
        for uid, a in acc.items():
            t = sum(a[k] for k in PARTIES)
            if t >= 100 and a["_reg"] > 0:
                M[uid][eid] = [round(100 * a["_voters"] / a["_reg"], 1), round(a["_reg"]), {k: round(100 * a[k] / t, 1) for k in PARTIES if a[k]}]
    for eid, (used, skipped, city) in check.items():
        print(f"  {eid}: {used:,.0f} valid votes placed in districts with outlines, {skipped:,.0f} in districts without; "
              f"city: " + ", ".join(f"{k} {100 * city[k] / city['_valid']:.1f}" for k in PARTIES) + f"; turnout {100 * city['_voters'] / city['_reg']:.1f}")
    g = lambda m, e, ks: round(sum(m[e][2].get(k, 0) for k in ks), 1) if e in m else None
    D = {u: {"rg22": g(m, "rd22", ("S", "V", "MP")),
             "sd_chg": round(g(m, "rd22", ("SD",)) - g(m, "rd18", ("SD",)), 1) if "rd22" in m and "rd18" in m else None} for u, m in M.items()}
    ids_ = ["rd18", "rd22"]
    return {"elections": E, "colors": COL,
            "series": [{"n": p, "c": COL[p], "ids": ids_, "parties": [p]} for p in ("S", "M", "SD", "V", "C", "KD", "MP", "L")],
            "series_note": "share of valid votes, Riksdag elections",
            "derived": [{"id": "rg22", "label": "Red-green bloc (S + V + MP) share, 2022", "fmt": "pct"},
                        {"id": "sd_chg", "label": "Sweden Democrats (SD), change 2018→22", "fmt": "pp", "div": 5}],
            "m": dict(M), "d": D,
            "source": "Valmyndigheten (Swedish Election Authority): final Riksdag results per valdistrikt, 2018 and 2022, with the valdistrikt maps "
                      "published for each election, spread over RegSO areas by overlapping area (SWEREF 99 TM). Votes in collection districts "
                      "(uppsamlingsdistrikt), which have no outline, are left out. Turnout is votes cast over eligible voters, with the votes cast at collection districts added back in proportion to each municipality's districts; shares are of valid votes."}
