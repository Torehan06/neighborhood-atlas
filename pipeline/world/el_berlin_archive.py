"""Germany (Berlin): state-level historical election and referendum archive (1990-2014)
from Berlin Returning Officer / Wikipedia official summary tables.

Complements the 2016-2026 Wahlbezirk-level results in site/berlin/elections.json.
Writes site/berlin/city_elections.json.
"""
import json
import re
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/world/de_votes"
SITE = ROOT / "site"
UA = {"User-Agent": "neighborhood-atlas/1.0 (https://github.com/Torehan06/neighborhood-atlas)"}

AGH_YEARS = [1990, 1995, 1999, 2001, 2006, 2011]
REFERENDUMS = [
    (2008, "2008 Tempelhof Airport referendum", "Volksentscheid_„Tempelhof_bleibt_Verkehrsflughafen!“_in_Berlin_2008"),
    (2009, "2009 Pro Reli referendum", "Volksentscheid_„Pro_Reli“_in_Berlin_2009"),
    (2011, "2011 Berlin Waterworks referendum", "Volksentscheid_über_die_Offenlegung_der_Teilprivatisierungsverträge_bei_den_Berliner_Wasserbetrieben_2011"),
    (2013, "2013 Berlin Energy Grid referendum", "Volksentscheid_über_die_Rekommunalisierung_der_Berliner_Energieversorgung_2013"),
    (2014, "2014 Tempelhofer Feld referendum", "Volksentscheid_über_den_Erhalt_des_Tempelhofer_Feldes_in_Berlin_2014"),
]
SKIP_ROWS = (
    "abgegebene", "gültig", "ungültig", "ausgefallen", "wählende", "wähler",
    "wahlberechtigte", "insgesamt", "gesamt", "summe", "quelle", "nichtwähler",
)


def fetch_wiki(page):
    RAW.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", page)
    cache = RAW / f"dewiki_{safe}.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    r = requests.get(
        "https://de.wikipedia.org/w/api.php",
        params={"action": "parse", "page": page, "redirects": 1, "prop": "text", "format": "json"},
        headers=UA,
        timeout=20,
    )
    r.raise_for_status()
    data = r.json()
    cache.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def clean(s):
    s = re.sub(r"\[[^\]]*\]", "", s.replace("\xad", "").replace("\xa0", " "))
    return re.sub(r"\s+", " ", s).strip()


def de_int(s):
    s = clean(s).replace(".", "")
    if not s or not re.fullmatch(r"\d+", s):
        return None
    return int(s)


def parse_agh(year):
    page = f"Wahl_zum_Abgeordnetenhaus_von_Berlin_{year}"
    parsed = fetch_wiki(page)
    soup = BeautifulSoup(parsed["parse"]["text"]["*"].replace("\xad", ""), "html.parser")
    table = next(
        tb for tb in soup.select("table.wikitable")
        if "Zweitstimmen" in tb.get_text() and "CDU" in tb.get_text()
    )
    votes = {}
    valid = cast = None
    for tr in table.select("tr")[2:]:
        cells = [clean(c.get_text(" ", strip=True)) for c in tr.select("th,td")]
        if len(cells) < 6:
            continue
        label = cells[1] if cells[0] == "" else cells[0]
        if not label:
            continue
        low = label.lower()
        val = de_int(cells[5] if cells[0] == "" else cells[4])
        if val is None:
            continue
        if low.startswith("gültige"):
            valid = val
        elif low.startswith(("wählende", "wähler")):
            cast = val
        elif any(low.startswith(k) for k in SKIP_ROWS):
            continue
        elif val > 0:
            votes[label] = votes.get(label, 0) + val
    assert votes, (year, page)
    listed = sum(votes.values())
    event = {
        "year": year,
        "label": f"{year} Abgeordnetenhaus (Zweitstimmen)",
        "url": f"https://de.wikipedia.org/wiki/{page}",
        "votes": votes,
        "listed": listed,
    }
    if valid and valid == listed:
        event["valid"] = valid
        if cast and cast >= valid:
            event["cast"] = cast
    return event


def parse_referendum(year, label, page):
    parsed = fetch_wiki(page)
    soup = BeautifulSoup(parsed["parse"]["text"]["*"].replace("\xad", ""), "html.parser")
    table = next(tb for tb in soup.select("table.wikitable") if "Ja" in tb.get_text() and "Nein" in tb.get_text())
    last = [clean(c.get_text(" ", strip=True)) for c in table.select("tr")[-1].select("th,td")]
    assert "Berlin" in last[0], (year, last)
    yes = de_int(last[8])
    no = de_int(last[11])
    assert yes and no, (year, last)
    votes = {"Yes": yes, "No": no}
    listed = yes + no
    valid = de_int(last[4])
    cast = de_int(last[2])
    event = {
        "year": year,
        "label": label,
        "url": f"https://de.wikipedia.org/wiki/{page}",
        "votes": votes,
        "listed": listed,
    }
    if valid == listed:
        event["valid"] = valid
        if cast and cast >= valid:
            event["cast"] = cast
    return event


def build():
    events = [parse_agh(yr) for yr in AGH_YEARS] + [
        parse_referendum(yr, lbl, pg) for yr, lbl, pg in REFERENDUMS
    ]
    events.sort(key=lambda e: (e["year"], e["label"]))
    (SITE / "berlin/city_elections.json").write_text(
        json.dumps(events, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    print(f"Berlin historical archive: {len(events)} elections ({events[0]['year']}-{events[-1]['year']})")


if __name__ == "__main__":
    build()
