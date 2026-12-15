"""Mexico City: INE federal results for presidency, Chamber and Senate by casilla.
Cómputos cuts: 8 July 2018 21:30 and 8 June 2024 20:30. Keep entity 09, exclude
special casillas and use 2024 legislative acta types 4 (Chamber) and 3 (Senate).
Presidential totals include overseas records as coded by INE (0 in 2018, 4074 in 2024).

2018 retains the INE 2021 proxy from emagar/mxDistritos. For 2024 use the full
election map archived by Eriana-129. IECM INF-041-24 p. 158 documents 24 retirements
and 64 additions (5562–5625), so appending new polygons to the old map is unsafe.
See https://www.iecm.mx/www/taip/cg/inf/2024/INF-041-24.pdf#page=158
Allocate by fraction of section area in each mapped AGEB (EPSG:6372), without
redistributing votes outside the footprint. Report missing boundaries separately.
"""
import csv, io, json, re, struct, zipfile
from collections import defaultdict
import numpy as np, shapely
from pyproj import Transformer
from shapely.geometry import MultiPolygon, Polygon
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


def sections_2021():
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


def sections_2024(project):
    """Read only geometry and section labels from the pinned R Leaflet widget."""
    url = ("https://raw.githubusercontent.com/Eriana-129/Elecciones_alcaldias_2024_CDMX/"
           "5d407d723943472fe0aa428a1e5a2a277bb2a423/resultados_electorales_alcaldes_2024.html")
    html = get(url, RAW / "alcaldias-5d407d7.html", headers=A).read_text(encoding="utf-8")
    widget = next(x for x in re.findall(r'<script type="application/json"[^>]*>(.*?)</script>', html, re.S)
                  if '"addPolygons"' in x)
    args = next(c["args"] for c in json.loads(widget)["x"]["calls"]
                if c["method"] == "addPolygons" and c["args"][2] == "Secciones electorales")

    def ring(r):
        return list(zip(r["lng"], r["lat"], strict=True))

    out = {}
    for parts, label in zip(args[0], args[4], strict=True):
        # Local races without returns have a shorter label, including federal section 483.
        match = re.match(r"<b>(?:Alcaldía/Sección: .*?-|Sección )(\d+)</b>", label)
        if not match:
            raise ValueError(f"Unknown section label: {label[:80]}")
        sec = int(match[1])
        geom = MultiPolygon([Polygon(ring(p[0]), [ring(r) for r in p[1:]]) for p in parts])
        if sec in out or not geom.is_valid or geom.area <= 0:
            raise ValueError(f"Duplicate or invalid 2024 section {sec}")
        out[sec] = project(geom)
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
    RAW.mkdir(parents=True, exist_ok=True)
    old, new = sections_2021(), sections_2024(tf)
    added = set(range(5562, 5626))
    if len(new) != 5575 or new.keys() - old.keys() != added or len(old.keys() - new.keys()) != 24:
        raise ValueError("Unexpected CDMX section vintage (expected 24 retired and 64 new sections)")

    def weights(secs):
        return {s: [(ids[j], ug[j].intersection(g).area / g.area)
                    for j in tree.query(g, predicate="intersects")] for s, g in secs.items() if g.area > 0}

    by_year = {"18": weights(old), "24": weights(new)}
    f24 = get("https://computos2024.ine.mx/20240608_2030_COMPUTOS.zip", RAW / "c24.zip", headers=A)
    f18 = get("https://computos2018.ine.mx/20180708_2130_CW.zip", RAW / "c18.zip", headers=A)
    raw = {"pres24": (casillas(f24, "20240608_2030_COMPUTOS_PRES.zip", "PRES_2024.csv", "ID_ENTIDAD", G24), G24),
           "dip24": (casillas(f24, "20240608_2030_COMPUTOS_DIP_FED.zip", "DIP_FED_2024.csv", "ID_ENTIDAD", G24_LEG, {"4"}), G24_LEG),
           "sen24": (casillas(f24, "20240608_2030_COMPUTOS_SEN.zip", "SEN_2024.csv", "ID_ENTIDAD", G24_LEG, {"3"}), G24_LEG),
           "pres18": (casillas(f18, "20180708_2130_CW_presidencia.zip", "20180708_2130_CW_presidencia/presidencia.csv", "ID_ESTADO", G18), G18),
           "dip18": (casillas(f18, "20180708_2130_CW_diputaciones.zip", "20180708_2130_CW_diputaciones/diputaciones.csv", "ID_ESTADO", G18_LEG), G18_LEG),
           "sen18": (casillas(f18, "20180708_2130_CW_senadurias.zip", "20180708_2130_CW_senadurias/senadurias.csv", "ID_ESTADO", G18_LEG), G18_LEG)}
    M, tot = defaultdict(dict), {}
    for eid, (acc, groups) in raw.items():
        w = by_year[eid[-2:]]
        missing = acc.keys() - w.keys()
        if eid.endswith("24"):
            if missing or len(acc) != 5568 or not added <= acc.keys():
                raise ValueError(f"{eid}: unexpected INE coverage, missing polygons {sorted(missing)}")
            covered = {s: sum(f for _, f in w[s]) for s in added}
            allocated = sum(acc[s]["_total"] * covered[s] for s in added)
            print(f"  {eid}: {sum(acc[s]['_total'] for s in added):.0f} votes in 64 new sections, "
                  f"{sum(f > 0 for f in covered.values())} intersect mapped AGEBs ({allocated:.1f} votes by area)")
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
        unmatched = {s: int(acc[s]["_total"]) for s in sorted(missing)}
        mapped = sum(d["_total"] for d in t.values())
        if not 0 < mapped <= out["_total"] - sum(unmatched.values()):
            raise ValueError(f"{eid}: invalid AGEB allocation {mapped}")
        print(f"  {eid}: votes without polygon {unmatched}, {sum(unmatched.values())} total; "
              f"{mapped:.1f} votes allocated by area before display filters")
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
                      "and allocated by area within mapped AGEBs. Boundaries: INE 2021 via emagar/mxDistritos for 2018 (no polygon for overseas code 0 or sections 3096 and 3600), "
                      "2024 election sections via Eriana-129/Elecciones_alcaldias_2024_CDMX for 2024. Special casillas excluded. "
                      "INE assigns overseas presidential votes to section 4074 in 2024. "
                      "Turnout is votes cast over lista nominal; shares are of valid votes (null votes excluded)."}
