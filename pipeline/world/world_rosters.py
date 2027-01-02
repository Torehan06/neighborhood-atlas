"""Import additional parliamentary, regional assembly, and municipal rosters into data/leadership.json.

Covers:
- Madrid: Congreso de los Diputados (XV Legislatura) & Asamblea de Madrid (XIII Legislatura)
- Barcelona: Congreso de los Diputados (XV Legislatura)
- Milan: Consiglio Comunale di Milano (Comune di Milano open data)
- Berlin: Deutscher Bundestag (21. Wahlperiode) citywide & Wahlkreis winners
- Paris: Sénat (senat.fr API) for Paris (75), Hauts-de-Seine (92), Seine-Saint-Denis (93), Val-de-Marne (94)
- Toronto: Legislative Assembly of Ontario (44th Parliament, 25 City of Toronto ridings)
- Sydney: New South Wales Legislative Assembly (58th Parliament)
- Melbourne: Victorian Legislative Assembly (61st Parliament, Nov 2026–2030)

Run turkish_rosters.py afterwards to rebuild site/officials.json.
"""
import json
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/directory"
SITE = ROOT / "site"
UA = {"User-Agent": "neighborhood-atlas/1.0 (https://github.com/Torehan06/neighborhood-atlas)"}

BERLIN_WK_BEZIRKE = {
    "074": ["Mitte"],
    "075": ["Pankow"],
    "076": ["Reinickendorf"],
    "077": ["Spandau", "Charlottenburg-Wilmersdorf"],
    "078": ["Steglitz-Zehlendorf"],
    "079": ["Charlottenburg-Wilmersdorf"],
    "080": ["Tempelhof-Schöneberg"],
    "081": ["Neukölln"],
    "082": ["Friedrichshain-Kreuzberg", "Pankow"],
    "083": ["Treptow-Köpenick"],
    "084": ["Marzahn-Hellersdorf"],
    "085": ["Lichtenberg"],
}


def fetch_json(url, params=None, cache_name=None, timeout=30):
    RAW.mkdir(parents=True, exist_ok=True)
    path = RAW / cache_name if cache_name else None
    if path and path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    r = requests.get(url, params=params, headers=UA, timeout=timeout)
    r.raise_for_status()
    data = r.json()
    if path:
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def replace_roles(rows, records, prefixes):
    old = {
        (r.get("role"), r.get("name"), r.get("url")): r
        for r in rows
        if any(r.get("role", "").startswith(p) for p in prefixes)
    }
    for rec in records:
        prior = old.get((rec["role"], rec["name"], rec["url"]), {})
        if not rec.get("wiki") and prior.get("wiki"):
            rec["wiki"] = prior["wiki"]
    rows[:] = [r for r in rows if not any(r.get("role", "").startswith(p) for p in prefixes)] + records


def wiki_tag_from_anchor(a, lang):
    if not a:
        return None
    href = a.get("href", "")
    if not href.startswith("/wiki/") or "redlink=1" in href:
        return None
    title = unquote(href.split("/wiki/", 1)[1]).replace("_", " ").strip()
    return f"{lang}:{title}" if title else None


def wiki_tag_from_uri(uri, lang):
    if not uri or "/wiki/" not in uri:
        return None
    title = unquote(uri.split("/wiki/", 1)[1]).replace("_", " ").strip()
    return f"{lang}:{title}" if title else None


def clean_text(s):
    s = re.sub(r"\[[^\]]*\]", "", s)
    s = s.replace("\u200b", "").replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip()


TORONTO_ONTARIO_RIDINGS = {
    "beaches-east york", "davenport", "don valley east", "don valley north", "don valley west",
    "eglinton-lawrence", "etobicoke centre", "etobicoke-lakeshore", "etobicoke north",
    "humber river-black creek", "parkdale-high park", "scarborough-agincourt",
    "scarborough centre", "scarborough-guildwood", "scarborough north",
    "scarborough-rouge park", "scarborough southwest", "spadina-fort york",
    "toronto centre", "toronto-danforth", "toronto-st. paul's",
    "university-rosedale", "willowdale", "york centre", "york south-weston",
}

MADRID_PARTIES = {
    "PP": "Partido Popular",
    "MM-VQ": "Más Madrid",
    "MM": "Más Madrid",
    "PSOE-M": "PSOE",
    "PSOE": "PSOE",
    "Vox": "Vox",
    "VOX": "Vox",
}


def add_madrid_asamblea(data):
    page = "Anexo:Diputados_de_la_XIII_legislatura_de_la_Comunidad_de_Madrid"
    parsed = fetch_json(
        "https://es.wikipedia.org/w/api.php",
        params={"action": "parse", "page": page, "redirects": 1, "prop": "text", "format": "json"},
        cache_name="eswiki_asamblea_madrid_xiii.json",
    )
    soup = BeautifulSoup(parsed["parse"]["text"]["*"], "html.parser")
    table = soup.select("table.wikitable")[1]
    ref_url = "https://www.asambleamadrid.es/organizacion/diputados"
    deputies = []
    for tr in table.select("tr")[1:]:
        tds = tr.select("td")
        if len(tds) < 5:
            continue
        baja = clean_text(tds[-1].get_text(" ", strip=True))
        if baja not in ("—", "-", ""):
            continue
        raw_name = clean_text(tds[0].get_text(" ", strip=True))
        if "," in raw_name:
            surname, given = [x.strip() for x in raw_name.split(",", 1)]
            name = f"{given} {surname}"
        else:
            name = raw_name
        party_code = clean_text(tds[2].get_text(" ", strip=True))
        party = MADRID_PARTIES.get(party_code, party_code)
        wiki = wiki_tag_from_anchor(tds[0].select_one("a[href^='/wiki/']"), "es")
        rec = {
            "role": "Asamblea de Madrid",
            "name": name,
            "party": party,
            "url": f"https://es.wikipedia.org/wiki/{wiki.split(':', 1)[1].replace(' ', '_')}" if wiki else ref_url,
        }
        if wiki:
            rec["wiki"] = wiki
        deputies.append(rec)

    assert len(deputies) == 135, f"Expected 135 active Asamblea de Madrid deputies, got {len(deputies)}"
    replace_roles(data["madrid"]["city"], deputies, ("Asamblea de Madrid",))
    print(f"Madrid Asamblea: {len(deputies)} active deputies")


def add_toronto_ontario(data):
    page = "44th_Parliament_of_Ontario"
    parsed = fetch_json(
        "https://en.wikipedia.org/w/api.php",
        params={"action": "parse", "page": page, "redirects": 1, "prop": "text", "format": "json"},
        cache_name="enwiki_ontario_44.json",
    )
    soup = BeautifulSoup(parsed["parse"]["text"]["*"], "html.parser")
    table = soup.select("table.wikitable")[2]
    ref_url = "https://www.ola.org/en/members/current"
    mpps = []
    for tr in table.select("tr")[1:]:
        tds = tr.select("th,td")
        if len(tds) < 4:
            continue
        dist = clean_text(tds[1].get_text(" ", strip=True))
        norm = re.sub(r"[—–-]+", "-", dist.lower())
        if norm not in TORONTO_ONTARIO_RIDINGS:
            continue
        name = clean_text(tds[2].get_text(" ", strip=True))
        if "(until" in name.lower():
            continue  # Resigned mid-term; a by-election winner has a separate "(from ...)" row.
        name = re.sub(r"\s*\(from[^)]*\)", "", name, flags=re.I)
        party = clean_text(tds[3].get_text(" ", strip=True))
        wiki = wiki_tag_from_anchor(tds[2].select_one("a[href^='/wiki/']"), "en")
        rec = {
            "role": f"Legislative Assembly of Ontario · {dist}",
            "name": name,
            "party": party,
            "url": ref_url,
        }
        if wiki:
            rec["wiki"] = wiki
        mpps.append(rec)

    assert len(mpps) == 25, f"Expected 25 Toronto MPPs, got {len(mpps)}"
    replace_roles(data["toronto"]["city"], mpps, ("Legislative Assembly of Ontario",))
    print(f"Toronto Ontario MPPs: {len(mpps)}")


def add_australian_state_assembly(data, slug, page, role_prefix, url, cache_name, col_map):
    parsed = fetch_json(
        "https://en.wikipedia.org/w/api.php",
        params={"action": "parse", "page": page, "redirects": 1, "prop": "text", "format": "json"},
        cache_name=cache_name,
    )
    soup = BeautifulSoup(parsed["parse"]["text"]["*"], "html.parser")
    table = soup.select("table.wikitable")[0]
    mps = []
    for tr in table.select("tr")[1:]:
        tds = tr.select("th,td")
        if len(tds) <= max(col_map.values()):
            continue
        term = clean_text(tds[col_map["term"]].get_text(" ", strip=True))
        if not any(k in term.lower() for k in ("present", "current")):
            continue
        raw_name = clean_text(tds[col_map["name"]].get_text(" ", strip=True))
        name = re.sub(r"\s*\(born[^)]*\)", "", raw_name).strip()
        party = clean_text(tds[col_map["party"]].get_text(" ", strip=True))
        electorate = clean_text(tds[col_map["electorate"]].get_text(" ", strip=True))
        wiki = wiki_tag_from_anchor(tds[col_map["name"]].select_one("a[href^='/wiki/']"), "en")
        rec = {
            "role": f"{role_prefix} · {electorate}",
            "name": name,
            "party": party,
            "url": url,
        }
        if wiki:
            rec["wiki"] = wiki
        mps.append(rec)

    assert len(mps) >= 85, f"Expected full active assembly for {slug}, got {len(mps)}"
    replace_roles(data[slug]["city"], mps, (role_prefix,))
    print(f"{slug} {role_prefix}: {len(mps)} active MPs")


def add_spain_congress(data):
    page = "Anexo:Diputados_de_la_XV_legislatura_de_España"
    parsed = fetch_json(
        "https://es.wikipedia.org/w/api.php",
        params={"action": "parse", "page": page, "prop": "text", "format": "json"},
        cache_name="eswiki_congreso_xv.json",
    )
    soup = BeautifulSoup(parsed["parse"]["text"]["*"], "html.parser")
    table = soup.select("table.wikitable")[1]
    by_city = {"Madrid": [], "Barcelona": []}
    ref_url = "https://es.wikipedia.org/wiki/Anexo:Diputados_de_la_XV_legislatura_de_Espa%C3%B1a"

    for tr in table.select("tr")[1:]:
        tds = tr.select("td")
        if len(tds) < 6:
            continue
        circ = clean_text(tds[5].get_text(" ", strip=True))
        if circ not in by_city:
            continue
        raw_name = clean_text(tds[0].get_text(" ", strip=True))
        if "," in raw_name:
            surname, given = [x.strip() for x in raw_name.split(",", 1)]
            name = f"{given} {surname}"
        else:
            name = raw_name
        party = clean_text(tds[4].get_text(" ", strip=True)) or clean_text(tds[2].get_text(" ", strip=True))
        wiki = wiki_tag_from_anchor(tds[0].select_one("a[href^='/wiki/']"), "es")
        url = (
            f"https://es.wikipedia.org/wiki/{wiki.split(':', 1)[1].replace(' ', '_')}"
            if wiki
            else ref_url
        )
        rec = {"role": f"Congreso de los Diputados · {circ}", "name": name, "party": party, "url": url}
        if wiki:
            rec["wiki"] = wiki
        by_city[circ].append(rec)

    assert len(by_city["Madrid"]) >= 35, len(by_city["Madrid"])
    assert len(by_city["Barcelona"]) >= 30, len(by_city["Barcelona"])
    replace_roles(data["madrid"]["city"], by_city["Madrid"], ("Congreso de los Diputados",))
    replace_roles(data["barcelona"]["city"], by_city["Barcelona"], ("Congreso de los Diputados",))
    print(f"Spain Congress: Madrid={len(by_city['Madrid'])}, Barcelona={len(by_city['Barcelona'])}")


def format_milan_name(raw):
    # Strip annotations like "(dal 27/07/2026)"
    s = re.sub(r"\s*\([^)]*\)", "", raw).strip()
    s = re.sub(r"\s+", " ", s)
    # Multi-word surnames/given names in Comune di Milano presenze table
    known_double_surnames = ("Bossi Moratti ", "De Chirico ", "De Marchi ")
    for prefix in known_double_surnames:
        if s.startswith(prefix):
            return f"{s[len(prefix):]} {prefix.strip()}"
    parts = s.split(" ", 1)
    if len(parts) == 2:
        return f"{parts[1]} {parts[0]}"
    return s


def add_milan_council(data):
    url = "https://dati.comune.milano.it/dataset/b4f04465-19a9-4514-ad71-fc01695d251d/resource/84063b92-0187-431f-8ba0-0cfdc4f09169/download/ds3062_presenze_quinquennio-2021-2026-novembre-2026.json"
    dataset_url = "https://dati.comune.milano.it/dataset/ds3062_consiglio-comunale-20212026--presenze-consiglieri--novembre-2026"
    rows = fetch_json(url, cache_name="milan_council_202611.json")
    councillors = []
    for row in rows:
        grp = (row.get("GRUPPO") or "").strip()
        if grp.upper() == "SINDACO":
            continue
        name = format_milan_name(row["CONSIGLIERE"])
        councillors.append({
            "role": "Consiglio Comunale · Milano",
            "name": name,
            "party": grp.title() if grp.isupper() else grp,
            "url": dataset_url,
        })
    assert len(councillors) == 48, len(councillors)
    replace_roles(data["milan"]["city"], councillors, ("Consiglio Comunale",))
    print(f"Milan Consiglio Comunale: {len(councillors)}")


def add_berlin_bundestag(data):
    page = "Liste_der_Mitglieder_des_Deutschen_Bundestages_(21._Wahlperiode)"
    parsed = fetch_json(
        "https://de.wikipedia.org/w/api.php",
        params={"action": "parse", "page": page, "prop": "text", "format": "json"},
        cache_name="dewiki_bundestag_21.json",
    )
    soup = BeautifulSoup(parsed["parse"]["text"]["*"], "html.parser")
    table = soup.select("table.wikitable")[2]
    ref_url = "https://de.wikipedia.org/wiki/Liste_der_Mitglieder_des_Deutschen_Bundestages_(21._Wahlperiode)"

    city_mps = []
    by_wk = defaultdict(list)
    for tr in table.select("tr")[1:]:
        tds = tr.select("td")
        if len(tds) < 12:
            continue
        if clean_text(tds[4].get_text(" ", strip=True)) != "Berlin":
            continue
        notes = clean_text(tds[11].get_text(" ", strip=True))
        if "ausgeschieden" in notes.lower():
            continue
        name = clean_text(tds[1].get_text(" ", strip=True))
        party = clean_text(tds[3].get_text(" ", strip=True))
        listenplatz = clean_text(tds[5].get_text(" ", strip=True))
        wk_name = clean_text(tds[6].get_text(" ", strip=True))
        wk_nr = clean_text(tds[7].get_text(" ", strip=True)).zfill(3)
        pct_text = clean_text(tds[8].get_text(" ", strip=True))
        wiki = wiki_tag_from_anchor(tds[1].select_one("a[href^='/wiki/']"), "de")
        url = (
            f"https://de.wikipedia.org/wiki/{wiki.split(':', 1)[1].replace(' ', '_')}"
            if wiki
            else ref_url
        )
        pos = f"{wk_name} ({listenplatz})" if listenplatz else wk_name
        rec = {"role": "Bundestag · Berlin", "name": name, "party": party, "position": pos, "url": url}
        if wiki:
            rec["wiki"] = wiki
        city_mps.append(rec)

        m_pct = re.search(r"(\d+[.,]\d+)\s*%", pct_text)
        if m_pct and wk_nr in BERLIN_WK_BEZIRKE:
            pct = float(m_pct.group(1).replace(",", "."))
            by_wk[wk_nr].append((pct, wk_name, rec))

    replace_roles(data["berlin"]["city"], city_mps, ("Bundestag",))

    # Map the 12 directly elected Wahlkreis winners (highest first-vote % per Berlin Wahlkreis) to their Bezirke
    bezirk_mps = defaultdict(list)
    for wk_nr, candidates in sorted(by_wk.items()):
        _, wk_name, winner = max(candidates, key=lambda x: x[0])
        for bezirk in BERLIN_WK_BEZIRKE[wk_nr]:
            item = dict(winner)
            item["role"] = f"Bundestag · {wk_name}"
            bezirk_mps[bezirk].append(item)

    for bezirk, members in data["berlin"]["groups"].items():
        replace_roles(members, bezirk_mps.get(bezirk, []), ("Bundestag",))

    print(f"Berlin Bundestag: {len(city_mps)} citywide, {len(by_wk)} direct Wahlkreis winners mapped")


def add_paris_senate(data):
    senators = fetch_json("https://www.senat.fr/api-senat/senateurs.json", cache_name="senat_fr.json")
    p1808 = fetch_json(
        "https://query.wikidata.org/sparql",
        params={
            "query": (
                "SELECT ?id ?en ?fr WHERE { ?item wdt:P1808 ?id . "
                "OPTIONAL { ?en schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> . } "
                "OPTIONAL { ?fr schema:about ?item ; schema:isPartOf <https://fr.wikipedia.org/> . } }"
            ),
            "format": "json",
        },
        cache_name="wd_fr_senat_p1808.json",
        timeout=45,
    )["results"]["bindings"]
    wiki_map = {}
    for b in p1808:
        sid = b["id"]["value"]
        tag = wiki_tag_from_uri(b.get("en", {}).get("value"), "en") or wiki_tag_from_uri(
            b.get("fr", {}).get("value"), "fr"
        )
        if tag:
            wiki_map[sid] = tag

    by_dept = defaultdict(list)
    for s in senators:
        circ = s.get("circonscription") or {}
        code = str(circ.get("code") or "")
        if code not in ("75", "92", "93", "94"):
            continue
        dept = circ.get("libelle") or code
        rel_url = s.get("url") or ""
        p1808_key = rel_url.lstrip("/").removesuffix(".html")
        grp = s.get("groupe") or {}
        party = grp.get("libelleCourt") or grp.get("libelle")
        rec = {
            "role": f"Sénat · {dept}",
            "name": f"{s['prenom']} {s['nom']}".strip(),
            "party": f"Group · {party}" if party else None,
            "url": f"https://www.senat.fr{rel_url}" if rel_url.startswith("/") else "https://www.senat.fr/senateurs/",
        }
        if p1808_key in wiki_map:
            rec["wiki"] = wiki_map[p1808_key]
        by_dept[code].append(rec)

    feats = json.loads((SITE / "paris/atlas.json").read_text(encoding="utf-8"))["units"]["features"]
    group_dept = {f["properties"]["group"]: f["properties"]["id"][:2] for f in feats}
    attached = 0
    for grp, members in data["paris"]["groups"].items():
        dept = group_dept.get(grp)
        recs = [dict(r) for r in by_dept.get(dept, [])]
        replace_roles(members, recs, ("Sénat",))
        attached += len(recs)
    print(f"Paris Sénat: {sum(len(v) for v in by_dept.values())} senators across depts 75/92/93/94 ({attached} group entries)")


def build():
    path = ROOT / "data/leadership.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    add_spain_congress(data)
    add_madrid_asamblea(data)
    add_milan_council(data)
    add_berlin_bundestag(data)
    add_paris_senate(data)
    add_toronto_ontario(data)
    add_australian_state_assembly(
        data,
        "sydney",
        "Members_of_the_New_South_Wales_Legislative_Assembly,_2023–2027",
        "NSW Legislative Assembly",
        "https://www.parliament.nsw.gov.au/members/pages/all-members.aspx",
        "enwiki_nsw_la_2023.json",
        {"name": 1, "party": 3, "electorate": 4, "term": 5},
    )
    add_australian_state_assembly(
        data,
        "melbourne",
        "Members_of_the_Victorian_Legislative_Assembly,_2026–2030",
        "Victorian Legislative Assembly",
        "https://www.parliament.vic.gov.au/members/",
        "enwiki_vic_la_2026.json",
        {"name": 1, "party": 3, "electorate": 4, "term": 5},
    )
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build()
