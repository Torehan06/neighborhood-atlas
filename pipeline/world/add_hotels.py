"""Add named hotels and hostels (OSM tourism=hotel|hostel) to cities whose place snapshot has none.

Needs Overpass access, so it runs on a GitHub runner (.github/workflows/add-hotels.yml). For each city it
reads the committed units, queries OSM for named hotels and hostels in the city's bounding box, keeps the
ones that fall strictly inside exactly one unit (the rule directory.py uses), and merges them into
data/snapshots/<slug>/places.json.gz. The same OSM objects supply their website, their X/Twitter tag and
their Wikipedia and Wikidata tags, so the finder gives them the same links as every other place. A Wikidata
item with exactly one non-human P2002 handle adds a Twitter link as well (place_wikidata.py's rule).

Usage: python3 add_hotels.py slug [slug ...]   (cities that already list hotels are skipped)
"""
import gzip
import json
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import requests
import shapely

from directory import units
from place_accounts import handle
from place_wikidata import collect
from websites import website
from wcommon import ROOT

SNAP = ROOT / "data/snapshots"
KINDS = ("hotel", "hostel")
MIRRORS = ["https://overpass.private.coffee/api/interpreter", "https://overpass-api.de/api/interpreter",
           "https://overpass.kumi.systems/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]
HEADERS = {"User-Agent": "NeighborhoodAtlas/1.0 (https://github.com/Torehan06/neighborhood-atlas)"}
TWITTER = ("contact:twitter", "twitter", "contact:x", "social_media:twitter")


def read(path):
    return json.loads(gzip.open(path).read()) if path.exists() else {}


def write(path, data, newline=False):
    text = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + ("\n" if newline else "")
    path.write_bytes(gzip.compress(text.encode(), mtime=0))


def overpass(bbox):
    south, west, north, east = bbox
    query = (f'[out:json][timeout:180];nwr["tourism"~"^(hotel|hostel)$"]["name"]({south},{west},{north},{east});'
             'out tags center;')
    for attempt in range(12):
        mirror = MIRRORS[attempt % len(MIRRORS)]
        try:
            response = requests.post(mirror, data={"data": query}, headers=HEADERS, timeout=240)
            if response.status_code == 200:
                return response.json()["elements"]
            print("overpass", mirror, response.status_code, flush=True)
        except (requests.RequestException, ValueError) as error:
            print("overpass", mirror, error, flush=True)
        time.sleep(min(15 * (attempt + 1), 60))
    raise RuntimeError("Overpass unavailable")


def gather(slug):
    rows = units(slug)
    tree = shapely.STRtree([r["geometry"] for r in rows])
    west, south, east, north = shapely.union_all([r["geometry"] for r in rows]).bounds
    found = {}
    for el in overpass((round(south, 4), round(west, 4), round(north, 4), round(east, 4))):
        tags = el.get("tags", {})
        kind = tags.get("tourism")
        name = tags.get("name", "").strip()
        point = el if "lat" in el else el.get("center")
        if kind not in KINDS or not name or not point:
            continue
        pt = shapely.Point(point["lon"], point["lat"])
        hits = tree.query(pt, predicate="within")
        if len(hits) != 1:
            continue
        row = [name, kind, round(pt.y, 6), round(pt.x, 6)]
        article = tags.get("wikipedia")
        item = tags.get("wikidata", "")
        if re.fullmatch(r"[a-z-]+:.+", article or ""):
            row.append(article)
        else:
            article = None
        if re.fullmatch(r"Q[1-9][0-9]*", item):
            if not article:
                row.append(None)
            row.append(item)
        accounts = {a for a in (handle(tags.get(f, "")) for f in TWITTER) if a}
        sites = {w for w in (website(tags.get(f, "")) for f in ("website", "contact:website")) if w}
        key = (rows[hits[0]]["id"], name.casefold(), kind, round(pt.y, 4), round(pt.x, 4))
        previous = found.get(key)
        if not previous or (bool(article), len(row)) > (bool(previous[1][4:5] and previous[1][4]), len(previous[1])):
            found[key] = (rows[hits[0]]["id"], row, accounts, sites)
    return found.values()


def main(slugs):
    all_accounts = read(SNAP / "place-accounts.json.gz")
    wikidata = json.loads(gzip.open(SNAP / "place-wikidata.json.gz").read())
    used = {r[-1].lower() for city in all_accounts.values() for rows in city.values() for r in rows} | \
        {h.lower() for h in wikidata.values()}
    existing_items = Counter(r[5] for f in SNAP.glob("*/places.json.gz") for rows in read(f).values()
                             for r in rows if len(r) > 5)
    added, own_account, failed = {}, set(), []
    for slug in slugs:
        places = read(SNAP / slug / "places.json.gz")
        if any(r[1] in KINDS for rows in places.values() for r in rows):
            print(slug, "already has hotels; skipped")
            continue
        sites, accounts = read(SNAP / slug / "websites.json.gz"), all_accounts.setdefault(slug, {})
        count = 0
        try:
            found = list(gather(slug))
        except RuntimeError as error:
            print(slug, "FAILED:", error, flush=True)
            failed.append(slug)
            continue
        for uid, row, tagged, urls in found:
            places.setdefault(uid, []).append(row)
            count += 1
            if len(tagged) == 1:
                accounts.setdefault(uid, []).append(row[:4] + [next(iter(tagged))])
                own_account.add(row[5] if len(row) > 5 else None)
            if len(urls) == 1:
                sites.setdefault(uid, []).append(row[:4] + [next(iter(urls))])
            if len(row) > 5:
                existing_items[row[5]] += 1
                added[row[5]] = row[:4]
        for rows in places.values():
            rows.sort(key=lambda r: (r[0], r[1], r[2], r[3]))
        for rows in list(accounts.values()):
            rows.sort(key=lambda r: tuple(r[:4]))
        write(SNAP / slug / "places.json.gz", places)
        write(SNAP / slug / "websites.json.gz", {k: sorted(v, key=lambda r: tuple(r[:4])) for k, v in sites.items()}, True)
        print(slug, count, flush=True)
    # A shared tagged account is a chain's, not a branch's: drop any handle that now occurs more than once.
    seen = Counter(r[-1].lower() for city in all_accounts.values() for rows in city.values() for r in rows)
    for city in all_accounts.values():
        for uid in list(city):
            city[uid] = [r for r in city[uid] if seen[r[-1].lower()] == 1]
            if not city[uid]:
                del city[uid]
    write(SNAP / "place-accounts.json.gz", all_accounts)
    # Wikidata handles for the new hotels, by the same rules as place_wikidata.py.
    tagged = {r[-1].lower() for city in all_accounts.values() for rows in city.values() for r in rows}
    raw = collect(sorted(q for q in added if existing_items[q] == 1 and q not in wikidata and q not in own_account))
    handles = Counter(h.lower() for h in raw.values())
    for q, h in raw.items():
        if handles[h.lower()] == 1 and h.lower() not in tagged | {x.lower() for x in wikidata.values()} \
                and re.fullmatch("[A-Za-z0-9_]{1,15}", h):
            wikidata[q] = h
    (SNAP / "place-wikidata.json.gz").write_bytes(gzip.compress(
        (json.dumps(wikidata, sort_keys=True, indent=2) + "\n").encode(), mtime=0))
    if failed:
        print("Not done, rerun for:", " ".join(failed))


if __name__ == "__main__":
    main(sys.argv[1:])
