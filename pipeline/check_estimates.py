"""Check the hand-written rows of data/estimates.psv against the map.

A description can only name a part of the city that the mahalle really is in or next to. Every place name in it is
looked up and measured from the mahalle's polygon:

  areas and landmarks   data/ankara/areas.json (points or polygons, each with its own reach)
  mahalle names         the official polygons, up to MAHALLE_KM away (any mahalle of that name will do)
  districts             the union of their mahalle, up to MAHALLE_KM away
  stations              data/rail.json, up to STATION_KM away

A capitalised word that is none of these, nor in WORDS, fails too: an unknown place can't be checked, so add it to
areas.json. It also fails if a mahalle has no description, or one too short for the page to show (under 4 words), and
if a row's name matches no polygon or its fields are malformed.

Run after 01_base.py and osm_rail.py. `--file` checks another copy of the estimates.
"""
import argparse, math, re, sys
import numpy as np
from pyproj import Transformer
from shapely import transform as shp_transform
from shapely.geometry import Point, shape
from shapely.ops import unary_union
from common import *

MAHALLE_KM = 1.0
STATION_KM = 1.5
MIN_WORDS = 4          # site/ui/mod-model.js hides anything shorter
ABBR = {"Alt": "Altındağ", "Eti": "Etimesgut", "Göl": "Gölbaşı", "Keç": "Keçiören", "Mam": "Mamak",
        "Pur": "Pursaklar", "Sin": "Sincan", "Yen": "Yenimahalle", "Çan": "Çankaya"}
ERAS, TAGS = set("RGOAKTSVUIC"), {"stu", "yp", "wc", "fam", "big", "old", "rich", "lowed", "blue", "mig", "civ", "rur"}
# capitalised words that name no particular place in the city
WORDS = {"Ankara", "TOKİ", "Ottoman", "Syrian", "Alevi", "MPs", "CBD", "University", "Univ", "State", "Hospital", "Başkentray",
         "M1", "M2", "M3", "M4", "Konya"}
CAP = "A-ZÇĞİÖŞÜ"
LETTER = "A-Za-zÇĞİÖŞÜçğıöşüâîû"


def load_places(base, rail, areas):
    """[(regex, label, [(geometry in metres, reach in km), ...])], longest name first; an areas.json entry overrides a mahalle or station of the same name."""
    fwd = Transformer.from_crs(4326, 32636, always_xy=True)
    to_m = lambda g: shp_transform(g, lambda xy: np.column_stack(fwd.transform(xy[:, 0], xy[:, 1])))
    point = lambda la, lo: Point(*fwd.transform(lo, la))
    polys = {r["id"]: to_m(shape(r["geometry"])) for r in base}
    refs, fixed = {}, set()
    for name, a in areas.items():
        geoms = [point(*p) for p in a.get("at", [])] + [polys[i] for i in a.get("mahalle", [])]
        for n in [name, *a.get("aka", [])]:
            refs[n] = [(g, a["km"]) for g in geoms]; fixed.add(n)
    by_d = {}
    for r in base:
        by_d.setdefault(r["district"], []).append(polys[r["id"]])
        if r["name"] not in fixed: refs.setdefault(r["name"], []).append((polys[r["id"]], MAHALLE_KM))
    for d, gs in by_d.items():
        if d not in fixed: refs.setdefault(d, []).append((unary_union(gs), MAHALLE_KM))
    for line in rail["lines"]:
        for n, la, lo in line["stations"]:
            if n not in fixed: refs.setdefault(n, []).append((point(la, lo), STATION_KM))
    out = []
    for n in sorted(refs, key=lambda s: (-len(s), s)):
        pat = r"\.\s*".join(re.escape(x) for x in re.split(r"\.\s*", n)).replace("yıl", "[Yy]ıl").replace("Yıl", "[Yy]ıl")
        out.append((re.compile(rf"(?<![{LETTER}0-9]){pat}(?![{LETTER}0-9])"), n, refs[n]))
    return polys, out


def check_text(text, poly, places):
    """Problems with the place names in one description."""
    errs, rest = [], text
    for rx, name, refs in places:
        if not rx.search(rest): continue
        rest = rx.sub(lambda m: "·" * len(m.group()), rest)
        km = min(poly.distance(g) / 1000 - reach for g, reach in refs)
        if km > 0:
            near = min(poly.distance(g) for g, _ in refs) / 1000
            errs.append(f"names {name}, which is {near:.1f} km away")
    for m in re.finditer(rf"[{CAP}][{LETTER}0-9]*", rest):
        w = m.group()
        if m.start() and re.match(rf"[{LETTER}0-9]", rest[m.start() - 1]): continue
        opens = not rest[:m.start()].strip() or rest[:m.start()].rstrip()[-1] in ".:;"
        if w in WORDS or (opens and w.isascii()): continue     # an ordinary English word opening a sentence
        errs.append(f'names "{w}", which is not in data/ankara/areas.json')
    return errs


def check(path, base, rail, areas):
    polys, places = load_places(base, rail, areas)
    ids = {(r["district"], r["key"]): r for r in base}
    errs, seen = [], set()
    for no, line in enumerate(open(path, encoding="utf-8"), 1):
        if not line.strip() or line.startswith("#"): continue
        f = line.rstrip("\n").split("|")
        if len(f) != 11 or f[0] not in ABBR:
            errs.append(f"line {no}: malformed row"); continue
        d, name, fl, fmax, biz, era, renew, ses, tags, vibe, conf = f
        who = f"{ABBR[d]}/{name}"
        r = ids.get((ABBR[d], norm(name)))
        if r is None: errs.append(f"{who}: no such mahalle"); continue
        if r["id"] in seen: errs.append(f"{who}: listed twice")
        seen.add(r["id"])
        bad_tags = [t for t in tags.split() if t[:-1] not in TAGS or t[-1] not in "0123"]
        if (bad_tags or not set(era.split("/")) <= ERAS or renew not in "012" or conf not in ("h", "m", "l")
                or not 1 <= float(ses) <= 5 or not 0 < float(fl) <= float(fmax)):
            errs.append(f"{who}: field out of range {bad_tags or ''}".rstrip())
        if len(vibe.split()) < MIN_WORDS: errs.append(f'{who}: description too short: "{vibe}"')
        errs += [f'{who}: "{vibe}" {e}' for e in check_text(vibe, polys[r["id"]], places)]
    for r in base:       # the same rule as 02_features.py: industrial zones and villages get a fixed description
        pop, area = r["pop2023"] or 0, r["area_km2"]
        dens = pop / area if area else 0
        rural = r["pop2023"] is not None and ((pop < 1500 and dens < 150) or (pop < 3000 and dens < 60))
        if r["id"] not in seen and not r["osb"] and not rural: errs.append(f"{r['district']}/{r['name']}: no description")
    return len(seen), errs


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=ROOT / "data" / "estimates.psv")
    a = ap.parse_args()
    n, errs = check(a.file, load_json(BUILD / "base.json"), load_json(ROOT / "data" / "rail.json"),
                    load_json(ROOT / "data" / "ankara" / "areas.json")["areas"])
    print("\n".join(errs))
    print(f"{'FAIL' if errs else 'OK'}: {n} hand rows checked, {len(errs)} problems")
    sys.exit(1 if errs else 0)
