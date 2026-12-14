"""Step 3: simplify geometry and write the site's data files.

site/atlas.json      mahalle polygons with every per-mahalle field (features.json + details.json), rail, stations
site/elections.json  all 15 votes since 2009 per mahalle, loaded by the page on demand
"""
from shapely.geometry import shape, mapping
from shapely.ops import unary_union
from common import *

base = {r["id"]: r for r in load_json(BUILD / "base.json")}
F = load_json(BUILD / "features.json")
rail = load_json(ROOT / "data" / "rail.json")
DET = load_json(BUILD / "details.json")
EL_IDS = load_json(BUILD / "elections.json")["elections"]
ST = load_json(BUILD / "stations.json")
SITE = ROOT / "site"; SITE.mkdir(exist_ok=True)

def rnd(c):
    if isinstance(c[0], (float, int)):
        return [round(c[0], 5), round(c[1], 5)]
    return [rnd(x) for x in c]

feats, by_d = [], {}
for f in F["features"]:
    g = shape(base[f["id"]]["geometry"])
    by_d.setdefault(f["district"], []).append(g)
    s = g.simplify(0.00012, preserve_topology=True)
    gm = mapping(s)
    det = DET[f["id"]]
    vh = det["pol"].get("voters", {})
    det["vhist"] = [vh.get(e["id"]) for e in EL_IDS]                     # registered voters at every vote, compact
    det["pol"] = {k: v for k, v in det["pol"].items() if k != "voters"}   # full results live in elections.json
    feats.append({"type": "Feature", "geometry": {"type": gm["type"], "coordinates": rnd(gm["coordinates"])},
                  "properties": {**f, **det}})
from age import estimate as estimate_age
from derived import walkability, similar
props = [f["properties"] for f in feats]
for i, a in estimate_age(props).items(): next(p for p in props if p["id"] == i)["age"] = a
WALK, SIM = walkability(props), similar(props)
for p in props:
    if p["id"] in WALK: p["walk"] = WALK[p["id"]]
    if p["id"] in SIM: p["similar"] = SIM[p["id"]]
from describe import describe_all
DESC = describe_all([f["properties"] for f in feats])
for f in feats: f["properties"]["desc"] = DESC[f["properties"]["id"]]
dists = []
for d, gs in by_d.items():
    u = unary_union(gs).buffer(0.0002).buffer(-0.0002).simplify(0.0004)
    c = u.representative_point()
    gm = mapping(u)
    dists.append({"type": "Feature", "geometry": {"type": gm["type"], "coordinates": rnd(gm["coordinates"])},
                  "properties": {"name": d, "lat": c.y, "lon": c.x}})

out = {"mahalle": {"type": "FeatureCollection", "features": feats},
       "districts": {"type": "FeatureCollection", "features": dists},
       "rail": rail["lines"], "stations": ST["stations"], "lines_pop": ST["lines"], "cover": ST["cover"],
       "archetypes": F["archetypes"], "eras": F["eras"], "dests": F["dests"],
       "built": "2026-12-14"}
dump_json(out, SITE / "atlas.json", separators=(",", ":"))
EL = load_json(BUILD / "elections.json")
dump_json(EL, SITE / "elections.json", separators=(",", ":"))
print("atlas.json", (SITE / "atlas.json").stat().st_size // 1024, "KB;",
      "elections.json", (SITE / "elections.json").stat().st_size // 1024, "KB")
