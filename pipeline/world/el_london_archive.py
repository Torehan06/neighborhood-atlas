"""United Kingdom (London): 2024 UK General Election apportioned to MSOAs (ge24)
and London-wide general + borough council election archive (1990-2024).

Writes:
- ge24 into data/world/london/elections.json (run w_build.py to sync site/london/elections.json)
- site/london/city_elections.json (1990-2024 London-wide UK General and London local elections)
"""
import json
import re
from collections import defaultdict
from pathlib import Path

import numpy as np
import requests
import shapely
from bs4 import BeautifulSoup
from pyproj import Transformer
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/world/uk_votes"
SITE = ROOT / "site"
UA = {"User-Agent": "neighborhood-atlas/1.0 (https://github.com/Torehan06/neighborhood-atlas)"}

GE_PAGES = [
    (1992, "1992_United_Kingdom_general_election_in_England"),
    (1997, "1997_United_Kingdom_general_election_in_England"),
    (2001, "2001_United_Kingdom_general_election_in_England"),
    (2005, "2005_United_Kingdom_general_election_in_England"),
    (2010, "2010_United_Kingdom_general_election_in_England"),
    (2015, "2015_United_Kingdom_general_election_in_England"),
    (2017, "2017_United_Kingdom_general_election_in_England"),
    (2019, "2019_United_Kingdom_general_election_in_England"),
]
LOCAL_YEARS = [1990, 1994, 1998, 2002, 2006, 2010, 2014, 2018, 2022]


def fetch_wiki_parse(page):
    RAW.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", page)
    cache = RAW / f"wiki_{safe}.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    r = requests.get(
        "https://en.wikipedia.org/w/api.php",
        params={"action": "parse", "page": page, "redirects": 1, "prop": "text", "format": "json"},
        headers=UA,
        timeout=30,
    )
    r.raise_for_status()
    data = r.json()
    cache.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def clean(s):
    s = re.sub(r"\[[^\]]*\]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def parse_int(s):
    s = clean(s).replace(",", "")
    if not s or s in ("—", "-", "n/a", "N/a", "— N/a"):
        return 0
    return int(float(s))


def norm_cons(s):
    return re.sub(r"[^a-z0-9]", "", s.lower().replace("&", "and"))


def build_ge24_and_city_2024():
    page = "Results_of_the_2024_United_Kingdom_general_election"
    parsed = fetch_wiki_parse(page)
    soup = BeautifulSoup(parsed["parse"]["text"]["*"], "html.parser")
    table = soup.select("table.wikitable")[0]

    # Parse 75 Greater London constituencies (Region == LND)
    cons_votes = {}
    city_totals = defaultdict(int)
    for tr in table.select("tr")[2:]:
        cells = [clean(c.get_text(" ", strip=True)) for c in tr.select("th,td")]
        if len(cells) < 19 or cells[1] != "LND":
            continue
        cname = cells[0]
        votes = {
            "Labour": parse_int(cells[11]),
            "Conservative": parse_int(cells[12]),
            "Reform UK": parse_int(cells[13]),
            "Lib Dem": parse_int(cells[14]),
            "Green": parse_int(cells[15]),
            "Other": parse_int(cells[16]),
        }
        reported_total = parse_int(cells[17])
        total = sum(votes.values())
        assert total > 0 and abs(total - reported_total) <= 500, (cname, votes, reported_total)
        turnout_m = re.search(r"(\d+(?:\.\d+)?)\s*%", cells[18])
        turnout = float(turnout_m.group(1)) if turnout_m else None
        electorate = total / (turnout / 100.0) if turnout else total
        cons_votes[norm_cons(cname)] = (votes, total, electorate)
        for k, v in votes.items():
            if v > 0:
                city_totals[k] += v

    assert len(cons_votes) == 75, len(cons_votes)

    # Match to ONS July 2024 Westminster constituencies & apportion over London MSOAs in EPSG:27700
    tr = Transformer.from_crs(4326, 27700, always_xy=True)
    proj = lambda g: shapely.make_valid(
        shapely.transform(g, lambda a: np.column_stack(tr.transform(a[:, 0], a[:, 1])))
    )
    geo = json.loads((ROOT / "data/raw/directory/london.geojson").read_text(encoding="utf-8"))["features"]
    c_geoms, c_data = [], []
    matched = set()
    for feat in geo:
        key = norm_cons(feat["properties"]["PCON24NM"])
        if key in cons_votes:
            matched.add(key)
            c_geoms.append(proj(shape(feat["geometry"])))
            c_data.append(cons_votes[key])
    assert matched == set(cons_votes), set(cons_votes) - matched

    atlas = json.loads((SITE / "london/atlas.json").read_text(encoding="utf-8"))["units"]["features"]
    uids = [f["properties"]["id"] for f in atlas]
    ugeoms = [proj(shape(f["geometry"])) for f in atlas]
    tree = shapely.STRtree(ugeoms)

    u_votes = {u: defaultdict(float) for u in uids}
    u_good = defaultdict(float)
    u_elec = defaultdict(float)
    for cg, (cv, ctot, celec) in zip(c_geoms, c_data):
        hits = tree.query(cg, predicate="intersects")
        areas = [(j, cg.intersection(ugeoms[j]).area) for j in hits]
        tot_area = sum(a for _, a in areas)
        if tot_area <= 0:
            continue
        for j, area in areas:
            if area <= 0:
                continue
            frac = area / tot_area
            u = uids[j]
            for party, val in cv.items():
                u_votes[u][party] += val * frac
            u_good[u] += ctot * frac
            u_elec[u] += celec * frac

    el_path = ROOT / "data/world/london/elections.json"
    el = json.loads(el_path.read_text(encoding="utf-8"))
    meta = {"id": "ge24", "label": "2024 UK General Election (by constituency)", "kind": "parliament", "date": 2024.51}
    el["elections"] = sorted([e for e in el["elections"] if e["id"] != "ge24"] + [meta], key=lambda e: e["date"])
    for u in uids:
        tot = u_good[u]
        if tot <= 0:
            continue
        shares = {p: round(100 * v / tot, 1) for p, v in u_votes[u].items() if v > 0}
        turnout = round(100 * tot / u_elec[u], 1) if u_elec[u] > 0 else None
        el["m"].setdefault(u, {})["ge24"] = [turnout, None, shares]
    el_path.write_text(json.dumps(el, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"London MSOA ge24: {len(cons_votes)} constituencies apportioned across {len(uids)} MSOAs")

    return {
        "year": 2024,
        "label": "2024 UK General Election",
        "url": f"https://en.wikipedia.org/wiki/{page}",
        "votes": dict(city_totals),
        "listed": sum(city_totals.values()),
    }


def parse_london_ge_history():
    events = []
    for yr, page in GE_PAGES:
        parsed = fetch_wiki_parse(page)
        soup = BeautifulSoup(parsed["parse"]["text"]["*"], "html.parser")
        table = None
        for h in soup.select("h2, h3, h4"):
            if "London" in h.get_text():
                table = h.find_next("table", class_="wikitable")
                break
        if not table:
            raise ValueError(f"Missing London table in {page}")
        votes = {}
        for tr in table.select("tr")[2:]:
            cells = [clean(c.get_text(" ", strip=True)) for c in tr.select("th,td")]
            if len(cells) < 8:
                continue
            party = cells[1] if cells[0] == "" else cells[0]
            if not party or party.lower().startswith(("total", "all ", "turnout", "registered", "source")):
                continue
            v = parse_int(cells[-3])
            if v > 0:
                votes[party] = votes.get(party, 0) + v
        assert votes, (yr, page)
        events.append({
            "year": yr,
            "label": f"{yr} UK General Election",
            "url": f"https://en.wikipedia.org/wiki/{page}",
            "votes": votes,
            "listed": sum(votes.values()),
        })
    return events


def parse_london_local_history():
    events = []
    for yr in LOCAL_YEARS:
        page = f"{yr}_London_local_elections"
        parsed = fetch_wiki_parse(page)
        soup = BeautifulSoup(parsed["parse"]["text"]["*"], "html.parser")
        table = next(
            (t for t in soup.select("table.wikitable") if "Votes won" in t.select("tr")[0].get_text()),
            None,
        )
        if not table:
            raise ValueError(f"Missing Votes won table in {page}")
        votes = {}
        for tr in table.select("tr")[1:]:
            cells = [clean(c.get_text(" ", strip=True)) for c in tr.select("th,td")]
            if len(cells) < 3:
                continue
            party = cells[1] if cells[0] == "" else cells[0]
            if not party or party.lower().startswith(("total", "no overall", "turnout", "registered")):
                continue
            v = parse_int(cells[2])
            if v > 0:
                votes[party] = votes.get(party, 0) + v
        assert votes, (yr, page)
        events.append({
            "year": yr,
            "label": f"{yr} London Borough Councils",
            "url": f"https://en.wikipedia.org/wiki/{page}",
            "votes": votes,
            "listed": sum(votes.values()),
        })
    return events


def build():
    ge24_city = build_ge24_and_city_2024()
    events = parse_london_local_history() + parse_london_ge_history() + [ge24_city]
    events.sort(key=lambda e: (e["year"], e["label"]))
    (SITE / "london/city_elections.json").write_text(
        json.dumps(events, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    print(f"London citywide archive: {len(events)} elections ({events[0]['year']}-{events[-1]['year']})")


if __name__ == "__main__":
    build()
