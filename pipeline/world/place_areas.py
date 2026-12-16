"""Small place finder indexes, without census values or polygon coordinates."""
import hashlib
import json
import os
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def resolve_out_dir(out_dir=None):
    if out_dir is not None:
        return Path(out_dir)
    env = os.environ.get("ATLAS_OUT_DIR")
    if env:
        return Path(env) if os.path.isabs(env) else ROOT / env
    return ROOT / "dist"


def version_finder_assets(out_dir):
    # Keep the finder and shared card API in sync for returning visitors.
    page = out_dir / "places/index.html"
    html = page.read_text(encoding="utf-8")
    for asset in ("../directory.js", "finder.js", "finder.css"):
        digest = hashlib.sha256((page.parent / asset).read_bytes()).hexdigest()[:12]
        pattern = rf'"{re.escape(asset)}(?:\?v=[0-9a-f]+)?"'
        html, n = re.subn(pattern, f'"{asset}?v={digest}"', html)
        if n != 1:
            raise ValueError(f"Expected one finder reference to {asset}")
    if html != page.read_text(encoding="utf-8"):
        page.write_text(html, encoding="utf-8")


def build(out_dir=None):
    site = resolve_out_dir(out_dir)
    version_finder_assets(site)
    counts = {}
    for city in json.loads((site / "cities.json").read_text(encoding="utf-8"))["cities"]:
        slug = city["slug"]
        folder = site / slug
        ankara = slug == "ankara"
        atlas = json.loads(((site if ankara else folder) / "atlas.json").read_text(encoding="utf-8"))
        features = atlas["mahalle" if ankara else "units"]["features"]
        areas = {}
        for feature in features:
            p = feature["properties"]
            name = " · ".join(dict.fromkeys(filter(None, (p.get("en"), p["name"]))))
            areas[p["id"]] = [p["district" if ankara else "group"], name]
        assert len(areas) == len(features)
        places = json.loads((folder / "places.json").read_text(encoding="utf-8"))
        assert places.keys() <= areas.keys(), slug
        counts[slug] = Counter(row[1] for rows in places.values() for row in rows)
        data = {"group": "District" if ankara else atlas["city"]["group"], "areas": areas}
        (folder / "place-areas.json").write_text(json.dumps(data, ensure_ascii=False, sort_keys=True,
                                                          separators=(",", ":")) + "\n", encoding="utf-8")
    (site / "places" / "counts.json").write_text(json.dumps(counts, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build()
