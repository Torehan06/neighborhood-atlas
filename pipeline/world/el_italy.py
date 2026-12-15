"""Italy: Milan, official results by sezione elettorale from the Comune di Milano open-data portal (dati.comune.milano.it).

  Camera dei Deputati 2022   list votes per sezione (Voti di lista, lists in the uninominal college; the Comune's "dati ufficiosi")
  European Parliament 2024   list votes per sezione
  Mayor 2021 (first round)   candidate votes per sezione

The Comune publishes no sezione outlines, only the stradario (every civico of the city and the sezione its residents vote in,
one file per election) and the civici with coordinates. So each sezione becomes the set of address points it serves: a civico is
placed at its coordinates (civici file; sub-units of one building are averaged, a civico that has since changed number falls back
to the average of its street), projected to EPSG:32632, and assigned to the NIL that contains it (nearest NIL within 300 m).
A sezione's electors and votes are spread over NILs in proportion to its civici in each NIL, i.e. by address count, which stands
in for the area its residents occupy. Sezioni with no address in the stradario (hospitals, prisons, special sections) are left out
and counted. Shares are of list (or candidate) votes; turnout is votanti / elettori.
"""
import csv
from collections import defaultdict
from wcommon import ROOT, get

RAW = ROOT / "data" / "raw" / "world" / "it_votes"
A = {"User-Agent": "neighborhood-atlas data pipeline"}
D = "https://dati.comune.milano.it/dataset/"
SRC = {
    "pol22_liste.csv": D + "7393762b-4a64-4153-bc21-067b4295ab9a/resource/77aabef9-08cd-42b9-a147-3437ebc37f43/download/ds1990_camera_20220925_voti_liste.csv",
    "pol22_riep.csv": D + "64a53c5e-5deb-4d39-af73-8bac75c4e6eb/resource/2dda3feb-679e-4e7b-9fd6-079e26d3046a/download/ds1986_camera_20220925_riepilogo_liste.csv",
    "eu24_liste.csv": D + "9f71a711-9bb7-40cf-aa57-398d68b55685/resource/8fb11a94-3ddc-453c-9a10-10c2efd70b4f/download/ds2747_europee_20240608_voti_liste.csv",
    "eu24_riep.csv": D + "4b0760fc-ecea-425c-bcf5-8cf0ecea5257/resource/0184f5ff-6120-4002-9f9d-d27c210bbb5b/download/ds2746_europee_20240608_riepilogo_sezioni.csv",
    "com21_liste.csv": D + "bef46f26-8821-47ad-892f-f116fd43874a/resource/115a9ec5-6ea7-431d-a454-2282afae19a5/download/ds1628_elezioni-comunali-2021-sindaco-voti-di-lista-per-sezione.csv",
    "com21_riep.csv": D + "3434dda5-0b83-43f9-94fb-5667752869b9/resource/4e79ffd5-ed08-4bbe-8aae-fa3009c84e01/download/ds1624_elezioni-comunali-2021-sindaco-riepiloghi-di-sezione.csv",
    "str21.csv": D + "dc07700f-5da7-4680-ae50-0b31f8be63a4/resource/7e931d44-5231-4c49-b56e-664d75f40795/download/ds1614_stradario_elettorale_2021.csv",
    "str22.zip": D + "747266d3-2f09-4c3d-8a37-06b7d66a9601/resource/64cffec1-544c-4ba7-a18b-6ca774a273cf/download/ds1979_stradario_elettorale_politiche_2022.zip",
    "str24.csv": D + "ba8b1bc3-377b-4b58-853e-b154ada169f5/resource/71565707-978d-4905-b829-601bbd0af3ed/download/ds2741_stradario_elettorale_apr2024.csv",
    "civ.zip": D + "5c6519f6-6d26-41c9-b53b-6106e08d1b90/resource/533b4e63-3d78-4bb5-aeb4-6c5f648f7f21/download/ds634_civici_coordinategeografiche_20261201_final_csv.zip",
}

COL = {"FdI": "#4a6fc9", "PD": "#e2001a", "Lega": "#2fa84f", "M5S": "#f2c80f", "FI": "#5ab4f0", "Azione-IV": "#8a7be0",
       "AVS": "#7fbf4f", "Sala": "#e2001a", "Bernardo": "#4a6fc9", "Other": "#999999"}
PARTIES = ["FdI", "PD", "Lega", "M5S", "FI", "Azione-IV", "AVS"]
PARTY = [("fratelli d'italia", "FdI"), ("partito democratico", "PD"), ("lega", "Lega"), ("movimento 5 stelle", "M5S"),
         ("forza italia", "FI"), ("azione", "Azione-IV"), ("alleanza verdi e sinistra", "AVS")]
CDX22 = ("FdI", "Lega", "FI", "NM")
ELECTIONS = [("com21", "2021 mayor (first round)", "local", 2021.76), ("pol22", "2022 Camera (list votes)", "general", 2022.73),
             ("eu24", "2024 European Parliament", "euro", 2024.44)]


def party(name, kind):
    n = name.lower()
    if kind == "com":
        return "Sala" if n.startswith("giuseppe sala") else "Bernardo" if n.startswith("luca bernardo") else "Other"
    if n.startswith("noi moderati/lupi"): return "NM"            # 2022 only; folded into FI's coalition measure, Other in the shares
    return next((v for k, v in PARTY if n.startswith(k)), "Other")


def rows(name, delim=";"):
    p = get(SRC[name], RAW / name, headers=A)
    if p.suffix == ".zip":
        import zipfile
        with zipfile.ZipFile(p) as z:
            f = next(n for n in z.namelist() if n.endswith(".csv"))
            data = z.read(f)
    else:
        data = p.read_bytes()
    try: txt = data.decode("utf-8-sig")
    except UnicodeDecodeError: txt = data.decode("cp1252")
    return list(csv.DictReader(txt.splitlines(), delimiter=delim))


def italy(c, U):
    import numpy as np, shapely
    from pyproj import Transformer
    RAW.mkdir(parents=True, exist_ok=True)
    tr = Transformer.from_crs(4326, 32632, always_xy=True)
    proj = lambda g: shapely.transform(g, lambda a: np.column_stack(tr.transform(a[:, 0], a[:, 1])))
    ids = [u["id"] for u in U]; ug = [proj(u["geometry"]) for u in U]; tree = shapely.STRtree(ug)

    # civico coordinates: (via, numero, suffix) -> mean point, with fallbacks to (via, numero) and to the street
    pt = defaultdict(list); pn = defaultdict(list); pv = defaultdict(list)
    for r in rows("civ.zip"):
        try: x, y = tr.transform(float(r["LONG_WGS84"]), float(r["LAT_WGS84"]))
        except ValueError: continue
        v, n = r["CODICE_VIA"], r["NUMERO"].strip()
        for suf in {(r["LETTERA"] or r["BARRA"] or "").strip().upper(), (r["BARRA"] or "").strip().upper(), (r["BARRA2"] or "").strip().upper()} - {""}:
            pt[(v, n, suf)].append((x, y))
        pn[(v, n)].append((x, y)); pv[v].append((x, y))
    mean = lambda L: (sum(p[0] for p in L) / len(L), sum(p[1] for p in L) / len(L))
    PT = {k: mean(L) for k, L in pt.items()}; PN = {k: mean(L) for k, L in pn.items()}; PV = {k: mean(L) for k, L in pv.items()}
    cache = {}

    def nil(x, y):
        k = (round(x), round(y))
        if k not in cache:
            p = shapely.Point(x, y); hit = tree.query(p, predicate="within")
            if len(hit): cache[k] = ids[hit[0]]
            else:
                j = int(tree.nearest(p)); cache[k] = ids[j] if ug[j].distance(p) < 300 else None
        return cache[k]

    def sezioni(name):
        """sezione -> {NIL id: number of civici}"""
        out = defaultdict(lambda: defaultdict(float)); how = defaultdict(int)
        for r in rows(name, "," if name == "str24.csv" else ";"):
            v = r["CODICE_VIA"]; n = (r["CIVICO"] or "").strip(); s = (r.get("BARRATO") or "").strip().upper()
            if (v, n, s) in PT: p = PT[(v, n, s)]; how["civico"] += 1
            elif (v, n) in PN: p = PN[(v, n)]; how["numero"] += 1
            elif v in PV: p = PV[v]; how["via"] += 1
            else: how["none"] += 1; continue
            u = nil(*p)
            if u is None: how["outside"] += 1; continue
            out[r["SEZIONE"].strip()][u] += 1
        print(f"  {name}: {len(out)} sezioni with civici; civici placed {dict(how)}")
        return out

    geo = {"com21": sezioni("str21.csv"), "pol22": sezioni("str22.zip"), "eu24": sezioni("str24.csv")}
    files = {"com21": ("com21_liste.csv", "com21_riep.csv", "com"), "pol22": ("pol22_liste.csv", "pol22_riep.csv", "pol"),
             "eu24": ("eu24_liste.csv", "eu24_riep.csv", "eu")}
    M = defaultdict(dict); RAWV = defaultdict(dict); E = []; lost = {}
    for eid, label, kind, date in ELECTIONS:
        fl, fr, k = files[eid]; g = geo[eid]
        el = {r["Sezione"].strip(): (float(r["Elettori"]), float(r["Votanti"])) for r in rows(fr)}
        votes = defaultdict(lambda: defaultdict(float))
        for r in rows(fl): votes[r["Sezione"].strip()][r["Lista"].strip()] += float(r["Voti"] or 0)
        acc = defaultdict(lambda: defaultdict(float)); rv = defaultdict(lambda: [0.0, 0.0]); miss = [0, 0]
        for s, (e, v) in el.items():
            if s not in g: miss[0] += 1; miss[1] += e; continue
            tot = sum(g[s].values())
            for u, n in g[s].items():
                w = n / tot; rv[u][0] += w * e; rv[u][1] += w * v
                for name, x in votes[s].items(): acc[u][party(name, k)] += w * x
        lost[eid] = f"{miss[0]} sezioni, {round(miss[1])} electors"
        E.append({"id": eid, "label": label, "kind": kind, "date": date})
        for u, d in acc.items():
            t = sum(d.values())
            if t < 30 or rv[u][0] <= 0: continue
            RAWV[u][eid] = {n: 100 * x / t for n, x in d.items()}
            sh = defaultdict(float)
            for n, x in d.items(): sh["Other" if n == "NM" else n] += x
            M[u][eid] = [round(100 * rv[u][1] / rv[u][0], 1), round(rv[u][0]), {n: round(100 * x / t, 1) for n, x in sorted(sh.items(), key=lambda a: (-a[1], a[0]))}]
    print("  sezioni with no civici in the stradario (left out):", lost)

    D = {}
    for u, m in M.items():
        r = RAWV[u]
        D[u] = {"cdx22": round(sum(r["pol22"].get(p, 0) for p in CDX22), 1) if "pol22" in r else None,
                "pd_chg": round(m["eu24"][2].get("PD", 0) - m["pol22"][2].get("PD", 0), 1) if "eu24" in m and "pol22" in m else None}
    ids_ = ["pol22", "eu24"]
    return {"elections": E, "colors": COL,
            "series": [{"n": p, "c": COL[p], "ids": ids_, "parties": [p]} for p in PARTIES],
            "series_note": "share of list votes, 2022 Camera and 2024 European Parliament",
            "derived": [{"id": "cdx22", "label": "Centre-right coalition share 2022 (FdI + Lega + FI + Noi Moderati)", "fmt": "pct"},
                        {"id": "pd_chg", "label": "Change in the PD vote 2022→24", "fmt": "pp", "div": 10}],
            "m": dict(M), "d": D,
            "source": "Comune di Milano open data (dati.comune.milano.it): results per sezione elettorale (Camera 2022 and European 2024, "
                      "the Comune's provisional 'dati ufficiosi'; mayor 2021 first round), spread over NIL by the civici each sezione serves "
                      "(stradario elettorale joined to the civici with coordinates, EPSG:32632), since no sezione outlines are published. "
                      "Shares are of list votes (Camera: votes for a list, not candidate-only votes); 2024 Forza Italia includes Noi Moderati, and Azione "
                      "stands alone (Italia Viva ran in Stati Uniti d'Europa, counted as Other). Turnout is votanti over elettori. "
                      "Sezioni with no civici (hospitals, prisons) are left out."}
