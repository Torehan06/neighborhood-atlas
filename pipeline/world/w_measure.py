"""Per-unit measures from OSM + Overture, with the Ankara definitions (04_details.py), for one city.

  python3 w_measure.py <slug>     (after adapters.py, w_osm.py, w_overture.py)  ->  data/world/<slug>/measures.json

Distances are straight lines from where people live (wcommon.residents) in the city's UTM zone.
"""
import csv, gzip, json, sys
import numpy as np, shapely
from shapely import STRtree
from wcommon import city, data_dir, raw_dir, load_units, residents, projector, read_gz

GROUPS = {
    "food":     lambda k, v: k == "amenity" and v in ("restaurant", "fast_food", "cafe", "bar", "pub", "food_court", "ice_cream", "biergarten"),
    "cafe":     lambda k, v: k == "amenity" and v == "cafe",
    "bar":      lambda k, v: k == "amenity" and v in ("bar", "pub", "biergarten"),
    "grocery":  lambda k, v: k == "shop" and v in ("supermarket", "convenience", "greengrocer", "bakery", "butcher", "deli", "grocery", "dairy", "pastry"),
    "shops":    lambda k, v: k == "shop",
    "pharmacy": lambda k, v: (k == "amenity" and v == "pharmacy") or (k == "healthcare" and v == "pharmacy"),
    "school":   lambda k, v: k == "amenity" and v in ("school", "kindergarten"),
    "health":   lambda k, v: (k == "amenity" and v in ("hospital", "clinic", "doctors", "dentist")) or (k == "healthcare" and v != "pharmacy"),
    "worship":  lambda k, v: k == "amenity" and v == "place_of_worship",
    "library":  lambda k, v: k == "amenity" and v == "library",
    "cinema":   lambda k, v: k == "amenity" and v == "cinema",
    "theatre":  lambda k, v: k == "amenity" and v == "theatre",
    "museum":   lambda k, v: k == "tourism" and v in ("museum", "gallery"),
    "bank":     lambda k, v: k == "amenity" and v in ("bank", "atm"),
    "sport":    lambda k, v: k == "leisure" and v in ("sports_centre", "fitness_centre", "pitch", "swimming_pool", "stadium", "sports_hall"),
}
NOT_GROCERY = {"liquor_store", "tobacco_shop", "vitamin_and_supplement_store"}
GROCER_EATS = {"bakery", "delicatessen", "cheese_shop"}
OV = {
    "food":     lambda r: r["root"] == "food_and_drink" and r["primary"] not in GROCER_EATS,
    "cafe":     lambda r: r["primary"] in ("cafe", "coffee_shop", "tea_room"),
    "bar":      lambda r: r["basic"] in ("bar", "pub") or r["primary"] in ("bar", "pub", "cocktail_bar", "wine_bar", "beer_bar", "sports_bar", "beer_garden", "izakaya"),
    "grocery":  lambda r: (r["basic"] == "food_and_beverage_store" and r["primary"] not in NOT_GROCERY) or r["basic"] == "convenience_store" or r["primary"] in GROCER_EATS,
    "shops":    lambda r: r["root"] == "shopping",
    "pharmacy": lambda r: r["basic"] == "pharmacy_and_drug_store" or r["primary"] == "pharmacy",
    "school":   lambda r: r["primary"] in ("elementary_school", "school", "preschool", "high_school", "middle_school", "private_school", "day_care_preschool", "kindergarten"),
    "health":   lambda r: r["root"] == "health_care" and r["basic"] != "pharmacy_and_drug_store",
    "worship":  lambda r: r["basic"].endswith("place_of_worship"),
    "library":  lambda r: r["primary"] == "library",
    "cinema":   lambda r: r["primary"] in ("movie_theater", "drive_in_theater"),
    "theatre":  lambda r: r["primary"] in ("theatre_venue", "performing_arts_venue"),
    "museum":   lambda r: "museum" in r["primary"] or r["basic"] == "art_gallery",
    "bank":     lambda r: r["primary"] in ("atm", "bank", "bank_or_credit_union") or r["basic"] in ("atm", "bank_or_credit_union"),
    "sport":    lambda r: r["basic"] in ("gym", "fitness_studio", "sport_or_fitness_facility", "stadium_arena", "swimming_pool"),
}
MERGE_M = {"worship": 60, "school": 50, "pharmacy": 20, "library": 40, "cinema": 60, "theatre": 40, "museum": 40}
NEAR_M = 500


def main(slug):
    c = city(slug); U = load_units(slug); n = len(U)
    xy = projector(c)
    gm = [shapely.transform(u["geometry"], lambda p: xy(p[:, 0], p[:, 1])) for u in U]
    area = np.array([g.area for g in gm])
    pop = np.array([u["pop"] or 0 for u in U], float)
    tree = STRtree(gm); near_tree = STRtree([g.buffer(NEAR_M) for g in gm])
    def owner(P):
        pi, gi = tree.query(shapely.points(P[:, 0], P[:, 1]), predicate="within"); o = np.full(len(P), -1); o[pi] = gi; return o
    def count_in(P):
        o = owner(P); return np.bincount(o[o >= 0], minlength=n)
    def count_near(P):
        if not len(P): return np.zeros(n, int)
        _, gi = near_tree.query(shapely.points(P[:, 0], P[:, 1]), predicate="within"); return np.bincount(gi, minlength=n)
    R = residents(c, U); RP = np.column_stack([R["x"], R["y"]]); Rw = R["w"] * pop[R["own"]]
    def nearest(T):
        if not len(T): return np.full(len(RP), np.inf)
        _, d = STRtree(shapely.points(T[:, 0], T[:, 1])).query_nearest(shapely.points(RP[:, 0], RP[:, 1]), return_distance=True, all_matches=False)
        return d
    def share(d, r):
        tot = np.bincount(R["own"], weights=Rw, minlength=n)
        s = np.bincount(R["own"], weights=Rw * (d <= r), minlength=n)
        return np.where(tot > 0, np.round(100 * s / np.maximum(tot, 1e-9)), np.nan)
    def wmean(v):
        return np.bincount(R["own"], weights=R["w"] * v, minlength=n)

    osm = raw_dir(slug) / "osm"
    # buildings
    b = np.load(osm / "buildings.npz")
    BP = xy(b["lon"], b["lat"]); bo = owner(BP)
    from wcommon import NONRES
    bres = np.array([k not in NONRES for k in b["kind"]]) & (b["area"] >= 30) & (b["area"] <= 20000)
    bldg = np.bincount(bo[bo >= 0], minlength=n)
    cover = np.bincount(bo[bo >= 0], weights=b["area"][bo >= 0], minlength=n) / area * 100
    fp_med, floors, ftag = [None] * n, [None] * n, [None] * n
    order = np.argsort(bo, kind="stable"); bnd = np.searchsorted(bo[order], np.arange(-1, n + 1))
    for i in range(n):
        idx = order[bnd[i + 1]:bnd[i + 2]]; r = idx[bres[idx]]
        if len(r) >= 10: fp_med[i] = int(round(float(np.median(b["area"][r])), -1))
        lv = b["lv"][r]; t = np.isfinite(lv)
        if len(r): ftag[i] = round(100 * t.mean())
        if t.sum() >= 20 and t.mean() >= 0.3: floors[i] = round(float(np.median(lv[t])), 1)
    # points of interest
    with gzip.open(osm / "pois.csv.gz", "rt", encoding="utf-8") as fh: P = list(csv.DictReader(fh))
    pp = xy([float(r["lon"]) for r in P], [float(r["lat"]) for r in P]); kv = [tuple(r["cat"].split(":", 1)) for r in P]
    with gzip.open(raw_dir(slug) / "places.csv.gz", "rt", encoding="utf-8") as fh: O = list(csv.DictReader(fh))
    op = xy([float(r["lon"]) for r in O], [float(r["lat"]) for r in O])
    pm = {g: np.array([fn(k, v) for k, v in kv], bool) for g, fn in GROUPS.items()}
    om = {g: np.array([fn(r) for r in O], bool) for g, fn in OV.items()}
    amen_in, amen_near, pts = {}, {}, {}
    for g in GROUPS:
        if g in MERGE_M:
            cand = np.vstack([pp[pm[g]], op[om[g]]]); n_osm = int(pm[g].sum()); keep = list(range(n_osm))
            kt = STRtree(shapely.points(cand[:n_osm, 0], cand[:n_osm, 1])) if n_osm else None
            extra = []
            for k in range(n_osm, len(cand)):
                x, y = cand[k]
                if kt is not None and len(kt.query(shapely.Point(x, y).buffer(MERGE_M[g]), predicate="intersects")): continue
                if extra:
                    e = cand[extra]
                    if (((e[:, 0] - x) ** 2 + (e[:, 1] - y) ** 2) < MERGE_M[g] ** 2).any(): continue
                extra.append(k)
            pts[g] = cand[keep + extra]
            amen_in[g], amen_near[g] = count_in(pts[g]), count_near(pts[g])
        else:
            amen_in[g] = np.maximum(count_in(pp[pm[g]]), count_in(op[om[g]]))
            amen_near[g] = np.maximum(count_near(pp[pm[g]]), count_near(op[om[g]]))
            pts[g] = np.vstack([pp[pm[g]], op[om[g]]])
    # green, streets, transit, roads
    green = [shapely.from_wkb(h) for h in json.loads(read_gz(osm / "green.wkb.json.gz"))]
    green_m = [shapely.make_valid(shapely.transform(g, lambda p: xy(p[:, 0], p[:, 1]))) for g in green]
    gu = shapely.union_all(green_m) if green_m else shapely.Polygon()
    green_area = np.array([g.intersection(gu).area for g in gm])
    parks = [g for g in green_m if g.area >= 1000]
    d_park = STRtree(parks).query_nearest(shapely.points(RP[:, 0], RP[:, 1]), return_distance=True, all_matches=False)[1] if parks else np.full(len(RP), np.inf)
    pts_npz = np.load(osm / "points.npz")
    inter = pts_npz["inter"]; inter_n = count_in(xy(inter[:, 1], inter[:, 0])) if len(inter) else np.zeros(n)
    bus = pts_npz["bus"]; d_bus = nearest(xy(bus[:, 1], bus[:, 0])) if len(bus) else np.full(len(RP), np.inf)
    named = json.load(open(osm / "named.json", encoding="utf-8"))
    # stations: one point per (name, kind) within 300 m (node, area and platform duplicates)
    st = []
    from station_catalog import catalog, KINDS
    source = catalog(slug)
    stations = named["stations"] if source is None else [
        (lat, lon, name, KINDS[mode], i)
        for i, mode, name, lon, lat, _ in source["stations"] if mode in KINDS]
    for la, lo, nm, kind, oid in stations:
        x, y = xy([lo], [la])[0]
        if source is None and any(s[2] == nm and (s[0] - x) ** 2 + (s[1] - y) ** 2 < 300 ** 2 for s in st if nm): continue
        st.append((x, y, nm, kind))
    SP = np.array([[s[0], s[1]] for s in st]) if st else np.zeros((0, 2))
    if len(SP):
        _, d_rail = STRtree(shapely.points(SP[:, 0], SP[:, 1])).query_nearest(shapely.points(RP[:, 0], RP[:, 1]), return_distance=True, all_matches=False)
        near_i = STRtree(shapely.points(SP[:, 0], SP[:, 1])).query_nearest(shapely.points(RP[:, 0], RP[:, 1]), all_matches=False)[1]
    else:
        d_rail, near_i = np.full(len(RP), np.inf), np.zeros(len(RP), int)
    roads = json.loads(read_gz(osm / "roads.json.gz"))
    rl = [shapely.LineString(xy([p[0] for p in r], [p[1] for p in r])) for r in roads]
    d_road = STRtree(rl).query_nearest(shapely.points(RP[:, 0], RP[:, 1]), return_distance=True, all_matches=False)[1] if rl else np.full(len(RP), np.inf)
    d_ess = {k: nearest(pts[k]) for k in ("grocery", "pharmacy", "school")}
    d_ess["park"] = d_park; d_ess["transit"] = np.minimum(d_bus, d_rail)
    all_ess = np.max(np.vstack(list(d_ess.values())), 0)
    cx, cy = xy([c["centre"][0]], [c["centre"][1]])[0]
    centre_km = wmean(np.hypot(RP[:, 0] - cx, RP[:, 1] - cy)) / 1000
    rail800, bus300, ess800, road100 = share(d_rail, 800), share(d_bus, 300), share(all_ess, 800), share(d_road, 100)
    # English names for Tokyo towns: OSM place nodes with the same Japanese name inside the town
    en = {}
    if c["lang"] != "en":
        for p in named["places"]:
            if not p["en"]: continue
            x, y = xy([p["lon"]], [p["lat"]])[0]
            for i in tree.query(shapely.Point(x, y), predicate="within"):
                if p["name"] == U[i]["name"] or (U[i]["name"] in p["name"] and i not in en): en[i] = p["en"]
    import re
    en = {i: re.sub(r"[\s-]*\d+(?:[\s-]*ch[oō]me)?$", "", v).strip() for i, v in en.items()}
    out = {}
    for i, u in enumerate(U):
        own_r = R["own"] == i
        nst = None
        if len(SP) and own_r.any():
            ids, cnt = np.unique(near_i[own_r], return_counts=True); j = ids[np.argmax(cnt)]
            nst = {"name": st[j][2], "kind": st[j][3], "m": int(round(float(np.median(d_rail[own_r])), -1))}
        num = lambda a: None if a is None or (isinstance(a, float) and not np.isfinite(a)) else a
        out[u["id"]] = {
            "area_km2": round(area[i] / 1e6, 2), "density": int(round(pop[i] / (area[i] / 1e6))) if area[i] else None,
            "bldg": int(bldg[i]), "cover": round(float(cover[i]), 1), "fp_med": fp_med[i], "floors": floors[i], "floors_tagged": ftag[i],
            "inter_km2": int(round(inter_n[i] / (area[i] / 1e6))), "green_pct": round(100 * green_area[i] / area[i], 1),
            "green_pc": round(green_area[i] / pop[i], 1) if pop[i] >= 200 else None,
            "poi": {g: int(amen_in[g][i]) for g in GROUPS}, "poi_near": {g: int(amen_near[g][i]) for g in GROUPS},
            "ess800": num(float(ess800[i])), "rail800": num(float(rail800[i])), "bus300": num(float(bus300[i])),
            "road100": num(float(road100[i])), "station": nst, "centre_km": round(float(centre_km[i]), 1), "en": en.get(i),
        }
    json.dump(out, open(data_dir(slug) / "measures.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    tw = pop.sum()
    print(f"{slug}: {n} units; residents within 800 m of rail {np.nansum(rail800 * pop) / tw:.0f}%, "
          f"300 m of a bus stop {np.nansum(bus300 * pop) / tw:.0f}%, all essentials 800 m {np.nansum(ess800 * pop) / tw:.0f}%; "
          f"{len(st)} stations; English names {len(en)}")


if __name__ == "__main__":
    main(sys.argv[1])
