"""Election results per unit, for cities whose country publishes small-area results.

  python3 w_elections.py <slug>     (after adapters.py)  ->  data/world/<slug>/elections.json

elections.json:
  elections  [{"id", "label", "kind", "date" (decimal year)}] oldest first
  colors     {party or candidate: colour}
  series     [{"n": label, "c": colour, "ids": [election ids], "parties": [names summed], "dash": 0/1}]  the history chart
  derived    [{"id", "label", "fmt", "div"?}]  country-specific measures, values in d
  m          {unit id: {election id: [turnout %, registered voters, {party: share of valid votes}]}}
  d          {unit id: {derived id: value}}
  source     one line for the page

One function per country, chosen by the city config's "elections" key: defined here, or in el_<key>.py next to this file.
"""
import json, sys
from pathlib import Path
from wcommon import ROOT, city, data_dir, load_units

sys.path.insert(0, str(ROOT / "pipeline"))


# Atlas mahalle ids whose YSK spelling differs (district-prefixed norm of the YSK name -> atlas id).
TR_UID_ALIASES = {"gursu-canbazlarkoyu": "gursu-canbazlar", "nilufer-yaylacik": "nilufer-yayalacik",
                  "osmangazi-ahmetpasa": "osmangazi-ahmatpasa", "osmangazi-alacamescit": "osmangazi-alacamascit",
                  "beyoglu-mueyyetzade": "beyoglu-mueyyedzade"}


def turkey(c, U):
    """YSK ballot-box results aggregated to mahalle (hamikumbasar/turkiye-secim-haritasi, CC BY-SA 4.0): the same 15
    votes and derived measures as the Ankara atlas. Local races are the district-mayor vote."""
    from common import norm, ballot_counts
    raw = ROOT / "data" / "raw"
    prov = c["tr_province"]
    names = json.load(open(raw / "secim" / f"mahalle_names_{c['tr_plate']}.json"))
    did = {r["district_id"]: r["district_name"] for r in json.load(open(raw / "yerlesimler.json")) if r["province_name"] == prov}
    ids = {u["id"] for u in U}
    E = [("2009yerel", "2009 local (district mayor)", "local", 2009.24), ("2010referandum", "2010 referendum", "ref", 2010.7),
         ("2011", "2011 general", "general", 2011.45), ("2014yerel", "2014 local (district mayor)", "local", 2014.25),
         ("2014cb", "2014 presidential", "pres", 2014.6), ("2015Haziran", "June 2015 general", "general", 2015.43),
         ("2015Kasim", "Nov 2015 general", "general", 2015.84), ("2017referandum", "2017 referendum", "ref", 2017.29),
         ("2018", "2018 general", "general", 2018.48), ("2018cb", "2018 presidential", "pres", 2018.48),
         ("2019yerel", "2019 local (district mayor)", "local", 2019.24), ("2023", "2023 general", "general", 2023.37),
         ("2023cb1tur", "2023 presidential, round 1", "pres", 2023.37), ("2023cb2tur", "2023 presidential, runoff", "pres", 2023.4),
         ("2024yerel", "2024 local (district mayor)", "local", 2024.25)]
    M, counts = {}, {}
    for eid, *_ in E:
        d = json.load(open(raw / "secim" / f"{eid}.json"))
        for k, dn in did.items():
            for rid, v in d.get(k, {}).items():
                nm = names.get(k, {}).get(rid, {}).get("ad")
                uid = f"{norm(dn)}-{norm(nm)}" if nm else None
                uid = TR_UID_ALIASES.get(uid, uid)
                if uid not in ids or not v.get("gecerliOy"): continue
                tot = v["gecerliOy"]; turn = v.get("katilim")
                shares = {p: round(100 * x["oy"] / tot, 1) for p, x in sorted(v["oy"].items(), key=lambda t: (-t[1]["oy"], t[0]))}
                counts.setdefault(uid, {})[eid] = ballot_counts(v)
                M.setdefault(uid, {})[eid] = [turn if turn is not None and turn <= 100 else None, v.get("secmen"), shares]
    sh = lambda m, eid, *ps: None if eid not in m else round(sum(m[eid][2].get(p, 0) for p in ps), 1)
    CUM = ("AK Parti", "MHP", "BBP")
    Dv = {}
    for uid, m in M.items():
        c19, c24 = sh(m, "2019yerel", *CUM), sh(m, "2024yerel", *CUM)
        g = m.get("2023"); enp = round(1 / sum((x / 100) ** 2 for x in g[2].values()), 2) if g and g[2] else None
        t19, t24 = (m.get("2019yerel") or [None])[0], (m.get("2024yerel") or [None])[0]
        Dv[uid] = {"swing": round(c24 - c19, 1) if c19 is not None and c24 is not None else None,
                   "erd23": sh(m, "2023cb2tur", "Recep Tayyip Erdoğan"), "enp23": enp,
                   "turn_19_24": round(t24 - t19, 1) if t19 is not None and t24 is not None else None}
    GEN = ["2011", "2015Haziran", "2015Kasim", "2018", "2023"]
    ERD = ["2010referandum", "2014cb", "2017referandum", "2018cb", "2023cb1tur", "2023cb2tur"]
    return {
        "elections": [{"id": a, "label": b, "kind": k, "date": t} for a, b, k, t in E],
        "colors": {"CHP": "#d7191c", "AK Parti": "#f2a900", "YENİDEN REFAH": "#1b8a3c", "MHP": "#a3262a", "İYİ Parti": "#3aa6d8",
                   "DEM Parti": "#7b3fa0", "HDP": "#7b3fa0", "YEŞİL SOL": "#7b3fa0", "ZP": "#1f3f8f", "BBP": "#5b2c83", "SP": "#6d9c3a",
                   "DSP": "#4a7fb5", "DP": "#9b5d3b", "Bağımsız": "#8a8a8a", "Diğer": "#bbbbbb", "Evet": "#f2a900", "Hayır": "#d7191c",
                   "Recep Tayyip Erdoğan": "#f2a900", "Kemal Kılıçdaroğlu": "#d7191c", "Ekmeleddin İhsanoğlu": "#d7191c",
                   "Muharrem İnce": "#d7191c", "Selahattin Demirtaş": "#7b3fa0", "Meral Akşener": "#3aa6d8", "Sinan Oğan": "#1f3f8f",
                   "Temel Karamollaoğlu": "#6d9c3a", "Doğu Perinçek": "#555555"},
        "series": [{"n": 'Erdoğan / "Yes"', "c": "#ff7a1a", "dash": 1, "ids": ERD, "parties": ["Recep Tayyip Erdoğan", "Evet"]},
                   {"n": "AK Parti", "c": "#c98a00", "ids": GEN, "parties": ["AK Parti"]},
                   {"n": "CHP", "c": "#d7191c", "ids": GEN, "parties": ["CHP"]},
                   {"n": "MHP", "c": "#7a1c20", "ids": GEN, "parties": ["MHP"]},
                   {"n": "İYİ", "c": "#3aa6d8", "ids": ["2018", "2023"], "parties": ["İYİ Parti"]},
                   {"n": "HDP / YSP", "c": "#7b3fa0", "ids": GEN, "parties": ["HDP", "YEŞİL SOL"]}],
        "series_note": 'general elections, plus Erdoğan / "Yes" in every presidential vote and referendum',
        "derived": [{"id": "swing", "label": "Swing 2019→24, AKP+MHP+BBP (district mayor)", "fmt": "pp", "div": 30},
                    {"id": "erd23", "label": "Erdoğan share, 2023 runoff", "fmt": "pct"},
                    {"id": "enp23", "label": "Effective number of parties, 2023", "fmt": "num"},
                    {"id": "turn_19_24", "label": "Turnout change 2019→24 (district mayor)", "fmt": "pp", "div": 15}],
        "m": M, "d": Dv, "counts": counts,
        "source": "YSK ballot-box results aggregated to mahalle by hamikumbasar/turkiye-secim-haritasi (CC BY-SA 4.0). Local races are the district-mayor vote.",
    }


US_ABBR = {"06": "CA", "11": "DC", "17": "IL", "25": "MA", "36": "NY", "42": "PA"}
US_OFF = {"PRE": "president", "USS": "U.S. Senate", "GOV": "governor", "HOU": "U.S. House", "MAY": "mayor"}
CA_OFFICES = {"ASS": "State Assembly", "SEN": "State Senate", "LTG": "lieutenant governor",
              "ATG": "attorney general", "SOS": "secretary of state", "TRS": "treasurer",
              "CON": "controller", "INS": "insurance commissioner", "BOE": "Board of Equalization",
              "USP": "U.S. Senate · partial term"}
US_OFF.update(CA_OFFICES)
US_OFF["AUD"] = "state auditor"
US_ORDER = ["MAY", *CA_OFFICES, "AUD", "GOV", "USS", "HOU", "PRE"]


def shp_4326(zb, recs):
    """Reproject read_shp records to lon/lat when the zip's .prj is a projected system."""
    import zipfile, io, numpy as np, shapely
    from pyproj import CRS, Transformer
    z = zipfile.ZipFile(io.BytesIO(zb))
    prj = next((z.read(n).decode("latin-1") for n in z.namelist() if n.lower().endswith(".prj")), "")
    if not prj.startswith("PROJCS"): return recs
    t2 = Transformer.from_crs(CRS.from_wkt(prj), 4326, always_xy=True)
    return [(r, None if g is None else shapely.transform(g, lambda a: np.column_stack(t2.transform(a[:, 0], a[:, 1])))) for r, g in recs]


def us_party(code):
    return {"DEM": "Democratic", "REP": "Republican"}.get(code, "Other")


# Nonpartisan candidates in SPINOP01 / SPINOP02 order from each county's
# Statewide Database Gyy/cNNN/NNN.codes file. 2002 uses unrelated column IDs.
CA_SUPERINTENDENT = {
    2010: ("Larry Aceves", "Tom Torlakson"),
    2014: ("Tom Torlakson", "Marshall Tuck"),
    2018: ("Marshall Tuck", "Tony K. Thurmond"),
    2022: ("Lance Ray Christensen", "Tony K. Thurmond"),
}


def ca_local(base, folder, county, yy):
    """City/county results keyed separately by office, district and candidate."""
    import csv
    from collections import defaultdict
    from wcommon import get
    sources = {"037": {"city": "City of Los Angeles", "county": "Los Angeles County"},
               "075": {"county": "San Francisco County"}}
    votes = defaultdict(dict)
    suppressed = defaultdict(set)
    if yy not in ("22", "24") or (county == "075" and yy == "22"):
        return votes
    for level, area in sources[county].items():
        url = f"{base}/c{county}_g{yy}_sov_local_{level}_by_g{yy}_srprec.csv"
        file = get(url, folder / f"local_{county}_g{yy}_{level}.csv")
        with file.open(encoding="latin-1", newline="") as f:
            for row in csv.DictReader(f):
                if row["jurisdiction"] != area or row["office"] == "Treasurer":
                    continue  # SF treasurer has one candidate with a corrupted name
                office = row["office"]
                if row["district"]:
                    office += " · District " + row["district"]
                key = ("local_" + office, row["candidate"])
                precinct = votes[row["srprec"]]
                if row["votes"] == "***":
                    suppressed[row["srprec"]].add(key[0])
                    continue
                if key in precinct or not row["votes"].isdigit():
                    raise ValueError(f"Duplicate or incomplete {key} in {file.name}")
                precinct[key] = int(row["votes"])
    for precinct, offices in suppressed.items():
        votes[precinct] = {k: v for k, v in votes[precinct].items() if k[0] not in offices}
    if not votes:
        raise ValueError(f"No local returns for {county} {yy}")
    return votes


def us_ca(c, raw):
    """California Statewide Database (UC Berkeley): statement of vote by SRPREC with matching SRPREC shapes,
    for general elections 2002-2024: president, U.S. Senate, governor, U.S. House and propositions."""
    import csv, io, re
    from collections import defaultdict
    from adapters import read_shp
    from wcommon import get
    cty = c["us"]["counties"][0]; d = raw / "swdb"; out = []
    OFF = {"PRS": "PRE", "USS": "USS", "GOV": "GOV", "CNG": "HOU"}
    for year in range(2002, 2025, 2):
        yy = str(year)[-2:]
        base = f"https://statewidedatabase.org/pub/data/G{yy}/c{cty}"
        sov = get(f"{base}/c{cty}_g{yy}_sov_data_by_g{yy}_srprec.csv", d / f"sov_{cty}_g{yy}.csv")
        zb = get(f"{base}/srprec_{cty}_g{yy}_v01_shp.zip", d / f"srprec_{cty}_g{yy}.zip").read_bytes()
        shp = {str(r.get("SRPREC") or r.get("srprec")): g for r, g in shp_4326(zb, read_shp(zb, enc="latin-1"))}
        rows = list(csv.DictReader(open(sov, encoding="latin-1")))
        cols = [k for k in rows[0] if re.match(r"^(PRS|USS|GOV|CNG)(DEM|REP|[A-Z]{3})\d\d$", k)]
        for pre, off in OFF.items():
            cc = [k for k in cols if k.startswith(pre)]
            if not any(k[3:6] == "DEM" for k in cc) or not any(k[3:6] == "REP" for k in cc): continue   # one-party top-two races
            acc = defaultdict(lambda: defaultdict(float))
            for r in rows:
                for k in cc:
                    x = r[k]
                    acc[r["srprec"]][us_party(k[3:6])] += float(x) if x and x.replace(".", "", 1).isdigit() else 0.0   # "***" = suppressed small count
            recs = [(shp[p], v) for p, v in acc.items() if p in shp and v.get("Democratic", 0) > 0 and v.get("Republican", 0) > 0]
            out.append(((2000 + int(yy), off), recs, "California Statewide Database (SRPREC results and shapes; a few suppressed small counts read as 0)"))
        # Apportion every proposition together, sharing one overlay per precinct.
        # 2002 uses PR46Y/N instead of PR_46_Y/N. Skip suppressed pairs.
        props = {}
        offices = defaultdict(list)
        for col in rows[0]:
            prop = re.fullmatch(r"PR_?(\d+[A-Z]?)_?Y", col)
            if prop and col[:-1]+"N" in rows[0]:
                props["PR_"+prop[1]] = (col, col[:-1]+"N")
            race = re.fullmatch(r"([A-Z]{3})([A-Z]{3})\d{2}", col)
            if race and race[1] in CA_OFFICES:
                offices[race[1]].append((col, us_party(race[2])))
        local = ca_local(base, d, cty, yy)
        ballots = []
        for r in rows:
            if r["srprec"] not in shp:
                continue
            choices = local.get(r["srprec"], {})
            contested = {k[0] for k, n in choices.items() if n}
            totals = {k: n for k, n in choices.items() if k[0] in contested}
            if year in CA_SUPERINTENDENT:
                pair = [r["SPINOP01"], r["SPINOP02"]]
                if all(x.isdigit() for x in pair):
                    for candidate, n in zip(CA_SUPERINTENDENT[year], pair):
                        totals[("local_State Superintendent of Public Instruction", candidate)] = int(n)
            for prop, (yes, no) in props.items():
                pair = [r[yes], r[no]]
                if all(x.isdigit() for x in pair):
                    totals[prop+"Y"], totals[prop+"N"] = map(int, pair)
            # Districts may have multiple candidates from one party. Combine by
            # party across each neighbourhood and never count suppressed cells as zero.
            for office, fields in offices.items():
                if all(r[col].isdigit() for col, _ in fields):
                    for col, party in fields:
                        if int(r[col]):
                            key = (office, party)
                            totals[key] = totals.get(key, 0) + int(r[col])
            if totals:
                ballots.append((shp[r["srprec"]], totals))
        if ballots:
            out.append(((2000 + int(yy), "PROP"), ballots, "California Statewide Database (suppressed pairs excluded)"))
    return out


MEDSL_OFF = {"US HOUSE": "HOU", "US SENATE": "USS", "GOVERNOR": "GOV", "US PRESIDENT": "PRE", "MAYOR": "MAY",
             "DELEGATE TO THE HOUSE OF REPRESENTATIVES": "HOU", "DELEGATE TO THE US HOUSE": "HOU"}


def medsl(path, keep, key, shapes, year, offices=None, allow_no_rep=False):
    """MEDSL precinct returns (Harvard Dataverse, CC0) joined to precinct shapes {key: geometry}.
    keep(row) picks the city's rows, key(row) gives the shape key. Uses TOTAL rows where the file has them."""
    import csv
    from collections import defaultdict
    rows = [r for r in csv.DictReader(open(path, encoding="utf-8-sig")) if keep(r) and r.get("stage", "GEN") == "GEN"
            and r.get("special", "FALSE") != "TRUE" and MEDSL_OFF.get(r["office"].strip().upper())]
    has_total = {(r["precinct"], r["office"]) for r in rows if r.get("mode") == "TOTAL"}
    acc = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))
    for r in rows:
        if (r["precinct"], r["office"]) in has_total and r.get("mode") != "TOTAL": continue
        off = MEDSL_OFF[r["office"].strip().upper()]
        if offices and off not in offices: continue
        if any(w in r["candidate"].upper().replace(" ", "") for w in ("UNDERVOTE", "OVERVOTE", "BLANK", "SCATTER")): continue
        party = {"DEMOCRAT": "Democratic", "REPUBLICAN": "Republican"}.get(r["party_simplified"], "Other")
        try: acc[off][key(r)][party] += float(r["votes"] or 0)
        except ValueError: pass
    out = []
    for off, pre in acc.items():
        recs = [(shapes[k], v) for k, v in pre.items() if k in shapes and v.get("Democratic", 0) > 0 and (allow_no_rep or off != "HOU" or v.get("Republican", 0) > 0)]
        if not recs or (not allow_no_rep and not any(v.get("Republican", 0) > 0 for _, v in recs)): continue
        out.append(((year, off), recs, "MEDSL precinct returns (Harvard Dataverse, CC0) on city precinct shapes"))
    return out


def geo_shapes(path, key):
    from shapely.geometry import shape
    import shapely
    return {key(f["properties"]): shapely.make_valid(shape(f["geometry"])) for f in json.load(open(path))["features"] if f["geometry"]}


def us_il(c, raw):
    """Chicago: MEDSL 2022 and 2024 precinct returns on the city's ward-precinct shapes (Chicago data portal)."""
    import re
    from wcommon import get
    d = raw / "medsl"; out = []
    wp = lambda r: (lambda m: f"{int(m.group(1)):02d}{int(m.group(2)):03d}" if m else None)(re.match(r"(?i)ward\s*(\d+)\s*precinct\s*(\d+)", r["precinct"]))
    for y, f, sid in ((2022, "il22_chicago.csv", "ruvz-nczq"), (2024, "il24_chicago.csv", "6piy-vbxa")):
        sh = geo_shapes(get(f"https://data.cityofchicago.org/api/geospatial/{sid}?method=export&format=GeoJSON", d / f"chi_{sid}.geojson"),
                        lambda p: p["ward_precinct"])
        out += medsl(d / f, lambda r: r["jurisdiction_name"] == "CITY OF CHICAGO", wp, sh, y, offices=None if y == 2022 else {"HOU", "USS"})
    return out


def us_dc(c, raw):
    """Washington: MEDSL 2022 and 2024 precinct returns (delegate to the House and mayor) on DC's precinct shapes (Open Data DC)."""
    from wcommon import get
    d = raw / "medsl"
    sh = geo_shapes(get("https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Administrative_Other_Boundaries_WebMercator/MapServer/0/query?where=1%3D1&outFields=NAME&outSR=4326&f=geojson",
                        d / "dc_precincts.geojson"), lambda p: p["NAME"].replace("Precinct", "").strip())
    out = []
    for y in (2022, 2024):
        f = get(f"https://dataverse.harvard.edu/api/access/datafile/{ {2022: 10855175, 2024: 13731137}[y] }?format=original", d / f"dc{y % 100}.csv")
        out += medsl(f, lambda r: True, lambda r: str(int(float(r["precinct"]))) if r["precinct"].replace(".", "", 1).isdigit() else r["precinct"],
                     sh, y, offices={"HOU", "MAY"} if y == 2022 else {"HOU"}, allow_no_rep=True)
    return out


def us_pa(c, raw):
    """Philadelphia: the city's official division-level results (City of Philadelphia, Election_Results service),
    2016-2024 general elections, on the division boundaries in force at each election (OpenDataPhilly)."""
    import io, zipfile, urllib.parse
    from collections import defaultdict
    from adapters import read_shp
    from wcommon import get
    d = raw / "philly"; d.mkdir(exist_ok=True); A = {"User-Agent": "neighborhood-atlas data pipeline"}
    B = "https://services.arcgis.com/fLeGjb7u4uXqeF9q/arcgis/rest/services"
    def vintage(v):                                  # loose shapefile parts in the OpenDataPhilly repo -> one zip
        zp = d / f"divisions_{v}.zip"
        if not zp.exists():
            buf = io.BytesIO(); z = zipfile.ZipFile(buf, "w")
            for ext in ("shp", "shx", "dbf", "prj"):
                u = f"https://raw.githubusercontent.com/opendataphilly/odp-data-storage/master/philadelphia-wards-divisions/{v}/{v}-ward-divisions.{ext}"
                try: z.writestr(f"div.{ext}", get(u, d / f"div_{v}.{ext}", headers=A).read_bytes())
                except Exception: pass
            z.close(); zp.write_bytes(buf.getvalue())
        zb = zp.read_bytes(); recs = shp_4326(zb, read_shp(zb, enc="latin-1"))
        k = next(f for f in recs[0][0] if f.upper() in ("DIVISION_N", "DIVISION_NUM", "WARD_DIVSN", "DIV_NUM"))
        return {str(r[k]).zfill(4): g for r, g in recs}
    def current():
        out, off = {}, 0
        while True:
            q = urllib.parse.urlencode({"where": "1=1", "outFields": "division_num", "outSR": 4326, "f": "geojson", "resultOffset": off, "resultRecordCount": 2000})
            fs = json.loads(get(f"{B}/Political_Divisions/FeatureServer/0/query?{q}", d / f"divisions_current_{off}.json", headers=A).read_text())["features"]
            from shapely.geometry import shape
            import shapely
            for f in fs: out[str(f["properties"]["division_num"]).zfill(4)] = shapely.make_valid(shape(f["geometry"]))
            off += len(fs)
            if len(fs) < 2000: break
        return out
    def office(cn):
        u = cn.upper()
        if "SPECIAL" in u: return None
        if u == "MAYOR": return "MAY"
        if u.startswith("PRESIDENT AND VICE"): return "PRE"
        if u.startswith("UNITED STATES SENATOR"): return "USS"
        if u.startswith("GOVERNOR AND LIEUT"): return "GOV"
        if u.startswith("REPRESENTATIVE IN CONGRESS"): return "HOU"
        return None
    out = []
    for y in (2014, 2015, 2016, 2018, 2019, 2020, 2022, 2023, 2024):
        rows, off = [], 0
        where = f"election_name='{y} General' and (contest_name='MAYOR' or contest_name like 'PRESIDENT%' or contest_name like 'UNITED STATES SENATOR%' or contest_name like 'GOVERNOR%' or contest_name like 'REPRESENTATIVE IN CONGRESS%')"
        while True:
            q = urllib.parse.urlencode({"where": where, "outFields": "precinct_code,contest_name,candidate_name,candidate_party,total_votes", "returnGeometry": "false",
                                        "f": "json", "resultOffset": off, "resultRecordCount": 2000, "orderByFields": "objectid"})
            J = json.loads(get(f"{B}/Election_Results/FeatureServer/0/query?{q}", d / f"results_{y}_{off}.json", headers=A).read_text())
            fs = [f["attributes"] for f in J.get("features", [])]; rows += fs; off += len(fs)
            if not fs or not (J.get("exceededTransferLimit") or len(fs) == 2000): break
        shapes = vintage("2016") if y <= 2016 else vintage("2018-08") if y <= 2019 else current()
        acc = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))
        for r in rows:
            o = office(r["contest_name"])
            if not o or (r["candidate_name"] or "").upper().replace(" ", "") in ("WRITE-IN", "WRITEIN", "OVERVOTES", "UNDERVOTES"): continue
            pty = (r["candidate_party"] or "").upper()
            party = "Democratic" if pty.startswith("DEM") else "Republican" if pty.startswith("REP") else "Other"
            acc[o][r["precinct_code"].zfill(4)][party] += float(r["total_votes"] or 0)
        for o, pre in acc.items():
            recs = [(shapes[k], v) for k, v in pre.items() if k in shapes and v.get("Democratic", 0) > 0 and (o != "HOU" or v.get("Republican", 0) > 0)]
            print(f"    philadelphia {y} {o}: {len(recs)} of {len(pre)} divisions matched")
            if recs and len(recs) >= 0.8 * len(pre):
                out.append(((y, o), recs, "City of Philadelphia division results on OpenDataPhilly division boundaries"))
    return out


def us_ma(c, raw):
    """Boston: Massachusetts Secretary of the Commonwealth precinct results (electionstats.state.ma.us), 2002-2024,
    on the city's precinct boundaries (2017 precincts up to 2020, 2022 precincts after; City of Boston ArcGIS)."""
    import csv, io, re, urllib.parse
    from collections import defaultdict
    from wcommon import get
    d = raw / "ma"; d.mkdir(exist_ok=True); A = {"User-Agent": "neighborhood-atlas data pipeline"}
    def shapes(svc, fld):
        q = urllib.parse.urlencode({"where": "1=1", "outFields": fld, "outSR": 4326, "f": "geojson"})
        return geo_shapes(get(f"https://services.arcgis.com/sFnw0xNflSi8J0uh/arcgis/rest/services/{svc}/FeatureServer/0/query?{q}", d / f"{svc}.geojson", headers=A),
                          lambda p: str(p[fld]).zfill(4))
    old, new = shapes("Precincts_2017", "WARD_PRECINCT"), shapes("Boston_Precinct_Boundaries", "WDPCT")
    OFF = {1: "PRE", 3: "GOV", 5: "HOU", 6: "USS", 12: "ATG", 45: "SOS", 53: "TRS", 90: "AUD"}; out = []
    for y in range(2002, 2025, 2):
        sh = old if y <= 2020 else new
        for oid, off in OFF.items():
            if oid >= 12 and y % 4 != 2: continue
            page = get(f"https://electionstats.state.ma.us/elections/search/year_from:{y}/year_to:{y}/office_id:{oid}/stage:General", d / f"search_{y}_{oid}.html", headers=A).read_text()
            acc = defaultdict(lambda: defaultdict(float))
            for eid in sorted(set(re.findall(r"elections/view/(\d+)", page))):
                t = get(f"https://electionstats.state.ma.us/elections/download/{eid}/precincts_include:1/", d / f"{eid}.csv", headers=A).read_text(encoding="utf-8-sig")
                rows = list(csv.reader(io.StringIO(t)))
                if len(rows) < 3 or not any(r and r[0] == "Boston" for r in rows): continue
                names, parties = rows[0], rows[1] + [""] * len(rows[0])
                for r in rows[2:]:
                    if not r or r[0] != "Boston": continue
                    k = f"{int(re.match(r'\d+', r[1]).group()):02d}{int(re.match(r'\d+', r[2]).group()):02d}"   # "2A" sub-precincts -> 2
                    for j in range(3, len(names)):
                        if names[j] in ("Blanks", "Total Votes Cast", "All Others"): continue
                        pty = parties[j]
                        party = "Democratic" if pty.startswith("Democ") else "Republican" if pty.startswith("Republ") else "Other"
                        acc[k][party] += float((r[j] or "0").replace(",", ""))
            recs = [(sh[k], v) for k, v in acc.items() if k in sh and v.get("Democratic", 0) > 0 and (off != "HOU" or v.get("Republican", 0) > 0)]
            if recs and len(recs) >= 0.8 * len(acc) and any(v.get("Republican", 0) > 0 for _, v in recs):
                print(f"    boston {y} {off}: {len(recs)} of {len(acc)} precincts matched")
                out.append(((y, off), recs, "Massachusetts election statistics (precinct results) on City of Boston precinct boundaries"))
    return out


def us_ny(c, raw):
    """New York City: Board of Elections results by election district (vote.nyc, ED-level files), 2014-2025, on the
    Department of City Planning election-district boundaries of each election. Fusion ballot lines are summed under
    each candidate's main party."""
    import csv, io, re, urllib.parse
    from collections import defaultdict
    from adapters import read_shp
    from wcommon import get
    d = raw / "nyc"; d.mkdir(exist_ok=True); A = {"User-Agent": "neighborhood-atlas data pipeline"}
    VIN = {2014: "https://s-media.nyc.gov/agencies/dcp/assets/files/zip/data-tools/bytes/election-districts/nyed_14d.zip",
           2016: "https://www1.nyc.gov/assets/planning/download/zip/data-maps/open-data/nyed_16d.zip",
           2017: "https://s-media.nyc.gov/agencies/dcp/assets/files/zip/data-tools/bytes/election-districts/nyed_17d.zip",
           2018: "https://www1.nyc.gov/assets/planning/download/zip/data-maps/open-data/nyed_18d.zip",
           2020: "https://www1.nyc.gov/assets/planning/download/zip/data-maps/open-data/nyed_20d.zip",
           2021: "https://s-media.nyc.gov/agencies/dcp/assets/files/zip/data-tools/bytes/election-districts/nyed_21d.zip",
           2022: "https://s-media.nyc.gov/agencies/dcp/assets/files/zip/data-tools/bytes/election-districts/nyed_22c.zip",
           2024: "https://s-media.nyc.gov/agencies/dcp/assets/files/zip/data-tools/bytes/election-districts/nyed_24c.zip",
           2025: "https://s-media.nyc.gov/agencies/dcp/assets/files/zip/data-tools/bytes/election-districts/nyed_25d.zip"}
    SKIP = {"public counter", "manually counted emergency", "absentee / military", "federal", "affidavit", "scattered",
            "absentee/military", "emergency", "special presidential"}
    out = []
    for y, url in VIN.items():
        zb = get(url, d / url.rsplit("/", 1)[1], headers=A).read_bytes()
        sh = {int(r["ElectDist"]): g for r, g in shp_4326(zb, read_shp(zb, enc="latin-1"))}
        page = get(f"https://www.vote.nyc/page/election-results-summary-{y}", d / f"summary_{y}.html", headers=A).read_text()
        links = sorted(set(urllib.parse.unquote(l) for l in re.findall(r'href="([^"]*EDLevel\.csv)"', page) if "General" in l))
        files = {}
        for l in links:
            name = l.rsplit("/", 1)[1]
            if re.search(r"Citywide (President|United States Senator|Governor|Mayor)", name):
                off = "PRE" if "President" in name else "USS" if "Senator" in name else "GOV" if "Governor" in name else "MAY"
            elif "Representative in Congress" in name and not re.search(r"\d(Crossover|Citywide) ", name): off = "HOU"
            else: continue
            files.setdefault(off, []).append(l)
        for off, ls in files.items():
            acc = defaultdict(lambda: defaultdict(float))
            for l in ls:
                u = "https://www.vote.nyc" + urllib.parse.quote(l)
                rows = list(csv.reader(io.StringIO(get(u, d / f"{y}_{re.sub(r'[^\w.]+', '_', l.rsplit('/', 1)[1])}", headers=A).read_text(encoding="utf-8-sig", errors="replace"))))
                cand = defaultdict(set); recs = []
                for r in rows:
                    if len(r) < 11: continue
                    r = r[-11:]                          # newer files repeat the header in front of every row
                    if r[0] == "AD": continue
                    unit = r[9]; m = re.match(r"(.+?) \((.+)\)$", unit)
                    if not m or unit.lower() in SKIP: continue
                    cand[m.group(1)].add(m.group(2)); recs.append((int(r[0]) * 1000 + int(r[1]), m.group(1), float(r[10].replace(",", "") or 0)))
                main = {k: "Democratic" if "Democratic" in v else "Republican" if "Republican" in v else "Other" for k, v in cand.items()}
                for ed, who, v in recs: acc[ed][main[who]] += v
            recs = [(sh[k], v) for k, v in acc.items() if k in sh and v.get("Democratic", 0) > 0 and (off != "HOU" or v.get("Republican", 0) > 0)]
            print(f"    newyork {y} {off}: {len(recs)} of {len(acc)} EDs matched ({len(ls)} files)")
            if recs: out.append(((y, off), recs, "NYC Board of Elections results by election district on City Planning election-district boundaries"))
    return out


US_EXTRA = {"CA": us_ca, "IL": us_il, "DC": us_dc, "PA": us_pa, "MA": us_ma, "NY": us_ny}


def usa(c, U):
    """VEST precinct results (Harvard Dataverse, CC BY 4.0) for 2016, 2018 and 2020 where VEST has the state, and
    2024 presidential results by census block group (Harvard Dataverse doi:10.7910/DVN/UE5DD0, CC0), split across
    neighbourhoods by area. Statewide races only: president, U.S. Senate, governor. Shares are of all votes cast
    for the office, grouped into Democratic, Republican and everyone else."""
    import re, zipfile, io, csv
    from collections import defaultdict
    import numpy as np, shapely
    from pyproj import Transformer
    from adapters import read_shp
    from wcommon import get
    st = c.get("us_state") or c["us"]["state"]; ab = US_ABBR[st]
    raw = ROOT / "data" / "raw" / "world" / "us_votes"
    tr = Transformer.from_crs(4326, 5070, always_xy=True)
    proj = lambda g: shapely.transform(g, lambda a: np.column_stack(tr.transform(a[:, 0], a[:, 1])))
    ids = [u["id"] for u in U]; ug = [proj(u["geometry"]) for u in U]; tree = shapely.STRtree(ug)
    x0, y0, x1, y1 = shapely.total_bounds([u["geometry"] for u in U]); box = shapely.box(x0, y0, x1, y1)
    def apportion(recs):
        out = defaultdict(lambda: defaultdict(float))
        for g, votes in recs:
            if g is None or not g.intersects(box): continue
            gp = shapely.make_valid(proj(g)); a = gp.area
            if a <= 0: continue
            for j in tree.query(gp, predicate="intersects"):
                f = gp.intersection(ug[j]).area / a
                if f > 0:
                    for k, v in votes.items(): out[ids[j]][k] += v * f
        return out
    PARTY = {"D": "Democratic", "R": "Republican"}
    races = {}                                           # (year, office) -> {unit: {party: votes}}
    srcs = {}                                            # (year, office) -> source name
    pat = re.compile(r"^G(\d\d)(PRE|USS|GOV|MAY|DEL)([A-Z])[A-Za-z0-9]{3}$")
    for f in sorted(raw.glob(f"vest_{ab.lower()}_*.zip")):
        zb = f.read_bytes(); recs = shp_4326(zb, read_shp(zb, enc="latin-1"))   # some states come in Web Mercator
        cols = [k for k in recs[0][0] if pat.match(k)]
        for yy, off in sorted({pat.match(k).groups()[:2] for k in cols}):
            cc = [k for k in cols if k.startswith(f"G{yy}{off}")]
            if ab != "DC" and off in ("MAY", "DEL"): continue
            if ab == "DC" and off == "USS": continue
            if sum(pat.match(k).group(3) == "D" for k in cc) == 0: continue
            if not (ab == "DC" and off in ("MAY", "DEL")) and sum(pat.match(k).group(3) == "R" for k in cc) == 0:
                continue                                 # top-two races between two candidates of one party
            rr = []
            for r, g in recs:
                v = defaultdict(float)
                for k in cc: v[PARTY.get(pat.match(k).group(3), "Other")] += float(r[k] or 0)
                rr.append((g, v))
            out_off = "HOU" if ab == "DC" and off == "DEL" else off
            races[(2000 + int(yy), out_off)] = apportion(rr); srcs[(2000 + int(yy), out_off)] = "VEST"
    # 2024 president by block group
    bz = get(f"https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_{st}_bg_500k.zip", raw / f"bg_{st}.zip").read_bytes()
    shapes = {r["GEOID"]: g for r, g in read_shp(bz, enc="latin-1")}
    rr = []
    for r in csv.DictReader(open(raw / "bg2024.csv", encoding="utf-8")):
        if r["STATE"] != ab: continue
        g = shapes.get(r["BLOCKGROUP_GEOID"])
        if g is not None: rr.append((g, {"Democratic": float(r["DEM"] or 0), "Republican": float(r["REP"] or 0), "Other": float(r["OTH"] or 0)}))
    races[(2024, "PRE")] = apportion(rr); srcs[(2024, "PRE")] = "block groups"
    for key, recs, src in US_EXTRA.get(ab, lambda *a: [])(c, raw):   # precinct files with matching shapes take precedence
        if key[1] == "PROP":
            combined = apportion(recs)
            for uid, votes in combined.items():
                for field, count in votes.items():
                    if isinstance(field, tuple):
                        office, party = field
                        race = key[0], office
                        races.setdefault(race, {}).setdefault(uid, {})[party] = count
                        srcs[race] = ("California Statewide Database (candidate votes by reporting precinct, suppressed contests excluded per precinct, no ranked-choice transfers)"
                                      if office.startswith("local_") else
                                      "California Statewide Database (party totals across districts, suppressed rows excluded)")
            for prop in sorted({k[:-1] for votes in combined.values() for k in votes if isinstance(k, str)}):
                race = (key[0], prop)
                races[race] = {uid: {"Yes": v.get(prop+"Y", 0), "No": v.get(prop+"N", 0)}
                               for uid, v in combined.items()}
                srcs[race] = src
        else:
            races[key] = apportion(recs); srcs[key] = src
    def office_label(off):
        if off.startswith("local_"): return off[6:]
        return "Proposition " + off[3:] if off.startswith("PR_") else US_OFF[off]
    E, M = [], defaultdict(dict)
    for (y, off) in sorted(races, key=lambda k: (k[0], -1 if k[1].startswith(("PR_", "local_")) else US_ORDER.index(k[1]))):
        if not any(sum(v.values()) >= 20 for v in races[(y, off)].values()): continue
        eid = str(y) + re.sub("[^a-z0-9_]+", "_", off.lower())
        E.append({"id": eid, "label": f"{y} " + ("delegate to the House" if ab == "DC" and off == "HOU" else office_label(off)), "kind": "local" if off.startswith("local_") else off.lower(), "date": y + 0.84})
        for uid, v in races[(y, off)].items():
            t = sum(v.values())
            if t >= 20: M[uid][eid] = [None, None, {k: round(100 * x / t, 1) for k, x in v.items()}]
    mg = lambda m, e: None if e not in m else round(m[e][2].get("Democratic", 0) - m[e][2].get("Republican", 0), 1)
    Dv = {uid: {"margin24": mg(m, "2024pre"),
                "shift": round(mg(m, "2024pre") - mg(m, "2020pre"), 1) if "2024pre" in m and "2020pre" in m else None}
          for uid, m in M.items()}
    pres = [e["id"] for e in E if e["kind"] == "pre"]; other = [e["id"] for e in E if e["kind"] in ("uss", "gov")]
    hou = [e["id"] for e in E if e["kind"] == "hou"]
    by = defaultdict(list)
    for (y, off), sname in sorted(srcs.items()): by[sname].append(f"{y} {office_label(off)}")
    NAME = {"VEST": "VEST precinct results (Harvard Dataverse, CC BY 4.0)",
            "block groups": "2024 presidential results by census block group (Harvard Dataverse, CC0)"}
    used = "; ".join(f"{NAME.get(k, k)}: {', '.join(v)}" for k, v in by.items())
    return {"elections": E, "colors": {"Democratic": "#2166ac", "Republican": "#c0392b", "Other": "#999999"},
            "series": [{"n": "Democratic, president", "c": "#2166ac", "ids": pres, "parties": ["Democratic"]},
                       {"n": "Republican, president", "c": "#c0392b", "ids": pres, "parties": ["Republican"]}]
                      + ([{"n": "Democratic, Senate and governor", "c": "#67a9cf", "dash": 1, "ids": other, "parties": ["Democratic"]}] if other else [])
                      + ([{"n": "Democratic, U.S. House", "c": "#5e3c99", "dash": 1, "ids": hou, "parties": ["Democratic"]}] if hou else []),
            "series_note": "share of all votes for the office",
            "derived": [{"id": "margin24", "label": "Harris margin over Trump, 2024", "fmt": "pp", "div": 60},
                        {"id": "shift", "label": "Shift in the Democratic margin, 2020→24", "fmt": "pp", "div": 20}],
            "m": dict(M), "d": Dv,
            "source": (f"Results split across neighbourhoods by area. {used}. Shares are of all votes for the office; House precincts "
                       "where only one of the two big parties ran are left out. Turnout is not estimated for these layers.")}


AU_EV = {2007: (13745, 0.90), 2010: (15508, 0.64), 2013: (17496, 0.68), 2016: (20499, 0.50),
         2019: (24310, 0.38), 2022: (27966, 0.39), 2025: (31496, 0.34)}


def au_party(nm):
    n = (nm or "").lower()
    if n in ("informal",): return None
    if "labor" in n: return "Labor"
    if "green" in n: return "Greens"
    if "one nation" in n: return "One Nation"
    if n.startswith("independent") or n == "": return "Independents"
    if ("liberal" in n and "democrat" not in n) or "national" in n or n == "country liberals (nt)": return "Coalition"
    return "Other"


def _au_voronoi_alloc(pp_file, st, c, ug_proj, uid):
    """Build polling-place Voronoi catchment -> [(unit_id, share)] weights in c['epsg'] for one AEC event."""
    import csv, shapely
    from collections import defaultdict
    from shapely.geometry import MultiPoint, box as sbox
    from wcommon import projector
    xy = projector(c)
    gx0, gy0, gx1, gy1 = shapely.total_bounds(ug_proj)
    margin = 35000.0
    env = sbox(gx0 - margin, gy0 - margin, gx1 + margin, gy1 + margin)
    lines = pp_file.read_text(encoding="utf-8-sig").splitlines()
    sites = defaultdict(list)
    for r in csv.DictReader(lines[1:]):
        if (r.get("State") or r.get("StateAb")) != st: continue
        la, lo = r.get("Latitude", ""), r.get("Longitude", "")
        if not la or not lo: continue
        try: lat, lon = float(la), float(lo)
        except ValueError: continue
        if not (-90 <= lat <= 90 and -180 <= lon <= 180): continue
        pt = xy([lon], [lat])[0]
        x, y = float(pt[0]), float(pt[1])
        if gx0 - margin <= x <= gx1 + margin and gy0 - margin <= y <= gy1 + margin:
            sites[(round(x, 1), round(y, 1))].append((r["DivisionNm"], r["PollingPlaceID"]))
    if len(sites) < 4: return {}
    pts = list(sites)
    vor = shapely.voronoi_polygons(MultiPoint(pts), extend_to=env)
    cells = list(vor.geoms)
    pt_tree = shapely.STRtree([shapely.Point(p) for p in pts])
    u_tree = shapely.STRtree(ug_proj)
    alloc = {}
    for cell in cells:
        cell = shapely.intersection(cell, env)
        a = cell.area
        if a <= 0: continue
        hits = pt_tree.query(cell.representative_point(), predicate="intersects")
        # map cell back to site point via bounding point containment
        p_idx = [j for j in pt_tree.query(cell, predicate="intersects") if shapely.Point(pts[j]).within(cell.buffer(0.05))]
        if not p_idx: continue
        shares = []
        for ui in u_tree.query(cell, predicate="intersects"):
            ov = cell.intersection(ug_proj[ui]).area
            if ov > 0: shares.append((uid[ui], ov / a))
        if shares:
            for pi in p_idx:
                for key in sites[pts[pi]]:
                    alloc[key] = shares
    return alloc


def australia(c, U):
    """AEC House of Representatives results (2007-2025) and 2023 Indigenous Voice Referendum.
    2019-2025 House elections use AEC SA1-to-polling-place tables summed into SA2s (with division shares for declaration
    votes); 2007-2016 House elections and the 2023 Voice Referendum apportion geocoded polling places by projected Voronoi area."""
    import csv, io, zipfile, urllib.parse
    from collections import defaultdict
    import numpy as np, shapely
    from shapely.geometry import shape
    from wcommon import get, projector
    st = c["au_state"]; raw = ROOT / "data" / "raw" / "world" / "au_votes"; A = "neighborhood-atlas data pipeline"
    ids = {u["id"] for u in U}; ug = [u["geometry"] for u in U]; uid = [u["id"] for u in U]; tree = shapely.STRtree(ug)
    xy = projector(c)
    ug_proj = [shapely.make_valid(shapely.transform(g, lambda a: xy(a[:, 0], a[:, 1]))) for g in ug]
    x0, y0, x1, y1 = shapely.total_bounds(ug)
    def sa1(ed):                                     # SA1s inside the city box: 7-digit code -> SA2 2021 unit
        out, off = {}, 0
        f7 = "sa1_7digitcode_2016" if ed == 2016 else "sa1_code_2021"
        while True:
            q = urllib.parse.urlencode({"where": "1=1", "geometry": f"{x0},{y0},{x1},{y1}", "geometryType": "esriGeometryEnvelope", "inSR": 4326,
                                        "spatialRel": "esriSpatialRelIntersects", "outFields": f7 + (",sa2_code_2021" if ed == 2021 else ""),
                                        "returnGeometry": "true" if ed == 2016 else "false", "outSR": 4326, "geometryPrecision": 5,
                                        "f": "geojson", "resultOffset": off, "resultRecordCount": 2000})
            J = json.loads(get(f"https://geo.abs.gov.au/arcgis/rest/services/ASGS{ed}/SA1/MapServer/0/query?{q}", raw / f"{c['slug']}_sa1_{ed}_{off}.json").read_text())
            fs = J["features"]; more = J.get("exceededTransferLimit") or (J.get("properties") or {}).get("exceededTransferLimit")
            for f in fs:
                pr = f["properties"]
                if ed == 2021:
                    code = pr["sa1_code_2021"]
                    if pr["sa2_code_2021"] in ids: out[code[0] + code[5:]] = pr["sa2_code_2021"]
                elif f["geometry"]:
                    pt = shapely.make_valid(shape(f["geometry"])).representative_point()
                    hit = tree.query(pt, predicate="within")
                    if len(hit): out[pr["sa1_7digitcode_2016"]] = uid[hit[0]]
            off += len(fs)
            if not fs or not (more or len(fs) == 2000): break
        return out
    S = {2016: sa1(2016), 2021: sa1(2021)}
    def rows(y):
        if y == 2025:
            z = zipfile.ZipFile(raw / "sa1_2025_states.zip")
            return csv.DictReader(io.TextIOWrapper(z.open(f"2025-federal-election-votes-sa1-{st.lower()}.csv"), encoding="utf-8-sig"))
        return csv.DictReader(open(raw / ("sa1_2022.csv" if y == 2022 else "sa1_2019.csv"), encoding="utf-8-sig"))
    def table(url, path):
        t = get(url, path, headers={"User-Agent": A}).read_text(encoding="utf-8-sig").splitlines()
        return csv.DictReader(t[1:])                 # the first line is a title
    E, M = [], defaultdict(dict)
    for y, (ev, frac_date) in sorted(AU_EV.items()):
        fp = defaultdict(lambda: defaultdict(float)); tpp = {}
        for r in table(f"https://results.aec.gov.au/{ev}/Website/Downloads/HouseStateFirstPrefsByPollingPlaceDownload-{ev}-{st}.csv", raw / f"fp_{ev}_{st}.csv"):
            g = au_party(r["PartyNm"]) if r["Surname"] != "Informal" else None
            if g: fp[(r["DivisionNm"], r["PollingPlaceID"])][g] += float(r["OrdinaryVotes"] or 0)
        for r in table(f"https://results.aec.gov.au/{ev}/Website/Downloads/HouseTppByPollingPlaceDownload-{ev}.csv", raw / f"tpp_pp_{ev}.csv"):
            if r["StateAb"] == st:
                tpp[(r["DivisionNm"], r["PollingPlaceID"])] = (float(r["Australian Labor Party Votes"] or 0), float(r["Liberal/National Coalition Votes"] or 0))
        acc = defaultdict(lambda: defaultdict(float)); tp = defaultdict(lambda: [0.0, 0.0])
        if y >= 2019:
            def share(d):
                t = sum(d.values()); return {k: v / t for k, v in d.items()} if t else None
            dfp, dtp = defaultdict(lambda: defaultdict(float)), defaultdict(lambda: [0.0, 0.0])
            for (dv, _), d in fp.items():
                for k, v in d.items(): dfp[dv][k] += v
            for (dv, _), (a, b) in tpp.items(): dtp[dv][0] += a; dtp[dv][1] += b
            pfp = {k: share(d) for k, d in fp.items()}; pfd = {k: share(d) for k, d in dfp.items()}
            ptp = {k: a / (a + b) for k, (a, b) in tpp.items() if a + b}; pdt = {k: a / (a + b) for k, (a, b) in dtp.items() if a + b}
            code = S[2021] if y == 2025 else S[2016]
            hit = tot = 0
            for r in rows(y):
                if r.get("state_ab") != st: continue
                u = code.get(r.get("ccd_id") or r.get("SA1_id"))
                if u is None: continue
                v = float(r["votes"]); key = (r["div_nm"], r["pp_id"]); tot += v
                sh = pfp.get(key); t2 = ptp.get(key)
                if sh is None: sh = pfd.get(r["div_nm"]); t2 = pdt.get(r["div_nm"])
                else: hit += v
                if sh:
                    for k, x in sh.items(): acc[u][k] += v * x
                if t2 is not None: tp[u][0] += v * t2; tp[u][1] += v
            print(f"  {y}: {tot:,.0f} votes in the city's SA1s, {100 * hit / max(tot, 1):.0f}% cast at polling places with results")
        else:
            pp_file = get(f"https://results.aec.gov.au/{ev}/Website/Downloads/GeneralPollingPlacesDownload-{ev}.csv",
                          raw / f"pp_{ev}.csv", headers={"User-Agent": A})
            alloc = _au_voronoi_alloc(pp_file, st, c, ug_proj, uid)
            tot = 0.0
            for key, d in fp.items():
                shares = alloc.get(key)
                if not shares: continue
                for u, w in shares:
                    for k, v in d.items(): acc[u][k] += w * v; tot += w * v
                if key in tpp:
                    a, b = tpp[key]
                    for u, w in shares: tp[u][0] += w * a; tp[u][1] += w * (a + b)
            print(f"  {y} (Voronoi): {len(alloc)} geocoded booths, {tot:,.0f} apportioned votes")
        eid = f"{y}fp"; E.append({"id": eid, "label": f"{y} House, first preferences", "kind": "fp", "date": y + frac_date})
        for u, d in acc.items():
            t = sum(d.values())
            if t >= 50:
                M[u][eid] = [None, None, {k: round(100 * x / t, 1) for k, x in d.items()}]   # vote counts here are apportioned, not a roll
                if tp[u][1]: M[u][eid].append(round(100 * tp[u][0] / tp[u][1], 1))
    # 2023 Indigenous Voice Referendum (event 29581)
    pp23 = get("https://results.aec.gov.au/29581/Website/Downloads/GeneralPollingPlacesDownload-29581.csv",
               raw / "pp_29581.csv", headers={"User-Agent": A})
    alloc23 = _au_voronoi_alloc(pp23, st, c, ug_proj, uid)
    acc23 = defaultdict(lambda: [0.0, 0.0]); tot23 = 0.0
    for r in table(f"https://results.aec.gov.au/29581/Website/Downloads/ReferendumPollingPlaceResultsByStateDownload-29581-{st}.csv",
                   raw / f"ref_29581_{st}.csv"):
        key = (r["DivisionName"], r["PollingPlaceId"])
        shares = alloc23.get(key)
        if not shares: continue
        yv, nv = float(r["YesVotes"] or 0), float(r["NoVotes"] or 0)
        for u, w in shares:
            acc23[u][0] += w * yv; acc23[u][1] += w * nv; tot23 += w * (yv + nv)
    print(f"  2023ref (Voronoi): {len(alloc23)} geocoded booths, {tot23:,.0f} apportioned votes")
    E.append({"id": "2023ref", "label": "2023 Voice referendum", "kind": "ref", "date": 2023.78})
    for u, (yv, nv) in acc23.items():
        t = yv + nv
        if t >= 50:
            M[u]["2023ref"] = [None, None, {"Yes": round(100 * yv / t, 1), "No": round(100 * nv / t, 1)}]
    E.sort(key=lambda e: e["date"])
    tpp_of = lambda m, e: m[e][3] if e in m and len(m[e]) > 3 else None
    D = {u: {"tpp25": tpp_of(m, "2025fp"),
             "swing": round(tpp_of(m, "2025fp") - tpp_of(m, "2022fp"), 1) if tpp_of(m, "2025fp") is not None and tpp_of(m, "2022fp") is not None else None,
             "voice23": m["2023ref"][2]["Yes"] if "2023ref" in m else None}
         for u, m in M.items()}
    for m in M.values():
        for e in m: m[e] = m[e][:3]
    ids_ = [e["id"] for e in E if e["kind"] == "fp"]
    return {"elections": E, "colors": {"Labor": "#d6232e", "Coalition": "#1c4f9c", "Greens": "#10a34a", "Independents": "#14b8a6",
                                       "One Nation": "#f28c28", "Yes": "#2e9e4f", "No": "#c0392b", "Other": "#999999"},
            "series": [{"n": k, "c": col, "ids": ids_, "parties": [k]} for k, col in
                       (("Labor", "#d6232e"), ("Coalition", "#1c4f9c"), ("Greens", "#10a34a"), ("Independents", "#14b8a6"))],
            "series_note": "first-preference share in House elections",
            "derived": [{"id": "tpp25", "label": "Labor two-party-preferred vote, 2025", "fmt": "pct"},
                        {"id": "swing", "label": "Two-party swing to Labor, 2022→25", "fmt": "pp", "div": 10},
                        {"id": "voice23", "label": "Voice referendum Yes vote, 2023", "fmt": "pct"}],
            "m": dict(M), "d": D,
            "source": "Australian Electoral Commission (CC BY 4.0): House of Representatives first preferences and two-party-preferred results "
                      "(2007–2025) and the 2023 Indigenous Voice Referendum. For 2019–2025 House races, polling-place shares are spread over SA1s "
                      "using AEC votes-by-SA1 tables (declaration votes receive division ordinary-vote shares) and summed into SA2s. For 2007–2016 "
                      "House races and the 2023 referendum, geocoded polling places are apportioned to SA2s by projected Voronoi catchment area. "
                      "No turnout: enrolment is not published by SA1."}


FR_PQ = [
    ("pres02t1", "2002_pres_t1", "2002 presidential, first round", "pres", 2002.30),
    ("pres02t2", "2002_pres_t2", "2002 presidential, runoff", "pres", 2002.34),
    ("pres07t1", "2007_pres_t1", "2007 presidential, first round", "pres", 2007.30),
    ("pres07t2", "2007_pres_t2", "2007 presidential, runoff", "pres", 2007.34),
    ("pres12t1", "2012_pres_t1", "2012 presidential, first round", "pres", 2012.30),
    ("pres12t2", "2012_pres_t2", "2012 presidential, runoff", "pres", 2012.34),
    ("euro14", "2014_euro_t1", "2014 European Parliament", "euro", 2014.40),
    ("pres17t1", "2017_pres_t1", "2017 presidential, first round", "pres", 2017.31),
    ("pres17t2", "2017_pres_t2", "2017 presidential, runoff", "pres", 2017.35),
    ("euro19", "2019_euro_t1", "2019 European Parliament", "euro", 2019.40),
    ("muni20t1", "2020_muni_t1", "2020 municipal, first round", "muni", 2020.20),
    ("pres22t1", "2022_pres_t1", "2022 presidential, first round", "pres", 2022.27),
    ("pres22t2", "2022_pres_t2", "2022 presidential, runoff", "pres", 2022.31),
    ("euro24", "2024_euro_t1", "2024 European Parliament", "euro", 2024.44),
    ("leg24t1", "2024_legi_t1", "2024 National Assembly, first round", "leg", 2024.49),
    ("muni26t1", "2026_muni_t1", "2026 municipal, first round", "muni", 2026.20),
]
FR_PRES = {"CHIRAC": "Chirac", "JOSPIN": "Jospin", "SARKOZY": "Sarkozy", "ROYAL": "Royal", "BAYROU": "Bayrou",
           "HOLLANDE": "Hollande", "FILLON": "Fillon", "HAMON": "Hamon", "MACRON": "Macron", "LE PEN": "Le Pen",
           "MÉLENCHON": "Mélenchon", "MELENCHON": "Mélenchon", "ZEMMOUR": "Zemmour", "PÉCRESSE": "Pécresse",
           "PECRESSE": "Pécresse", "JADOT": "Jadot", "HIDALGO": "Hidalgo", "ROUSSEL": "Roussel",
           "JOLY": "Joly", "VOYNET": "Greens", "MAMERE": "Greens", "MAMÈRE": "Greens", "COHN-BENDIT": "Greens"}
FR_EURO = {"LFI": "Aubry (LFI)", "LUG": "Glucksmann (PS–PP)", "LENS": "Hayer (Renaissance)", "LRN": "Bardella (RN)",
           "LLR": "Bellamy (LR)", "LVEC": "Toussaint (Écologistes)", "LREC": "Maréchal (Reconquête)"}
FR_LEG = {"UG": "Nouveau Front populaire", "ENS": "Ensemble", "HOR": "Ensemble", "RN": "RN and allies", "UXD": "RN and allies",
          "LR": "Les Républicains", "DVD": "Other right", "DVC": "Other centre", "DVG": "Other left", "REC": "Reconquête"}
FR_COL = {"Macron": "#e8a33d", "Ensemble": "#e8a33d", "Hayer (Renaissance)": "#e8a33d", "Renaissance (Loiseau)": "#e8a33d",
          "Centre": "#e8a33d", "Bayrou": "#f0b949", "Other centre": "#f2cf8c",
          "Le Pen": "#4a5fbf", "RN and allies": "#4a5fbf", "Bardella (RN)": "#4a5fbf", "RN (Bardella)": "#4a5fbf",
          "Far right": "#4a5fbf", "Zemmour": "#8f5e3e", "Maréchal (Reconquête)": "#8f5e3e", "Reconquête": "#8f5e3e",
          "Mélenchon": "#c9302c", "Aubry (LFI)": "#c9302c", "LFI (Aubry)": "#c9302c", "Nouveau Front populaire": "#c9302c",
          "Left": "#c9302c", "Jospin": "#d94356", "Royal": "#e06fa0", "Hollande": "#df4f75", "Hamon": "#d95f86",
          "Hidalgo": "#e06fa0", "Glucksmann (PS–PP)": "#e06fa0", "PS–PP (Glucksmann)": "#e06fa0", "Roussel": "#b33a3a",
          "Other left": "#e8a0a0", "Jadot": "#2e9e4f", "Joly": "#2e9e4f", "Greens": "#2e9e4f",
          "Toussaint (Écologistes)": "#2e9e4f", "Écologistes (Jadot)": "#2e9e4f",
          "Chirac": "#1c4f9c", "Sarkozy": "#2457a6", "Fillon": "#2a5ea8", "Pécresse": "#2b6cb0",
          "Bellamy (LR)": "#2b6cb0", "Les Républicains": "#2b6cb0", "Right": "#2b6cb0", "Other right": "#8db4e2",
          "Yes": "#2e9e4f", "No": "#c0392b", "Other": "#999999"}
FR_BLOC = {"Left": (["Jospin", "Royal", "Hollande", "Hamon", "Mélenchon", "Jadot", "Joly", "Greens", "Hidalgo", "Roussel",
                     "Aubry (LFI)", "LFI (Aubry)", "Glucksmann (PS–PP)", "PS–PP (Glucksmann)", "Toussaint (Écologistes)",
                     "Écologistes (Jadot)", "Nouveau Front populaire", "Left", "Other left"], "#c9302c"),
           "Centre / Macron": (["Macron", "Bayrou", "Hayer (Renaissance)", "Renaissance (Loiseau)", "Ensemble",
                                "Centre", "Other centre"], "#e8a33d"),
           "Right (LR / UMP)": (["Chirac", "Sarkozy", "Fillon", "Pécresse", "Bellamy (LR)", "Les Républicains",
                                 "Right", "Other right"], "#2b6cb0"),
           "Far right": (["Le Pen", "Zemmour", "Bardella (RN)", "RN (Bardella)", "Maréchal (Reconquête)",
                          "RN and allies", "Reconquête", "Far right"], "#4a5fbf")}


def _fr_group(eid, kind, nuance, nom, ll):
    nu = (nuance or "").upper().strip()
    nm = (nom or "").upper().strip()
    lb = (ll or "").upper().strip()
    if kind == "pres":
        return FR_PRES.get(nm, "Other")
    if eid == "euro24":
        return FR_EURO.get(nu, "Other")
    if eid == "leg24t1":
        return FR_LEG.get(nu, "Other")
    if eid == "euro19":
        for k, v in (("RENAISSANCE", "Renaissance (Loiseau)"), ("EUROPE ÉCOLOGIE", "Écologistes (Jadot)"),
                     ("PRENEZ LE POUVOIR", "RN (Bardella)"), ("UNION DROITE", "Les Républicains"),
                     ("ENVIE D'EUROPE", "PS–PP (Glucksmann)"), ("FRANCE INSOUMISE", "LFI (Aubry)")):
            if k in lb or k in nm: return v
        return "Other"
    if nu in ("VEC", "LVEC", "ECO", "LECO"): return "Greens"
    if nu in ("UG", "NUP", "LUG", "GAU", "SOC", "LSOC", "COM", "LPC", "FG", "LFG", "LFI", "FI", "DVG", "LDVG", "EXG", "LEXG", "RDG", "PG"):
        return "Left"
    if nu in ("REM", "ENS", "LREM", "LENS", "MDM", "UDF", "LUDF", "UC", "LUC", "LCMD", "DVC", "LDVC", "MODEM", "CEN"):
        return "Centre"
    if nu in ("UMP", "LUMP", "LR", "LLR", "DTE", "UD", "LUD", "MAJ", "LMAJ", "DVD", "LDVD", "RPR", "DL", "HOR"):
        return "Right"
    if nu in ("FN", "LFN", "RN", "LRN", "EXD", "LEXD", "REC", "LREC", "UXD", "DLF", "LDLF", "LDD", "MNR"):
        return "Far right"
    return "Other"


def topo_polys(path, keep):
    """Decode a quantized TopoJSON of polygons into shapely geometries for the features keep(properties) accepts."""
    import shapely
    T = json.load(open(path)); sx, sy = T["transform"]["scale"]; tx, ty = T["transform"]["translate"]
    arcs = []
    for a in T["arcs"]:
        x = y = 0; pts = []
        for dx, dy in a: x += dx; y += dy; pts.append((x * sx + tx, y * sy + ty))
        arcs.append(pts)
    def ring(ix):
        pts = []
        for i in ix:
            seg = arcs[i] if i >= 0 else arcs[~i][::-1]
            pts += seg if not pts else seg[1:]
        return pts
    out = []
    for o in T["objects"].values():
        for g in o["geometries"]:
            if not keep(g["properties"]): continue
            polys = [g["arcs"]] if g["type"] == "Polygon" else g["arcs"] if g["type"] == "MultiPolygon" else []
            shp = [shapely.Polygon(ring(p[0]), [ring(h) for h in p[1:]]) for p in polys if p]
            if shp: out.append((g["properties"], shapely.make_valid(shapely.MultiPolygon(shp) if len(shp) > 1 else shp[0])))
    return out


def france(c, U):
    """Ministry of the Interior results by polling station (bureau de vote, data.gouv.fr, Licence Ouverte), spread over
    IRIS by area using the polling-station outlines data.gouv.fr derives from the electoral register (INSEE method)."""
    from collections import defaultdict
    import numpy as np, shapely
    import pyarrow.parquet as pq
    from pyproj import Transformer
    from wcommon import get
    raw = ROOT / "data" / "raw" / "world" / "fr_votes"; A = {"User-Agent": "neighborhood-atlas data pipeline"}
    deps = set(c["fr"]["deps"])
    R = "https://static.data.gouv.fr/resources/"
    PQ = "https://data-pipeline-open.s3.sbg.io.cloud.ovh.net/elections/"
    contours = get(R + "proposition-de-contours-des-bureaux-de-vote-selon-la-methode-de-linsee/20240711-174028/contours-bureaux-vote.json",
                   raw / "contours.json", headers=A)
    gen_p = get(PQ + "general_results.parquet", raw / "general_results.parquet", headers=A)
    cand_p = get(PQ + "candidats_results.parquet", raw / "candidats_results.parquet", headers=A)
    rf05_p = get(R + "referendum-de-2005-resultats-par-bureaux-de-vote/20150925-112918/RF05_BVot.txt", raw / "rf05.txt", headers=A)

    shapes = {(p["codeCommune"], p["codeBureauVote"].zfill(4)): g for p, g in topo_polys(contours, lambda p: p["codeDepartement"] in deps)}
    tr = Transformer.from_crs(4326, 2154, always_xy=True)
    proj = lambda g: shapely.transform(g, lambda a: np.column_stack(tr.transform(a[:, 0], a[:, 1])))
    ids = [u["id"] for u in U]; ug = [proj(u["geometry"]) for u in U]; tree = shapely.STRtree(ug)
    pb = {}
    for k, g in shapes.items():
        gp = shapely.make_valid(proj(g)); a = gp.area
        if a > 0: pb[k] = [(ids[j], gp.intersection(ug[j]).area / a) for j in tree.query(gp, predicate="intersects")]

    # Read filtered parquet tables once for departments 75, 92, 93, 94
    dep_list = list(deps)
    id_map = {pq_id: (eid, label, kind, date) for eid, pq_id, label, kind, date in FR_PQ}
    gen_tbl = pq.read_table(gen_p, filters=[("code_departement", "in", dep_list)],
                            columns=["id_election", "code_commune", "code_bv", "inscrits", "votants"])
    cand_tbl = pq.read_table(cand_p, filters=[("code_departement", "in", dep_list)],
                             columns=["id_election", "code_commune", "code_bv", "nuance", "nom", "libelle_abrege_liste", "voix"])

    gen_by = defaultdict(dict)
    for eid_pq, cc, bv, ins, vot in zip(gen_tbl["id_election"].to_pylist(), gen_tbl["code_commune"].to_pylist(),
                                         gen_tbl["code_bv"].to_pylist(), gen_tbl["inscrits"].to_pylist(), gen_tbl["votants"].to_pylist()):
        if eid_pq not in id_map: continue
        gen_by[eid_pq][(str(cc).zfill(5), str(bv).zfill(4))] = (float(ins or 0), float(vot or 0))

    cand_by = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))
    for eid_pq, cc, bv, nu, nm, ll, vx in zip(cand_tbl["id_election"].to_pylist(), cand_tbl["code_commune"].to_pylist(),
                                               cand_tbl["code_bv"].to_pylist(), cand_tbl["nuance"].to_pylist(),
                                               cand_tbl["nom"].to_pylist(), cand_tbl["libelle_abrege_liste"].to_pylist(), cand_tbl["voix"].to_pylist()):
        if eid_pq not in id_map or not vx: continue
        eid, _, kind, _ = id_map[eid_pq]
        grp = _fr_group(eid, kind, nu, nm, ll)
        cand_by[eid_pq][(str(cc).zfill(5), str(bv).zfill(4))][grp] += float(vx)

    E, M, match = [], defaultdict(dict), {}
    for eid, pq_id, label, kind, date in FR_PQ:
        bvs = gen_by.get(pq_id, {}); cvotes = cand_by.get(pq_id, {})
        acc = defaultdict(lambda: defaultdict(float)); rv = defaultdict(lambda: [0.0, 0.0]); hit = tot = 0
        for k, (ins, vot) in bvs.items():
            tot += 1
            if k not in pb: continue
            hit += 1
            votes = cvotes.get(k, {})
            for uid, w in pb[k]:
                rv[uid][0] += w * ins; rv[uid][1] += w * vot
                for n, v in votes.items(): acc[uid][n] += w * v
        match[eid] = f"{hit}/{tot}"
        E.append({"id": eid, "label": label, "kind": kind, "date": date})
        for uid, d in acc.items():
            t = sum(d.values())
            if t >= 30 and rv[uid][0] > 0:
                M[uid][eid] = [round(100 * rv[uid][1] / rv[uid][0], 1), round(rv[uid][0]), {k: round(100 * x / t, 1) for k, x in d.items()}]

    # 2005 EU Constitution Referendum (OUI / NON)
    rf_bvs = {}
    for ln in rf05_p.read_bytes().decode("latin-1").splitlines():
        if ln.startswith("--") or not ln.strip(): continue
        p = ln.split(";")
        if len(p) < 16 or p[2].zfill(2) not in deps: continue
        k = (p[2].zfill(2) + p[6].zfill(3), p[9].zfill(4))
        ent = rf_bvs.setdefault(k, [float(p[10] or 0), float(p[11] or 0), {"Yes": 0.0, "No": 0.0}])
        ans = "Yes" if p[14].strip().upper() == "OUI" else "No" if p[14].strip().upper() == "NON" else None
        if ans: ent[2][ans] += float(p[15] or 0)
    acc05 = defaultdict(lambda: defaultdict(float)); rv05 = defaultdict(lambda: [0.0, 0.0]); hit05 = tot05 = 0
    for k, (ins, vot, d) in rf_bvs.items():
        tot05 += 1
        if k not in pb: continue
        hit05 += 1
        for uid, w in pb[k]:
            rv05[uid][0] += w * ins; rv05[uid][1] += w * vot
            for n, v in d.items(): acc05[uid][n] += w * v
    match["ref05"] = f"{hit05}/{tot05}"
    E.append({"id": "ref05", "label": "2005 EU Constitution referendum", "kind": "ref", "date": 2005.41})
    for uid, d in acc05.items():
        t = sum(d.values())
        if t >= 30 and rv05[uid][0] > 0:
            M[uid]["ref05"] = [round(100 * rv05[uid][1] / rv05[uid][0], 1), round(rv05[uid][0]), {k: round(100 * x / t, 1) for k, x in d.items()}]

    E.sort(key=lambda e: e["date"])
    print("  polling stations matched to outlines:", match)
    g = lambda m, e, ks: round(sum(m[e][2].get(k, 0) for k in ks), 1) if e in m else None
    D = {u: {"lepen22": g(m, "pres22t2", ["Le Pen"]),
             "fr_shift": round(g(m, "euro24", FR_BLOC["Far right"][0]) - g(m, "pres22t1", FR_BLOC["Far right"][0]), 1)
                         if "euro24" in m and "pres22t1" in m else None} for u, m in M.items()}
    first = [e["id"] for e in E if e["kind"] in ("pres", "euro", "leg", "muni") and not e["id"].endswith("t2")]
    return {"elections": E, "colors": FR_COL,
            "series": [{"n": n, "c": col, "ids": first, "parties": ps} for n, (ps, col) in FR_BLOC.items()],
            "series_note": "share of valid votes, by camp (first rounds and European elections)",
            "derived": [{"id": "lepen22", "label": "Le Pen in the 2022 runoff", "fmt": "pct"},
                        {"id": "fr_shift", "label": "Far right (RN + Reconquête), change 2022→24 European vote", "fmt": "pp", "div": 10}],
            "m": dict(M), "d": D,
            "source": "Ministère de l'Intérieur results by polling station (data.gouv.fr aggregated elections 1999–2026 and 2005 referendum, "
                      "Licence Ouverte), spread over IRIS by area using data.gouv.fr's polling-station outlines built from the electoral "
                      "register (INSEE method, 2024). Turnout is votes cast over registered voters."}


def main(slug):
    c = city(slug); U = load_units(slug)
    fn = globals().get(c["elections"])
    if fn is None:                                   # one module per country: pipeline/world/el_<name>.py defines <name>(c, U)
        import importlib
        fn = getattr(importlib.import_module(f"el_{c['elections']}"), c["elections"])
    out = fn(c, U)
    json.dump(out, open(data_dir(slug) / "elections.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    n = {e["id"]: sum(1 for m in out["m"].values() if e["id"] in m) for e in out["elections"]}
    print(f"{slug}: {len(out['m'])} of {len(U)} units with results; per election {n}")


if __name__ == "__main__":
    for s in sys.argv[1:]: main(s)
