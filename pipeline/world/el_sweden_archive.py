"""Sweden (Stockholm, Solna, Sundbyberg): historical municipal-level election archive (1991-2009)
from Statistics Sweden (SCB) PxWeb API.

Writes site/stockholm/district_elections.json in the same schema as Turkish and Japanese
district archives so Directory.districtArchive renders counts, shares, turnout, and warnings.
"""
import json
import re
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/world/se_votes"
SITE = ROOT / "site"
UA = {"User-Agent": "neighborhood-atlas/1.0 (https://github.com/Torehan06/neighborhood-atlas)"}
SCB = "https://api.scb.se/OV0104/v1/doris/sv/ssd/START/ME"

REGIONS = {"0180": "Stockholm", "0183": "Sundbyberg", "0184": "Solna"}
PARTY_NAMES = {
    "M": "M",
    "C": "C",
    "FP": "L (FP)",
    "KD": "KD",
    "MP": "MP",
    "S": "S",
    "V": "V",
    "SD": "SD",
    "ÖVRIGA": "Other",
}

GENERAL_YEARS = ["1991", "1994", "1998", "2002", "2006"]
EP_YEARS = ["1995", "1999", "2004", "2009"]

TABLES = [
    ("rd", "Riksdag", f"{SCB}/ME0104/ME0104C/ME0104T3", "ME0104B6", GENERAL_YEARS, "https://www.statistikdatabasen.scb.se/pxweb/sv/ssd/START__ME__ME0104__ME0104C/ME0104T3/"),
    ("rf", "County council (Landsting)", f"{SCB}/ME0104/ME0104B/ME0104T2", "ME0104B4", GENERAL_YEARS, "https://www.statistikdatabasen.scb.se/pxweb/sv/ssd/START__ME__ME0104__ME0104B/ME0104T2/"),
    ("kf", "Municipal council (Kommun)", f"{SCB}/ME0104/ME0104A/ME0104T1", "ME0104B1", GENERAL_YEARS, "https://www.statistikdatabasen.scb.se/pxweb/sv/ssd/START__ME__ME0104__ME0104A/ME0104T1/"),
    ("ep", "European Parliament", f"{SCB}/ME0109/ME0109A/EUvalA", "ME0109Z0", EP_YEARS, "https://www.statistikdatabasen.scb.se/pxweb/sv/ssd/START__ME__ME0109__ME0109A/EUvalA/"),
]


def query_scb(url, payload, cache_name):
    RAW.mkdir(parents=True, exist_ok=True)
    cache = RAW / cache_name
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    r = requests.post(url, json=payload, headers=UA, timeout=30)
    r.raise_for_status()
    data = r.json()
    cache.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def num(val):
    if val in (None, "", "..", "-", "."):
        return None
    return int(round(float(str(val).replace(" ", "").replace(",", "."))))


def build():
    # Fetch turnout rates
    t_gen = query_scb(
        f"{SCB}/ME0104/ME0104D/ME0104T4",
        {
            "query": [
                {"code": "Region", "selection": {"filter": "item", "values": list(REGIONS)}},
                {"code": "ContentsCode", "selection": {"filter": "item", "values": ["ME0104B8", "ME0104C5", "ME0104C6"]}},
                {"code": "Tid", "selection": {"filter": "item", "values": GENERAL_YEARS}},
            ],
            "response": {"format": "json"},
        },
        "scb_turnout_gen.json",
    )
    turnout_gen = {}
    for row in t_gen["data"]:
        reg, yr = row["key"]
        for idx, kind in enumerate(["rd", "rf", "kf"]):
            val = row["values"][idx]
            if val not in (None, "..", "-"):
                turnout_gen[(reg, kind, yr)] = round(float(val), 1)

    t_ep = query_scb(
        f"{SCB}/ME0109/ME0109A/ME0109T07",
        {
            "query": [
                {"code": "Region", "selection": {"filter": "item", "values": list(REGIONS)}},
                {"code": "ContentsCode", "selection": {"filter": "item", "values": ["ME0109AC"]}},
                {"code": "Tid", "selection": {"filter": "item", "values": EP_YEARS}},
            ],
            "response": {"format": "json"},
        },
        "scb_turnout_ep.json",
    )
    turnout_ep = {}
    for row in t_ep["data"]:
        reg, yr = row["key"]
        val = row["values"][0]
        if val not in (None, "..", "-"):
            turnout_ep[(reg, "ep", yr)] = round(float(val), 1)

    elections = []
    districts = {name: {} for name in REGIONS.values()}
    counts = {name: {} for name in REGIONS.values()}
    all_parties = list(PARTY_NAMES) + ["OGILTIGA", "VALSKOLKARE"]

    for kind, label_suffix, api_url, contents_code, years, src_url in TABLES:
        res = query_scb(
            api_url,
            {
                "query": [
                    {"code": "Region", "selection": {"filter": "item", "values": list(REGIONS)}},
                    {"code": "Partimm", "selection": {"filter": "item", "values": all_parties}},
                    {"code": "ContentsCode", "selection": {"filter": "item", "values": [contents_code]}},
                    {"code": "Tid", "selection": {"filter": "item", "values": years}},
                ],
                "response": {"format": "json"},
            },
            f"scb_{kind}_1991_2009.json",
        )
        grid = {}
        for row in res["data"]:
            reg, party, yr = row["key"]
            v = num(row["values"][0])
            if v is not None:
                grid.setdefault((reg, yr), {})[party] = v

        for yr in years:
            eid = f"{kind}{yr[-2:]}"
            elections.append({
                "id": eid,
                "year": int(yr),
                "label": f"{yr} {label_suffix}",
                "url": src_url,
            })
            for reg, dist_name in REGIONS.items():
                cell = grid.get((reg, yr), {})
                votes = {PARTY_NAMES[p]: cell[p] for p in PARTY_NAMES if cell.get(p, 0) > 0}
                if not votes:
                    continue
                valid = sum(votes.values())
                invalid = cell.get("OGILTIGA", 0)
                nonvoters = cell.get("VALSKOLKARE")
                cast = valid + invalid
                registered = cast + nonvoters if nonvoters is not None else None
                turnout = (turnout_ep if kind == "ep" else turnout_gen).get((reg, kind, yr))
                if turnout is None and registered:
                    turnout = round(100 * cast / registered, 1)
                shares = {k: round(100 * v / valid, 1) for k, v in votes.items()}
                districts[dist_name][eid] = [turnout, registered, shares]
                counts[dist_name][eid] = {"votes": votes, "valid": valid, "cast": cast}

    elections.sort(key=lambda e: (e["year"], {"kf": 0, "rf": 1, "rd": 2, "ep": 3}[re.match(r"^[a-z]+", e["id"]).group()]))
    out = {
        "scope": "Municipal totals (1991–2009)",
        "note": "Official municipal returns from Statistics Sweden (SCB) covering pre-2010 elections alongside the 2010–2026 valdistrikt results.",
        "source_name": "Statistics Sweden (SCB)",
        "source_url": "https://www.statistikdatabasen.scb.se/",
        "elections": elections,
        "districts": districts,
        "counts": counts,
    }
    (SITE / "stockholm/district_elections.json").write_text(
        json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    print(f"Stockholm historical archive: {len(elections)} elections across {len(districts)} municipalities")


if __name__ == "__main__":
    build()
