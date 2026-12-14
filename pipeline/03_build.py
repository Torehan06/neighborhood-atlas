"""Step 3: simplify geometry and write the site's data file (site/atlas.json)."""
from shapely.geometry import shape, mapping
from shapely.ops import unary_union
from common import *

base = {r["id"]: r for r in load_json(BUILD / "base.json")}
F = load_json(BUILD / "features.json")
rail = load_json(ROOT / "data" / "rail.json")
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
    feats.append({"type": "Feature", "geometry": {"type": gm["type"], "coordinates": rnd(gm["coordinates"])},
                  "properties": f})
dists = []
for d, gs in by_d.items():
    u = unary_union(gs).buffer(0.0002).buffer(-0.0002).simplify(0.0004)
    c = u.representative_point()
    gm = mapping(u)
    dists.append({"type": "Feature", "geometry": {"type": gm["type"], "coordinates": rnd(gm["coordinates"])},
                  "properties": {"name": d, "lat": c.y, "lon": c.x}})

out = {"mahalle": {"type": "FeatureCollection", "features": feats},
       "districts": {"type": "FeatureCollection", "features": dists},
       "rail": rail["lines"], "archetypes": F["archetypes"], "eras": F["eras"], "dests": F["dests"],
       "built": "2026-12-14"}
dump_json(out, SITE / "atlas.json", separators=(",", ":"))
print("atlas.json", (SITE / "atlas.json").stat().st_size // 1024, "KB")
