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


def main(slug):
    c = city(slug); U = load_units(slug)
    out = globals()[c["elections"]](c, U)
    json.dump(out, open(data_dir(slug) / "elections.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    n = {e["id"]: sum(1 for m in out["m"].values() if e["id"] in m) for e in out["elections"]}
    print(f"{slug}: {len(out['m'])} of {len(U)} units with results; per election {n}")


if __name__ == "__main__":
    for s in sys.argv[1:]: main(s)
