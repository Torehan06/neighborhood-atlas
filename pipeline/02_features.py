"""Step 2: derive per-mahalle features, estimates and archetype scores.

Inputs : data/build/base.json, data/rail.json, data/estimates.psv
Output : data/build/features.json
"""
import math, heapq, statistics
import numpy as np
from shapely.geometry import shape, Point
from shapely.prepared import prep
from shapely import transform as shp_transform
from pyproj import Transformer
from common import *

fwd = Transformer.from_crs(4326, 32636, always_xy=True)
def to_m(geom):
    return shp_transform(geom, lambda xy: np.column_stack(fwd.transform(xy[:, 0], xy[:, 1])))
def pt_m(lat, lon):
    x, y = fwd.transform(lon, lat)
    return x, y

base = load_json(BUILD / "base.json")
rail = load_json(ROOT / "data" / "rail.json")

# ---------------------------------------------------------------- rail graph
nodes = {}            # (line, station) -> (x, y)
for L in rail["lines"]:
    for n, la, lo in L["stations"]:
        nodes[(L["id"], n)] = pt_m(la, lo)
TRANSFER = 4.0
headway = {L["id"]: L["headway_min"] for L in rail["lines"]}
line_of = {L["id"]: L for L in rail["lines"]}


def build_adj(lines):
    """Travel-time graph over the given lines (transfers only between lines in the set)."""
    adj = {}
    def add_edge(a, b, t):
        adj.setdefault(a, []).append((b, t)); adj.setdefault(b, []).append((a, t))
    ids_in = {L["id"] for L in lines}
    for L in lines:
        st = L["stations"]
        for (n1, *_), (n2, *_) in zip(st, st[1:]):
            a, b = (L["id"], n1), (L["id"], n2)
            d = math.dist(nodes[a], nodes[b]) * 1.05
            add_edge(a, b, d / 1000 / L["speed_kmh"] * 60)
    for tr in rail["transfers"]:
        name, lines_ = tr[0], tr[1]
        alias = tr[2] if len(tr) > 2 else None
        ids = []
        for lid in lines_:
            if lid not in ids_in: continue
            if (lid, name) in nodes: ids.append((lid, name))
            elif alias and (lid, alias) in nodes: ids.append((lid, alias))
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                add_edge(ids[i], ids[j], TRANSFER)
    return adj


open_lines = [L for L in rail["lines"] if L["status"] == "open"]
adj = build_adj(open_lines)

def dijkstra(src_nodes):
    dist = {n: 0.0 for n in src_nodes}
    pq = [(0.0, n) for n in src_nodes]
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist.get(u, 1e9): continue
        for v, w in adj.get(u, []):
            nd = d + w
            if nd < dist.get(v, 1e9):
                dist[v] = nd; heapq.heappush(pq, (nd, v))
    return dist

DESTS = {
    "kizilay":  {"label": "Kızılay", "nodes": [("M1", "Kızılay"), ("M2", "Kızılay"), ("A1", "Kızılay"), ("M4", "Kızılay")], "egress": 2, "lat": 39.9207, "lon": 32.8545},
    "ulus":     {"label": "Ulus", "nodes": [("M1", "Ulus")], "egress": 3, "lat": 39.9418, "lon": 32.8548},
    "sogutozu": {"label": "Söğütözü CBD", "nodes": [("M2", "Söğütözü")], "egress": 4, "lat": 39.9105, "lon": 32.8100},
    "odtu":     {"label": "ODTÜ Teknokent", "nodes": [("M2", "ODTÜ")], "egress": 12, "lat": 39.8925, "lon": 32.7840},
    "bilkent":  {"label": "Bilkent (main campus)", "nodes": [("M2", "Bilkent")], "egress": 12, "lat": 39.8700, "lon": 32.7490},
}
dest_dist = {k: dijkstra(v["nodes"]) for k, v in DESTS.items()}

def unique_stations(lines):
    uniq = {}
    for lid, n, xy in [(lid, n, nodes[(lid, n)]) for L in lines for lid, n in [(L["id"], s[0]) for s in L["stations"]]]:
        key = (round(xy[0] / 60), round(xy[1] / 60))   # merge co-located interchange nodes
        uniq.setdefault(key, {"name": n, "xy": xy, "lines": set()})["lines"].add(lid)
    return list(uniq.values())
stations_u = unique_stations(open_lines)
st_xy = np.array([s["xy"] for s in stations_u])

# scenario: the same model with lines under construction (Dikimevi–Natoyolu) running
built_lines = [L for L in rail["lines"] if L["status"] in ("open", "construction")]
adj_open = adj
adj = build_adj(built_lines)
dest_dist_built = {k: dijkstra(v["nodes"]) for k, v in DESTS.items()}
adj = adj_open
stations_built = unique_stations(built_lines)
st_xy_built = np.array([s["xy"] for s in stations_built])

def walk_min(d):   return d * 1.25 / 80.0          # 80 m/min, 25% detour
def access_min(d):
    w = walk_min(d)
    bus = 8 + d * 1.35 / 300.0                      # feeder bus ~18 km/h + wait
    return min(w, bus) if d > 1200 else w

# ---------------------------------------------------------------- estimates
est = {}
abbr = {"Alt": "Altındağ", "Eti": "Etimesgut", "Göl": "Gölbaşı", "Keç": "Keçiören", "Mam": "Mamak",
        "Pur": "Pursaklar", "Sin": "Sincan", "Yen": "Yenimahalle", "Çan": "Çankaya"}
for line in open(ROOT / "data" / "estimates.psv", encoding="utf-8"):
    if not line.strip() or line.startswith("#"): continue
    d, name, fl, fmax, biz, era, renew, ses, tags, vibe, conf = line.rstrip("\n").split("|")
    t = {}
    for tok in tags.split():
        t[tok[:-1]] = int(tok[-1])
    est[(abbr[d], norm(name))] = dict(fl=float(fl), fmax=float(fmax), biz=float(biz), era=era, renew=int(renew),
                                      ses=float(ses), tags=t, vibe=vibe, conf=conf, src="hand")

DIST_DEFAULT = {  # fallback for urban mahalle without a hand row
    "Çankaya": dict(fl=5, fmax=8, biz=2, era="A", renew=1, ses=3, tags={"wc": 1, "old": 1}),
    "Altındağ": dict(fl=4, fmax=8, biz=2, era="G/A", renew=1, ses=2, tags={"fam": 2, "lowed": 2}),
}
GENERIC_URBAN = dict(fl=5, fmax=8, biz=2, era="A", renew=1, ses=2.5, tags={"fam": 2, "lowed": 1})
RURAL = dict(fl=1.5, fmax=2, biz=1, era="R", renew=0, ses=2, tags={"rur": 3, "old": 2, "lowed": 2}, vibe="Former village, now a rural mahalle", conf="m")

ERA_NAMES = {"R": "Village", "G": "Gecekondu / self-built", "O": "Pre-1970 historic core", "A": "1970–90s apartment blocks",
             "K": "1980–2000s cooperative estates", "T": "TOKİ / public mass towers", "S": "2010s+ private sites & towers",
             "V": "Villas & detached houses", "U": "Active urban renewal", "I": "Industrial zone", "C": "Campus / institutional"}

# district rent/sale anchors (TL/m², late-2026, from Emlakjet/Evdeğer mid-2026 district averages, inflated ~5%)
RENT_D = {"Çankaya": 400, "Gölbaşı": 420, "Yenimahalle": 305, "Etimesgut": 290, "Keçiören": 250,
          "Altındağ": 240, "Mamak": 235, "Pursaklar": 240, "Sincan": 211}
SALE_D = {"Çankaya": 58000, "Gölbaşı": 72000, "Yenimahalle": 43000, "Etimesgut": 42000, "Keçiören": 34000,
          "Altındağ": 35000, "Mamak": 31000, "Pursaklar": 40000, "Sincan": 29000}

def commute_times(P, stations, med_by_st, order, dd_by_dest):
    commute = {}
    for k, dd in DESTS.items():
        best = 1e9
        for i in order:
            s = stations[int(i)]
            acc = access_min(float(med_by_st[i]))
            for lid in s["lines"]:
                n = (lid, s["name"]) if (lid, s["name"]) in nodes else None
                if n is None:
                    cand = [nn for nn in nodes if nn[0] == lid and math.dist(nodes[nn], s["xy"]) < 80]
                    if not cand: continue
                    n = cand[0]
                ride = dd_by_dest[k].get(n)
                if ride is None: continue
                best = min(best, acc + headway[lid] / 2 + ride + dd["egress"])
        dx = pt_m(dd["lat"], dd["lon"])
        direct = float(np.median(np.sqrt(((P - np.array(dx)) ** 2).sum(1))))
        best = min(best, walk_min(direct) if direct < 3000 else 1e9, 10 + direct * 1.35 / 300 + 5)  # walk, or a direct bus
        commute[k] = round(best)
    return commute


kiz = pt_m(39.9207, 32.8545)
OSM_LV = load_json(BUILD / "osm_levels.json") if (BUILD / "osm_levels.json").exists() else {}
feats = []
for r in base:
    g = shape(r["geometry"]); gm = to_m(g)
    pop = r["pop2023"] or 0
    area = r["area_km2"]
    dens = pop / area if area else 0
    # sample points inside polygon (proxy for where people are; uniform over area)
    minx, miny, maxx, maxy = gm.bounds
    step = max(math.sqrt(gm.area / 250), 40)
    xs = np.arange(minx + step / 2, maxx, step); ys = np.arange(miny + step / 2, maxy, step)
    pg = prep(gm)
    pts = [(x, y) for x in xs for y in ys if pg.contains(Point(x, y))]
    if len(pts) < 5:
        c = gm.representative_point(); pts = [(c.x, c.y)]
    P = np.array(pts)
    D = np.sqrt(((P[:, None, :] - st_xy[None, :, :]) ** 2).sum(-1))       # pts x stations
    nearest = D.min(1)
    med_near = float(np.median(nearest))
    share800 = float((nearest <= 800).mean())
    share1500 = float((nearest <= 1500).mean())
    med_by_st = np.median(D, 0)
    order = np.argsort(med_by_st)[:6]
    ns = stations_u[int(order[0])]
    commute = commute_times(P, stations_u, med_by_st, order, dest_dist)
    Db = np.sqrt(((P[:, None, :] - st_xy_built[None, :, :]) ** 2).sum(-1))
    mb = np.median(Db, 0)
    commute_built = commute_times(P, stations_built, mb, np.argsort(mb)[:6], dest_dist_built)
    dist_kiz = float(np.median(np.sqrt(((P - np.array(kiz)) ** 2).sum(1)))) / 1000

    v14, v24, v23 = r.get("voters2014"), r.get("voters2024"), r.get("voters2023")
    adult = (v23 / pop) if (v23 and pop) else None
    growth = (v24 / v14 - 1) if (v14 and v24 and v14 > 50) else None

    e = est.get((r["district"], r["key"]))
    # unknown population (industrial zones, Namık Kemal) says nothing about being rural: don't read it as 0
    rural = r["pop2023"] is not None and ((pop < 1500 and dens < 150) or (pop < 3000 and dens < 60))
    if e is None:
        if r["osb"]:
            e = dict(fl=2, fmax=4, biz=2, era="I", renew=0, ses=2, tags={"blue": 1}, vibe="Organised industrial zone (no residents)", conf="h", src="rule")
        elif rural:
            e = dict(RURAL, src="rule")
        else:
            e = dict(DIST_DEFAULT.get(r["district"], GENERIC_URBAN), vibe="", conf="l", src="district-default")
    o = OSM_LV.get(r["id"])
    if o and o["tagged"] >= 30:          # measured OSM heights beat hand estimates
        e = dict(e, fl=round(o["p50"]), fmax=round(o["p90"]), src=e.get("src", "") + "+osm")
    era1 = e["era"].split("/")[0]
    tags = dict(e["tags"])

    # ---- resident mix (0-100), blending hand tags with measured proxies
    kids = None if adult is None else max(0.0, min(0.5, 1 - adult))
    def T(k): return tags.get(k, 0) / 3.0
    inst = adult is not None and adult < 0.5 and pop > 500
    mix = {
        "students":      T("stu"),
        "young_pros":    T("yp"),
        "white_collar":  T("wc"),
        "families_kids": 0.6 * T("fam") + (0.4 * min(1, max(0, (kids - 0.15) / 0.2)) if kids is not None and not inst else 0.4 * T("fam")),
        "large_families": 0.6 * T("big") + (0.4 * min(1, max(0, (kids - 0.25) / 0.12)) if kids is not None and not inst else 0.4 * T("big")),
        "retirees":      0.6 * T("old") + (0.4 * min(1, max(0, (adult - 0.74) / 0.12)) if adult is not None and not inst else 0.4 * T("old")),
        "affluent":      0.6 * T("rich") + 0.4 * max(0, (e["ses"] - 3) / 2),
        "hs_or_less":    0.6 * T("lowed") + 0.4 * max(0, (3 - e["ses"]) / 2),
        "blue_collar":   T("blue"),
        "migrants":      T("mig"),
        "state_military": T("civ"),
        "villagers":     T("rur"),
    }
    mix = {k: round(100 * min(1, v)) for k, v in mix.items()}

    # ---- rent / sale estimates
    rent = RENT_D[r["district"]] * math.exp(0.22 * (e["ses"] - 3)) / math.exp(0.22 * ({"Çankaya": 3.3, "Gölbaşı": 3.6}.get(r["district"], 2.4) - 3))
    if era1 in ("S", "T", "U"): rent *= 1.08
    if era1 in ("G", "R"): rent *= 0.85
    if share800 > 0.5: rent *= 1.05
    sale = SALE_D[r["district"]] * (rent / RENT_D[r["district"]]) ** 1.15
    has_housing = pop > 200 and era1 not in ("I",)

    feats.append({
        "id": r["id"], "district": r["district"], "name": r["name"], "osb": r["osb"],
        "area_km2": area, "pop2023": r["pop2023"], "density": round(dens),
        "voters": {"2014": v14, "2019": r.get("voters2019"), "2023": v23, "2024": v24},
        "adult_share": None if adult is None else round(adult * 100, 1),
        "growth_14_24": None if growth is None else round(growth * 100),
        "rail": {"nearest": ns["name"], "lines": sorted(ns["lines"]), "median_m": round(med_near),
                  "share800": round(share800 * 100), "share1500": round(share1500 * 100)},
        "commute": commute, "dist_kizilay_km": round(dist_kiz, 1),
        "commute_built": {k: v for k, v in commute_built.items() if v < commute[k]},   # only where M5 would help
        "floors": {"typ": e["fl"], "max": e["fmax"], "biz": e["biz"]},
        "era": e["era"], "era_main": ERA_NAMES.get(era1, era1), "renewal": e["renew"], "ses": e["ses"],
        "mix": mix, "vibe": e.get("vibe", ""), "conf": e.get("conf", "l"), "est_src": e.get("src"),
        "rent_m2": round(rent / 5) * 5 if has_housing else None,
        "sale_m2": round(sale / 500) * 500 if has_housing else None,
        "rural": rural, "institutional": inst,
        "el2024": r.get("el2024"), "cb2023_r2": r.get("cb2023_r2"), "ge2023": r.get("ge2023"),
    })

# ---------------------------------------------------------------- archetype scores
def clip(x, a=0.0, b=1.0): return max(a, min(b, x))
def era_has(f, *codes): return any(c in f["era"].split("/") for c in codes)
def era_main(f, *codes): return f["era"].split("/")[0] in codes

ARCH = [
    ("student_belt",   "Student belt",            "Dorms, shared flats, campuses and cheap cafés"),
    ("young_urban",    "Young-professional hub",  "25–35s, rentals, nightlife, good transit"),
    ("old_money",      "Old-money establishment", "Settled, affluent, older buildings, leafy"),
    ("new_money",      "New-money towers & sites","Gated towers, new wealth, car-oriented"),
    ("family_suburb",  "Family suburb",           "Kids, schools, parks, sites, quieter"),
    ("coop_middle",    "Co-op middle class",      "1980–2000s cooperative estates, ageing middle class"),
    ("retiree",        "Retiree enclave",         "Older population, stable, low turnover"),
    ("gecekondu",      "Gecekondu remnant",       "Self-built low-rise, low income"),
    ("renewal",        "Renewal frontier",        "Demolition and new towers, fast change"),
    ("toki",           "TOKİ estate",             "Public mass-housing towers on the edge"),
    ("working_grid",   "Working-class grid",      "Dense mid-rise blocks, blue-collar, lower-middle"),
    ("big_family",     "Big-family belt",         "Many children per household, younger age profile"),
    ("downtown",       "Downtown / CBD",          "Offices, shops, few residents, max centrality"),
    ("village",        "Village",                 "Former villages, farmland, low density"),
    ("institutional",  "Institutional / industrial","Campuses, barracks, prisons, OSBs"),
    ("car_free",       "Car-free friendly",       "Walkable density plus rail — livable without a car"),
]

for f in feats:
    m = {k: v / 100 for k, v in f["mix"].items()}
    freq = 0.6 if set(f["rail"]["lines"]) <= {"B", "T"} else 1.0
    ses = f["ses"]; rail_s = f["rail"]["share800"] / 100; rail15 = f["rail"]["share1500"] / 100
    dens = f["density"]; cen = clip(1 - f["dist_kizilay_km"] / 15)
    gr = f["growth_14_24"]; grn = 0 if gr is None else clip(gr / 150)
    shrink = 0 if gr is None else clip(-gr / 30)
    biz = f["floors"]["biz"]; fmax = f["floors"]["max"]
    pop = f["pop2023"] or 0
    s = {}
    s["student_belt"] = 0.75 * m["students"] + 0.1 * rail15 + 0.15 * cen
    s["young_urban"] = 0.45 * m["young_pros"] + 0.2 * rail_s + 0.15 * cen + 0.1 * clip(biz / 6) + 0.1 * clip(dens / 15000)
    s["old_money"] = clip((ses - 2.75) / 1.5) * (0.4 * m["affluent"] + 0.25 * m["retirees"] + 0.15 * clip((ses - 3) / 2) + 0.2 * (1 if era_has(f, "A", "V", "O") else 0) - 0.3 * grn)
    s["new_money"] = 0.35 * clip((ses - 2.5) / 2) + 0.3 * (1 if era_main(f, "S", "V") else 0) + 0.2 * clip(fmax / 25) + 0.15 * grn
    s["family_suburb"] = 0.45 * m["families_kids"] + 0.25 * (1 if era_has(f, "S", "K", "T", "V") else 0) + 0.15 * clip((ses - 2) / 2) + 0.15 * clip(1 - cen * 1.3)
    s["coop_middle"] = 0.5 * (1 if era_has(f, "K") else 0) + 0.25 * m["white_collar"] + 0.25 * m["retirees"]
    s["retiree"] = 0.6 * m["retirees"] + 0.2 * shrink + 0.2 * (0 if f["adult_share"] is None else clip((f["adult_share"] - 75) / 12))
    s["gecekondu"] = 0.5 * (1 if era_main(f, "G") else 0.4 if era_has(f, "G") else 0) + 0.3 * clip((3 - ses) / 1.5) + 0.2 * m["hs_or_less"]
    s["renewal"] = 0.45 * (f["renewal"] / 2) + 0.3 * (1 if era_has(f, "U") else 0) + 0.25 * grn
    s["toki"] = 0.6 * (1 if era_main(f, "T") else 0.5 if era_has(f, "T") else 0) + 0.2 * m["families_kids"] + 0.2 * clip(1 - cen * 1.5)
    s["working_grid"] = clip((3.25 - ses) / 1.25) * (0.25 * (1 if era_main(f, "A") else 0.5 if era_has(f, "A", "T") else 0) + 0.3 * m["blue_collar"] + 0.3 * m["hs_or_less"] + 0.15 * clip(dens / 25000))
    s["big_family"] = 0.85 * m["large_families"] + 0.15 * m["families_kids"]
    s["downtown"] = 0.45 * clip(biz / 7) + 0.35 * cen ** 2 + 0.2 * rail_s
    s["village"] = 0.6 * m["villagers"] + 0.4 * (1 if f["rural"] else 0)
    s["institutional"] = 0.7 * (1 if era_main(f, "C", "I") else 0.4 if era_has(f, "C", "I") else 0) + 0.3 * (1 if f["institutional"] or f["osb"] else 0)
    s["car_free"] = 0.4 * rail_s * freq + 0.2 * rail15 + 0.25 * clip(dens / 12000) + 0.15 * clip(1 - f["commute"]["kizilay"] / 60)
    f["_raw"] = s

for k, *_ in ARCH:
    vals = sorted(f["_raw"][k] for f in feats if not f["osb"])
    hi = vals[int(len(vals) * 0.99)] or 1
    for f in feats:
        f.setdefault("arch", {})[k] = int(round(100 * clip(f["_raw"][k] / hi)))
for f in feats:
    del f["_raw"]
    f["top_arch"] = sorted(f["arch"], key=lambda k: -f["arch"][k])[:3]

dump_json({"features": feats, "archetypes": [dict(id=a, name=b, desc=c) for a, b, c in ARCH],
           "eras": ERA_NAMES, "dests": {k: v["label"] for k, v in DESTS.items()}}, BUILD / "features.json")
print(len(feats), "features")
for nm in ["Naci Çakır", "Kavaklıdere", "Üniversiteler", "Karapürçek", "Eryaman", "Tuzluçayır", "Kızılay", "Önder", "Bağlıca", "Peçenek"]:
    for f in feats:
        if f["name"] == nm:
            print(f"{nm:14s} rail {f['rail']} commute {f['commute']} rent {f['rent_m2']} top {[(a, f['arch'][a]) for a in f['top_arch']]}")
