"""Netherlands (Amsterdam): historical citywide election archive (1990-2005)
from the Dutch Electoral Council (Kiesraad, verkiezingsuitslagen.nl).

Complements the 2006-2026 stembureau-level data in site/amsterdam/elections.json.
Writes site/amsterdam/city_elections.json.
"""
import json
import subprocess
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/world/nl_votes"
SITE = ROOT / "site"

EVENTS = [
    ("GR19900321", 1990, "1990 Gemeenteraad", 628539),
    ("PS19910306", 1991, "1991 Provinciale Staten", 628533),
    ("GR19940302", 1994, "1994 Gemeenteraad", 628534),
    ("TK19940503", 1994, "1994 Tweede Kamer", 628561),
    ("EP19940609", 1994, "1994 European Parliament", 628567),
    ("PS19950308", 1995, "1995 Provinciale Staten", 628547),
    ("GR19980304", 1998, "1998 Gemeenteraad", 628555),
    ("TK19980506", 1998, "1998 Tweede Kamer", 628544),
    ("PS19990303", 1999, "1999 Provinciale Staten", 628556),
    ("EP19990610", 1999, "1999 European Parliament", 628558),
    ("GR20020306", 2002, "2002 Gemeenteraad", 628560),
    ("TK20020515", 2002, "2002 Tweede Kamer", 628572),
    ("TK20030122", 2003, "2003 Tweede Kamer", 628568),
    ("PS20030311", 2003, "2003 Provinciale Staten", 628565),
    ("EP20040610", 2004, "2004 European Parliament", 628554),
    ("NR20050601", 2005, "2005 EU Constitution referendum", 628548),
]


def fetch_kiesraad(code, ams_id):
    RAW.mkdir(parents=True, exist_ok=True)
    cache = RAW / f"kiesraad_{code}_{ams_id}.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    url = f"https://www.verkiezingsuitslagen.nl/verkiezingen/detail/{code}/{ams_id}"
    html = subprocess.check_output(["curl", "-fsS", url], text=True)
    ta = BeautifulSoup(html, "html.parser").find("textarea")
    if not ta:
        raise ValueError(f"Missing textarea at {url}")
    data = json.loads(ta.text)
    cache.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def build():
    out = []
    for code, year, label, ams_id in EVENTS:
        d = fetch_kiesraad(code, ams_id)
        votes = {}
        for item in d.get("PieChart") or []:
            name = (item.get("Name") or "").strip()
            cnt = int(item.get("AantalStemmen") or 0)
            if name and cnt > 0:
                votes[name] = cnt
        assert votes, (code, ams_id)
        out.append({
            "year": year,
            "label": label,
            "url": f"https://www.verkiezingsuitslagen.nl/verkiezingen/detail/{code}/{ams_id}",
            "votes": votes,
            "listed": sum(votes.values()),
        })
    (SITE / "amsterdam/city_elections.json").write_text(
        json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    print(f"Amsterdam historical archive: {len(out)} elections ({out[0]['year']}-{out[-1]['year']})")


if __name__ == "__main__":
    build()
