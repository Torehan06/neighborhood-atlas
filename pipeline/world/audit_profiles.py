"""Audit the same representative joins used by site/directory.js."""
import csv
import json
import re
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parents[2] / "site"


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def audit():
    profiles = read(SITE / "profiles.json")
    writer = csv.writer(sys.stdout)
    writer.writerow(["city", "unit", "named", "wikipedia", "twitter", "muhtars", "office_accounts"])
    for slug, data in read(SITE / "officials.json").items():
        folder = SITE / slug
        base = SITE if slug == "ankara" else folder
        atlas = read(base / "atlas.json")
        seats = read(folder / "seats.json") if data.get("seats") else {}
        for feature in atlas["mahalle" if slug == "ankara" else "units"]["features"]:
            p = feature["properties"]
            uid = p["id"]
            group = p.get("district") or p.get("group")
            people = (data.get("city", []) + data.get("groups", {}).get(group, [])
                      + data.get("units", {}).get(uid, []) + seats.get("city", [])
                      + [seats["seats"][key] for key, _ in seats.get("units", {}).get(uid, [])])
            assert people, (slug, uid)
            muhtars = sum(r.get("role", "").split(" · ")[0] == "Muhtar" for r in people)
            for person in people.copy():
                if person.get("kayyum"):
                    old = person["kayyum"]
                    people.append(dict(name=old["elected_mayor"], wiki=old.get("elected_wiki")))
            wiki = twitter = office_count = 0
            for person in people:
                name = person["name"].strip()
                assert name, (slug, uid)
                tag = person.get("wiki") or profiles["articles"].get(slug, {}).get(name)
                tag = profiles["redirects"].get(tag, tag)
                if tag:
                    assert re.fullmatch(r"[a-z-]+:.+", tag)
                    wiki += 1
                account = profiles["accounts"].get(tag, [None])[0] or profiles["local"].get(slug, {}).get(name)
                office = profiles["offices"].get(tag)
                if person in data.get("city", []):
                    office = office or profiles["institutions"].get(slug, {}).get(person["role"])
                if office:
                    assert re.fullmatch(r"[A-Za-z0-9_]{1,15}", office)
                    assert office.lower() != (account or "").lower()
                    office_count += 1
                if account:
                    assert re.fullmatch(r"[A-Za-z0-9_]{1,15}", account)
                    twitter += 1
            writer.writerow([slug, uid, len(people), wiki, twitter, muhtars, office_count])


if __name__ == "__main__":
    audit()
