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

One function per country, chosen by the city config's "elections" key.
"""
import json, sys
from pathlib import Path
from wcommon import ROOT, city, data_dir, load_units

sys.path.insert(0, str(ROOT / "pipeline"))


def turkey(c, U):
    """YSK ballot-box results aggregated to mahalle (hamikumbasar/turkiye-secim-haritasi, CC BY-SA 4.0): the same 15
    votes and derived measures as the Ankara atlas. Local races are the district-mayor vote."""
    from common import norm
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
    M = {}
    for eid, *_ in E:
        d = json.load(open(raw / "secim" / f"{eid}.json"))
        for k, dn in did.items():
            for rid, v in d.get(k, {}).items():
                nm = names.get(k, {}).get(rid, {}).get("ad")
                uid = f"{norm(dn)}-{norm(nm)}" if nm else None
                if uid not in ids or not v.get("gecerliOy"): continue
                tot = v["gecerliOy"]; turn = v.get("katilim")
                shares = {p: round(100 * x["oy"] / tot, 1) for p, x in sorted(v["oy"].items(), key=lambda t: (-t[1]["oy"], t[0]))}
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
        "m": M, "d": Dv,
        "source": "YSK ballot-box results aggregated to mahalle by hamikumbasar/turkiye-secim-haritasi (CC BY-SA 4.0). Local races are the district-mayor vote.",
    }


US_ABBR = {"06": "CA", "11": "DC", "17": "IL", "25": "MA", "36": "NY", "42": "PA"}
US_OFF = {"PRE": "president", "USS": "U.S. Senate", "GOV": "governor"}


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
    pat = re.compile(r"^G(\d\d)(PRE|USS|GOV)([A-Z])[A-Za-z0-9]{3}$")
    for f in sorted(raw.glob(f"vest_{ab.lower()}_*.zip")):
        zb = f.read_bytes(); recs = read_shp(zb, enc="latin-1")
        prj = next((zipfile.ZipFile(io.BytesIO(zb)).read(n).decode() for n in zipfile.ZipFile(io.BytesIO(zb)).namelist() if n.endswith(".prj")), "")
        if prj.startswith("PROJCS"):                     # some states come in Web Mercator
            from pyproj import CRS
            t2 = Transformer.from_crs(CRS.from_wkt(prj), 4326, always_xy=True)
            recs = [(r, None if g is None else shapely.transform(g, lambda a: np.column_stack(t2.transform(a[:, 0], a[:, 1])))) for r, g in recs]
        cols = [k for k in recs[0][0] if pat.match(k)]
        for yy, off in sorted({pat.match(k).groups()[:2] for k in cols}):
            cc = [k for k in cols if k.startswith(f"G{yy}{off}")]
            if ab == "DC" and off != "PRE": continue           # DC's "senator" is a non-voting shadow seat
            if sum(pat.match(k).group(3) == "R" for k in cc) == 0 or sum(pat.match(k).group(3) == "D" for k in cc) == 0:
                continue                                 # top-two races between two candidates of one party
            rr = []
            for r, g in recs:
                v = defaultdict(float)
                for k in cc: v[PARTY.get(pat.match(k).group(3), "Other")] += float(r[k] or 0)
                rr.append((g, v))
            races[(2000 + int(yy), off)] = apportion(rr)
    # 2024 president by block group
    bz = get(f"https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_{st}_bg_500k.zip", raw / f"bg_{st}.zip").read_bytes()
    shapes = {r["GEOID"]: g for r, g in read_shp(bz, enc="latin-1")}
    rr = []
    for r in csv.DictReader(open(raw / "bg2024.csv", encoding="utf-8")):
        if r["STATE"] != ab: continue
        g = shapes.get(r["BLOCKGROUP_GEOID"])
        if g is not None: rr.append((g, {"Democratic": float(r["DEM"] or 0), "Republican": float(r["REP"] or 0), "Other": float(r["OTH"] or 0)}))
    races[(2024, "PRE")] = apportion(rr)
    E, M = [], defaultdict(dict)
    for (y, off) in sorted(races, key=lambda k: (k[0], ["GOV", "USS", "PRE"].index(k[1]))):
        eid = f"{y}{off.lower()}"; E.append({"id": eid, "label": f"{y} {US_OFF[off]}", "kind": off.lower(), "date": y + 0.84})
        for uid, v in races[(y, off)].items():
            t = sum(v.values())
            if t >= 20: M[uid][eid] = [None, None, {k: round(100 * x / t, 1) for k, x in v.items()}]
    mg = lambda m, e: None if e not in m else round(m[e][2].get("Democratic", 0) - m[e][2].get("Republican", 0), 1)
    Dv = {uid: {"margin24": mg(m, "2024pre"),
                "shift": round(mg(m, "2024pre") - mg(m, "2020pre"), 1) if "2024pre" in m and "2020pre" in m else None}
          for uid, m in M.items()}
    pres = [e["id"] for e in E if e["kind"] == "pre"]; other = [e["id"] for e in E if e["kind"] != "pre"]
    yrs = sorted({e["id"][:4] for e in E})
    return {"elections": E, "colors": {"Democratic": "#2166ac", "Republican": "#c0392b", "Other": "#999999"},
            "series": [{"n": "Democratic, president", "c": "#2166ac", "ids": pres, "parties": ["Democratic"]},
                       {"n": "Republican, president", "c": "#c0392b", "ids": pres, "parties": ["Republican"]}]
                      + ([{"n": "Democratic, Senate and governor", "c": "#67a9cf", "dash": 1, "ids": other, "parties": ["Democratic"]}] if other else []),
            "series_note": "share of all votes for the office",
            "derived": [{"id": "margin24", "label": "Harris margin over Trump, 2024", "fmt": "pp", "div": 60},
                        {"id": "shift", "label": "Shift in the Democratic margin, 2020→24", "fmt": "pp", "div": 20}],
            "m": dict(M), "d": Dv,
            "source": (f"Precinct results from VEST ({', '.join(y for y in yrs if y != '2024')}; Harvard Dataverse, CC BY 4.0) and 2024 presidential results "
                       "by census block group (Harvard Dataverse, CC0), split across neighbourhoods by area. Statewide races only (president, "
                       "U.S. Senate, governor); no turnout, because registered voters are not published at this level. U.S. House races and the 2022 "
                       "midterms are missing: no precinct results with boundaries have been published for them, and VEST lacks some state-years.")}


def main(slug):
    c = city(slug); U = load_units(slug)
    out = globals()[c["elections"]](c, U)
    json.dump(out, open(data_dir(slug) / "elections.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    n = {e["id"]: sum(1 for m in out["m"].values() if e["id"] in m) for e in out["elections"]}
    print(f"{slug}: {len(out['m'])} of {len(U)} units with results; per election {n}")


if __name__ == "__main__":
    for s in sys.argv[1:]: main(s)
