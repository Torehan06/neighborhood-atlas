"""United States (Chicago, Los Angeles, New York, Philadelphia, San Francisco, Washington):
historical citywide election archives (1990-2024) from Wikipedia official result tables.

Complements the precinct/tract unit-level returns in each city's elections.json.
Writes site/<slug>/city_elections.json.
"""
import json
import re
from collections import defaultdict
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/world/us_votes"
SITE = ROOT / "site"
UA = {"User-Agent": "neighborhood-atlas/1.0 (https://github.com/Torehan06/neighborhood-atlas)"}

SKIP_CAND = (
    "total", "t o t a l", "valid", "invalid", "blank", "turnout", "registered", "unrecorded",
    "scattered", "all others", "margin", "source", "candidate", "party", "none of",
    "change in", "giuliani –", "undervotes", "under votes", "overvotes", "over votes",
    "exhausted", "continuing votes", "majority", "rejected", "swing", "write-in",
)

MAYOR_PAGES = {
    "chicago": [
        (1991, "1991 Chicago mayoral election (General)", "1991_Chicago_mayoral_election", [-1]),
        (1995, "1995 Chicago mayoral election (General)", "1995_Chicago_mayoral_election", [-1]),
        (1999, "1999 Chicago mayoral election", "1999_Chicago_mayoral_election", [-1]),
        (2003, "2003 Chicago mayoral election", "2003_Chicago_mayoral_election", [-1]),
        (2007, "2007 Chicago mayoral election", "2007_Chicago_mayoral_election", [-1]),
        (2011, "2011 Chicago mayoral election", "2011_Chicago_mayoral_election", [-1]),
        (2015, "2015 Chicago mayoral election (First round)", "2015_Chicago_mayoral_election", [0]),
        (2015, "2015 Chicago mayoral election (Runoff)", "2015_Chicago_mayoral_election", [-1]),
        (2019, "2019 Chicago mayoral election (First round)", "2019_Chicago_mayoral_election", [0]),
        (2019, "2019 Chicago mayoral election (Runoff)", "2019_Chicago_mayoral_election", [-1]),
        (2023, "2023 Chicago mayoral election (First round)", "2023_Chicago_mayoral_election", [0]),
        (2023, "2023 Chicago mayoral election (Runoff)", "2023_Chicago_mayoral_election", [-1]),
    ],
    "losangeles": [
        (1993, "1993 Los Angeles mayoral election (Primary)", "1993_Los_Angeles_mayoral_election", [0]),
        (1993, "1993 Los Angeles mayoral election (General)", "1993_Los_Angeles_mayoral_election", [-1]),
        (1997, "1997 Los Angeles mayoral election", "1997_Los_Angeles_mayoral_election", [-1]),
        (2001, "2001 Los Angeles mayoral election (Primary)", "2001_Los_Angeles_mayoral_election", [0]),
        (2001, "2001 Los Angeles mayoral election (General)", "2001_Los_Angeles_mayoral_election", [-1]),
        (2005, "2005 Los Angeles mayoral election (Primary)", "2005_Los_Angeles_mayoral_election", [0]),
        (2005, "2005 Los Angeles mayoral election (General)", "2005_Los_Angeles_mayoral_election", [-1]),
        (2009, "2009 Los Angeles mayoral election", "2009_Los_Angeles_mayoral_election", [-1]),
        (2013, "2013 Los Angeles mayoral election (Primary)", "2013_Los_Angeles_mayoral_election", [0]),
        (2013, "2013 Los Angeles mayoral election (General)", "2013_Los_Angeles_mayoral_election", [-1]),
        (2017, "2017 Los Angeles mayoral election", "2017_Los_Angeles_mayoral_election", [-1]),
        (2022, "2022 Los Angeles mayoral election (Primary)", "2022_Los_Angeles_mayoral_election", [0]),
        (2022, "2022 Los Angeles mayoral election (General)", "2022_Los_Angeles_mayoral_election", [-1]),
    ],
    "sanfrancisco": [
        (1991, "1991 San Francisco mayoral election (First round)", "1991_San_Francisco_mayoral_election", [0]),
        (1991, "1991 San Francisco mayoral election (Runoff)", "1991_San_Francisco_mayoral_election", [-1]),
        (1995, "1995 San Francisco mayoral election (First round)", "1995_San_Francisco_mayoral_election", ["first_part"]),
        (1995, "1995 San Francisco mayoral election (Runoff)", "1995_San_Francisco_mayoral_election", ["runoff_part"]),
        (1999, "1999 San Francisco mayoral election (First round)", "1999_San_Francisco_mayoral_election", ["first_part"]),
        (1999, "1999 San Francisco mayoral election (Runoff)", "1999_San_Francisco_mayoral_election", ["runoff_part"]),
        (2003, "2003 San Francisco mayoral election (First round)", "2003_San_Francisco_mayoral_election", ["first_part"]),
        (2003, "2003 San Francisco mayoral election (Runoff)", "2003_San_Francisco_mayoral_election", ["runoff_part"]),
        (2007, "2007 San Francisco mayoral election", "2007_San_Francisco_mayoral_election", [0]),
        (2011, "2011 San Francisco mayoral election (First round)", "2011_San_Francisco_mayoral_election", ["rcv_first"]),
        (2011, "2011 San Francisco mayoral election (Final RCV round)", "2011_San_Francisco_mayoral_election", ["rcv_last"]),
        (2015, "2015 San Francisco mayoral election", "2015_San_Francisco_mayoral_election", [0]),
        (2018, "2018 San Francisco mayoral special election (First round)", "2018_San_Francisco_mayoral_special_election", ["rcv_first"]),
        (2018, "2018 San Francisco mayoral special election (Final RCV round)", "2018_San_Francisco_mayoral_special_election", ["rcv_last"]),
        (2019, "2019 San Francisco mayoral election", "2019_San_Francisco_mayoral_election", ["max_votes"]),
    ],
    "philadelphia": [
        (1991, "1991 Philadelphia mayoral election (General)", "1991_Philadelphia_mayoral_election", [-1]),
        (1995, "1995 Philadelphia mayoral election (General)", "1995_Philadelphia_mayoral_election", [-1]),
        (1999, "1999 Philadelphia mayoral election (General)", "1999_Philadelphia_mayoral_election", [-1]),
        (2003, "2003 Philadelphia mayoral election (General)", "2003_Philadelphia_mayoral_election", [-1]),
        (2007, "2007 Philadelphia mayoral election (General)", "2007_Philadelphia_mayoral_election", [-1]),
        (2011, "2011 Philadelphia mayoral election (General)", "2011_Philadelphia_mayoral_election", [-1]),
    ],
    "washington": [
        (1990, "1990 Washington, D.C. mayoral election (General)", "1990_Washington,_D.C._mayoral_election", [-1]),
        (1994, "1994 Washington, D.C. mayoral election (General)", "1994_Washington,_D.C._mayoral_election", [-1]),
        (1998, "1998 Washington, D.C. mayoral election (General)", "1998_Washington,_D.C._mayoral_election", [-1]),
        (2002, "2002 Washington, D.C. mayoral election (General)", "2002_Washington,_D.C._mayoral_election", [-1]),
        (2006, "2006 Washington, D.C. mayoral election (General)", "2006_Washington,_D.C._mayoral_election", [-1]),
        (2010, "2010 Washington, D.C. mayoral election (General)", "2010_Washington,_D.C._mayoral_election", [-1]),
        (2014, "2014 Washington, D.C. mayoral election (General)", "2014_Washington,_D.C._mayoral_election", [-1]),
    ],
}

NYC_MAYOR = [
    (1993, "1993 New York City mayoral election (General)", "1993_New_York_City_mayoral_election"),
    (1997, "1997 New York City mayoral election (General)", "1997_New_York_City_mayoral_election"),
    (2001, "2001 New York City mayoral election (General)", "2001_New_York_City_mayoral_election"),
    (2005, "2005 New York City mayoral election (General)", "2005_New_York_City_mayoral_election"),
    (2009, "2009 New York City mayoral election (General)", "2009_New_York_City_mayoral_election"),
    (2013, "2013 New York City mayoral election (General)", "2013_New_York_City_mayoral_election"),
]

PRES_STATES = {
    "washington": ("the_District_of_Columbia", None, [1992, 1996, 2000, 2004, 2008, 2012]),
    "newyork": ("New_York", {"Bronx", "Kings", "New York", "Queens", "Richmond"}, [1992, 1996, 2000, 2004, 2008, 2012]),
    "philadelphia": ("Pennsylvania", {"Philadelphia"}, [1992, 1996, 2000, 2004, 2008, 2012]),
    "sanfrancisco": ("California", {"San Francisco"}, [1992, 1996, 2000]),
}


def fetch_wiki(page):
    RAW.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", page)
    cache = RAW / f"enwiki_{safe}.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    r = requests.get(
        "https://en.wikipedia.org/w/api.php",
        params={"action": "parse", "page": page, "redirects": 1, "prop": "text", "format": "json"},
        headers=UA,
        timeout=20,
    )
    r.raise_for_status()
    data = r.json()
    cache.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def clean(s):
    s = re.sub(r"\[[^\]]*\]", "", s.replace("\xa0", " ").replace("\u200b", ""))
    s = re.sub(r"\(\s*incumbent\s*\)", "", s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip()


def parse_int(s):
    s = clean(s).replace(",", "").strip()
    if not s or not re.fullmatch(r"\d+", s):
        return None
    return int(s)


def election_tables(soup):
    out = []
    for t in soup.select("table"):
        if "infobox" in (t.get("class") or []):
            continue
        rows = [[clean(c.get_text(" ", strip=True)) for c in tr.select("th,td")] for tr in t.select("tr")]
        if not (3 <= len(rows) <= 45):
            continue
        hdr_join = " ".join(rows[0] + (rows[1] if len(rows) > 1 else []))
        if ("Candidate" in hdr_join or "Party" in hdr_join) and ("Votes" in hdr_join or "votes" in hdr_join):
            out.append(rows)
    return out


def parse_rcv_table(soup, mode):
    for t in soup.select("table.wikitable"):
        rows = [[clean(c.get_text(" ", strip=True)) for c in tr.select("th,td")] for tr in t.select("tr")]
        if not rows:
            continue
        hdr = rows[0]
        if mode == "max_votes" and "Candidate" in hdr and "Maximum votes" in hdr:
            ci, vi = hdr.index("Candidate"), hdr.index("Maximum votes")
        elif mode in ("rcv_first", "rcv_last") and "Candidate" in hdr and "Round 1" in hdr:
            ci = hdr.index("Candidate")
            vi = hdr.index("Round 1") if mode == "rcv_first" else len(hdr) - 1
        else:
            continue
        votes = {}
        for r in rows[1:]:
            if len(r) <= max(ci, vi):
                continue
            cand = r[ci].rstrip("†*# ").strip()
            if not cand or any(cand.lower().startswith(k) for k in SKIP_CAND):
                continue
            v = parse_int(r[vi])
            if v and v > 0:
                votes[cand] = v
        if votes:
            return votes
    return {}


def parse_standard_box(rows):
    hi = next(i for i, r in enumerate(rows[:3]) if "Candidate" in r and any("votes" in c.lower() for c in r))
    hdr = rows[hi]
    i_cand = hdr.index("Candidate")
    i_votes = next(i for i, c in enumerate(hdr) if "votes" in c.lower() and "first" not in c.lower() and "transfer" not in c.lower())
    votes = {}
    for r in rows[hi + 1:]:
        if len(r) <= max(i_cand, i_votes):
            continue
        off = 1 if (len(r) == len(hdr) + 1 and r[0] == "") else 0
        cand = r[i_cand + off].rstrip("†*# ").strip()
        if not cand or any(cand.lower().startswith(k) for k in SKIP_CAND):
            continue
        v = parse_int(r[i_votes + off])
        if v and v > 0:
            votes[cand] = votes.get(cand, 0) + v
    return votes


def parse_split_box(tabs, mode):
    for rows in tabs:
        split_idx = next((i for i, r in enumerate(rows) if any("runoff election" in c.lower() for c in r)), None)
        if split_idx is None:
            continue
        if mode == "first_part":
            return parse_standard_box(rows[:split_idx])
        return parse_standard_box(rows[:1] + rows[split_idx + 1:])
    return {}


def parse_leading_int(s):
    m = re.match(r"\s*([\d,]+)", clean(s))
    return int(m.group(1).replace(",", "")) if m else None


def parse_nyc_mayor(year, page):
    soup = BeautifulSoup(fetch_wiki(page)["parse"]["text"]["*"], "html.parser")
    if year in (1993, 2005, 2009):
        # Standard election box with fusion rows followed by a "Total" summary row
        tabs = election_tables(soup)
        rows = tabs[-1]
        hi = next(i for i, r in enumerate(rows[:3]) if "Candidate" in r and any("votes" in c.lower() for c in r))
        hdr = rows[hi]
        i_party = hdr.index("Party") if "Party" in hdr else 0
        i_cand = hdr.index("Candidate")
        i_votes = next(i for i, c in enumerate(hdr) if "votes" in c.lower())
        parsed = []
        fusion_totals = set()
        for r in rows[hi + 1:]:
            if len(r) <= max(i_cand, i_votes):
                continue
            off = 1 if (len(r) == len(hdr) + 1 and r[0] == "") else 0
            party_label = r[i_party + off].strip().lower()
            cand = r[i_cand + off].rstrip("†*# ").strip()
            if not cand or any(cand.lower().startswith(k) for k in SKIP_CAND):
                continue
            v = parse_int(r[i_votes + off])
            is_tot = party_label == "total"
            if is_tot:
                fusion_totals.add(cand)
            parsed.append((cand, v, is_tot))
        votes = {}
        for cand, v, is_tot in parsed:
            if not v or v <= 0:
                continue
            if cand in fusion_totals and not is_tot:
                continue
            votes[cand] = v
        return votes
    for t in reversed(soup.select("table.wikitable")):
        rows = [[clean(c.get_text(" ", strip=True)) for c in tr.select("th,td")] for tr in t.select("tr")]
        hdr_join = " ".join(rows[0] + (rows[1] if len(rows) > 1 else []))
        if "Manhattan" not in hdr_join or "Total" not in hdr_join:
            continue
        hi = next(i for i, r in enumerate(rows[:3]) if "Total" in r)
        hdr = rows[hi]
        if year == 1997 and "Candidate" in hdr:
            i_cand = hdr.index("Candidate")
            i_tot = hdr.index("Total")
            votes = {}
            for r in rows[hi + 1:]:
                if len(r) <= i_tot:
                    continue
                cand = r[i_cand].rstrip("†*# ").strip()
                if not cand or any(cand.lower().startswith(k) for k in SKIP_CAND):
                    continue
                v = parse_int(r[i_tot])
                if v and v > 0:
                    votes[cand] = v
            if votes:
                return votes
        if year in (2001, 2013):
            votes = {}
            for r in rows[hi + 1:]:
                if len(r) < 3:
                    continue
                cand = r[1].rstrip("†*# ").strip()
                if not cand or any(cand.lower().startswith(k) for k in SKIP_CAND):
                    continue
                v = parse_leading_int(r[-1])
                if v and v > 0:
                    votes[cand] = v
            if votes:
                return votes
    return {}


def parse_presidential_city(slug, year):
    st, counties, _ = PRES_STATES[slug]
    page = f"{year}_United_States_presidential_election_in_{st}"
    soup = BeautifulSoup(fetch_wiki(page)["parse"]["text"]["*"], "html.parser")
    if counties is None:
        # Washington, D.C. statewide general election box (avoid picking primary tables)
        tabs = election_tables(soup)
        for rows in tabs:
            flat = " ".join(" ".join(r) for r in rows[:3]).lower()
            if "primary" in flat:
                continue
            if "running mate" in flat or "electoral votes" in flat or "presidential election in" in flat:
                return parse_standard_box(rows), f"https://en.wikipedia.org/wiki/{page}"
        if tabs:
            return parse_standard_box(tabs[-1]), f"https://en.wikipedia.org/wiki/{page}"
        return {}, None

    # County-level table
    for t in soup.select("table.wikitable"):
        rows = [[clean(c.get_text(" ", strip=True)) for c in tr.select("th,td")] for tr in t.select("tr")]
        if not rows or not any(c in rows[0][0] for c in ("County", "Borough")):
            continue
        hdr = rows[0]
        # Candidate vote columns are pairs (votes, %) before Margin / Total
        cand_cols = []
        for idx, h in enumerate(hdr[1:], 1):
            if any(k in h for k in ("Margin", "Total")):
                break
            if h and h not in ("#", "%"):
                cand_cols.append((idx, h))
        # Determine exact numeric column indices from a matching data row
        matched_rows = [r for r in rows[1:] if r and r[0].rstrip("*† ").strip() in counties]
        if not matched_rows:
            continue
        # Map candidate columns dynamically: header has 1 col per candidate spanning (votes, %) in data rows
        # Data rows have: [County, v1, p1, v2, p2, ...]
        votes = defaultdict(int)
        for r in matched_rows:
            # Extract alternating integer vote counts before Margin/Total
            vals = [parse_int(x) for x in r[1:] if "%" not in x]
            # Wait: Margin is also an integer without %, followed by Total votes cast.
            # Pair headers strictly with (votes, %) pairs starting from col 1!
            pos = 1
            for _, cname in cand_cols:
                if pos >= len(r):
                    break
                v = parse_int(r[pos])
                if v is not None:
                    # Clean header like "Bill Clinton Democratic" -> "Bill Clinton (Democratic)" or keep concise
                    votes[cname] += v
                pos += 2 if (pos + 1 < len(r) and "%" in r[pos + 1]) else 1
        if votes:
            return dict(votes), f"https://en.wikipedia.org/wiki/{page}"
    return {}, None


def build():
    for slug in ("chicago", "losangeles", "sanfrancisco", "newyork", "philadelphia", "washington"):
        events = []
        if slug == "newyork":
            for yr, label, page in NYC_MAYOR:
                votes = parse_nyc_mayor(yr, page)
                if votes:
                    events.append({
                        "year": yr,
                        "label": label,
                        "url": f"https://en.wikipedia.org/wiki/{page}",
                        "votes": votes,
                        "listed": sum(votes.values()),
                    })
        else:
            for yr, label, page, idxs in MAYOR_PAGES[slug]:
                soup = BeautifulSoup(fetch_wiki(page)["parse"]["text"]["*"], "html.parser")
                tabs = election_tables(soup)
                for idx in idxs:
                    if idx in ("first_part", "runoff_part"):
                        votes = parse_split_box(tabs, idx)
                    elif isinstance(idx, str):
                        votes = parse_rcv_table(soup, idx)
                    elif abs(idx) <= len(tabs):
                        votes = parse_standard_box(tabs[idx])
                    else:
                        votes = {}
                    if votes:
                        events.append({
                            "year": yr,
                            "label": label,
                            "url": f"https://en.wikipedia.org/wiki/{page}",
                            "votes": votes,
                            "listed": sum(votes.values()),
                        })
        if slug in PRES_STATES:
            for yr in PRES_STATES[slug][2]:
                votes, url = parse_presidential_city(slug, yr)
                if votes:
                    events.append({
                        "year": yr,
                        "label": f"{yr} U.S. President",
                        "url": url,
                        "votes": votes,
                        "listed": sum(votes.values()),
                    })
        events.sort(key=lambda e: (e["year"], e["label"]))
        (SITE / slug / "city_elections.json").write_text(
            json.dumps(events, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
        )
        print(f"{slug:14s}: {len(events)} citywide contests ({events[0]['year']}-{events[-1]['year']})")


if __name__ == "__main__":
    build()
