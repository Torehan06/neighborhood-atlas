"""Harvest verified X / Twitter handles for officials from authoritative sources.

Sources (cached under data/raw/directory/profile_cache/):
1. unitedstates/congress-legislators (current legislators + paired official office handles)
2. Local authoritative CSV rosters in data/raw/directory/ (fr.csv, ny.csv, pa.csv, il.csv)
3. Tweede Kamer OData API (PersoonContactinformatie Twitter handles)
4. Wikidata wbgetentities (active P2002 claims)
5. Wikipedia extlinks API (direct profile URLs only, deduplicated across people)
"""
import argparse
import csv
import hashlib
import json
import re
import time
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/directory"
CACHE = RAW / "profile_cache"
SITE = ROOT / "site"
UA = {"User-Agent": "NeighborhoodAtlas/1.0 (https://github.com/Torehan06/neighborhood-atlas)"}
RESERVED = {"search", "home", "intent", "share", "explore", "hashtag", "i", "twitter", "x", "status", "tos", "privacy"}
PROFILE_URL_RE = re.compile(
    r"^https?://(?:(?:www|mobile)\.)?(?:twitter|x)\.com/([A-Za-z0-9_]{1,15})/?(?:\?[^#]*)?$",
    re.I,
)

# Verified multi-claim Wikidata items and non-ASCII Wikipedia extlink matches
VERIFIED_ACCOUNTS = {
    "ca:David González Chanca": ["DGChanca", "Q105815924"],
    "en:Arnaud Le Gall": ["Arnaud_LeGall", "Q112654178"],
    "en:Becca Rausch": ["BeccaRauschMA", "Q68336816"],
    "en:Dave McCormick": ["DaveMcCormickPA", "Q5234544"],
    "en:John Fetterman": ["JohnFetterman", "Q3181500"],
    "en:Liz Miranda": ["RepLizMiranda", "Q60501747"],
    "en:William Driscoll": ["BillDriscollJr", "Q65029560"],
    "ja:岸本聡子": ["satokokishimoto", "Q113566032"],
    "ja:大久保朋果": ["okubo_tomoka", "wiki-extlink"],
    "ja:山本泰人": ["yamamoto_taito", "wiki-extlink"],
    "ja:樋口高顕": ["higuchi_takaaki", "wiki-extlink"],
    "ja:青木克徳": ["katsunoriaoki09", "wiki-extlink"],
}
VERIFIED_OFFICES = {
    "en:Dave McCormick": "SenMcCormickPA",
    "en:John Fetterman": "SenFettermanPA",
    "ja:岸本聡子": "satokokishi2022",
}


OFFICE_HANDLE_RE = re.compile(r"^(rep|sen|speaker|congress|senator)", re.I)


def dedupe_handles(profiles):
    """Never list one X handle as both a person's account and their office account.

    A Rep.../Sen.../Speaker... handle is the office's account, so it stays in `offices` and leaves
    `accounts`. Any other duplicated handle is personal: it stays in `accounts` and leaves `offices`.
    The same rule applies to the per-city `local` / `localOffices` maps. Returns the number removed.
    """
    removed = 0
    pairs = [(profiles["accounts"], profiles["offices"], True)]
    for slug, offices in profiles.get("localOffices", {}).items():
        pairs.append((profiles.get("local", {}).get(slug, {}), offices, False))
    for people, offices, nested in pairs:
        for key in list(offices):
            rec = people.get(key)
            handle = rec[0] if nested and rec else rec
            if not handle or handle.lower() != offices[key].lower():
                continue
            if OFFICE_HANDLE_RE.match(handle):
                del people[key]
            else:
                del offices[key]
            removed += 1
    return removed


def norm(text):
    """ASCII-fold and keep lowercase alphanumeric characters for name matching."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", text.lower())


def surname_tokens(name):
    """Extract normalized surname/name tokens (length >= 3) for handle sanity checks."""
    cleaned = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    tokens = [re.sub(r"[^a-z0-9]", "", t.lower()) for t in re.split(r"[\s,.-]+", cleaned)]
    return [t for t in tokens if len(t) >= 3]


def clean_handle(value):
    """Extract a valid X handle from a raw handle or profile URL."""
    if not value:
        return None
    s = value.strip()
    m = PROFILE_URL_RE.fullmatch(s)
    if m:
        h = m.group(1)
    elif re.fullmatch(r"@?[A-Za-z0-9_]{1,15}", s):
        h = s.lstrip("@")
    else:
        return None
    if h.lower() in RESERVED:
        return None
    return h


def fetch_json_cached(url, cache_name, params=None, timeout=45):
    """Fetch JSON with disk cache and polite retry backoff."""
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / cache_name
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    for attempt in range(5):
        r = requests.get(url, params=params, headers=UA, timeout=timeout)
        if r.status_code in (429, 502, 503, 504):
            time.sleep(2 ** attempt)
            continue
        r.raise_for_status()
        data = r.json()
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return data
    r.raise_for_status()


def fetch_bytes_cached(url, cache_name, timeout=45):
    """Fetch raw bytes with disk cache."""
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / cache_name
    if path.exists():
        return path.read_bytes()
    r = requests.get(url, headers=UA, timeout=timeout)
    r.raise_for_status()
    path.write_bytes(r.content)
    return r.content


def collect_records(profiles):
    """Return unique (slug, scope, role, name, wiki_tag, url) entries across all cities."""
    officials = json.loads((SITE / "officials.json").read_text(encoding="utf-8"))
    records = []
    seen = set()
    for slug, data in sorted(officials.items()):
        seats = json.loads((SITE / slug / "seats.json").read_text(encoding="utf-8")) if data.get("seats") else {}
        pool = []
        for p in data.get("city", []):
            pool.append(("city", p))
        for ppl in data.get("groups", {}).values():
            for p in ppl:
                pool.append(("group", p))
        for ppl in data.get("units", {}).values():
            for p in ppl:
                pool.append(("unit", p))
        for p in seats.get("city", []):
            pool.append(("seat_city", p))
        for p in seats.get("seats", {}).values():
            pool.append(("seat", p))
        for _, p in list(pool):
            if p.get("kayyum"):
                old = p["kayyum"]
                pool.append(("kayyum", {"name": old["elected_mayor"], "wiki": old.get("elected_wiki"), "role": "Suspended mayor"}))
        for scope, p in pool:
            name = (p.get("name") or "").strip()
            if not name:
                continue
            tag = p.get("wiki") or profiles.get("articles", {}).get(slug, {}).get(name)
            tag = profiles.get("redirects", {}).get(tag, tag)
            key = (slug, name, tag or "")
            if key in seen:
                continue
            seen.add(key)
            records.append((slug, scope, p.get("role", ""), name, tag, p.get("url") or ""))
    return records


def harvest_congress(records, profiles):
    """Match US Senators and Representatives against unitedstates/congress-legislators."""
    leg_bytes = fetch_bytes_cached(
        "https://unitedstates.github.io/congress-legislators/legislators-current.json",
        "legislators-current.json",
    )
    soc_bytes = fetch_bytes_cached(
        "https://unitedstates.github.io/congress-legislators/legislators-social-media.json",
        "legislators-social-media.json",
    )
    legislators = json.loads(leg_bytes)
    social = {s["id"]["bioguide"]: s.get("social", {}) for s in json.loads(soc_bytes) if s.get("id", {}).get("bioguide")}
    by_wiki = {}
    by_name = {}
    for leg in legislators:
        bio = leg.get("id", {}).get("bioguide")
        tw = clean_handle(social.get(bio, {}).get("twitter"))
        if not tw:
            continue
        entry = (tw, bio)
        wiki_title = leg.get("id", {}).get("wikipedia")
        if wiki_title:
            by_wiki["en:" + wiki_title] = entry
        full = leg.get("name", {}).get("official_full") or f"{leg['name'].get('first','')} {leg['name'].get('last','')}"
        by_name[norm(full)] = entry
        fl = f"{leg['name'].get('first','')} {leg['name'].get('last','')}"
        by_name.setdefault(norm(fl), entry)

    acc_found = {}
    office_found = {}
    us_cities = {"boston", "chicago", "losangeles", "newyork", "philadelphia", "sanfrancisco", "washington"}
    for slug, _, _, name, tag, _ in records:
        if slug not in us_cities or not tag:
            continue
        m = by_wiki.get(tag) or by_name.get(norm(name))
        if not m:
            continue
        tw, bio = m
        existing = profiles["accounts"].get(tag, [None])[0]
        if not existing:
            acc_found[tag] = [tw, bio]
        elif tw.lower() != existing.lower() and not profiles.get("offices", {}).get(tag):
            # Pair official Rep.../Sen... handle when accounts holds a personal handle
            if tw.lower().startswith(("rep", "sen")) and not existing.lower().startswith(("rep", "sen")):
                office_found[tag] = tw
    return acc_found, office_found


def harvest_local_csvs(records, profiles):
    """Extract missing handles from already-downloaded local CSV rosters (fr.csv, ny.csv, pa.csv, il.csv)."""
    fr_by_id = {}
    fr_path = RAW / "fr.csv"
    if fr_path.exists():
        for row in csv.DictReader(fr_path.open(encoding="utf-8")):
            h = clean_handle(row.get("twitter", ""))
            if h and row.get("id"):
                fr_by_id[row["id"].strip()] = h

    state_maps = {}
    for slug, fn in [("newyork", "ny.csv"), ("philadelphia", "pa.csv"), ("chicago", "il.csv")]:
        p = RAW / fn
        if not p.exists():
            continue
        m = {}
        for row in csv.DictReader(p.open(encoding="utf-8")):
            h = clean_handle(row.get("twitter", ""))
            if not h:
                for u in (row.get("links") or "").split(";"):
                    h = clean_handle(u)
                    if h:
                        break
            if h and row.get("name"):
                m[norm(row["name"])] = h
        state_maps[slug] = m

    acc_updates = {}
    local_updates = defaultdict(dict)
    for slug, _, _, name, tag, url in records:
        if tag and profiles["accounts"].get(tag):
            continue
        if profiles.get("local", {}).get(slug, {}).get(name):
            continue
        if slug == "paris" and "/deputes/PA" in url:
            pid = "PA" + url.split("/deputes/PA", 1)[1].split("/", 1)[0]
            h = fr_by_id.get(pid)
            if h and tag:
                acc_updates[tag] = [h, pid]
        elif slug in state_maps:
            h = state_maps[slug].get(norm(name))
            if h:
                if tag:
                    acc_updates[tag] = [h, "openstates"]
                else:
                    local_updates[slug][name] = h
    return acc_updates, dict(local_updates)


def harvest_tweedekamer(records, profiles):
    """Fetch official Twitter handles from Tweede Kamer OData API."""
    CACHE.mkdir(parents=True, exist_ok=True)
    cache_path = CACHE / "tweedekamer_twitter.json"
    if cache_path.exists():
        rows = json.loads(cache_path.read_text(encoding="utf-8"))
    else:
        url = "https://gegevensmagazijn.tweedekamer.nl/OData/v4/2.0/PersoonContactinformatie"
        params = {"$filter": "Soort eq 'Twitter' and Verwijderd eq false", "$expand": "Persoon", "$top": "250"}
        rows = []
        while url:
            r = requests.get(url, params=params, headers=UA, timeout=25)
            r.raise_for_status()
            d = r.json()
            rows.extend(d.get("value", []))
            url = d.get("@odata.nextLink")
            params = None
        cache_path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")

    by_name = defaultdict(set)
    for row in rows:
        h = clean_handle(row.get("Waarde", ""))
        p = row.get("Persoon") or {}
        full = " ".join(x for x in (p.get("Roepnaam") or "", p.get("Tussenvoegsel") or "", p.get("Achternaam") or "") if x)
        if h and full:
            by_name[norm(full)].add(h)

    updates = {}
    fixes = {}
    for slug, _, role, name, tag, _ in records:
        if slug != "amsterdam" or not role.startswith("Tweede Kamer") or not tag:
            continue
        vals = by_name.get(norm(name), set())
        if len(vals) != 1:
            continue
        h = next(iter(vals))
        existing = profiles["accounts"].get(tag)
        if not existing:
            updates[tag] = [h, "tweedekamer-api"]
        elif existing[0].strip().lower() != h.lower():
            fixes[tag] = [h, existing[1]]
    return updates, fixes


def query_wikidata_claims(tags, websites=None):
    """Batch-query Wikidata P2002 statements for wiki tags."""
    by_site = defaultdict(list)
    for tag in sorted(set(tags)):
        lang, title = tag.split(":", 1)
        by_site[f"{lang}wiki"].append((tag, title))

    results = {}
    for site_key, items in sorted(by_site.items()):
        for i in range(0, len(items), 50):
            batch = items[i:i + 50]
            titles = [t for _, t in batch]
            digest = hashlib.sha256((site_key + "|" + "|".join(titles)).encode()).hexdigest()[:16]
            data = fetch_json_cached(
                "https://www.wikidata.org/w/api.php",
                f"wd_{site_key}_{digest}.json",
                params={
                    "action": "wbgetentities",
                    "sites": site_key,
                    "titles": "|".join(titles),
                    "props": "claims|sitelinks",
                    "format": "json",
                },
            )
            title_to_tag = {t.replace("_", " "): tag for tag, t in batch}
            for qid, ent in data.get("entities", {}).items():
                if qid.startswith("-"):
                    continue
                stitle = ent.get("sitelinks", {}).get(site_key, {}).get("title")
                tag = title_to_tag.get(stitle)
                if not tag:
                    continue
                if websites is not None:
                    claims_by_property = ent.get("claims", {})
                    if any(c["mainsnak"].get("datavalue", {}).get("value", {}).get("id") == "Q5"
                           for c in claims_by_property.get("P31", [])):
                        for claim in claims_by_property.get("P856", []):
                            if claim.get("rank") == "deprecated" or "P582" in claim.get("qualifiers", {}):
                                continue
                            url = claim["mainsnak"].get("datavalue", {}).get("value")
                            if url:
                                websites[tag].add(url)
                claims = []
                for cl in ent.get("claims", {}).get("P2002", []):
                    rank = cl.get("rank", "normal")
                    if rank == "deprecated":
                        continue
                    quals = cl.get("qualifiers", {})
                    if "P582" in quals:
                        continue
                    val = cl.get("mainsnak", {}).get("datavalue", {}).get("value")
                    h = clean_handle(val)
                    if h:
                        claims.append((h, rank))
                if claims:
                    results[tag] = (qid, claims)
            time.sleep(0.05)
    return results


def query_wikipedia_extlinks(tags):
    """Batch-query Wikipedia extlinks API for direct X/Twitter profile URLs."""
    by_lang = defaultdict(list)
    for tag in sorted(set(tags)):
        lang, title = tag.split(":", 1)
        by_lang[lang].append((tag, title))

    raw_links = {}
    for lang, items in sorted(by_lang.items()):
        for i in range(0, len(items), 50):
            batch = items[i:i + 50]
            titles = [t for _, t in batch]
            digest = hashlib.sha256((lang + "|" + "|".join(titles)).encode()).hexdigest()[:16]
            data = fetch_json_cached(
                f"https://{lang}.wikipedia.org/w/api.php",
                f"wp_ext_{lang}_{digest}.json",
                params={
                    "action": "query",
                    "titles": "|".join(titles),
                    "prop": "extlinks",
                    "ellimit": "max",
                    "redirects": "1",
                    "format": "json",
                },
            )
            title_to_tag = {t.replace("_", " "): tag for tag, t in batch}
            redir_map = {r["from"]: r["to"] for r in data.get("query", {}).get("redirects", [])}
            norm_map = {n["from"]: n["to"] for n in data.get("query", {}).get("normalized", [])}
            for page in data.get("query", {}).get("pages", {}).values():
                ptitle = page.get("title", "")
                matched_tags = []
                for orig_t, orig_tag in title_to_tag.items():
                    t1 = norm_map.get(orig_t, orig_t)
                    t2 = redir_map.get(t1, t1)
                    if t2 == ptitle:
                        matched_tags.append(orig_tag)
                handles = []
                for ext in page.get("extlinks", []):
                    url = ext.get("url") or ext.get("*") or ""
                    h = clean_handle(url)
                    if h:
                        handles.append(h)
                if handles:
                    dedup = list(dict.fromkeys(handles))
                    for tag in matched_tags:
                        raw_links[tag] = dedup
            time.sleep(0.05)
    return raw_links


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Write verified handles into site/profiles.json")
    args = parser.parse_args()

    profiles = json.loads((SITE / "profiles.json").read_text(encoding="utf-8"))
    records = collect_records(profiles)
    tag_to_info = {tag: (slug, role, name, url) for slug, _, role, name, tag, url in records if tag}

    congress_hits, congress_offices = harvest_congress(records, profiles)
    csv_acc_hits, csv_local_hits = harvest_local_csvs(records, profiles)
    tk_hits, tk_fixes = harvest_tweedekamer(records, profiles)

    still_missing_tags = [
        tag for tag in sorted(tag_to_info)
        if not profiles["accounts"].get(tag)
        and tag not in congress_hits
        and tag not in csv_acc_hits
        and tag not in tk_hits
        and tag not in VERIFIED_ACCOUNTS
    ]
    wd_claims = query_wikidata_claims(still_missing_tags)

    wd_single = {}
    for tag, (qid, claims) in wd_claims.items():
        by_low = {}
        for h, rank in claims:
            if h.lower() not in by_low or rank == "preferred":
                by_low[h.lower()] = (h, rank)
        uniq = list(by_low.values())
        if len(uniq) == 1:
            wd_single[tag] = [uniq[0][0], qid]
        else:
            pref = [h for h, rank in uniq if rank == "preferred"]
            if len(pref) == 1:
                wd_single[tag] = [pref[0], qid]

    wp_missing = [t for t in still_missing_tags if t not in wd_single]
    wp_ext = query_wikipedia_extlinks(wp_missing)
    ext_handle_counts = Counter(h.lower() for hs in wp_ext.values() for h in hs)
    wp_auto = {}
    for tag, hs in sorted(wp_ext.items()):
        uniq_hs = [h for h in hs if ext_handle_counts[h.lower()] == 1]
        if len(uniq_hs) == 1:
            h = uniq_hs[0]
            _, _, name, _ = tag_to_info[tag]
            if any(tok in h.lower() for tok in surname_tokens(name)):
                wp_auto[tag] = [h, "wiki-extlink"]

    print(f"congress-legislators new:  {len(congress_hits)}, offices: {len(congress_offices)}")
    print(f"local CSV acc hits:        {len(csv_acc_hits)}")
    print(f"Tweede Kamer new / fixes:  {len(tk_hits)} / {len(tk_fixes)}")
    print(f"Wikidata single active:    {len(wd_single)}")
    print(f"Wikipedia extlinks auto:   {len(wp_auto)}")
    print(f"Verified multi/non-ASCII:  {len(VERIFIED_ACCOUNTS)} accounts, {len(VERIFIED_OFFICES)} offices")

    if args.apply:
        # Clean whitespace on any existing handles
        for rec in profiles["accounts"].values():
            rec[0] = rec[0].strip()

        existing_handles = {v[0].lower(): k for k, v in profiles["accounts"].items()}
        added_acc = added_off = fixed = 0

        for tag, val in tk_fixes.items():
            profiles["accounts"][tag] = val
            existing_handles[val[0].lower()] = tag
            fixed += 1

        for src in (congress_hits, csv_acc_hits, tk_hits, wd_single, wp_auto, VERIFIED_ACCOUNTS):
            for tag, val in src.items():
                if tag in profiles["accounts"]:
                    continue
                h = val[0].strip()
                if h.lower() in existing_handles:
                    continue
                profiles["accounts"][tag] = [h, val[1]]
                existing_handles[h.lower()] = tag
                added_acc += 1

        for tag, h in {**congress_offices, **VERIFIED_OFFICES}.items():
            if tag not in profiles["offices"]:
                profiles["offices"][tag] = h
                added_off += 1

        for slug, m in csv_local_hits.items():
            loc = profiles.setdefault("local", {}).setdefault(slug, {})
            for name, h in m.items():
                if name not in loc:
                    loc[name] = h
                    added_acc += 1

        deduped = dedupe_handles(profiles)
        print(f"Removed {deduped} handles listed as both account and office")
        (SITE / "profiles.json").write_text(
            json.dumps(profiles, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        print(f"Applied: +{added_acc} accounts, +{added_off} offices, {fixed} handle fixes")


if __name__ == "__main__":
    main()
