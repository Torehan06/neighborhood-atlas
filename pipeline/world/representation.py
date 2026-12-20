"""Join legislative rosters to all intersecting atlas units. See docs/directory.md."""
import csv
import json
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from collections import defaultdict

import shapely
from pyproj import Transformer
from shapely.geometry import shape

from adapters import read_shp
from itertools import chain
from urllib.parse import quote, unquote as requests_unquote, urlsplit, urlunsplit
from local_seats import COUNCILS, australia, council
from directory import RAW, SITE, units

STATES = {"losangeles": ("06", "CA"), "sanfrancisco": ("06", "CA"), "boston": ("25", "MA"),
          "chicago": ("17", "IL"), "newyork": ("36", "NY"), "philadelphia": ("42", "PA"),
          "washington": ("11", "DC")}


def key(name):
    return re.sub(r"[^a-z0-9]", "", name.lower().replace("&", "and"))


def clean_url(url):
    """Percent-encode unsafe characters (e.g. a space) in an http(s) URL; None when it is not a usable link."""
    url = (url or "").strip()
    if not url:
        return None
    try:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or "." not in (parts.hostname or ""):
            return None
        safe = "/%:@!$&'()*+,;=~-._"
        return urlunsplit((parts.scheme, parts.netloc, quote(parts.path, safe=safe),
                           quote(parts.query, safe=safe + "?"), quote(parts.fragment, safe=safe + "?")))
    except ValueError:
        return None


def person(name, party, url, wiki=None):
    return dict(name=name, party=party, url=clean_url(url), wiki=wiki)


def american(slug, citywide):
    state, ab = STATES[slug]
    people = {}
    for m in json.loads((RAW / "congress.json").read_text()):
        t = m["terms"][-1]
        if t["state"] != ab:
            continue
        wiki = m["id"].get("wikipedia")
        p = person(m["name"]["official_full"], t["party"], t.get("url"), "en:"+wiki if wiki else None)
        if t["type"] == "sen":
            citywide.append(dict(role="U.S. Senate", **p))
        else:
            people["CD", str(t["district"])] = p
    if ab != "DC":
        for m in csv.DictReader((RAW / (ab.lower()+".csv")).open()):
            tier = "SLDU" if m["current_chamber"] == "upper" else "SLDL"
            wiki = next((u for u in m.get("sources", "").split(";") if "en.wikipedia.org/wiki/" in u), None)
            wiki_tag = "en:" + requests_unquote(wiki.split("/wiki/")[-1]).replace("_", " ") if wiki else None
            people[tier, key(m["current_district"])] = person(
                m["name"], m["current_party"], m["links"].split(";")[0], wiki_tag)
        if ab == "NY" and ("SLDU", "12") not in people:
            from local_seats import wiki_district_table
            ny12 = wiki_district_table("wiki-ny-senate.json", 3, 0, 1, 2).get(12)
            if ny12:
                people["SLDU", "12"] = person(ny12["name"], ny12["party"], "https://www.nysenate.gov/district/12", ny12["wiki"])
    for tier in (["CD"] if ab == "DC" else ["CD", "SLDU", "SLDL"]):
        for r, g in read_shp(RAW / f"{state}-{tier}.zip", enc="latin1"):
            if "not defined" in r["NAMELSAD"]:
                continue
            number = r["GEOID"][2:].lstrip("0")
            if tier != "CD" and ab == "MA":
                name = r["NAMELSAD"].removesuffix(" District")
                if name in ("Norfolk-Plymouth-Bristol", "Norfolk-Worcester-Middlesex"):
                    name = " and ".join(name.rsplit("-",1))
                number = key(name)
            if ab == "DC":
                number = "0"
            label = ("U.S. House" if tier == "CD" else "State legislature") + " · " + r["NAMELSAD"]
            yield label, people.get((tier, number)), g


def european(slug):
    members = {}
    if slug == "london":
        for path in RAW.glob("uk[0-9]*.json"):
            for item in json.loads(path.read_text())["items"]:
                m = item["value"]
                members[key(m["latestHouseMembership"]["membershipFrom"])] = person(
                    m["nameDisplayAs"], m["latestParty"]["name"], f'https://members.parliament.uk/member/{m["id"]}/contact')
        path = RAW / "london.geojson"
    else:
        for m in csv.DictReader((RAW / "fr.csv").open()):
            members[m["departementCode"]+m["circo"].zfill(2)] = person(
                m["prenom"]+" "+m["nom"], "Group · "+m["groupe"], "https://www.assemblee-nationale.fr/dyn/deputes/"+m["id"])
        path = RAW / "fr.geojson"
    for f in json.loads(path.read_text())["features"]:
        r = f["properties"]
        if slug == "london":
            label, code = "House of Commons · "+r["PCON24NM"], key(r["PCON24NM"])
        else:
            code = r["codeCirconscription"]
            label = "Assemblée nationale · "+r["nomDepartement"]+" · "+r["nomCirconscription"]
        yield label, members.get(code), shapely.make_valid(shape(f["geometry"]))


def canada():
    names = {}
    with zipfile.ZipFile(RAW / "fed.zip") as z:
        for path in z.namelist():
            if path.endswith(".csv"):
                code, name = next(csv.reader(z.read(path).decode("utf-8-sig").splitlines()[1:2]))[:2]
                names[code] = name
    members = {}
    for m in ET.parse(RAW / "canada.xml").getroot():
        members[key(m.findtext("ConstituencyName"))] = person(
            m.findtext("PersonOfficialFirstName")+" "+m.findtext("PersonOfficialLastName"), m.findtext("CaucusShortName"),
            "https://www.ourcommons.ca/members/en/"+m.findtext("PersonId"))
    districts = defaultdict(list)
    for r, g in read_shp(RAW / "pd.zip", enc="utf8", keep=lambda r: r["FED_NUM"] in names):
        districts[r["FED_NUM"]].append(g)
    tr = Transformer.from_crs(3347, 4326, always_xy=True)
    for code, parts in districts.items():
        name = names[code]
        member = members.get(key(name)) or (members.get("northyork") if key(name) == "yorkcentre" else None)
        yield "House of Commons · "+name, member, shapely.transform(
            shapely.union_all(parts), tr.transform, interleaved=False)


def build(slug):
    rows = units(slug)
    shapes = [u["geometry"] for u in rows]
    tree = shapely.STRtree(shapes)
    citywide, roster, matches = [], {}, defaultdict(list)
    if slug in STATES:
        seats = american(slug, citywide)
    elif slug in ('sydney', 'melbourne'):
        seats = australia(slug, citywide)
    else:
        seats = canada() if slug == 'toronto' else european(slug)
    if slug in COUNCILS:
        seats = chain(seats, council(slug, citywide))
    for label, member, g in seats:
        for i in tree.query(g, predicate="intersects"):
            area = g.intersection(shapes[i]).area
            if area <= 0:
                continue
            share = round(100 * area / shapes[i].area, 2)
            roster[label] = member
            matches[rows[i]["id"]].append([label, share])
    assert matches and any(roster.values())
    print(slug, len(matches), len(rows), len(roster), [k for k,v in roster.items() if not v], flush=True)
    for seats in matches.values():
        seats.sort(key=lambda s: (-s[1], s[0]))
    data = dict(city=citywide, seats=roster, units=matches)
    (SITE / slug / "seats.json").write_text(json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    for slug in sys.argv[1:]:
        build(slug)
