"""Small place finder indexes, without census values or polygon coordinates."""
import json
from collections import Counter
from pathlib import Path

SITE = Path(__file__).resolve().parents[2] / "site"


def build():
    counts = {}
    for city in json.loads((SITE / "cities.json").read_text())["cities"]:
        slug = city["slug"]
        folder = SITE / slug
        ankara = slug == "ankara"
        atlas = json.loads(((SITE if ankara else folder) / "atlas.json").read_text())
        features = atlas["mahalle" if ankara else "units"]["features"]
        areas = {}
        for feature in features:
            p = feature["properties"]
            name = " · ".join(dict.fromkeys(filter(None, (p.get("en"), p["name"]))))
            areas[p["id"]] = [p["district" if ankara else "group"], name]
        assert len(areas) == len(features)
        places = json.loads((folder / "places.json").read_text())
        assert places.keys() <= areas.keys(), slug
        counts[slug] = Counter(row[1] for rows in places.values() for row in rows)
        data = {"group": "District" if ankara else atlas["city"]["group"], "areas": areas}
        (folder / "place-areas.json").write_text(json.dumps(data, ensure_ascii=False, sort_keys=True,
                                                          separators=(",", ":")) + "\n")
    (SITE / "places" / "counts.json").write_text(json.dumps(counts, sort_keys=True, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    build()
