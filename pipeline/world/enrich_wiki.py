"""Enrich Wikipedia links for officials (seats.json, data/leadership.json) and places (site/*/places.json)
using authoritative Wikidata external IDs, official OpenStates CSVs, and OSM Wikidata QIDs.

Caches Wikidata API/SPARQL responses under data/raw/directory/ (gitignored).
Never overwrites an existing non-null Wikipedia tag.
"""
import argparse
import csv
import json
import re
import time
import unicodedata
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/directory"
SITE = ROOT / "site"
UA = {"User-Agent": "neighborhood-atlas/1.0 (https://github.com/Torehan06/neighborhood-atlas)"}

LOCAL_WIKI = {
    "ankara": ["tr"], "istanbul": ["tr"], "izmir": ["tr"], "bursa": ["tr"], "adana": ["tr"],
    "paris": ["fr"], "berlin": ["de"], "amsterdam": ["nl"], "stockholm": ["sv"],
    "madrid": ["es", "ca"], "barcelona": ["ca", "es"], "milan": ["it"],
    "tokyo": ["ja"], "osaka": ["ja"], "mexicocity": ["es"],
    "almaty": ["ru", "kk"], "astana": ["ru", "kk"], "shymkent": ["ru", "kk"],
}
NON_WIKIPEDIA = {
    "commonswiki", "specieswiki", "metawiki", "mediawikiwiki", "wikidatawiki",
    "foundationwiki", "incubatorwiki", "outreachwiki", "wikimaniawiki",
}
US_STATES = {
    "losangeles": "ca", "sanfrancisco": "ca", "boston": "ma",
    "chicago": "il", "newyork": "ny", "philadelphia": "pa",
}


def norm(s):
    s = re.sub(r"^(Dr\.|Prof\.|Mr\.|Ms\.|Mrs\.|Ir\.|Drs\.)\s+", "", s.strip())
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", s.lower())


def get_json(url, params=None, cache_name=None, timeout=45):
    RAW.mkdir(parents=True, exist_ok=True)
    cache_path = RAW / cache_name if cache_name else None
    if cache_path and cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8"))
    for attempt in range(5):
        r = requests.get(url, params=params, headers=UA, timeout=timeout)
        if r.status_code in (429, 502, 503, 504):
            time.sleep(2 ** attempt)
            continue
        r.raise_for_status()
        data = r.json()
        if cache_path:
            cache_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return data
    r.raise_for_status()


def sparql(query, cache_name):
    return get_json(
        "https://query.wikidata.org/sparql",
        params={"query": query, "format": "json"},
        cache_name=cache_name,
        timeout=60,
    )["results"]["bindings"]


def wiki_tag_from_url(url):
    if not url or "/wiki/" not in url:
        return None
    host = url.split("//", 1)[1].split("/", 1)[0]
    lang = host.split(".", 1)[0]
    title = unquote(url.split("/wiki/", 1)[1]).replace("_", " ").strip()
    if not lang or not title:
        return None
    return f"{lang}:{title}"


def pick_sparql_tag(binding, langs):
    for lang in langs:
        if lang in binding:
            tag = wiki_tag_from_url(binding[lang]["value"])
            if tag:
                return tag
    return None


def query_ext_id(prop, langs, cache_name):
    opts = " ".join(
        f"OPTIONAL {{ ?{l} schema:about ?item ; schema:isPartOf <https://{l}.wikipedia.org/> . }}"
        for l in langs
    )
    q = f"""SELECT ?id {' '.join('?'+l for l in langs)} WHERE {{
      ?item wdt:{prop} ?id .
      {opts}
    }}"""
    rows = sparql(q, cache_name)
    out = defaultdict(set)
    for b in rows:
        tag = pick_sparql_tag(b, langs)
        if tag:
            out[b["id"]["value"]].add(tag)
    return {k: next(iter(v)) for k, v in out.items() if len(v) == 1}


def query_p39_names(qid, langs, label_langs, cache_name):
    opts = " ".join(
        f"OPTIONAL {{ ?{l} schema:about ?item ; schema:isPartOf <https://{l}.wikipedia.org/> . }}"
        for l in langs
    )
    lang_filter = " || ".join(f'LANG(?label)="{l}"' for l in label_langs)
    q = f"""SELECT ?item ?label {' '.join('?'+l for l in langs)} WHERE {{
      ?item wdt:P39 wd:{qid} ; rdfs:label ?label .
      FILTER({lang_filter})
      {opts}
    }}"""
    rows = sparql(q, cache_name)
    out = defaultdict(set)
    for b in rows:
        tag = pick_sparql_tag(b, langs)
        if tag:
            out[norm(b["label"]["value"])].add(tag)
    return {k: next(iter(v)) for k, v in out.items() if len(v) == 1}


def fetch_eerstekamer_map():
    cache_path = RAW / "nlwiki_ek_2023_2027.json"
    data = get_json(
        "https://nl.wikipedia.org/w/api.php",
        params={"action": "parse", "page": "Lijst_van_Eerste_Kamerleden_2023-2027", "prop": "text", "format": "json"},
        cache_name=cache_path.name,
    )
    soup = BeautifulSoup(data["parse"]["text"]["*"], "html.parser")
    by_surname_party = defaultdict(set)
    nl_titles = set()
    for tr in soup.select("table.wikitable tr"):
        tds = tr.select("td")
        if len(tds) < 5:
            continue
        # Active members have no end date (or empty/note-only cell in col 4 / date col)
        a = tds[0].select_one('a[href^="/wiki/"]')
        if not a:
            continue
        title = unquote(a["href"].split("/wiki/", 1)[1]).replace("_", " ").strip()
        row_text = tds[0].get_text(" ", strip=True)
        party = tds[2].get_text(" ", strip=True)
        end_text = tds[4].get_text(" ", strip=True)
        # Skip departed members if end_text contains a 4-digit year (e.g. 2024, 2025, 2026)
        if re.search(r"\b20\d{2}\b", end_text):
            continue
        surname = row_text.split(",", 1)[0].strip()
        key = (norm(surname), norm(party))
        by_surname_party[key].add(title)
        nl_titles.add(title)

    # Resolve enwiki via nl.wikipedia langlinks in batches of 50
    en_map = {}
    titles_list = sorted(nl_titles)
    ll_cache = RAW / "nlwiki_ek_langlinks.json"
    if ll_cache.exists():
        en_map = json.loads(ll_cache.read_text(encoding="utf-8"))
    else:
        for i in range(0, len(titles_list), 50):
            batch = titles_list[i:i + 50]
            res = get_json(
                "https://nl.wikipedia.org/w/api.php",
                params={"action": "query", "titles": "|".join(batch), "prop": "langlinks", "lllang": "en", "lllimit": "max", "format": "json"},
            )
            for page in res.get("query", {}).get("pages", {}).values():
                t = page.get("title")
                lls = page.get("langlinks", [])
                if t and lls:
                    en_map[t] = "en:" + lls[0]["*"]
        ll_cache.write_text(json.dumps(en_map, ensure_ascii=False), encoding="utf-8")

    resolved = {}
    for key, titles in by_surname_party.items():
        if len(titles) == 1:
            t = next(iter(titles))
            resolved[key] = en_map.get(t, "nl:" + t)
    return resolved


def enrich_officials():
    uk_map = query_ext_id("P10428", ["en"], "wd_uk_p10428.json")
    fr_map = query_ext_id("P4123", ["en", "fr"], "wd_fr_p4123.json")
    se_map = query_ext_id("P1214", ["en", "sv"], "wd_se_p1214.json")
    ca_map = query_p39_names("Q15964890", ["en"], ["en", "fr"], "wd_ca_hoc.json")
    nl_tk = query_p39_names("Q18887908", ["en", "nl"], ["nl", "en"], "wd_nl_tk.json")
    de_ber = query_p39_names("Q18327335", ["en", "de"], ["de", "en"], "wd_de_ber.json")
    es_cat = query_p39_names("Q18714088", ["en", "ca", "es"], ["ca", "es", "en"], "wd_es_cat.json")
    ek_map = fetch_eerstekamer_map()

    # OpenStates CSV maps for US state legislators
    us_maps = {}
    for slug, ab in US_STATES.items():
        m = {}
        csv_path = RAW / f"{ab}.csv"
        if csv_path.exists():
            for row in csv.DictReader(csv_path.open(encoding="utf-8")):
                wiki_url = next((u for u in row.get("sources", "").split(";") if "en.wikipedia.org/wiki/" in u), None)
                if wiki_url:
                    tag = wiki_tag_from_url(wiki_url)
                    if tag:
                        m[row["name"].strip()] = tag
        us_maps[slug] = m

    seat_updates = {}
    for slug in ["london", "paris", "toronto", *US_STATES]:
        path = SITE / slug / "seats.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        added = 0
        for seat_key, rec in data["seats"].items():
            if rec.get("wiki"):
                continue
            tag = None
            url = rec.get("url") or ""
            if slug == "london" and "/member/" in url:
                mid = url.split("/member/", 1)[1].split("/", 1)[0]
                tag = uk_map.get(mid)
            elif slug == "paris" and "/deputes/PA" in url:
                pid = url.split("/deputes/PA", 1)[1].split("/", 1)[0]
                tag = fr_map.get(pid)
            elif slug == "toronto" and "ourcommons.ca" in url:
                tag = ca_map.get(norm(rec["name"]))
            elif slug in US_STATES and seat_key.startswith("State legislature"):
                tag = us_maps[slug].get(rec["name"])
            if tag:
                rec["wiki"] = tag
                added += 1
        if added:
            path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
        seat_updates[slug] = added

    lead_path = ROOT / "data/leadership.json"
    lead = json.loads(lead_path.read_text(encoding="utf-8"))
    lead_updates = defaultdict(int)

    for p in lead["amsterdam"]["city"]:
        if p.get("wiki"):
            continue
        if p["role"].startswith("Tweede Kamer"):
            tag = nl_tk.get(norm(p["name"]))
            if tag:
                p["wiki"] = tag
                lead_updates["amsterdam"] += 1
        elif p["role"].startswith("Eerste Kamer"):
            cleaned = re.sub(r"\b(prof\.|dr\.|mr\.|ir\.|drs\.|ing\.|MA|MSc|LLM|MBA|BSc|BA|Bc\.|PhD)\b", "", p["name"], flags=re.I)
            tokens = cleaned.replace(".", " ").split()
            if tokens:
                # Try surname token after initials or particles (van/de/den/ter/ten)
                party_norm = norm(p.get("party") or "")
                # Handle GroenLinks-PvdA -> GroenLinks-PvdA or PvdA
                party_candidates = [party_norm]
                if party_norm == "groenlinkspvda":
                    party_candidates.append("glpvda")
                if party_norm == "christenunie":
                    party_candidates.append("cu")
                if party_norm == "partijvoordedieren":
                    party_candidates.append("pvdd")
                # Find the main surname token (strip compound second part like Aelst-den Uijl -> Aelst)
                last_part = tokens[-1].split("-")[0]
                # If multi-word surname like "van Aelst-den Uijl", check any capitalized token after initials
                cand_surnames = [norm(t.split("-")[0]) for t in tokens if len(t) > 2] + [norm(last_part)]
                matched = set()
                for sn in cand_surnames:
                    for pt in party_candidates:
                        if (sn, pt) in ek_map:
                            matched.add(ek_map[(sn, pt)])
                if len(matched) == 1:
                    p["wiki"] = next(iter(matched))
                    lead_updates["amsterdam"] += 1

    for p in lead["berlin"]["city"]:
        if not p.get("wiki") and p["role"].startswith("Abgeordnetenhaus"):
            tag = de_ber.get(norm(p["name"]))
            if tag:
                p["wiki"] = tag
                lead_updates["berlin"] += 1

    for p in lead["barcelona"]["city"]:
        if not p.get("wiki") and p["role"].startswith("Parlament de Catalunya"):
            tag = es_cat.get(norm(p["name"]))
            if tag:
                p["wiki"] = tag
                lead_updates["barcelona"] += 1

    for ppl in lead["stockholm"].get("groups", {}).values():
        for p in ppl:
            if not p.get("wiki") and p["role"].startswith("Riksdag") and "/_" in (p.get("url") or ""):
                sid = p["url"].split("/_", 1)[1].rstrip("/")
                tag = se_map.get(sid)
                if tag:
                    p["wiki"] = tag
                    lead_updates["stockholm"] += 1

    # Kazakhstan Akims
    for p in lead["almaty"]["city"]:
        if p.get("role") == "Akim" and not p.get("wiki") and p["name"] == "Дархан Сатыбалды":
            p["wiki"] = "en:Darkhan Satybaldy"
            lead_updates["almaty"] += 1
    for p in lead["shymkent"]["city"]:
        if p.get("role") == "Akim" and not p.get("wiki") and p["name"] == "Габит Сыздыкбеков":
            p["wiki"] = "ru:Габит Сыздыкбеков"
            lead_updates["shymkent"] += 1

    lead_path.write_text(json.dumps(lead, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("Seat wiki added:", seat_updates)
    print("Leadership wiki added:", dict(lead_updates))


def pick_place_sitelink(sitelinks, local_langs):
    if not sitelinks:
        return None
    prefs = ["enwiki"] + [f"{l}wiki" for l in local_langs]
    for site_key in prefs:
        if site_key in sitelinks:
            lang = site_key[:-4]
            return f"{lang}:{sitelinks[site_key]['title']}"
    for site_key in sorted(sitelinks):
        if site_key not in NON_WIKIPEDIA and re.fullmatch(r"[a-z-]+wiki", site_key):
            lang = site_key[:-4]
            return f"{lang}:{sitelinks[site_key]['title']}"
    return None


def enrich_places():
    RAW.mkdir(parents=True, exist_ok=True)
    cache_path = RAW / "wikidata_place_sitelinks.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}

    qids = set()
    place_files = sorted(SITE.glob("*/places.json"))
    for pf in place_files:
        pl = json.loads(pf.read_text(encoding="utf-8"))
        for items in pl.values():
            for row in items:
                bad_wiki = len(row) > 4 and row[4] and not re.fullmatch(r"[a-z-]+:.+", row[4])
                if len(row) > 5 and row[5] and (not row[4] or bad_wiki):
                    qids.add(row[5])

    missing = sorted(q for q in qids if q not in cache)
    print(f"Places QIDs needing sitelinks: {len(qids)} total, {len(missing)} uncached", flush=True)

    for i in range(0, len(missing), 50):
        batch = missing[i:i + 50]
        res = get_json(
            "https://www.wikidata.org/w/api.php",
            params={"action": "wbgetentities", "ids": "|".join(batch), "props": "sitelinks", "format": "json"},
        )
        for qid, ent in res.get("entities", {}).items():
            cache[qid] = {
                k: {"title": v["title"]}
                for k, v in ent.get("sitelinks", {}).items()
                if k not in NON_WIKIPEDIA and re.fullmatch(r"[a-z-]+wiki", k)
            }
        if (i // 50) % 20 == 19:
            cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
            print(f"  fetched {i + len(batch)}/{len(missing)}", flush=True)
        time.sleep(0.05)

    cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")

    total_added = 0
    # Verify and normalize pre-existing OSM tags that lacked a <lang>: prefix
    raw_fixes = {
        ("berlin", "Markthalle_IX"): "de",
        ("newyork", "Columbia University"): "en",
        ("paris", "Méridienne verte"): "fr",
        ("tokyo", "Ramen_Jiro"): "en",
    }
    for pf in place_files:
        slug = pf.parent.name
        pl = json.loads(pf.read_text(encoding="utf-8"))
        local = LOCAL_WIKI.get(slug, [])
        added = 0
        for items in pl.values():
            for row in items:
                bad_wiki = len(row) > 4 and row[4] and not re.fullmatch(r"[a-z-]+:.+", row[4])
                if len(row) > 5 and row[5] and (not row[4] or bad_wiki):
                    tag = pick_place_sitelink(cache.get(row[5], {}), local)
                    if tag:
                        row[4] = tag
                        added += 1
                    elif bad_wiki:
                        row[4] = None
                elif bad_wiki:
                    lang = raw_fixes.get((slug, row[4]))
                    if lang:
                        row[4] = f"{lang}:{row[4].replace('_', ' ')}"
                        added += 1
                    else:
                        row[4] = None
        if added:
            pf.write_text(json.dumps(pl, ensure_ascii=False, sort_keys=True, separators=(",", ":")), encoding="utf-8")
            total_added += added
    print(f"Places wiki tags added: {total_added}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("targets", nargs="*", default=["officials", "places"], choices=["officials", "places"])
    args = parser.parse_args()
    if "officials" in args.targets:
        enrich_officials()
    if "places" in args.targets:
        enrich_places()
