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
from geom_pack import bucket_id, num_buckets, pack_polygons, pack_rail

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
HT = load_json(ROOT / "data" / "ankara" / "heights.json") if (ROOT / "data" / "ankara" / "heights.json").exists() else {}   # pipeline/world/w_height.py --ankara
for p_ in (f["properties"] for f in feats):
    h_ = HT.get(p_["id"])
    if h_ and h_[0] is not None: p_["ht"] = {"m": h_[0], "m90": h_[1]}      # GHS-BUILT-H 2018 average building height, same as the other cities
from walk_values import walk_values
WALK_M = walk_values("ankara")
for p_ in (f["properties"] for f in feats): p_["urban"].update(WALK_M.get(p_["id"], {}))      # pipeline/world/w_junctions.py and w_reach.py, same rules as the other cities
def is_res(p): return not p.get("osb") and not p.get("institutional") and (p.get("pop2023") or 0) > 0
from walk_scores import foot
for p_ in (f["properties"] for f in feats):
    if sc := foot(p_["urban"].get("reach"), p_.get("pop2023"), is_res(p_)): p_["foot"] = sc                    # errands and discovery scores, docs/walking.md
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
    "rail": [{**r, "chip": {"B": "Başkentray", "T": r["name"]}.get(r["id"], r["id"])} for r in out["rail"]],   # chip: short label for line badges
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
# --- world-layout keys, added next to the Ankara-specific ones so the one city program (site/ui/city-core.js) loads
# Ankara like every other city. Same names as pipeline/world/w_build.py writes: u.g/pop/res/centre_km, city{}, m{}, land.passes.
ank_map["u"].update({"g": ank_map["u"]["d"], "pop": ank_map["u"]["pop2023"], "centre_km": ank_map["u"]["dist_kizilay_km"],
                     "res": [1 if is_res(p) else 0 for p in props]})
EL_OUT = ANK / "el"
EL_OUT.mkdir(exist_ok=True)
rev = list(reversed(EL["elections"]))
n_el = max(1, len(EL["m"]))
sub = []
for e in rev:
    tot = defaultdict(float)
    for m in EL["m"].values():
        if e["id"] in m:
            for k, v in m[e["id"]][2].items(): tot[k] += v
    for k, _ in sorted(((k, v) for k, v in tot.items() if v / n_el >= 3), key=lambda x: -x[1]):
        sub.append([f"{e['id']}|{k}", f"{e['label']}: {k}"])
# "Data & honesty" text: i18n keys (site/i18n/locales/*/ankara.json), rendered by the one city page in this order
ABOUT = {
 "title": "ankara.what_s_measured_and_what_s_guessed",
 "intro": "ankara.each_layer_is_tagged_measured_model_or_e",
 "sections": [
  {
   "h": "ankara.measured",
   "items": [
    "ankara.boundaries_ankara_b_y_k_ehir_belediyesi_",
    "ankara.population_t_i_k_adnks_31_dec_2023_by_ma",
    "ankara.voters_and_elections_ysk_ballot_box_data",
    "ankara.building_heights_where_a_mahalle_has_at_",
    "ankara.land_heat_and_hazards_are_measured_heigh",
    "ankara.walkability_averages_five_percentiles_in",
    "ankara.median_age_and_share_aged_65_are_estimat",
    "ankara.under_18_share_1_2023_voters_population_",
    "ankara.every_vote_since_2009_15_elections_and_r",
    "ankara.buildings_and_earthquake_codes_abb_build",
    "ankara.bus_stops_are_ego_s_own_list_of_10_351_s",
    "ankara.streets_and_buildings_openstreetmap_odbl",
    "atlas.about.li.junctions",
    "atlas.about.li.reach",
    "atlas.reach.compare",
    "ankara.amenities_osm_s_shops_and_services_are_t"
   ]
  },
  {
   "h": "ankara.model",
   "items": [
    "ankara.rail_stations_and_track_come_from_openst",
    "ankara.commute_walk_80_m_min_or_a_feeder_bus_be",
    "ankara.where_people_live_each_mahalle_s_t_i_k_p",
    "ankara.when_dikimevi_natoyolu_opens_the_same_co",
    "ankara.rent_and_sale_per_m_district_averages_em"
   ]
  },
  {
   "h": "ankara.estimate_written_by_claude",
   "items": [
    "ankara.floors_where_osm_coverage_is_thin_buildi",
    "ankara.resident_mix_blends_those_hand_tags_60_w",
    "ankara.university_degree_graduate_degree_middle",
    "ankara.newcomers_since_2019_measured_net_growth",
    "ankara.archetype_scores_are_formulas_over_all_o"
   ]
  },
  {
   "h": "atlas.tabs.explore",
   "items": [],
   "p": [
    "ankara.the_explore_tab_plots_any_number_against"
   ]
  }
 ]
}
ABOUT["built"] = out["built"]
ank_map["city"] = {
    "name": "Ankara", "country": "Türkiye", "centre": [32.8545, 39.9207], "centre_name": "Kızılay", "unit": "mahalle", "group": "District",
    "source": "TÜİK ADNKS 2023 mahalle population; YSK election results (hamikumbasar/turkiye-secim-haritasi, CC BY-SA 4.0); ABB building and bus-stop data; OpenStreetMap",
    "lang": "tr", "notes": [], "slug": "ankara", "census": "TÜİK", "fields": [], "city_avg": {}, "field_max": {}, "heat_passes": [],
    "rail": True, "elections": True, "local_tag": "estimates + records", "pop_label": None, "buckets": n_buckets,
    "heat_min_passes": 4, "vhist_ids": [e["id"] for e in EL_IDS], "about": ABOUT, "ext": ["age", "political_history", "rent"], "elections_url": "../elections.json", "atlas_url": "../atlas.json", "atlas_key": "mahalle",
    "el_meta": {"elections": EL["elections"], "derived": [], "has_turnout": any(r[0] is not None for m in EL["m"].values() for r in m.values()), "sub": sub},
}
el_b = defaultdict(lambda: {"m": {}})
for p in props:
    if p["id"] in EL["m"]: el_b[bucket_id(p["id"], n_buckets)]["m"][p["id"]] = EL["m"][p["id"]]
for bkt in {bucket_id(p["id"], n_buckets) for p in props}:
    dump_json({"elections": EL["elections"], "derived": [], "colors": {}, "series": None, "source": None, "m": el_b[bkt]["m"], "d": {}}, EL_OUT / f"{bkt}.json", separators=(",", ":"), sort_keys=True)

def world_keys(p):
    u, a, h = p.get("urban") or {}, p.get("access") or {}, p.get("hazard") or {}
    m = {k: u[k] for k in ("cover", "fp_med", "inter_km2", "junc_km2", "junc_n", "built_km2", "reach", "green_pct", "green_pc", "poi", "poi_near", "bldg") if u.get(k) is not None}
    m.update({k: a[k] for k in ("rail800", "bus300", "ess800") if a.get(k) is not None})
    if h.get("road100") is not None: m["road100"] = h["road100"]
    out = {"m": m}
    if p.get("land"): out["land"] = {**p["land"], "passes": p["land"].get("heat_passes")}
    return out

rail_obj = {"lines": [{"id": r["id"], "name": r["name"], "ref": r["id"], "mode": r["mode"], "color": r["color"], "status": r["status"],
                      "geometry": r["geometry"], "stops": r["stations"]} for r in out["rail"]]}
dump_json(rail_obj, ANK / "rail.json", separators=(",", ":"), sort_keys=True)
dump_json(pack_rail(rail_obj), ANK / "rail-q.json", separators=(",", ":"), sort_keys=True)
dump_json(ank_map, ANK / "map.json", separators=(",", ":"), sort_keys=True)

metrics = {p["id"]: {**{k: v for k, v in p.items() if k not in CORE_KEYS and k not in PROFILE_ONLY_KEYS}, **world_keys(p)} for p in props}
dump_json(metrics, ANK / "metrics.json", separators=(",", ":"), sort_keys=True)

prof_dir = ANK / "profiles"
prof_dir.mkdir(exist_ok=True)
buckets = defaultdict(dict)
for p in props:
    bkt = bucket_id(p["id"], n_buckets)
    buckets[bkt][p["id"]] = {**{k: v for k, v in p.items() if k not in CORE_KEYS}, **world_keys(p)}
for bkt, payload in buckets.items():
    dump_json(payload, prof_dir / f"{bkt}.json", separators=(",", ":"), sort_keys=True)

print("atlas.json", (OUT / "atlas.json").stat().st_size // 1024, "KB;",
      "elections.json", (OUT / "elections.json").stat().st_size // 1024, "KB;",
      "ankara/map.json", (ANK / "map.json").stat().st_size // 1024, "KB")

from reach_poi import main as _reach_poi
_reach_poi(ANK)
