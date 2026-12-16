"""Assemble the world-city atlases from the committed inputs in data/world/<slug>/ (units, meta, measures, land).

  python3 pipeline/world/w_build.py     ->  site/<slug>/atlas.json, site/<slug>/index.html, site/cities.json,
                                             site/index.html (the city list, the home page; Ankara lives at site/ankara/)

Adds walkability (as in Ankara: average percentile of intersection density, everyday places within 500 m, every
essential within 800 m, bus stop within 300 m and flat ground; once within the city and once across every city),
five similar units in the same city, and 'twins' in every other city (Ankara included) on measures that are made the
same way everywhere. Descriptions state measured numbers only. Needs only numpy; deterministic.
"""
import csv, gzip, json, math, re, shutil
from bisect import bisect_left, bisect_right
from collections import defaultdict
import numpy as np, shapely
from shapely.geometry import shape, mapping
from shapely.ops import unary_union
import place_areas
from wcommon import CITIES, ROOT, HERE, data_dir
from common import ensure_valid_polygonal

SITE = ROOT / "site"
EVERYDAY = ("food", "grocery", "pharmacy", "school", "health", "bank")
RES_MIN = 1000


def g(p, path):
    for k in path.split("."):
        if not isinstance(p, dict) or p.get(k) is None: return None
        p = p[k]
    return p


def rank(vals):
    xs = sorted(v for v in vals if v is not None)
    return [None if v is None else 100 * (bisect_left(xs, v) + bisect_right(xs, v)) / 2 / len(xs) for v in vals]


# ISO 3166-1 alpha-2 codes, so the site can name each country in the visitor's language (Intl.DisplayNames)
COUNTRY_CODE = {"Australia": "AU", "Canada": "CA", "France": "FR", "Germany": "DE", "Italy": "IT", "Japan": "JP", "Kazakhstan": "KZ",
                "Mexico": "MX", "Netherlands": "NL", "Spain": "ES", "Sweden": "SE", "Türkiye": "TR", "United Kingdom": "GB", "United States": "US"}
STOREY = 3.3      # metres per floor, only to say roughly how many floors a GHSL height is


def districts(feats):
    """Outlines of the city's groups (boroughs, wards, districts), dissolved from the units, with a label point."""
    by = defaultdict(list)
    for f in feats: by[f["properties"]["group"]].append(shape(f["geometry"]).buffer(0.00005))
    if len(by) < 2 or len(by) > 0.5 * len(feats): return None
    out = []
    for name, gs in sorted(by.items()):
        g = shapely.make_valid(unary_union(gs).buffer(-0.00005).simplify(0.0004, preserve_topology=True))
        parts = [x for x in getattr(g, "geoms", [g]) if x.geom_type == "Polygon" and x.area > 2e-6]
        if not parts: continue
        big = max(parts, key=lambda x: x.area); lp = big.representative_point() if big.area < 1e-3 else big.centroid
        if not big.contains(lp): lp = big.representative_point()
        geom = mapping(shapely.MultiPolygon(parts) if len(parts) > 1 else parts[0])
        out.append({"type": "Feature", "properties": {"name": name, "lat": round(lp.y, 4), "lon": round(lp.x, 4)},
                    "geometry": ensure_valid_polygonal(shape(geom))})
    return {"type": "FeatureCollection", "features": out}


def load_city(slug):
    d = data_dir(slug)
    fc = json.loads(gzip.open(d / "units.geojson.gz", "rt", encoding="utf-8").read())
    meta = json.load(open(d / "meta.json", encoding="utf-8"))
    M = json.load(open(d / "measures.json", encoding="utf-8"))
    land = {r["id"]: r for r in csv.DictReader(open(d / "land.csv"))} if (d / "land.csv").exists() else {}
    H = json.load(open(d / "heights.json")) if (d / "heights.json").exists() else {}
    num = lambda v, f=float: f(v) if v not in (None, "") else None
    feats = []
    for f in fc["features"]:
        f["geometry"] = ensure_valid_polygonal(shape(f["geometry"]))
        p = f["properties"]; m = M[p["id"]]; L = land.get(p["id"], {})
        p.update({k: m[k] for k in ("area_km2", "density", "centre_km")})
        p["en"] = m.get("en")
        p["m"] = {k: v for k, v in m.items() if k not in ("area_km2", "density", "centre_km", "en")}
        p["land"] = {"elev_m": num(L.get("elev_m"), int), "slope": num(L.get("slope")), "slope_area": num(L.get("slope_area")),
                     "relief_m": num(L.get("relief_m"), int), "lst_c": num(L.get("lst_c")), "heat": num(L.get("heat")),
                     "passes": num(L.get("passes"), int)}
        h = H.get(p["id"])
        if h and (h[0] is not None or h[2] is not None):
            p["ht"] = {"osm": h[0], "osm90": h[1], "m": h[2], "m90": h[3]}
        feats.append(f)
    return feats, meta


def tier1(p):
    """Measures made the same way in every city (OSM + Overture + DEM), for walkability across cities and twins."""
    near = g(p, "m.poi_near") or {}
    return {"inter": g(p, "m.inter_km2"), "everyday": sum(near.get(k, 0) for k in EVERYDAY) if near else None,
            "ess800": g(p, "m.ess800"), "bus300": g(p, "m.bus300"), "slope": g(p, "land.slope"),
            "density": p.get("density"), "cover": g(p, "m.cover"), "streetlife": (near.get("food", 0) + near.get("shops", 0)) if near else None,
            "green_pc": g(p, "m.green_pc"), "rail800": g(p, "m.rail800"), "centre_km": p.get("centre_km")}


def ankara_units():
    A = json.load(open(SITE / "atlas.json", encoding="utf-8"))["mahalle"]["features"]
    out = []
    for f in A:
        p = f["properties"]
        if (p.get("pop2023") or 0) < RES_MIN or p.get("osb") or p.get("rural"): continue
        near = g(p, "urban.poi_near") or {}
        out.append({"city": "ankara", "id": p["id"], "name": p["name"], "group": p["district"], "t": {
            "inter": g(p, "urban.inter_km2"), "everyday": sum(near.get(k, 0) for k in EVERYDAY) if near else None,
            "ess800": g(p, "access.ess800"), "bus300": g(p, "access.bus300"), "slope": g(p, "land.slope"),
            "density": p.get("density"), "cover": g(p, "urban.cover"), "streetlife": near.get("food", 0) + near.get("shops", 0),
            "green_pc": g(p, "urban.green_pc"), "rail800": g(p, "access.rail800"), "centre_km": p.get("dist_kizilay_km")}})
    return out


WALK_KEYS = [("inter", 1), ("everyday", 1), ("ess800", 1), ("bus300", 1), ("slope", -1)]
TWIN = [("density", "log"), ("cover", None), ("inter", "log"), ("streetlife", "log1p"), ("green_pc", "log1p"),
        ("rail800", None), ("bus300", None), ("ess800", None), ("slope", None), ("centre_km", "log1p")]


def walk_scores(rows):
    cols = []
    for k, s in WALK_KEYS:
        r = rank([x["t"][k] for x in rows]); cols.append([None if v is None else (v if s > 0 else 100 - v) for v in r])
    out = []
    for j in range(len(rows)):
        parts = [c[j] for c in cols]; ok = [v for v in parts if v is not None]
        out.append(None if len(ok) < 4 else (round(sum(ok) / len(ok)), [None if v is None else round(v) for v in parts]))
    return out


def zmatrix(rows, spec):
    X = []
    for x in rows:
        r = []
        for k, tf in spec:
            v = x["t"][k]
            if v is None: r.append(np.nan); continue
            r.append(math.log10(max(v, 1)) if tf == "log" else math.log1p(max(v, 0)) if tf == "log1p" else v)
        X.append(r)
    X = np.array(X, float); mu, sd = np.nanmean(X, 0), np.nanstd(X, 0)
    return np.nan_to_num((X - mu) / np.where(sd > 0, sd, 1))


# ---------------------------------------------------------------- descriptions (measured facts only)
LOCAL_TXT = {
    "median_age": lambda v, c: f"median age {v:.0f} ({c:.0f} citywide)",
    "p65": lambda v, c: f"{v:.0f}% are 65 or older ({c:.0f}% citywide)",
    "u15": lambda v, c: f"{v:.0f}% are under 15 ({c:.0f}% citywide)",
    "u18": lambda v, c: f"{v:.0f}% are under 18 ({c:.0f}% citywide)",
    "degree": lambda v, c: f"{v:.0f}% have a degree ({c:.0f}% citywide)",
    "grad": lambda v, c: f"{v:.0f}% have a graduate degree ({c:.0f}% citywide)",
    "income": lambda v, c: ("median household income is $200,000 or more" if v >= 200000 else f"median household income is ${v:,.0f}") + f" (${c:,.0f} citywide)",
    "owner": lambda v, c: f"{v:.0f}% of households own their home ({c:.0f}% citywide)",
    "social_rent": lambda v, c: f"{v:.0f}% of households rent social housing ({c:.0f}% citywide)",
    "private_rent": lambda v, c: f"{v:.0f}% of households rent privately ({c:.0f}% citywide)",
    "foreign_born": lambda v, c: f"{v:.0f}% were born abroad ({c:.0f}% citywide)",
    "no_car": lambda v, c: f"{v:.0f}% of households have no car ({c:.0f}% citywide)",
    "one_person": lambda v, c: f"{v:.0f}% of households are one person living alone ({c:.0f}% citywide)",
    "couple_kids": lambda v, c: f"{v:.0f}% of households are couples with children ({c:.0f}% citywide)",
    "detached": lambda v, c: f"{v:.0f}% of households live in detached houses ({c:.0f}% citywide)",
    "highrise": lambda v, c: f"{v:.0f}% of households live in buildings of 11 or more floors ({c:.0f}% citywide)",
}
SYM = {"usd": "$", "eur": "€", "gbp": "£", "jpy": "¥", "krw": "₩", "cad": "C$", "aud": "A$", "sek": "SEK ", "dkk": "DKK ", "mxn": "MX$", "brl": "R$", "ars": "AR$"}


COMMON = {"aged", "residents", "under", "born", "foreign", "households", "homes", "median", "mean", "average", "registered", "receiving", "children",
          "single-parent", "living", "unemployed", "immigrants", "migration", "in", "at", "above", "below", "one-person", "single-person",
          "speak", "social", "vacant", "higher", "bachelor's", "cars", "turnout", "low", "visible", "commute", "walk", "3+", "bac+3", "bac+5"}


def generic_txt(label, kind, v, c):
    """'label: value (city value citywide)' for fields without a hand-written phrase."""
    unit = " m²" if label.endswith("(m²)") else ""
    lab = re.sub(r"\s*\([^)]*\)", "", label).strip()
    first = lab.split()[0]
    if first.istitle() and first.lower() in COMMON: lab = lab[0].lower() + lab[1:]
    if kind == "pct": f = lambda x: f"{x:.0f}%"
    elif kind == "age": f = lambda x: f"{x:.0f}"
    elif kind in SYM: f = lambda x: f"{SYM[kind]}{x:,.0f}"
    else: f = lambda x: f"{x:.1f}{unit}"
    return f"{lab} {f(v)} ({f(c)} citywide)"


KIND = {"subway": "metro", "train": "rail", "light_rail": "light rail", "tram": "tram", "monorail": "monorail"}


def describe(p, C, pc, cityname, centre_name, fields=(), prefix="Census:"):
    """pc(path) -> percentile of this unit among the city's populated units for that measure."""
    s = []
    # Record the same selections as the prose, before formatting units or names.
    story = p["story"] = []
    def add(key, **values):
        story.append([key, values] if values else [key])
    pop, dens = p["pop"], p.get("density")
    if not p["res"]:
        add("sparse", pop=pop)
        return f"Few residents ({pop:,}): the land is mostly offices, parks, industry, transport or institutions, so figures about residents are left out."
    add("people", pop=pop, density=dens)
    t = f"{pop:,} residents at {dens:,} per km²"
    q = pc("density")
    if q is not None and q >= 90:
        add("dense")
        t += f", one of the densest neighbourhoods in {cityname}"
    elif q is not None and q <= 10:
        add("thin")
        t += f", one of the most thinly settled in {cityname}"
    add("centre", centre=centre_name, km=round(p["centre_km"]))
    s.append(t + f", {p['centre_km']:.0f} km from {centre_name}.")
    loc = []
    for k, v in (p.get("local") or {}).items():
        if v is None or C.get(k) is None: continue
        q = pc("local." + k)
        if q is not None and (q >= 85 or q <= 15): loc.append((abs(q - 50), k, v))
    loc.sort(key=lambda x: (-x[0], x[1]))
    if loc:
        FK = {k: (l, f) for k, l, f in fields}
        for _, key, value in loc[:3]:
            if key in FK:
                add("local", field=key, value=value, average=round(C[key], 2))
        txt = [LOCAL_TXT[k](v, C[k]) if k in LOCAL_TXT and not (k == "income" and FK.get(k, ("", "usd"))[1] != "usd") else generic_txt(*FK[k], v, C[k])
               for _, k, v in loc[:3] if k in LOCAL_TXT or k in FK]
        s.append(prefix + " " + "; ".join(txt) + ".")
    m = p["m"]
    ht = p.get("ht")
    if ht and ht.get("osm") is not None:
        add("floors", floors=round(ht["osm"]), count=m["bldg"], cover=round(m["cover"]))
        s.append(f"Homes are typically {ht['osm']:.0f} floors high ({m['bldg']:,} buildings, {m['cover']:.0f}% of the ground built on).")
    elif ht and ht.get("m") is not None:
        fl = max(1, round(ht["m"] / STOREY))
        add("height", height=round(ht["m"]), floors=fl, cover=round(m["cover"]))
        s.append(f"Buildings stand about {ht['m']:.0f} m high on average (roughly {fl} floor{'s' if fl != 1 else ''}, satellite estimate); {m['cover']:.0f}% of the ground is built on.")
    near = m.get("poi_near") or {}
    sl = near.get("food", 0) + near.get("shops", 0); q = pc("streetlife")
    if q is not None and q >= 90:
        add("busy", food=near.get("food", 0), shops=near.get("shops", 0))
        s.append(f"A busy street: {near.get('food', 0):,} places to eat or drink and {near.get('shops', 0):,} shops within 500 m.")
    elif q is not None and q <= 10:
        add("quiet", food=near.get("food", 0), shops=near.get("shops", 0))
        s.append(f"Quiet streets: {near.get('food', 0):,} places to eat or drink and {near.get('shops', 0):,} shops within 500 m.")
    q = pc("m.green_pc")
    if q is not None and q >= 90 and m.get("green_pc"):
        add("green", area=round(m["green_pc"]))
        s.append(f"Plenty of public green: {m['green_pc']:,.0f} m² per resident.")
    elif q is not None and q <= 10 and m.get("green_pc") is not None:
        add("bare", area=round(m["green_pc"], 1))
        s.append(f"Little public green space ({m['green_pc']:.1f} m² per resident).")
    st = m.get("station")
    if m.get("rail800") is not None:
        if m["rail800"] >= 50 and st:
            add("rail", share=round(m["rail800"]), station=st["name"], kind=st["kind"])
            s.append(f"{m['rail800']:.0f}% of residents live within 800 m of a station; most are closest to {st['name'] or 'an unnamed stop'} ({KIND.get(st['kind'], st['kind'])}).")
        elif m["rail800"] < 20 and st:
            add("far", share=round(m["rail800"]), station=st["name"], km=round(st["m"] / 1000, 1))
            s.append(f"Few residents ({m['rail800']:.0f}%) live within 800 m of a station; the typical walk to the nearest, {st['name'] or 'unnamed'}, is {st['m'] / 1000:.1f} km.")
    L = p["land"]
    if L.get("slope") is not None and pc("land.slope") is not None and pc("land.slope") >= 92 and L["slope"] >= 4:
        add("steep", share=round(L["slope"]))
        s.append(f"Hilly: homes sit on an average {L['slope']:.0f}% slope.")
    if L.get("heat") is not None and (L.get("passes") or 0) >= 3:
        if L["heat"] >= 2:
            add("hot", temp=round(L["heat"], 1))
            s.append(f"Runs hot in summer: on clear mornings its ground is {L['heat']:.1f} °C hotter than the city average (Landsat).")
        elif L["heat"] <= -2:
            add("cool", temp=round(-L["heat"], 1))
            s.append(f"Stays cool in summer: on clear mornings its ground is {-L['heat']:.1f} °C cooler than the city average (Landsat).")
    if (m.get("road100") or 0) >= 40:
        add("road", share=round(m["road100"]))
        s.append(f"{m['road100']:.0f}% of residents live within 100 m of a motorway or main road.")
    return " ".join(s)


def main():
    cities = {s: load_city(s) for s in CITIES if (data_dir(s) / "measures.json").exists() and (data_dir(s) / "land.csv").exists()}
    # pooled rows of populated units, for cross-city walkability and twins
    rows = []
    for s, (feats, _) in cities.items():
        for f in feats:
            p = f["properties"]
            if p["res"] and p["pop"] >= RES_MIN: rows.append({"city": s, "id": p["id"], "name": p.get("en") or p["name"], "group": p["group"], "t": tier1(p)})
    rows += ankara_units()
    gw = walk_scores(rows)
    Z = zmatrix(rows, TWIN)
    index = {(r["city"], r["id"]): j for j, r in enumerate(rows)}
    allc = sorted({r["city"] for r in rows})
    by_city = {c: np.array([j for j, r in enumerate(rows) if r["city"] == c]) for c in allc}
    summary = []
    for s, (feats, meta) in cities.items():
        c = CITIES[s]; props = [f["properties"] for f in feats]
        res = [p for p in props if p["res"] and p["pop"] >= RES_MIN]
        # within-city walkability and similar units
        R = [{"t": tier1(p)} for p in res]
        cw = walk_scores(R)
        loc_keys = [k for k, _, _ in meta["fields"]]
        sim_rows = [{"t": {**tier1(p), **{("l_" + k): (p.get("local") or {}).get(k) for k in loc_keys}}} for p in res]
        Zs = zmatrix(sim_rows, TWIN + [("l_" + k, None) for k in loc_keys])
        D = ((Zs[:, None, :] - Zs[None, :, :]) ** 2).sum(-1); np.fill_diagonal(D, np.inf)
        # percentiles within the city, for descriptions and the city-average line
        paths = ["density", "streetlife", "m.green_pc", "land.slope"] + ["local." + k for k in loc_keys]
        def val(p, path): return tier1(p)["streetlife"] if path == "streetlife" else g(p, path)
        P = {path: rank([val(p, path) for p in res]) for path in paths}
        pos = {p["id"]: j for j, p in enumerate(res)}
        C = {}
        for k in loc_keys:
            vs = [((p.get("local") or {}).get(k), p["pop"]) for p in props if (p.get("local") or {}).get(k) is not None and p["pop"] > 0]
            C[k] = sum(v * w for v, w in vs) / sum(w for _, w in vs) if vs else None
        TW, TN = {}, defaultdict(dict)
        for p in props:
            j = pos.get(p["id"])
            if j is not None:
                if cw[j]: p["walk"] = {"score": cw[j][0], "parts": cw[j][1]}
                gj = index.get((s, p["id"]))
                if gj is not None and gw[gj]: p.setdefault("walk", {})["global"] = gw[gj][0]
                p["similar"] = [res[k]["id"] for k in np.argsort(D[j], kind="stable")[:5]]
                if gj is not None:
                    tw = {}
                    for oc in allc:
                        if oc == s: continue
                        idx = by_city[oc]; d = ((Z[idx] - Z[gj]) ** 2).sum(1)
                        best = [rows[idx[k]] for k in np.argsort(d, kind="stable")[:2]]
                        tw[oc] = [r["id"] for r in best]
                        for r in best: TN[oc][r["id"]] = [r["name"], r["group"]]
                    TW[p["id"]] = tw
            pc = (lambda path, j=j: None if j is None else P[path][j])
            p["desc"] = describe(p, C, pc, c["name"], c["centre_name"], meta["fields"], c.get("local_prefix", "Census:"))
        out = SITE / s; out.mkdir(exist_ok=True)
        lp = (data_dir(s) / "land_passes.txt").read_text().split() if (data_dir(s) / "land_passes.txt").exists() else []
        atlas = {"city": {**{k: c[k] for k in ("name", "country", "centre", "centre_name", "unit", "group", "source", "lang") if k in c}, "notes": c.get("notes", []), "slug": s,
                          "census": meta["census"], "fields": meta["fields"], "city_avg": {k: (round(v, 1) if v is not None else None) for k, v in C.items()},
                          "heat_passes": lp, "rail": (data_dir(s) / "rail.json").exists() and bool(json.loads((data_dir(s) / "rail.json").read_text()).get("lines")),
                          "elections": (data_dir(s) / "elections.json").exists(), "local_tag": c.get("local_tag", "census"), "pop_label": c.get("pop_label", "official count")},
                 "districts": districts(feats),
                 "units": {"type": "FeatureCollection", "features": feats}}
        (out / "atlas.json").write_text(json.dumps(atlas, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
        (out / "twins.json").write_text(json.dumps({"names": TN, "twins": TW}, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
        (out / "index.html").write_text((HERE / "city.html").read_text().replace("CITY_SLUG", s))
        for extra in ("rail.json", "elections.json"):
            if (data_dir(s) / extra).exists(): shutil.copyfile(data_dir(s) / extra, out / extra)
        tp = sum(p["pop"] for p in props)
        summary.append({"slug": s, "name": c["name"], "country": c["country"], "cc": COUNTRY_CODE[c["country"]], "units": len(props), "pop": tp, "unit": c["unit"],
                        "lon": round(c["centre"][0], 3), "lat": round(c["centre"][1], 3)})
        print(f"{s}: {len(props)} units, {tp:,} residents, atlas {(out / 'atlas.json').stat().st_size // 1024} KB")
    summary.sort(key=lambda x: x["name"])
    summary.append({"slug": "ankara", "name": "Ankara", "country": "Türkiye", "cc": "TR", "units": 497, "pop": 5157000, "unit": "mahalle", "lon": 32.86, "lat": 39.93, "href": "../ankara/"})
    names = {"ankara": "Ankara", **{s: CITIES[s]["name"] for s in cities}}
    (SITE / "cities.json").write_text(json.dumps({"cities": summary, "names": names}, ensure_ascii=False, indent=1), encoding="utf-8")
    place_areas.build()
    (SITE / "cities").mkdir(exist_ok=True)
    esc = lambda t: t.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
    rows = "".join(f'<tr data-slug="{x["slug"]}" data-n="{esc(x["name"])}" data-c="{esc(x["country"])}" data-cc="{x["cc"]}" data-p="{x["pop"]}" data-u="{x["units"]}" data-unit="{esc(x["unit"])}" data-lat="{x["lat"]}" data-lon="{x["lon"]}"><td><a href="{x["slug"]}/">{esc(x["name"])}</a></td><td>{esc(x["country"])}</td><td class="n">{x["units"]:,}</td><td class="u">{esc(x["unit"])}</td><td class="n">{x["pop"]:,}</td></tr>' for x in sorted(summary, key=lambda x: (x["country"], x["name"])))
    # the city list is the home page; /cities/ (the old address) forwards to it
    (SITE / "index.html").write_text((HERE / "index_cities.html").read_text().replace("<!--ROWS-->", rows).replace("<!--N-->", str(len(summary))), encoding="utf-8")
    (SITE / "cities" / "index.html").write_text('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Neighbourhood atlas</title>'
                                                '<meta http-equiv="refresh" content="0; url=../"><link rel="canonical" href="../"></head>'
                                                '<body><a href="../">Neighbourhood atlas: every city</a></body></html>\n', encoding="utf-8")


if __name__ == "__main__":
    main()
