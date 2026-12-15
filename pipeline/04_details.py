"""Step 4: the detail layers: politics 2009–2024, transit access and urban form.

Inputs : data/build/base.json, data/build/features.json, data/rail.json,
         data/osm/{buildings,pois,intersections}.csv.gz, data/osm/green.json.gz, data/abb/ (EGO stops, building codes),
         data/raw/secim/*.json (15 YSK votes, mahalle level)
Outputs: data/build/details.json    {mahalle id: {...}}   merged into site/atlas.json by 03_build.py
         data/build/stations.json   residents around each station
         data/build/elections.json  every vote per mahalle (site/elections.json, loaded on demand)

Residents are placed on OSM building footprints: a mahalle's TÜİK population is spread over its
residential-looking buildings in proportion to footprint area (no floors: most buildings have no
levels tag). Distances are straight lines. Both are stated on the site.
"""
import csv, gzip, json, math, sys
import numpy as np
import shapely
from shapely.geometry import shape
from shapely.strtree import STRtree
from pyproj import Transformer
from common import *

OSM = ROOT / "data" / "osm"
fwd = Transformer.from_crs(4326, 32636, always_xy=True)
def xy(lon, lat):
    x, y = fwd.transform(np.asarray(lon, float), np.asarray(lat, float))
    return np.column_stack([x, y])

base = load_json(BUILD / "base.json")
feats = {f["id"]: f for f in load_json(BUILD / "features.json")["features"]}
rail = load_json(ROOT / "data" / "rail.json")
geoms = [shape(r["geometry"]) for r in base]
gm = [shapely.transform(g, lambda c: xy(c[:, 0], c[:, 1])) for g in geoms]   # metres
tree = STRtree(geoms)
area_km2 = np.array([r["area_km2"] for r in base])
pop = np.array([r["pop2023"] or 0 for r in base], float)

def owner_of(lat, lon):
    own = np.full(len(lat), -1)
    pi, gi = tree.query(shapely.points(lon, lat), predicate="within")
    own[pi] = gi
    return own

def read_csv(name):
    with gzip.open(OSM / name, "rt", encoding="utf-8") as f:
        return list(csv.DictReader(f))

# ---------------------------------------------------------------- residents on building footprints
NONRES = set("""industrial warehouse commercial retail office mosque church synagogue religious school university college
kindergarten hospital clinic garage garages shed roof hangar service transformer_tower kiosk stadium sports_hall
sports_centre grandstand public civic government train_station transportation parking greenhouse barn stable cowshed
farm_auxiliary ruins toilets hotel fire_station police military prison bunker water_tower silo storage_tank tent
container carport bridge gatehouse pavilion construction manufacture factory supermarket""".split())
B = read_csv("buildings.csv.gz")
b_lat = np.array([float(r["lat"]) for r in B]); b_lon = np.array([float(r["lon"]) for r in B])
b_area = np.array([float(r["area"] or 0) for r in B])
b_kind = [r.get("building", "") for r in B]
b_own = owner_of(b_lat, b_lon)
b_xy = xy(b_lon, b_lat)
res = np.array([(k not in NONRES) and 30 <= a <= 20000 for k, a in zip(b_kind, b_area)])

ABB = ROOT / "data" / "abb"
# buildings by the earthquake code they were built under (ABB building report, one row per ABB mahalle)
with open(ABB / "bina_donemi.csv", encoding="utf-8") as fh:
    BD = list(csv.DictReader(fh))
bd_own = owner_of(np.array([float(r["lat"]) for r in BD]), np.array([float(r["lon"]) for r in BD]))
code = {}
for r, o in zip(BD, bd_own):
    if o < 0: continue
    n = [int(r[k]) for k in ("toplambina", "y98Oncesi", "y98eGore", "y2007Oncesi", "y2007yeGore", "y2018eGore")]
    c = code.setdefault(o, [0, 0, 0])
    c[0] += n[0]; c[1] += n[1] + n[2] + n[3]; c[2] += n[5]

# OSM building completeness: OSM buildings / ABB's official building count
osm_n = np.bincount(b_own[b_own >= 0], minlength=len(base))
complete = np.array([min(1.0, osm_n[i] / code[i][0]) if code.get(i, [0])[0] >= 20 else 1.0 for i in range(len(base))])

# resident weight per building, by footprint area. Where OSM lacks buildings that ABB counts, the share of residents
# living in the missing ones (1 - completeness) is spread evenly over the mahalle; no usable buildings → all on the grid
w_xy, w_wt, w_own = [], [], []
for i, r in enumerate(base):
    if pop[i] <= 0: continue
    m = (b_own == i) & res
    on_b = complete[i] if m.sum() >= 5 else 0.0
    if on_b > 0:
        a = b_area[m]; w_xy.append(b_xy[m]); w_wt.append(on_b * pop[i] * a / a.sum()); w_own.append(np.full(m.sum(), i))
    if on_b < 1:
        g = gm[i]; minx, miny, maxx, maxy = g.bounds; step = max(math.sqrt(g.area / 200), 30)
        P = np.array([(x, y) for x in np.arange(minx + step / 2, maxx, step) for y in np.arange(miny + step / 2, maxy, step)])
        P = P[shapely.contains_xy(g, P[:, 0], P[:, 1])] if len(P) else P
        if not len(P): c = g.representative_point(); P = np.array([[c.x, c.y]])
        w_xy.append(P); w_wt.append(np.full(len(P), (1 - on_b) * pop[i] / len(P))); w_own.append(np.full(len(P), i))
R_xy = np.vstack(w_xy); R_wt = np.concatenate(w_wt); R_own = np.concatenate(w_own)
print(f"residents placed on {len(R_xy):,} points ({res.sum():,} residential-looking buildings of {len(B):,})")

def nearest_dist(targets_xy, pts=R_xy):
    if not len(targets_xy): return np.full(len(pts), np.inf)
    t = STRtree(shapely.points(targets_xy[:, 0], targets_xy[:, 1]))
    _, d = t.query_nearest(shapely.points(pts[:, 0], pts[:, 1]), return_distance=True, all_matches=False)
    return d

def share_within(dist, r):
    """per mahalle: share of residents with dist <= r, in %"""
    ok = np.bincount(R_own, weights=R_wt * (dist <= r), minlength=len(base))
    tot = np.bincount(R_own, weights=R_wt, minlength=len(base))
    return np.where(tot > 0, 100 * ok / np.maximum(tot, 1e-9), np.nan)

# ---------------------------------------------------------------- transit access
st_rows = []
for L in rail["lines"]:
    for n, la, lo in L["stations"]:
        st_rows.append((L["id"], L["status"], n, la, lo))
st_xy_all = xy([s[4] for s in st_rows], [s[3] for s in st_rows])
open_m = np.array([s[1] == "open" for s in st_rows])
built_m = np.array([s[1] in ("open", "construction") for s in st_rows])
d_rail = nearest_dist(st_xy_all[open_m]); d_rail_b = nearest_dist(st_xy_all[built_m])
# bus stops: EGO's own list (ABB GIS), not OSM, whose stop mapping is thin in Sincan, Etimesgut and Pursaklar
with gzip.open(ABB / "ego_stops.csv.gz", "rt", encoding="utf-8") as fh:
    S = list(csv.DictReader(fh))
bs_xy = xy([float(r["lon"]) for r in S], [float(r["lat"]) for r in S])
bs_own = owner_of(np.array([float(r["lat"]) for r in S]), np.array([float(r["lon"]) for r in S]))
d_bus = nearest_dist(bs_xy)

# stations: residents within 800 / 1500 m (straight line), interchanges merged by name + proximity
stations = {}
for (lid, status, n, la, lo), p in zip(st_rows, st_xy_all):
    k = next((k for k, s in stations.items() if s["n"] == n and math.dist(s["_xy"], p) < 400), None)
    if k is None:
        k = len(stations); stations[k] = {"n": n, "l": [], "la": round(la, 5), "lo": round(lo, 5), "s": status, "_xy": p}
    stations[k]["l"].append(lid)
    if status == "open": stations[k]["s"] = "open"
own_st = owner_of(np.array([s["la"] for s in stations.values()]), np.array([s["lo"] for s in stations.values()]))
st_out = []
for (k, s), o in zip(stations.items(), own_st):
    d = np.sqrt(((R_xy - s["_xy"]) ** 2).sum(1))
    st_out.append({"n": s["n"], "l": sorted(set(s["l"])), "s": s["s"], "la": s["la"], "lo": s["lo"],
                   "m": base[o]["id"] if o >= 0 else None,
                   "p800": int(round(R_wt[d <= 800].sum(), -1)), "p1500": int(round(R_wt[d <= 1500].sum(), -1))})
lines_pop = {}
for L in rail["lines"]:
    sx = xy([s[2] for s in L["stations"]], [s[1] for s in L["stations"]])
    lines_pop[L["id"]] = int(round(R_wt[nearest_dist(sx) <= 800].sum(), -1))
tot_pop = R_wt.sum()
cover = {"open": round(100 * R_wt[d_rail <= 800].sum() / tot_pop, 1),
         "built": round(100 * R_wt[d_rail_b <= 800].sum() / tot_pop, 1),
         "bus300": round(100 * R_wt[d_bus <= 300].sum() / tot_pop, 1)}
print("residents within 800 m of rail:", cover, "per line:", lines_pop)

# ---------------------------------------------------------------- amenities (POIs)
GROUPS = {
    "food":     lambda k, v: k == "amenity" and v in ("restaurant", "fast_food", "cafe", "bar", "pub", "food_court", "ice_cream", "biergarten"),
    "cafe":     lambda k, v: k == "amenity" and v == "cafe",
    "grocery":  lambda k, v: k == "shop" and v in ("supermarket", "convenience", "greengrocer", "bakery", "butcher", "deli", "grocery", "dairy", "pastry"),
    "shops":    lambda k, v: k == "shop",
    "pharmacy": lambda k, v: (k == "amenity" and v == "pharmacy") or (k == "healthcare" and v == "pharmacy"),
    "school":   lambda k, v: k == "amenity" and v in ("school", "kindergarten"),
    "health":   lambda k, v: (k == "amenity" and v in ("hospital", "clinic", "doctors", "dentist")) or (k == "healthcare" and v != "pharmacy"),
    "worship":  lambda k, v: k == "amenity" and v == "place_of_worship",
    "culture":  lambda k, v: (k == "amenity" and v in ("library", "theatre", "cinema", "arts_centre", "community_centre")) or (k == "tourism" and v in ("museum", "gallery")),
    "library":  lambda k, v: k == "amenity" and v == "library",
    "cinema":   lambda k, v: k == "amenity" and v == "cinema",
    "theatre":  lambda k, v: k == "amenity" and v == "theatre",
    "museum":   lambda k, v: k == "tourism" and v == "museum",
    "bank":     lambda k, v: k == "amenity" and v in ("bank", "atm"),
    "sport":    lambda k, v: k == "leisure" and v in ("sports_centre", "fitness_centre", "pitch", "swimming_pool", "stadium", "sports_hall"),
}
DIV_GROUPS = ["food", "grocery", "pharmacy", "school", "health", "worship", "culture", "bank", "sport"]   # + other shops
Pq = read_csv("pois.csv.gz")
p_lat = np.array([float(r["lat"]) for r in Pq]); p_lon = np.array([float(r["lon"]) for r in Pq])
p_own = owner_of(p_lat, p_lon); p_xy = xy(p_lon, p_lat)
p_kv = [tuple(r["cat"].split(":", 1)) for r in Pq]
grp_mask = {g: np.array([fn(k, v) for k, v in p_kv]) for g, fn in GROUPS.items()}
poi_counts = {g: np.bincount(p_own[(p_own >= 0) & m], minlength=len(base)) for g, m in grp_mask.items()}
poi_total = np.bincount(p_own[p_own >= 0], minlength=len(base))

# Overture places (fetch_overture.py): far fuller than OSM for shops and services, but noisier. Each group is counted
# in both sources and the higher count is kept; for distances, places from either source count.
NOT_GROCERY = {"liquor_store", "tobacco_shop", "vitamin_and_supplement_store"}
GROCER_EATS = {"bakery", "delicatessen", "cheese_shop"}
OV_GROUPS = {
    "food":     lambda r: r["root"] == "food_and_drink" and r["primary"] not in GROCER_EATS,
    "cafe":     lambda r: r["primary"] in ("cafe", "coffee_shop", "tea_room"),
    "grocery":  lambda r: (r["basic"] == "food_and_beverage_store" and r["primary"] not in NOT_GROCERY)
                          or r["basic"] == "convenience_store" or r["primary"] in GROCER_EATS,
    "shops":    lambda r: r["root"] == "shopping",
    "pharmacy": lambda r: r["basic"] == "pharmacy_and_drug_store" or r["primary"] == "pharmacy",
    "school":   lambda r: r["primary"] in ("elementary_school", "school", "preschool", "high_school", "middle_school",
                                           "private_school", "day_care_preschool", "kindergarten"),
    "health":   lambda r: r["root"] == "health_care" and r["basic"] != "pharmacy_and_drug_store",
    "worship":  lambda r: r["basic"].endswith("place_of_worship"),
    "culture":  lambda r: r["primary"] in ("library", "movie_theater", "drive_in_theater", "theatre_venue", "performing_arts_venue")
                          or "museum" in r["primary"] or r["basic"] in ("art_gallery", "cultural_center", "community_center"),
    "library":  lambda r: r["primary"] == "library",
    "cinema":   lambda r: r["primary"] in ("movie_theater", "drive_in_theater"),
    "theatre":  lambda r: r["primary"] in ("theatre_venue", "performing_arts_venue"),
    "museum":   lambda r: "museum" in r["primary"],
    "bank":     lambda r: r["primary"] in ("atm", "bank", "bank_or_credit_union") or r["basic"] in ("atm", "bank_or_credit_union"),
    "sport":    lambda r: r["basic"] in ("gym", "fitness_studio", "sport_or_fitness_facility", "stadium_arena", "swimming_pool"),
}
assert set(OV_GROUPS) == set(GROUPS)
with gzip.open(ROOT / "data" / "overture" / "places.csv.gz", "rt", encoding="utf-8") as fh:
    OV = list(csv.DictReader(fh))
o_lat = np.array([float(r["lat"]) for r in OV]); o_lon = np.array([float(r["lon"]) for r in OV])
o_own = owner_of(o_lat, o_lon); o_xy = xy(o_lon, o_lat)
o_mask = {g: np.array([fn(r) for r in OV]) for g, fn in OV_GROUPS.items()}
o_any = np.any(np.vstack(list(o_mask.values())), 0)
o_counts = {g: np.bincount(o_own[(o_own >= 0) & m], minlength=len(base)) for g, m in o_mask.items()}
o_total = np.bincount(o_own[(o_own >= 0) & o_any], minlength=len(base))

# Rarer places are merged across the two sources: every OSM place counts, and an Overture place counts unless one of
# the same kind (from OSM, or an Overture place already kept) is within MERGE_M metres. Dense kinds (food, shops, banks, clinics...) sit a few metres apart on
# commercial streets, where merging would fuse real neighbours, so those keep the higher of the two counts.
MERGE_M = {"worship": 60, "school": 50, "pharmacy": 20, "library": 40, "cinema": 60, "theatre": 40, "museum": 40}
NEAR_M = 500
near_tree = STRtree([g.buffer(NEAR_M) for g in gm])       # each mahalle plus 500 m around it, in metres

def count_near(pts_xy):
    if not len(pts_xy): return np.zeros(len(base), int)
    pi, gi = near_tree.query(shapely.points(pts_xy[:, 0], pts_xy[:, 1]), predicate="within")
    return np.bincount(gi, minlength=len(base))

def merged(g):
    cand = np.vstack([p_xy[grp_mask[g]], o_xy[o_mask[g]]])          # OSM first, so its position wins
    own = np.concatenate([p_own[grp_mask[g]], o_own[o_mask[g]]])
    n_osm = int(grp_mask[g].sum())
    keep = list(range(n_osm))
    for k in range(n_osm, len(cand)):
        x, y = cand[k]
        if keep:
            kx = cand[keep]
            if (((kx[:, 0] - x) ** 2 + (kx[:, 1] - y) ** 2) < MERGE_M[g] ** 2).any(): continue
        keep.append(k)
    keep = np.array(keep, int)
    return np.bincount(own[keep][own[keep] >= 0], minlength=len(base)), count_near(cand[keep]), len(keep)

amen_in, amen_near, merged_tot = {}, {}, {}
for g in GROUPS:
    if g in MERGE_M:
        amen_in[g], amen_near[g], merged_tot[g] = merged(g)
    else:
        amen_in[g] = np.maximum(poi_counts[g], o_counts[g])
        amen_near[g] = np.maximum(count_near(p_xy[grp_mask[g]]), count_near(o_xy[o_mask[g]]))
print("merged rare amenities (OSM, Overture, merged):", {g: (int(grp_mask[g].sum()), int(o_mask[g].sum()), merged_tot[g]) for g in MERGE_M})

# ---------------------------------------------------------------- green space, streets
with gzip.open(OSM / "green.json.gz", "rt", encoding="utf-8") as f:
    green = json.load(f)["features"]
g_geoms = [shapely.make_valid(shape(f["geometry"])) for f in green]
g_union = shapely.union_all(g_geoms) if g_geoms else None
g_union_m = shapely.transform(g_union, lambda c: xy(c[:, 0], c[:, 1])) if g_union is not None else None
d_park = np.full(len(R_xy), np.inf)
if g_geoms:
    gm_parks = [shapely.transform(g, lambda c: xy(c[:, 0], c[:, 1])) for g in g_geoms]
    gm_parks = [g for g in gm_parks if g.area >= 1000]          # pocket greens under 0.1 ha don't count as a park
    t = STRtree(gm_parks)
    _, d_park = t.query_nearest(shapely.points(R_xy[:, 0], R_xy[:, 1]), return_distance=True, all_matches=False)
I = read_csv("intersections.csv.gz")
i_own = owner_of(np.array([float(r["lat"]) for r in I]), np.array([float(r["lon"]) for r in I]))
inter_n = np.bincount(i_own[i_own >= 0], minlength=len(base))

# everyday essentials within 800 m: grocery, pharmacy, school, park, and a bus stop or station
d_ess = {k: nearest_dist(np.vstack([p_xy[grp_mask[k]], o_xy[o_mask[k]]])) for k in ("grocery", "pharmacy", "school")}
d_ess["park"] = d_park
d_ess["transit"] = np.minimum(d_bus, d_rail)
all_ess = np.max(np.vstack([d_ess[k] for k in d_ess]), 0)

acc = {"rail800": share_within(d_rail, 800), "rail800_built": share_within(d_rail_b, 800),
       "bus300": share_within(d_bus, 300), "ess800": share_within(all_ess, 800),
       **{f"{k}800": share_within(d, 800) for k, d in d_ess.items()}}

# ---------------------------------------------------------------- hazards and roads
def lines_xy(lines):
    return [shapely.LineString(xy(np.array(l)[:, 0], np.array(l)[:, 1])) for l in lines if len(l) >= 2]

def per_mahalle_mean(d):
    w = np.bincount(R_own, weights=R_wt * d, minlength=len(base)); t = np.bincount(R_own, weights=R_wt, minlength=len(base))
    return np.where(t > 0, w / np.maximum(t, 1e-9), np.nan)

with gzip.open(OSM / "major_roads.json.gz", "rt") as fh:
    roads = lines_xy([p for _, p in json.load(fh)])
_, d_road = STRtree(roads).query_nearest(shapely.points(R_xy[:, 0], R_xy[:, 1]), return_distance=True, all_matches=False)
road100 = share_within(d_road, 100)

with gzip.open(ABB / "faults.json.gz", "rt") as fh:
    faults = lines_xy(json.load(fh))
f_tree = STRtree(faults)
_, d_fault = f_tree.query_nearest(shapely.points(R_xy[:, 0], R_xy[:, 1]), return_distance=True, all_matches=False)
fault_km = per_mahalle_mean(d_fault) / 1000
for i in range(len(base)):            # nobody placed (industrial zones): use the polygon's middle
    if np.isnan(fault_km[i]):
        c = gm[i].representative_point(); fault_km[i] = f_tree.geometries[f_tree.query_nearest(c)[0]].distance(c) / 1000

# fire-brigade flood callouts: by recorded position, else by recorded district + mahalle name
def tr_key(s):
    s = s.replace("İ", "i").replace("I", "ı").lower()
    s = s.translate(str.maketrans("çğıöşüâî", "cgiosuai"))
    return "".join(ch for ch in s if ch.isalnum())
name_ix = {(tr_key(r["district"]), tr_key(r["name"])): i for i, r in enumerate(base)}
with gzip.open(ABB / "flood_calls.csv.gz", "rt", encoding="utf-8") as fh:
    FL = list(csv.DictReader(fh))
fl_lat = np.array([float(r["lat"]) if r["lat"] else np.nan for r in FL]); fl_lon = np.array([float(r["lon"]) if r["lon"] else np.nan for r in FL])
has = ~np.isnan(fl_lat)
fl_own = np.full(len(FL), -1); fl_own[has] = owner_of(fl_lat[has], fl_lon[has])
for k in np.where(fl_own < 0)[0]:
    fl_own[k] = name_ix.get((tr_key(FL[k]["district"]), tr_key(FL[k]["mahalle"])), -1)
flood_n = np.bincount(fl_own[fl_own >= 0], minlength=len(base))
fl_years = sorted({r["year"] for r in FL if r["year"]})
print(f"flood callouts {fl_years[0]}–{fl_years[-1]}: {int((fl_own >= 0).sum()):,} of {len(FL):,} placed in an atlas mahalle;"
      f" residents within 100 m of a major road: {np.nansum(road100 * pop) / 100 / pop.sum():.1%}")

# terrain (fetch_terrain.py, Copernicus GLO-30) and summer surface heat (fetch_heat.py, Landsat), when present
def by_id(path):
    if not path.exists(): print("missing", path.name, "(run its fetch script)"); return {}
    with open(path) as fh: return {r["id"]: r for r in csv.DictReader(fh)}
TERRAIN = by_id(ROOT / "data" / "terrain" / "terrain.csv")
HEAT = by_id(ROOT / "data" / "heat" / "heat.csv")
num = lambda v, f=float: f(v) if v not in (None, "") else None

# ---------------------------------------------------------------- elections
names = load_json(RAW / "secim" / "mahalle_names_06.json")
dist_ids = {r["district_id"]: r["district_name"] for r in load_json(RAW / "yerlesimler.json")
            if r["province_name"] == "Ankara" and r["district_name"] in DISTRICTS}
ELECTIONS = [  # id, label, kind
    ("2009yerel", "2009 local (district mayor)", "local"), ("2010referandum", "2010 referendum", "ref"),
    ("2011", "2011 general", "general"), ("2014yerel", "2014 local (district mayor)", "local"),
    ("2014cb", "2014 presidential", "pres"), ("2015Haziran", "June 2015 general", "general"),
    ("2015Kasim", "Nov 2015 general", "general"), ("2017referandum", "2017 referendum", "ref"),
    ("2018", "2018 general", "general"), ("2018cb", "2018 presidential", "pres"),
    ("2019yerel", "2019 local (district mayor)", "local"), ("2023", "2023 general", "general"),
    ("2023cb1tur", "2023 presidential, round 1", "pres"), ("2023cb2tur", "2023 presidential, runoff", "pres"),
    ("2024yerel", "2024 local (district mayor)", "local"),
]
key_of = {(r["district"], r["key"]): r["id"] for r in base}
EL = {}
counts = {}
for eid, _, _ in ELECTIONS:
    fp = RAW / "secim" / f"{eid}.json"
    if not fp.exists(): sys.exit(f"missing {fp}: run pipeline/fetch_sources.sh")
    d = load_json(fp)
    for did, dname in dist_ids.items():
        for rid, v in d.get(did, {}).items():
            nm = names.get(did, {}).get(rid, {}).get("ad")
            mid = key_of.get((dname, norm(nm))) if nm else None
            if mid is None: continue
            tot = v.get("gecerliOy") or 0
            if not tot: continue
            shares = {p: round(100 * x["oy"] / tot, 1) for p, x in sorted(v["oy"].items(), key=lambda t: -t[1]["oy"])}
            turn = v.get("katilim")
            counts.setdefault(mid, {})[eid] = ballot_counts(v)
            EL.setdefault(mid, {})[eid] = [turn if turn is not None and turn <= 100 else None, v.get("secmen"), shares]

def sh(mid, eid, *parties):
    e = EL.get(mid, {}).get(eid)
    return None if not e else round(sum(e[2].get(p, 0) for p in parties), 1)

ERD = {"2010referandum": ("Evet",), "2014cb": ("Recep Tayyip Erdoğan",), "2017referandum": ("Evet",),
       "2018cb": ("Recep Tayyip Erdoğan",), "2023cb1tur": ("Recep Tayyip Erdoğan",), "2023cb2tur": ("Recep Tayyip Erdoğan",)}
CUMHUR = ("AK Parti", "MHP", "BBP")
KURD = {"2014cb": ("Selahattin Demirtaş",), "2015Haziran": ("HDP",), "2015Kasim": ("HDP",), "2018": ("HDP",), "2023": ("YEŞİL SOL",)}

# ---------------------------------------------------------------- more resident groups (estimates)
# No official education, age or occupation figures exist below province level in a form we can fetch, so these
# are indices built from what the atlas already has, scaled so the 99th percentile = 100 like the archetypes.
uni_m = np.array([k == "amenity" and v in ("university", "college") for k, v in p_kv])
d_uni = nearest_dist(p_xy[uni_m])
med_uni = np.full(len(base), np.nan)
for i in range(len(base)):
    m = R_own == i
    if m.any(): med_uni[i] = float(np.median(d_uni[m]))
def clip(x, a=0.0, b=1.0): return max(a, min(b, x))
raw = {}
for i, r in enumerate(base):
    f = feats[r["id"]]
    if (f["pop2023"] or 0) < 200 or f["osb"]:
        continue
    mx = {k: v / 100 for k, v in f["mix"].items()}
    eras = f["era"].split("/")
    ses = f["ses"]; adult = (f["adult_share"] or 0) / 100 if f["adult_share"] is not None and f["adult_share"] >= 45 else None
    uni = 0.45 * clip((ses - 1.5) / 3) + 0.3 * mx["white_collar"] + 0.15 * mx["affluent"] + 0.1 * mx["young_pros"]
    campus = 0.0 if np.isnan(med_uni[i]) else clip(1 - med_uni[i] / 3000)
    grad = 0.45 * uni + 0.35 * campus * clip((ses - 2) / 2.5) + 0.2 * clip((ses - 3) / 2)
    midage = (0.45 * (clip((adult - 0.66) / 0.18) if adult is not None else 0.4)
           + 0.3 * (1 if eras[0] in ("A", "K", "O", "V") else 0.5 if set(eras) & {"A", "K", "O", "V"} else 0)
           + 0.25 * (1 - max(mx["students"], mx["large_families"])))
    civ = 0.4 * mx["state_military"] + 0.3 * (1 if "K" in eras else 0) + 0.3 * mx["white_collar"]
    raw[r["id"]] = {"university": uni, "graduate": grad, "middle_aged": midage, "civil_servants": civ}
mix2 = {}
for k in ("university", "graduate", "middle_aged", "civil_servants"):
    vals = sorted(v[k] for v in raw.values())
    hi = vals[int(len(vals) * 0.99)] or 1
    for mid_, v in raw.items():
        mix2.setdefault(mid_, {})[k] = int(round(100 * clip(v[k] / hi)))

# ---------------------------------------------------------------- assemble
details = {}
for i, r in enumerate(base):
    mid = r["id"]; a = area_km2[i]; P = pop[i]
    mb = (b_own == i)
    fp_area = b_area[mb].sum()
    green_m2 = shapely.intersection(gm[i], g_union_m).area if g_union_m is not None else 0.0
    cnt = {g: int(amen_in[g][i]) for g in GROUPS}
    other_shops = cnt["shops"] - cnt["grocery"]
    parts = [cnt[g] for g in DIV_GROUPS] + [max(other_shops, 0)]
    tot = sum(parts)
    div = None
    if tot >= 10:
        ps = [x / tot for x in parts if x]
        div = round(-sum(p * math.log(p) for p in ps) / math.log(len(parts)), 2)
    e = EL.get(mid, {})
    turn = {k: e[k][0] for k in e}
    gen23 = e.get("2023")
    enp = None
    if gen23:
        s = [x / 100 for p, x in gen23[2].items()]
        enp = round(1 / sum(x * x for x in s), 2) if s else None
    cum = {y: sh(mid, f"{y}yerel", *CUMHUR) for y in ("2009", "2014", "2019", "2024")}
    v19, v24 = feats[mid]["voters"].get("2019"), feats[mid]["voters"].get("2024")
    det = {
        "mix2": mix2.get(mid),
        "newcomers": round(100 * max(0, v24 - v19) / v24) if v19 and v24 and v19 > 100 else None,
        "urban": {
            "bldg": code[i][0] if i in code else int(mb.sum()),
            "bldg_km2": round((code[i][0] if i in code else mb.sum()) / a) if a else None,
            "osm_done": round(100 * complete[i]),
            # footprint measures need the footprints: only where OSM has at least 70% of ABB's buildings
            "cover": round(100 * fp_area / (a * 1e6), 1) if a and complete[i] >= 0.7 else None,
            "fp_med": int(np.median(b_area[mb & (b_area > 0)])) if (mb & (b_area > 0)).sum() >= 5 and complete[i] >= 0.7 else None,
            "inter_km2": round(inter_n[i] / a, 1) if a else None,
            "green_pct": round(100 * green_m2 / (a * 1e6), 1) if a else None,
            "green_pc": round(green_m2 / P, 1) if P >= 200 else None,
            "bus_stops": int((bs_own == i).sum()), "poi": cnt, "poi_near": {g: int(amen_near[g][i]) for g in GROUPS},
            "pre2007": round(100 * code[i][1] / code[i][0]) if code.get(i, [0])[0] >= 20 else None,
            "code2018": round(100 * code[i][2] / code[i][0]) if code.get(i, [0])[0] >= 20 else None, "poi_total": int(max(poi_total[i], o_total[i])), "poi_div": div,
        },
        "access": {k: (None if np.isnan(v[i]) else round(float(v[i]))) for k, v in acc.items()},
        "land": {
            "elev_m": num(TERRAIN.get(mid, {}).get("elev_m"), int), "slope": num(TERRAIN.get(mid, {}).get("slope_res")),
            "slope_area": num(TERRAIN.get(mid, {}).get("slope_area")), "relief_m": num(TERRAIN.get(mid, {}).get("relief_m"), int),
            "lst_c": num(HEAT.get(mid, {}).get("lst_c")), "heat": num(HEAT.get(mid, {}).get("anomaly_c")),
            "heat_passes": num(HEAT.get(mid, {}).get("passes"), int),
        },
        "hazard": {
            "fault_km": round(float(fault_km[i]), 1),
            "flood_calls": int(flood_n[i]),
            "flood_per1k": round(1000 * flood_n[i] / P, 1) if P >= 2000 else None,   # few residents: calls are shops and offices
            "road100": None if P <= 0 or np.isnan(road100[i]) else round(float(road100[i])),
        },
        "pol": {
            "erd": {k: sh(mid, k, *v) for k, v in ERD.items()},
            "cumhur": cum,
            "swing_19_24": round(cum["2024"] - cum["2019"], 1) if cum["2019"] is not None and cum["2024"] is not None else None,
            "turn_19_24": round(turn["2024yerel"] - turn["2019yerel"], 1) if turn.get("2024yerel") and turn.get("2019yerel") else None,
            "turnout": {k: turn.get(k) for k in ("2019yerel", "2023", "2023cb2tur", "2024yerel")},
            "enp23": enp,
            "kurd": {k: sh(mid, k, *v) for k, v in KURD.items()},
            "iyi": {k: sh(mid, k, "İYİ Parti") for k in ("2018", "2023")},
            "win": {k: (max(e[k][2], key=e[k][2].get) if k in e else None) for k in ("2011", "2015Haziran", "2015Kasim", "2018", "2023", "2014yerel", "2019yerel", "2024yerel")},
            "voters": {k: e[k][1] for k in e},
        },
    }
    if P <= 0:   # nobody lives here: access shares mean nothing
        det["access"] = {k: None for k in det["access"]}
    details[mid] = det

dump_json(details, BUILD / "details.json")
dump_json({"stations": st_out, "lines": lines_pop, "cover": cover}, BUILD / "stations.json")
dump_json({"elections": [{"id": a, "label": b, "kind": c} for a, b, c in ELECTIONS], "m": EL, "counts": counts}, BUILD / "elections.json",
          separators=(",", ":"))
n_el = {eid: sum(1 for m in EL.values() if eid in m) for eid, _, _ in ELECTIONS}
print("mahalle with results per vote:", n_el)
print("ABB building-code rows joined:", len(code), "of", len(base), "atlas mahalle")
print("Overture places:", len(OV), "| amenity totals, OSM vs Overture vs kept:",
      {g: (int(poi_counts[g].sum()), int(o_counts[g].sum()), int(np.maximum(poi_counts[g], o_counts[g]).sum())) for g in GROUPS})
print("pois:", len(Pq), " EGO bus stops:", len(S), " intersections:", len(I), " green areas:", len(green))
