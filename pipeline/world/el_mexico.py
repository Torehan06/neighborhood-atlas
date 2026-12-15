"""Mexico City: INE presidential results by casilla (polling station), summed to sección electoral and spread over AGEBs.

  2018 presidential   INE Cómputos 2018 database (computos2018.ine.mx, 8 July 2018 21:30 cut, 100% of actas)
  2024 presidential   INE Cómputos Distritales 2024 database (computos2024.ine.mx, 8 June 2024 20:30 cut, 100% of actas)

Both national files are streamed and only entity 09 (Ciudad de México) rows are kept. Special casillas (tipo S, where anyone in
transit may vote) are left out of the sección sums: their voters are not residents of the sección and their lista nominal is a
fixed ballot allotment. Every other casilla is summed to its sección.

Sección polygons: INE Marco Geográfico Electoral, entity 09, 2021 vintage (the latest cut of INE's section shapefile available
without a login; mirrored in the emagar/mxDistritos repository). Secciones created after that cut have no polygon and are left
out; both are counted and printed. Each sección's votes go to the AGEBs it overlaps in proportion to the share of the sección's
area inside each AGEB (EPSG:6372). Shares are of valid votes (candidates plus unregistered candidates; null votes excluded);
turnout is all votes cast (nulls included) over lista nominal.

Not done: the 2024 Jefatura de Gobierno (IECM publishes no casilla-level file in an easy form that could be found).
"""
import csv, io, struct, zipfile
from collections import defaultdict
import numpy as np, shapely
from pyproj import Transformer
from shapely.geometry import Polygon
from wcommon import ROOT, get

RAW = ROOT / "data" / "raw" / "world" / "mx_votes"
A = {"User-Agent": "neighborhood-atlas data pipeline"}
SHP = "https://raw.githubusercontent.com/emagar/mxDistritos/master/mapasComparados/sec/shp/sec2021/df/SECCION."

E = [("pres18", "2018 presidential", "pres", 2018.5), ("dip18", "2018 Chamber of Deputies", "dip", 2018.5),
     ("sen18", "2018 Senate", "sen", 2018.5), ("pres24", "2024 presidential", "pres", 2024.43),
     ("dip24", "2024 Chamber of Deputies", "dip", 2024.43), ("sen24", "2024 Senate", "sen", 2024.43)]
# brightened from the brief's #b5243a (2.8:1 on the dark background) to #d6354d (3.8:1)
COLORS = {"Sheinbaum": "#d6354d", "López Obrador": "#d6354d", "Gálvez": "#3b78d8", "Anaya": "#3b78d8",
          "Máynez": "#ff8300", "Meade": "#2fa84f", "Morena–PT–PVEM": "#d6354d", "Morena–PT–PES": "#d6354d",
          "PAN–PRI–PRD": "#3b78d8", "PAN–PRD–MC": "#3b78d8", "PRI–PVEM–NA": "#2fa84f", "MC": "#ff8300",
          "Other": "#999999"}

G24 = {"Sheinbaum": ["PVEM", "PT", "MORENA", "PVEM_PT_MORENA", "PVEM_PT", "PVEM_MORENA", "PT_MORENA"],
       "Gálvez": ["PAN", "PRI", "PRD", "PAN_PRI_PRD", "PAN_PRI", "PAN_PRD", "PRI_PRD"],
       "Máynez": ["MC"], "Other": ["CANDIDATO/A NO REGISTRADO/A"]}
G24_LEG = {"Morena–PT–PVEM": G24["Sheinbaum"], "PAN–PRI–PRD": G24["Gálvez"], "MC": ["MC"],
           "Other": ["CANDIDATO/A INDEPENDIENTE", "CANDIDATO/A NO REGISTRADO/A"]}
G18 = {"López Obrador": ["PT", "MORENA", "ENCUENTRO SOCIAL", "PT_MORENA_PES", "PT_MORENA", "PT_PES", "MORENA_PES"],
       "Anaya": ["PAN", "PRD", "MOVIMIENTO CIUDADANO", "PAN_PRD_MC", "PAN_PRD", "PAN_MC", "PRD_MC"],
       "Meade": ["PRI", "PVEM", "NUEVA ALIANZA", "PRI_PVEM_NA", "PRI_PVEM", "PRI_NA", "PVEM_NA"],
       "Other": ["CAND_IND_01", "CAND_IND_02", "CNR"]}
G18_LEG = {"Morena–PT–PES": G18["López Obrador"], "PAN–PRD–MC": G18["Anaya"],
           "PRI–PVEM–NA": G18["Meade"], "Other": G18["Other"]}


def sections():
    """INE sección polygons for entity 09: {sección: geometry in EPSG:6372}."""
    p = {e: get(SHP + e, RAW / f"SECCION.{e}", headers=A) for e in ("shp", "dbf", "prj")}
    dbf = open(p["dbf"], "rb").read()
    n, hl, rl = struct.unpack("<xxxxIHH", dbf[:12])
    fields, i = [], 32
    while dbf[i] != 13:
        fields.append((dbf[i:i + 11].split(b"\0")[0].decode(), dbf[i + 16])); i += 32
    off, pos = {}, 1
    for nm, ln in fields: off[nm] = (pos, pos + ln); pos += ln
    sec = [int(dbf[hl + k * rl + off["SECCION"][0]: hl + k * rl + off["SECCION"][1]]) for k in range(n)]
    ent = [int(dbf[hl + k * rl + off["ENTIDAD"][0]: hl + k * rl + off["ENTIDAD"][1]]) for k in range(n)]
    b = open(p["shp"], "rb").read(); pos = 100; geoms = []
    while pos < len(b):
        ln = struct.unpack(">i", b[pos + 4:pos + 8])[0] * 2; rec = b[pos + 8:pos + 8 + ln]; pos += 8 + ln
        t = struct.unpack("<i", rec[:4])[0]
        if t == 0: geoms.append(None); continue
        npart, npts = struct.unpack("<ii", rec[36:44])
        parts = list(struct.unpack(f"<{npart}i", rec[44:44 + 4 * npart])) + [npts]
        xy = np.frombuffer(rec, "<f8", npts * 2, 44 + 4 * npart).reshape(-1, 2)
        g = None
        for a, z in zip(parts, parts[1:]):                  # rings: outer and inner alternate by orientation; xor handles both
            r = shapely.make_valid(Polygon(xy[a:z])) if z - a >= 4 else None
            if r is not None and not r.is_empty: g = r if g is None else g.symmetric_difference(r)
        geoms.append(g)
    assert len(geoms) == n, (len(geoms), n)
    # the .prj is WGS 84 / UTM 14N
    tr = Transformer.from_crs(32614, 6372, always_xy=True)
    out = {}
    for s, e, g in zip(sec, ent, geoms):
        if e == 9 and g is not None and not g.is_empty:
            out[s] = shapely.transform(g, lambda a: np.column_stack(tr.transform(a[:, 0], a[:, 1])))
    return out


def casillas(zpath, inner, member, ent_col, groups, tipo_acta=None):
    """Sum entity-09 casillas to {sección: {group: votes, '_total': all votes, '_ln': lista nominal}}; special casillas skipped."""
    outer = zipfile.ZipFile(zpath)
    z = zipfile.ZipFile(io.BytesIO(outer.read(inner))) if inner else outer
    txt = io.TextIOWrapper(io.BytesIO(z.read(member)), encoding="latin-1", newline="")
    rd = csv.reader(txt, delimiter="|")
    for r in rd:
        if r and r[0] == "CLAVE_CASILLA": h = r; break
    ix = {k: i for i, k in enumerate(h)}
    cl = lambda v: v.strip().replace("=", "").replace('"', "").replace("'", "")
    acc = defaultdict(lambda: defaultdict(float)); seen = skipped = 0
    for r in rd:
        if len(r) < len(h) - 3 or int(cl(r[ix[ent_col]]) or 0) != 9: continue
        if tipo_acta and "TIPO_ACTA" in ix and cl(r[ix["TIPO_ACTA"]]) not in tipo_acta: continue
        seen += 1
        if cl(r[ix["TIPO_CASILLA"]]) == "S": skipped += 1; continue
        try: ln = float(r[ix["LISTA_NOMINAL" if "LISTA_NOMINAL" in ix else "LISTA_NOMINAL_CASILLA"]]); tv = float(r[ix["TOTAL_VOTOS_CALCULADOS"]])
        except ValueError: continue
        s = int(cl(r[ix["SECCION"]]))
        a = acc[s]; a["_ln"] += ln; a["_total"] += tv
        for g, cols in groups.items():
            for c in cols:
                if c in ix:
                    v = cl(r[ix[c]])
                    a[g] += float(v) if v not in ("", "-") else 0.0
    print(f"  {member}: {seen} entity-09 casillas, {skipped} special skipped, {len(acc)} secciones")
    return acc


def mexico(c, U):
    proj = Transformer.from_crs(4326, 6372, always_xy=True)
    tf = lambda g: shapely.transform(g, lambda a: np.column_stack(proj.transform(a[:, 0], a[:, 1])))
    ids = [u["id"] for u in U]; ug = [tf(u["geometry"]) for u in U]; tree = shapely.STRtree(ug)
    secs = sections(); print(f"  {len(secs)} sección polygons (INE 2021 cut)")
    w = {}
    for s, g in secs.items():
        a = g.area
        if a > 0: w[s] = [(ids[j], ug[j].intersection(g).area / a) for j in tree.query(g, predicate="intersects")]
    RAW.mkdir(parents=True, exist_ok=True)
    f24 = get("https://computos2024.ine.mx/20240608_2030_COMPUTOS.zip", RAW / "c24.zip", headers=A)
    f18 = get("https://computos2018.ine.mx/20180708_2130_CW.zip", RAW / "c18.zip", headers=A)
    raw = {"pres24": (casillas(f24, "20240608_2030_COMPUTOS_PRES.zip", "PRES_2024.csv", "ID_ENTIDAD", G24), G24),
           "dip24": (casillas(f24, "20240608_2030_COMPUTOS_DIP_FED.zip", "DIP_FED_2024.csv", "ID_ENTIDAD", G24_LEG, {"4"}), G24_LEG),
           "sen24": (casillas(f24, "20240608_2030_COMPUTOS_SEN.zip", "SEN_2024.csv", "ID_ENTIDAD", G24_LEG, {"3"}), G24_LEG),
           "pres18": (casillas(f18, "20180708_2130_CW_presidencia.zip", "20180708_2130_CW_presidencia/presidencia.csv", "ID_ESTADO", G18), G18),
           "dip18": (casillas(f18, "20180708_2130_CW_diputaciones.zip", "20180708_2130_CW_diputaciones/diputaciones.csv", "ID_ESTADO", G18_LEG), G18_LEG),
           "sen18": (casillas(f18, "20180708_2130_CW_senadurias.zip", "20180708_2130_CW_senadurias/senadurias.csv", "ID_ESTADO", G18_LEG), G18_LEG)}
    M, tot, miss = defaultdict(dict), {}, {}
    for eid, (acc, groups) in raw.items():
        miss[eid] = sorted(set(acc) - set(w))
        t = defaultdict(lambda: defaultdict(float)); out = defaultdict(float)
        for s, a in acc.items():
            for g in (*groups, "_total", "_ln"): out[g] += a[g]
            for uid, f in w.get(s, ()):
                for g in (*groups, "_total", "_ln"): t[uid][g] += f * a[g]
        tot[eid] = dict(out)
        for uid, d in t.items():
            valid = sum(d[g] for g in groups)
            if valid >= 30 and d["_ln"] > 0 and d["_total"] / d["_ln"] <= 1:
                M[uid][eid] = [round(100 * d["_total"] / d["_ln"], 1), round(d["_ln"]),
                               {g: round(100 * d[g] / valid, 1) for g in sorted(groups, key=lambda g: -d[g])}]
        print(f"  {eid}: {len(miss[eid])} secciones with votes but no 2021 polygon: {sum(acc[s]['_total'] for s in miss[eid]):.0f} votes")
    print("  CDMX totals (non-special casillas, votes):", {e: {k: round(v) for k, v in t.items()} for e, t in tot.items()})
    D = {}
    for uid, m in M.items():
        a, b = m.get("pres18"), m.get("pres24")
        D[uid] = {"sheinbaum24": b[2].get("Sheinbaum") if b else None,
                  "morena_chg": round(b[2]["Sheinbaum"] - a[2]["López Obrador"], 1) if a and b else None}
    first = ["pres18", "pres24"]
    return {"elections": [{"id": e, "label": l, "kind": k, "date": d} for e, l, k, d in E], "colors": COLORS,
            "series": [{"n": "Morena bloc (López Obrador, Sheinbaum)", "c": COLORS["Sheinbaum"], "ids": first, "parties": ["López Obrador", "Sheinbaum"]},
                       {"n": "PAN-led bloc (Anaya, Gálvez)", "c": COLORS["Gálvez"], "ids": first, "parties": ["Anaya", "Gálvez"]},
                       {"n": "PRI bloc (Meade)", "c": COLORS["Meade"], "ids": ["pres18"], "parties": ["Meade"]},
                       {"n": "MC (Máynez)", "c": COLORS["Máynez"], "ids": ["pres24"], "parties": ["Máynez"]}],
            "series_note": "share of valid votes in the presidential vote, by bloc",
            "derived": [{"id": "sheinbaum24", "label": "Sheinbaum share, 2024 presidential", "fmt": "pct"},
                        {"id": "morena_chg", "label": "Change in the Morena-bloc vote 2018→24", "fmt": "pp", "div": 10}],
            "m": dict(M), "d": D,
            "source": "INE federal results by casilla (Cómputos 2018 and Cómputos Distritales 2024, 100% of actas: presidency, Senate and Chamber of Deputies), summed to sección electoral "
                      "and spread over AGEBs by area using INE's Marco Geográfico Electoral section outlines (2021 cut). Special casillas are left out. "
                      "Turnout is votes cast over lista nominal; shares are of valid votes (null votes excluded)."}
