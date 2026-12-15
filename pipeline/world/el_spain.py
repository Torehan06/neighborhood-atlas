"""Spain: official results by census section (sección censal), from the two city councils' open-data portals.

  Madrid     datos.madrid.es (Subdirección General de Estadística), results by mesa electoral: Congreso Nov 2019 and
             July 2023, municipal 2023, European 2024. Rows carry district, section and mesa; mesas are summed to sections.
  Barcelona  opendata-ajuntament.barcelona.cat, results by census section (CKAN datastore): Congreso Nov 2019, July 2023
             and Nov 2026 (provisional), municipal 2023, European 2024.

Units are INE census sections with id = 5-digit municipality + 2-digit district + 3-digit section, so every result joins
by code. Sections whose code does not exist in the units (codes are redrawn between elections) are left out and counted.
Shares are of valid votes (blank votes included), the official convention; turnout is votes cast / electors.
The Interior Ministry's own mesa files (infoelectoral) sit behind a bot check, so they are not used here.
"""
import json
from collections import defaultdict
from wcommon import ROOT, get

RAW = ROOT / "data" / "raw" / "world" / "es_votes"
MAD = "https://datos.madrid.es/dataset"
BCN_API = "https://opendata-ajuntament.barcelona.cat/data/api/3/action/datastore_search"

COLORS = {"PSOE": "#e30613", "PP": "#1d84ce", "Vox": "#63be21", "Sumar": "#e5007d", "Junts": "#20c0b2", "ERC": "#ffb232",
          "CUP": "#ffed00", "Cs": "#eb6109", "Más Madrid": "#0b8f5a", "BComú": "#7b2d8e", "Other": "#999999"}

GROUPS = {
    "PSOE": {"PSOE", "PSC-PSOE", "PSC", "PSC-CP"},
    "PP": {"PP"},
    "Vox": {"VOX"},
    "Sumar": {"SUMAR", "SUMAR-ECP", "ECPGUANYEM", "COMUNS-FA", "PODEMOS-IU", "PODEMOS-IU EQUO"},
    "Junts": {"JUNTS", "JUNTS UE", "JXCAT-JUNTS", "JXCAT", "TRIASXBCN"},
    "ERC": {"ERC", "ERC-SOBIRANISTES", "ERC-AM", "ERC-ARA REPÚBLIQUES", "AHORA REPÚBLICAS (ERC-EH BILDU-BNG-ARA MÉS)"},
    "CUP": {"CUP-PR", "CUP-AMUNT"},
    "Cs": {"CS"},
    "Más Madrid": {"MM-VQ"},
    "BComú": {"BCOMU-C"},
}
LOOKUP = {code: g for g, codes in GROUPS.items() for code in codes}
BLANK = {"BLANCO", "VOTS BLANCS", "BLANCS"}

# id, label, kind, date, Madrid file, Barcelona resource (datastore id)
ELECTIONS = [
    ("cong2019n", "Nov 2019 general (Congreso)", "general", 2019.86,
     ("mad_cong_2.xls", f"{MAD}/210278-0-elecciones-congreso-diputados/resource/210278-2-elecciones-congreso-diputados-xls/download/210278-2-elecciones-congreso-diputados-xls.xls"),
     "16bba718-17b9-4477-ba68-323899881ddf"),
    ("mun2023", "2023 municipal", "local", 2023.41,
     ("mad_mun_1.xlsx", f"{MAD}/210285-0-elecciones-ayuntamiento-madrid/resource/210285-1-elecciones-ayuntamiento-madrid-xlsx/download/210285-1-elecciones-ayuntamiento-madrid-xlsx.xlsx"),
     "6dded8d1-1768-4576-88fb-252d77ca756a"),
    ("cong2023", "July 2023 general (Congreso)", "general", 2023.56,
     ("mad_cong_9.xlsx", f"{MAD}/210278-0-elecciones-congreso-diputados/resource/210278-9-elecciones-congreso-diputados-xlsx/download/210278-9-elecciones-congreso-diputados-xlsx.xlsx"),
     "e8fce35e-46b9-429e-a29f-945c33a3a8ef"),
    ("eur2024", "2024 European Parliament", "eu", 2024.44,
     ("mad_eur_8.xlsx", f"{MAD}/210313-0-elecciones-parlamento-europeo/resource/210313-8-elecciones-parlamento-europeo-xlsx/download/210313-8-elecciones-parlamento-europeo-xlsx.xlsx"),
     "a578fcfb-ac13-4134-ad8d-47d066e8264e"),
    ("cong2026", "Nov 2026 general (Congreso), provisional", "general", 2026.91, None, "fbd7b353-82c9-4f86-b445-3103a770a553"),
]


def group(code):
    return LOOKUP.get(" ".join(str(code).upper().split()), "Other")


def madrid_sections(file_url):
    """{CUSEC: (electors, votes cast, valid, {group: votes})} summed over mesas; also the portal's city total row."""
    name, url = file_url
    path = get(url, RAW / name)
    if name.endswith(".xlsx"):
        from xlsx import read_xlsx
        rows = read_xlsx(path)
    else:
        from xls import read_xls
        rows = next(iter(read_xls(path).values()))
    head = next(r for r in rows if len(r) > 5 and r[5] == "Abstención")
    names = [" ".join(str(x).split()) if x else "" for x in head]
    num = lambda v: float(v) if v not in (None, "") else 0.0
    out = {}; total = None
    for r in rows:
        if not r: continue
        if r[0] == "Ciudad de Madrid":
            total = (num(r[4]), num(r[6]), num(r[8]), {names[i]: num(r[i]) for i in range(11, len(names)) if names[i] and i < len(r)}); continue
        if not str(r[0]).strip().replace(".0", "").isdigit(): continue
        key = "28079%02d%03d" % (int(float(r[0])), int(float(r[2])))
        e, v, ok = num(r[4]), num(r[6]), num(r[8])
        d = out.setdefault(key, [0.0, 0.0, 0.0, defaultdict(float)])
        d[0] += e; d[1] += v; d[2] += ok
        for i in range(11, min(len(names), len(r))):
            if names[i]: d[3][names[i]] += num(r[i])
    return out, total


def barcelona_sections(rid):
    rows, off, tot = [], 0, None
    while tot is None or off < tot:
        p = get(f"{BCN_API}?resource_id={rid}&limit=20000&offset={off}", RAW / f"bcn_{rid[:8]}_{off}.json")
        j = json.load(open(p, encoding="utf-8"))["result"]; tot = j["total"]
        rows += j["records"]; off += 20000
        if not j["records"]: break
    out = {}
    for r in rows:
        key = "08019%02d%03d" % (int(float(r["Codi_Districte"])), int(float(r["Seccio_Censal"])))
        d = out.setdefault(key, {})
        d[r["Camp"]] = d.get(r["Camp"], 0.0) + float(r["Nombre"] or 0)
    res = {}; tot_d = defaultdict(float); parties = defaultdict(float)
    for k, d in out.items():
        e, v, ok = d.get("Electors", 0.0), d.get("Votants", 0.0), d.get("Vots vàlids", 0.0)
        pv = {c: x for c, x in d.items() if c not in ("Electors", "Votants", "Vots vàlids", "Nuls", "Vots nuls", "Blancs", "Vots blancs")}
        res[k] = [e, v, ok, pv]
    return res, None


def spain(c, U):
    slug = c["slug"]; madrid = slug == "madrid"
    ids = {u["id"] for u in U}
    E, M, notes = [], defaultdict(dict), []
    totals = {}
    for eid, label, kind, date, mad, bcn in ELECTIONS:
        if madrid and mad is None: continue
        sec, official = madrid_sections(mad) if madrid else barcelona_sections(bcn)
        hit = {k: v for k, v in sec.items() if k in ids}
        votes_all = sum(v[1] for v in sec.values()); votes_hit = sum(v[1] for v in hit.values())
        print(f"  {slug} {eid}: {len(hit)} of {len(sec)} result sections match the {len(ids)} units "
              f"({100 * len(hit) / len(ids):.1f}% of units, {100 * votes_hit / votes_all:.2f}% of votes cast)")
        if len(hit) < len(sec): notes.append(f"{label}: {len(sec) - len(hit)} result sections ({100 * (1 - votes_hit / votes_all):.1f}% of the votes) match no unit")
        E.append({"id": eid, "label": label, "kind": kind, "date": date})
        agg = defaultdict(float)
        for k, (el, vo, ok, pv) in hit.items():
            if el <= 0 or ok < 10: continue
            g = defaultdict(float)
            for code, x in pv.items(): g[group(code)] += x
            M[k][eid] = [round(100 * vo / el, 1), int(round(el)),
                         {p: round(100 * x / ok, 1) for p, x in sorted(g.items(), key=lambda t: (-t[1], t[0]))}]
            for p, x in g.items(): agg[p] += x
        # city-wide check: every section in the file (matched or not) vs the matched sections, shares of valid votes
        allg = defaultdict(float)
        for el, vo, ok, pv in sec.values():
            for code, x in pv.items(): allg[group(code)] += x
        okall = sum(v[2] for v in sec.values()); okhit = sum(v[2] for v in hit.values())
        totals[eid] = {"units": len(hit), "sections_in_file": len(sec), "turnout_all": round(100 * votes_all / sum(v[0] for v in sec.values()), 2),
                       "all": {p: round(100 * x / okall, 2) for p, x in sorted(allg.items(), key=lambda t: -t[1])[:8]},
                       "matched": {p: round(100 * x / okhit, 2) for p, x in sorted(agg.items(), key=lambda t: -t[1])[:8]},
                       "official_total": None if official is None else {p: round(100 * x / official[2], 2) for p, x in sorted(official[3].items(), key=lambda t: -t[1])[:6]}}
    json.dump(totals, open(RAW / f"{slug}_totals_check.json", "w"), ensure_ascii=False, indent=1)
    sh = lambda m, eid, *ps: round(sum(m[eid][2].get(p, 0) for p in ps), 1) if eid in m else None
    Dv = {}
    for uid, m in M.items():
        a, b = sh(m, "cong2019n", "PSOE"), sh(m, "cong2023", "PSOE")
        Dv[uid] = {"ppvox23": sh(m, "cong2023", "PP", "Vox"),
                   "psoe_chg": round(b - a, 1) if a is not None and b is not None else None}
    gen = [e["id"] for e in E if e["kind"] == "general"]
    big = {p for eid in gen for m in M.values() if eid in m for p, x in m[eid][2].items() if x >= 25}   # parties that win a quarter of a section somewhere
    lead = ["PSOE", "PP", "Vox", "Sumar", "Junts", "ERC", "CUP"]
    series = [{"n": "PSOE (PSC in Catalonia)" if not madrid else "PSOE", "c": COLORS["PSOE"], "ids": gen, "parties": ["PSOE"]},
              {"n": "PP", "c": COLORS["PP"], "ids": gen, "parties": ["PP"]},
              {"n": "Vox", "c": COLORS["Vox"], "ids": gen, "parties": ["Vox"]},
              {"n": "Sumar (Unidas Podemos / En Comú Podem in 2019)", "c": COLORS["Sumar"], "ids": gen, "parties": ["Sumar"]}]
    if not madrid:
        series += [{"n": p, "c": COLORS[p], "ids": gen, "parties": [p]} for p in ("Junts", "ERC", "CUP")]
    sumar_note = ("Sumar includes Unidas Podemos (Podemos-IU) in 2019. " if madrid else
                  "Sumar includes En Comú Podem in 2019 and the Comuns list in 2026. ") + \
                 "Podemos running alone in the 2024 European and 2023 municipal elections is in Other. "
    return {
        "elections": E, "colors": COLORS, "series": series,
        "series_note": "share of valid votes, general elections (Congreso)",
        "derived": [{"id": "ppvox23", "label": "PP + Vox share, July 2023 general", "fmt": "pct"},
                    {"id": "psoe_chg", "label": ("Change in the PSC-PSOE vote, Nov 2019→July 2023" if not madrid else "Change in the PSOE vote, Nov 2019→July 2023"),
                     "fmt": "pp", "div": 10}],
        "m": dict(M), "d": Dv,
        "source": ((f"Madrid City Council open data (datos.madrid.es, Subdirección General de Estadística): results by electoral mesa, summed to census sections. "
                    "Congreso Nov 2019 and July 2023 (the 2023 file is provisional), municipal 2023, European 2024. "
                    if madrid else
                    "Barcelona City Council open data (opendata-ajuntament.barcelona.cat): results by census section. Congreso Nov 2019, July 2023 and "
                    "Nov 2026 (published as provisional), municipal 2023, European 2024. PSOE is the PSC; Junts includes the Trias per Barcelona list in 2023. ")
                   + sumar_note + "Más Madrid / BComú are the municipal lists. Shares are of valid votes including blanks; turnout is votes cast over electors. "
                   "Sections whose code is not in the 2024 INE section boundaries are left out"
                   + (" (" + "; ".join(notes) + ")" if notes else " (every section matched)") + "."),
    }
