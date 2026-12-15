"""Boston citywide general elections from Massachusetts Election Statistics.

Keep the original candidate and party columns. Older exports only report one
Boston total. Never project those votes onto neighbourhoods or precincts.
"""
import csv
import json
import re
from collections import Counter

from wcommon import ROOT, get

BASE = "https://electionstats.state.ma.us/elections/"
RAW = ROOT / "data/raw/world/us_votes/ma"
OFFICES = {1: "President", 3: "Governor", 6: "U.S. Senate", 12: "Attorney general",
           45: "Secretary of the Commonwealth", 53: "Treasurer", 90: "Auditor"}


def build():
    RAW.mkdir(exist_ok=True, parents=True)
    events = []
    for year in range(1990, 2025, 2):
        for office, title in OFFICES.items():
            if office != 6 and year % 4 != (0 if office == 1 else 2):
                continue
            query = f"search/year_from:{year}/year_to:{year}/office_id:{office}/stage:General"
            page = get(BASE + query, RAW / f"search_{year}_{office}.html").read_text()
            for eid in sorted(set(re.findall(r"elections/view/(\d+)", page))):
                path = get(BASE + f"download/{eid}/precincts_include:1/", RAW / f"{eid}.csv")
                with path.open(encoding="utf-8-sig", newline="") as file:
                    reader = csv.reader(file)
                    names = next(reader)
                    parties = next(reader)
                    assert names[-3:] == ["All Others", "Blanks", "Total Votes Cast"], eid
                    rows = [r for r in reader if r and r[0] == "Boston"]
                if not rows:
                    continue
                assert len({tuple(r[1:3]) for r in rows}) == len(rows), eid
                totals = Counter()
                for row in rows:
                    counts = [int(x.replace(",", "") or 0) for x in row[3:]]
                    assert len(row) == len(names) and sum(counts[:-1]) == counts[-1], (eid, row[:3])
                    totals.update(dict(enumerate(counts, 3)))
                votes = {}
                for j in range(3, len(names) - 2):
                    party = parties[j] if j < len(parties) else ""
                    key = names[j] + (" · " + party if party else "")
                    votes[key] = votes.get(key, 0) + totals[j]
                events.append(dict(year=year, label=f"{year} {title}", url=BASE + f"view/{eid}/",
                                   votes=votes, cast=totals[len(names)-1], valid=sum(votes.values())))
    assert events[0]["year"] == 1990 and events[-1]["year"] == 2024
    (ROOT / "site/boston/city_elections.json").write_text(json.dumps(events, ensure_ascii=False, separators=(",", ":")))
    print(len(events), "Boston contests")


if __name__ == "__main__":
    build()
