"""Step 3: simplify geometry and write the site's data files.

OUT/atlas.json           mahalle polygons with every per-mahalle field (download / compatibility)
OUT/elections.json       all 15 votes since 2009 per mahalle, loaded by the page on demand
OUT/ankara/map.json      compact quantized map + core unit table for fast initial paint
OUT/ankara/metrics.json  remaining per-unit layer/explore/compare metrics, loaded on demand
OUT/ankara/profiles/     bucketed full mahalle profile records (~45 mahalle per file)
"""
from collections import defaultdict
import os
from pathlib import Path
from shapely.geometry import shape
from shapely.ops import unary_union
from common import *
from geom_pack import bucket_id, num_buckets, pack_polygons

_env_out = os.environ.get("ATLAS_OUT_DIR")
OUT = (Path(_env_out) if Path(_env_out).is_absolute() else ROOT / _env_out) if _env_out else (ROOT / "dist")
OUT.mkdir(parents=True, exist_ok=True)
ANK = OUT / "ankara"
ANK.mkdir(parents=True, exist_ok=True)

base = {r["id"]: r for r in load_json(BUILD / "base.json")}
F = load_json(BUILD / "features.json")
rail = load_json(ROOT / "data" / "rail.json")
DET = load_json(BUILD / "details.json")
EL_IDS = load_json(BUILD / "elections.json")["elections"]
ST = load_json(BUILD / "stations.json")

feats, by_d = [], {}
for f in F["features"]:
    g = shape(base[f["id"]]["geometry"])
    by_d.setdefault(f["district"], []).append(g)
    s = g.simplify(0.00012, preserve_topology=True)
    gm = ensure_valid_polygonal(s)
    det = DET[f["id"]]
    vh = det["pol"].get("voters", {})
    det["vhist"] = [vh.get(e["id"]) for e in EL_IDS]                     # registered voters at every vote, compact
    det["pol"] = {k: v for k, v in det["pol"].items() if k != "voters"}   # full results live in elections.json
    feats.append({"type": "Feature", "geometry": gm,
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
    u = unary_union(gs).buffer(0.0002).buffer(-0.0002).simplify(0.0004, preserve_topology=True)
    c = u.representative_point()
    gm = ensure_valid_polygonal(u)
    dists.append({"type": "Feature", "geometry": gm,
                  "properties": {"name": d, "lat": round(c.y, 5), "lon": round(c.x, 5)}})

out = {"mahalle": {"type": "FeatureCollection", "features": feats},
       "districts": {"type": "FeatureCollection", "features": dists},
       "rail": rail["lines"], "stations": ST["stations"], "lines_pop": ST["lines"], "cover": ST["cover"],
       "archetypes": F["archetypes"], "eras": F["eras"], "dests": F["dests"],
       "built": "2026-12-14"}
dump_json(out, OUT / "atlas.json", separators=(",", ":"), sort_keys=True)
EL = load_json(BUILD / "elections.json")
dump_json(EL, OUT / "elections.json", separators=(",", ":"), sort_keys=True)

# Split outputs for fast initial load
CORE_KEYS = {"id", "name", "district", "pop2023", "density", "area_km2", "dist_kizilay_km", "osb", "institutional", "rural"}
PROFILE_ONLY_KEYS = {"desc", "story", "similar"}
groups = sorted({p["district"] for p in props})
g_idx = {g: i for i, g in enumerate(groups)}
n_buckets = num_buckets(len(props))

ank_map = {
    "built": out["built"],
    "buckets": n_buckets,
    "groups": groups,
    "districts": {
        "pack": pack_polygons([d["geometry"] for d in dists]),
        "meta": [d["properties"] for d in dists],
    },
    "rail": out["rail"],
    "stations": out["stations"],
    "lines_pop": out["lines_pop"],
    "cover": out["cover"],
    "archetypes": out["archetypes"],
    "eras": out["eras"],
    "dests": out["dests"],
    "geom": pack_polygons([f["geometry"] for f in feats]),
    "u": {
        "id": [p["id"] for p in props],
        "name": [p["name"] for p in props],
        "d": [g_idx[p["district"]] for p in props],
        "pop2023": [p.get("pop2023") for p in props],
        "density": [p.get("density") for p in props],
        "area_km2": [p.get("area_km2") for p in props],
        "dist_kizilay_km": [p.get("dist_kizilay_km") for p in props],
        "osb": [1 if p.get("osb") else 0 for p in props],
        "institutional": [1 if p.get("institutional") else 0 for p in props],
        "rural": [1 if p.get("rural") else 0 for p in props],
    },
}
dump_json(ank_map, ANK / "map.json", separators=(",", ":"), sort_keys=True)

metrics = {p["id"]: {k: v for k, v in p.items() if k not in CORE_KEYS and k not in PROFILE_ONLY_KEYS} for p in props}
dump_json(metrics, ANK / "metrics.json", separators=(",", ":"), sort_keys=True)

prof_dir = ANK / "profiles"
prof_dir.mkdir(exist_ok=True)
buckets = defaultdict(dict)
for p in props:
    bkt = bucket_id(p["id"], n_buckets)
    buckets[bkt][p["id"]] = {k: v for k, v in p.items() if k not in CORE_KEYS}
for bkt, payload in buckets.items():
    dump_json(payload, prof_dir / f"{bkt}.json", separators=(",", ":"), sort_keys=True)

print("atlas.json", (OUT / "atlas.json").stat().st_size // 1024, "KB;",
      "elections.json", (OUT / "elections.json").stat().st_size // 1024, "KB;",
      "ankara/map.json", (ANK / "map.json").stat().st_size // 1024, "KB")
