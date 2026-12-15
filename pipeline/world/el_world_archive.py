"""International cities (Milan, Paris, Toronto, Mexico City, Tokyo, Osaka, Sydney, Melbourne):
historical citywide / state-level election archives (1990-2012) closing the pre-unit-layer gap back to 1990-1993.

Writes site/<slug>/city_elections.json.
"""
import hashlib
import json
import re
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/world/world_votes"
SITE = ROOT / "site"
UA = {"User-Agent": "neighborhood-atlas/1.0 (https://github.com/Torehan06/neighborhood-atlas; bot)"}

SKIP_PREFIXES = (
    "total", "totals", "valid", "invalid", "blank", "turnout", "registered",
    "exprimés", "blancs", "abstention", "inscrits", "votants", "source",
    "habitantes", "población", "votos", "no registrados", "nulos",
    "two-party", "formal", "informal", "majority", "swing",
)


def fetch_wiki(lang, page):
    RAW.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", page)
    digest = hashlib.md5(page.encode("utf-8")).hexdigest()[:8]
    cache = RAW / f"{lang}_{safe}_{digest}.json"
    if cache.exists():
        data = json.loads(cache.read_text(encoding="utf-8"))
        if "parse" in data:
            return data
    time.sleep(0.2)
    r = requests.get(
        f"https://{lang}.wikipedia.org/w/api.php",
        params={"action": "parse", "page": page, "redirects": 1, "prop": "text", "format": "json"},
        headers=UA,
        timeout=25,
    )
    r.raise_for_status()
    data = r.json()
    cache.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def clean(s):
    s = re.sub(r"\[[^\]]*\]", "", s.replace("\xa0", " ").replace("\u200b", ""))
    s = re.sub(r"\(\s*(?:incumbent|sortant|sortante)\s*\)", "", s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip()


def parse_int(s):
    s = clean(s).replace(",", "").replace(" ", "").rstrip("票").strip()
    if not s or not re.fullmatch(r"\d+", s):
        return None
    return int(s)


def wiki_url(lang, page):
    return f"https://{lang}.wikipedia.org/wiki/{page}"


def parse_milan():
    events = []
    for yr in (1993, 1997):
        page = f"{yr}_Milan_municipal_election"
        soup = BeautifulSoup(fetch_wiki("en", page)["parse"]["text"]["*"], "html.parser")
        r1, r2 = {}, {}
        for t in soup.select("table.wikitable"):
            rows = [[clean(c.get_text(" ", strip=True)) for c in tr.select("th,td")] for tr in t.select("tr")]
            hdr = " ".join(" ".join(r) for r in rows[:3])
            if "Candidates" in hdr and "1st round" in hdr and "2nd round" in hdr:
                for r in rows[3:]:
                    if len(r) < 7 or r[0] != "":
                        continue
                    cand = r[1].rstrip("*† ").strip()
                    if not cand or any(cand.lower().startswith(k) for k in SKIP_PREFIXES):
                        continue
                    v1 = parse_int(r[2])
                    v2 = parse_int(r[4])
                    if v1:
                        r1[cand] = v1
                    if v2:
                        r2[cand] = v2
                break
        url = wiki_url("en", page)
        if r1:
            events.append({"year": yr, "label": f"{yr} Milan municipal election (First round)", "url": url, "votes": r1, "listed": sum(r1.values())})
        if r2:
            events.append({"year": yr, "label": f"{yr} Milan municipal election (Runoff)", "url": url, "votes": r2, "listed": sum(r2.values())})
    return events


def parse_paris():
    events = []
    # 1992 Maastricht Treaty referendum (Paris department row)
    page_92 = "1992_French_Maastricht_Treaty_referendum"
    soup_92 = BeautifulSoup(fetch_wiki("en", page_92)["parse"]["text"]["*"], "html.parser")
    for t in soup_92.select("table.wikitable"):
        rows = [[clean(c.get_text(" ", strip=True)) for c in tr.select("th,td")] for tr in t.select("tr")]
        if rows and rows[0] and rows[0][0] == "Department":
            for r in rows[1:]:
                if r and r[0] == "Paris":
                    v_for, v_ag = parse_int(r[1]), parse_int(r[2])
                    if v_for and v_ag:
                        votes = {"For": v_for, "Against": v_ag}
                        events.append({"year": 1992, "label": "1992 Maastricht Treaty referendum (Paris)", "url": wiki_url("en", page_92), "votes": votes, "listed": sum(votes.values())})
                    break
            break

    # 1995 & 2001 Paris municipal elections (citywide coalition totals matching Exprimes)
    for yr, page in ((1995, "Élections_municipales_de_1995_à_Paris"), (2001, "Élections_municipales_de_2001_à_Paris")):
        soup = BeautifulSoup(fetch_wiki("fr", page)["parse"]["text"]["*"], "html.parser")
        for t in soup.select("table.wikitable"):
            rows = [[clean(c.get_text(" ", strip=True)) for c in tr.select("th,td")] for tr in t.select("tr")]
            txt = " ".join(" ".join(r) for r in rows)
            if "Premier tour" not in txt or "Second tour" not in txt or "Exprimés" not in txt:
                continue
            exp_row = next((r for r in rows if r and r[0] == "Exprimés"), None)
            if not exp_row:
                continue
            exp1 = parse_int(exp_row[1])
            exp2 = parse_int(exp_row[3]) if len(exp_row) > 3 else None
            if not exp1 or exp1 < 500_000:
                continue
            r1, r2 = {}, {}
            for r in rows[2:]:
                if len(r) < 3 or r[0] != "":
                    continue
                if any(r[1].lower().startswith(k) for k in SKIP_PREFIXES):
                    continue
                lbl = r[1].rstrip("* ").strip()
                v1 = parse_int(r[2])
                v2 = parse_int(r[4]) if len(r) > 4 else None
                if v1:
                    r1[lbl] = v1
                if v2:
                    r2[lbl] = v2
            # Ensure we picked the non-overlapping summary table rather than the party sub-breakdown
            if r1 and abs(sum(r1.values()) - exp1) < 1000:
                url = wiki_url("fr", page)
                events.append({"year": yr, "label": f"{yr} Paris municipal election (First round)", "url": url, "votes": r1, "listed": sum(r1.values())})
                if r2 and exp2 and abs(sum(r2.values()) - exp2) < 1000:
                    events.append({"year": yr, "label": f"{yr} Paris municipal election (Second round)", "url": url, "votes": r2, "listed": sum(r2.values())})
                break
    return events


def parse_toronto():
    events = []
    for yr in (1991, 1994, 1997, 2000, 2003, 2006):
        page = f"{yr}_Toronto_municipal_election"
        soup = BeautifulSoup(fetch_wiki("en", page)["parse"]["text"]["*"], "html.parser")
        votes = {}
        for t in soup.select("table.wikitable, table"):
            rows = [[clean(c.get_text(" ", strip=True)) for c in tr.select("th,td")] for tr in t.select("tr")]
            if not rows or len(rows) < 4:
                continue
            hdr = None
            hi = 0
            for idx, r in enumerate(rows[:3]):
                if ("Candidate" in r or "Name" in r) and any("vote" in c.lower() for c in r):
                    hdr, hi = r, idx
                    break
            if yr == 2000:
                if "Mayor, City of Toronto" not in " ".join(rows[0]):
                    continue
            elif not hdr:
                continue
            ci = hdr.index("Candidate") if "Candidate" in hdr else hdr.index("Name")
            vi = next(i for i, c in enumerate(hdr) if "vote" in c.lower())
            cand_votes = {}
            for r in rows[hi + 1:]:
                if len(r) <= max(ci, vi):
                    continue
                cand = r[ci].lstrip("(x) ").rstrip("†*# ").strip()
                if not cand or any(cand.lower().startswith(k) for k in SKIP_PREFIXES):
                    continue
                v = parse_int(r[vi])
                if v and v > 0:
                    cand_votes[cand] = v
            # Mayoral total table has >100k votes
            if cand_votes and sum(cand_votes.values()) > 100_000:
                votes = cand_votes
                break
        if votes:
            events.append({"year": yr, "label": f"{yr} Toronto mayoral election", "url": wiki_url("en", page), "votes": votes, "listed": sum(votes.values())})
    return events


def parse_mexicocity():
    events = []
    # Official IEDF 2000 Jefe de Gobierno table (avoids the missing digit typo on eswiki for PDS)
    f2000 = RAW / "iedf_2000.html"
    if f2000.exists():
        soup2 = BeautifulSoup(f2000.read_text(encoding="utf-8"), "html.parser")
        rows = [[clean(c.get_text(" ", strip=True)) for c in tr.select("th,td")] for tr in soup2.select("tr")]
        tot = next((r for r in rows if r and r[0] == "Total"), None)
        if tot and len(tot) >= 13:
            votes = {
                "Andrés Manuel López Obrador (Alianza por la Ciudad de México)": parse_int(tot[12]),
                "Santiago Creel Miranda (Alianza por el Cambio)": parse_int(tot[1]),
                "Jesús Silva-Herzog Flores (PRI)": parse_int(tot[2]),
                "Teresa Guadalupe Vale Castilla (PDS)": parse_int(tot[10]),
                "Antonio Ordorica Ortega (PARM)": parse_int(tot[8]),
            }
            if all(votes.values()):
                events.append({
                    "year": 2000,
                    "label": "2000 Federal District Head of Government election",
                    "url": "https://web.archive.org/web/20171226130307/http://www.iedf.org.mx/secciones/elecciones/estadisticas/2000/EJG_RD.html",
                    "votes": votes,
                    "listed": sum(votes.values()),
                })

    for yr in (1997, 2006, 2012):
        page = f"Elecciones_locales_del_Distrito_Federal_de_México_de_{yr}"
        soup = BeautifulSoup(fetch_wiki("es", page)["parse"]["text"]["*"], "html.parser")
        t = soup.select("table.wikitable")[0]
        rows = [[clean(c.get_text(" ", strip=True)) for c in tr.select("th,td")] for tr in t.select("tr")]
        votes = {}
        for r in rows[2:]:
            if len(r) < 4:
                continue
            cand = r[0].strip()
            if not cand or cand in ("Candidato",) or any(cand.lower().startswith(k) for k in SKIP_PREFIXES):
                continue
            # First integer cell >= 1000 is the candidate total
            v = next((parse_int(c) for c in r[2:] if (parse_int(c) or 0) >= 1000 and "%" not in c), None)
            if v:
                votes[cand] = v
        if votes:
            events.append({"year": yr, "label": f"{yr} Federal District Head of Government election", "url": wiki_url("es", page), "votes": votes, "listed": sum(votes.values())})
    events.sort(key=lambda e: e["year"])
    return events


def parse_jp_table(rows):
    hdr = rows[0]
    if "候補者名" not in hdr or "得票数" not in hdr:
        return {}
    ci, vi = hdr.index("候補者名"), hdr.index("得票数")
    votes = {}
    for r in rows[1:]:
        if len(r) <= max(ci, vi):
            continue
        cand = r[ci].strip()
        if not cand:
            continue
        v = parse_int(r[vi])
        if v and v > 0:
            votes[cand] = v
    return votes


def parse_tokyo():
    events = []
    for yr in (1991, 1995):
        page = f"{yr}年東京都知事選挙"
        soup = BeautifulSoup(fetch_wiki("ja", page)["parse"]["text"]["*"], "html.parser")
        for t in soup.select("table.wikitable"):
            rows = [[clean(c.get_text(" ", strip=True)) for c in tr.select("th,td")] for tr in t.select("tr")]
            votes = parse_jp_table(rows)
            if votes and sum(votes.values()) > 1_000_000:
                events.append({"year": yr, "label": f"{yr} Tokyo gubernatorial election", "url": wiki_url("ja", page), "votes": votes, "listed": sum(votes.values())})
                break
    # 1999 from enwiki
    page99 = "1999_Tokyo_gubernatorial_election"
    soup99 = BeautifulSoup(fetch_wiki("en", page99)["parse"]["text"]["*"], "html.parser")
    t = soup99.select("table.wikitable")[0]
    rows = [[clean(c.get_text(" ", strip=True)) for c in tr.select("th,td")] for tr in t.select("tr")]
    hdr = rows[0]
    ci, vi = hdr.index("Candidate"), hdr.index("Votes")
    votes = {}
    for r in rows[1:]:
        if len(r) <= max(ci, vi):
            continue
        off = 1 if (len(r) == len(hdr) + 1 and r[0] == "") else 0
        cand = r[ci + off].strip()
        if not cand or any(cand.lower().startswith(k) for k in SKIP_PREFIXES):
            continue
        v = parse_int(r[vi + off])
        if v:
            votes[cand] = v
    if votes:
        events.append({"year": 1999, "label": "1999 Tokyo gubernatorial election", "url": wiki_url("en", page99), "votes": votes, "listed": sum(votes.values())})
    return events


def parse_osaka():
    events = []
    # 1) Municipal mayoral elections from ja:大阪市長 (1991, 1995, 1999, 2003, 2005, 2007)
    mayor_page = "大阪市長"
    soup = BeautifulSoup(fetch_wiki("ja", mayor_page)["parse"]["text"]["*"], "html.parser")
    mayor_terms = {
        "第13回": (1991, "1991 Osaka mayoral election"),
        "第14回": (1995, "1995 Osaka mayoral election"),
        "第15回": (1999, "1999 Osaka mayoral election"),
        "第16回": (2003, "2003 Osaka mayoral election"),
        "第17回": (2005, "2005 Osaka mayoral election"),
        "第18回": (2007, "2007 Osaka mayoral election"),
    }
    for t in soup.select("table.wikitable"):
        h = t.find_previous(["h2", "h3", "h4"])
        htxt = clean(h.get_text(" ", strip=True)) if h else ""
        matched = next(((yr, lbl) for key, (yr, lbl) in mayor_terms.items() if key in htxt), None)
        if not matched:
            continue
        rows = [[clean(c.get_text(" ", strip=True)) for c in tr.select("th,td")] for tr in t.select("tr")]
        votes = parse_jp_table(rows)
        if votes:
            events.append({"year": matched[0], "label": matched[1], "url": wiki_url("ja", mayor_page), "votes": votes, "listed": sum(votes.values())})

    # 2) Prefectural gubernatorial elections (1995, 2000, 2004, 2008)
    for yr in (1995, 2000, 2004):
        page = f"{yr}年大阪府知事選挙"
        soup_g = BeautifulSoup(fetch_wiki("ja", page)["parse"]["text"]["*"], "html.parser")
        for t in soup_g.select("table.wikitable"):
            rows = [[clean(c.get_text(" ", strip=True)) for c in tr.select("th,td")] for tr in t.select("tr")]
            votes = parse_jp_table(rows)
            if votes and sum(votes.values()) > 500_000:
                events.append({"year": yr, "label": f"{yr} Osaka Prefecture gubernatorial election", "url": wiki_url("ja", page), "votes": votes, "listed": sum(votes.values())})
                break

    page08 = "2008_Osaka_gubernatorial_election"
    soup08 = BeautifulSoup(fetch_wiki("en", page08)["parse"]["text"]["*"], "html.parser")
    rows08 = [[clean(c.get_text(" ", strip=True)) for c in tr.select("th,td")] for tr in soup08.select("table.wikitable")[0].select("tr")]
    hdr = rows08[0]
    ci, vi = hdr.index("Candidate"), hdr.index("Votes")
    v08 = {}
    for r in rows08[1:]:
        if len(r) <= max(ci, vi):
            continue
        off = 1 if (len(r) == len(hdr) + 1 and r[0] == "") else 0
        cand = r[ci + off].strip()
        if not cand or any(cand.lower().startswith(k) for k in SKIP_PREFIXES):
            continue
        v = parse_int(r[vi + off])
        if v:
            v08[cand] = v
    if v08:
        events.append({"year": 2008, "label": "2008 Osaka Prefecture gubernatorial election", "url": wiki_url("en", page08), "votes": v08, "listed": sum(v08.values())})

    events.sort(key=lambda e: (e["year"], e["label"]))
    return events


def parse_australia(state_wiki, state_label):
    events = []
    for yr in (1990, 1993, 1996, 1998, 2001, 2004):
        page = f"Results_of_the_{yr}_Australian_federal_election_in_{state_wiki}"
        soup = BeautifulSoup(fetch_wiki("en", page)["parse"]["text"]["*"], "html.parser")
        t = soup.select("table.wikitable")[0]
        rows = [[clean(c.get_text(" ", strip=True)) for c in tr.select("th,td")] for tr in t.select("tr")]
        hdr = rows[0]
        vi = hdr.index("Votes")
        pi = hdr.index("Party")
        votes = {}
        for r in rows[1:]:
            if not r:
                continue
            joined = " ".join(r).lower()
            if "two-party" in joined or (r[0] and any(r[0].lower().startswith(k) for k in ("total", "formal", "invalid", "turnout", "registered", "source"))):
                break
            if "coalition" in joined:
                continue
            if len(r) <= vi:
                continue
            # Leading color/empty cells can shift Liberal row by +1 or +2 while Votes stays directly after party cell
            # Find party string and matching vote count safely:
            party = next((c for c in r[pi:pi + 3] if c and not c.replace(",", "").isdigit()), "")
            v = next((parse_int(c) for c in r[pi + 1:pi + 5] if parse_int(c) is not None), None)
            # In standard rows: ['', '', 'Liberal', '975,083', ...] vs ['', 'Labor', '1,380,780', ...]
            # So find first integer cell after the non-empty party cell:
            p_idx = next((idx for idx, c in enumerate(r) if c and not parse_int(c)), None)
            if p_idx is None or p_idx + 1 >= len(r):
                continue
            party = r[p_idx].rstrip("*† ").strip()
            v = parse_int(r[p_idx + 1])
            if party and v and v > 0 and not any(party.lower().startswith(k) for k in SKIP_PREFIXES):
                votes[party] = votes.get(party, 0) + v
        if votes:
            events.append({
                "year": yr,
                "label": f"{yr} Australian Federal Election ({state_label})",
                "url": wiki_url("en", page),
                "votes": votes,
                "listed": sum(votes.values()),
            })
    return events


def build():
    builders = {
        "milan": parse_milan,
        "paris": parse_paris,
        "toronto": parse_toronto,
        "mexicocity": parse_mexicocity,
        "tokyo": parse_tokyo,
        "osaka": parse_osaka,
        "sydney": lambda: parse_australia("New_South_Wales", "New South Wales"),
        "melbourne": lambda: parse_australia("Victoria", "Victoria"),
    }
    for slug, fn in builders.items():
        events = fn()
        (SITE / slug / "city_elections.json").write_text(
            json.dumps(events, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
        )
        print(f"{slug:12s}: {len(events)} contests ({events[0]['year']}-{events[-1]['year']})")


if __name__ == "__main__":
    build()
