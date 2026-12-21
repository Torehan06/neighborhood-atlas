"""Archetypes v2: neighbourhood archetypes defined from measured inputs only, for every city (Ankara included).

  python3 pipeline/world/archetypes2.py [--dir dist]            ->  <dir>/<slug>/arch2.json for every city in <dir>/cities.json
  python3 pipeline/world/archetypes2.py --report docs/archetypes-v2.md [--dir dist]    also writes the validation report

Reads only the built output (map.json, metrics.json), so it runs at the end of w_build.main, before the capability manifest.

Two kinds of archetype, both a weighted mean of 0-100 terms:
  core   the same formula and the same inputs in every city. Each input is turned into its percentile among the residential
         neighbourhoods of ALL cities pooled (so "dense" or "tall" means the same thing everywhere), then each term is the
         percentile (+), 100 minus it (-) or closeness to the middle (mid). Inputs are measured: census density, building count,
         GHS-BUILT-H building height, street intersections, places within walking distance, green land use, rail and bus access,
         distance to the centre, land-surface heat and slope. A unit missing an input is scored on the terms it has, and gets no
         score when the terms it has carry less than 70% of the weight.
  local  only where the measured signal exists: (a) census concepts (age, tenure, children, cars, degree, income, foreign-born)
         ranked within the city, because every country counts them differently; an archetype needs all of its concepts for the
         city; (b) Ankara only: share of buildings built before the 2007 earthquake code, after the 2018 code, and growth of the
         voter roll 2014-2024.
Nothing is estimated by hand; no archetype uses the hand estimates behind Ankara's v1 archetypes.
Deterministic (sorted keys, integers).
"""
import argparse, json, math
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
MIN_WEIGHT = 0.70
EVERYDAY_STREET = ("food", "shops")

# ---- inputs: key -> (label, how it is measured)
INPUTS = {
    "dens": "population density (people per km2; census or official register)",
    "bk": "buildings per km2 (OpenStreetMap)",
    "h50": "median building height in metres (GHS-BUILT-H 2018, 100 m grid)",
    "h90": "90th percentile building height in metres (GHS-BUILT-H 2018)",
    "inter": "street intersections per km2 (OpenStreetMap)",
    "street": "food places and shops within walking distance (OpenStreetMap, Overture)",
    "ess800": "share of residents with every essential within 800 m (model on OpenStreetMap places)",
    "bus300": "share of residents within 300 m of a bus stop (OpenStreetMap)",
    "rail800": "share of residents within 800 m of a rail station (OpenStreetMap)",
    "cen": "distance to the city centre point in km",
    "grn": "share of land that is park, garden, forest or other green land use (OpenStreetMap)",
    "heat": "summer land-surface temperature against the city average (Landsat 8/9)",
    "slope": "mean slope of the ground in degrees (Copernicus DEM)",
    "relief": "elevation range inside the unit in metres (Copernicus DEM)",
}
RANK_FLOORS = {"dens": 1, "bk": 1, "inter": 1, "street": 0, "cen": 0}

# ---- core archetypes: (id, [(input, mode, weight)]), mode + (percentile), - (100 - percentile), mid (closeness to the middle)
CORE = [
    ("centre_core", [("cen", "-", .35), ("dens", "+", .20), ("street", "+", .20), ("rail800", "+", .10), ("h90", "+", .15)]),
    ("highrise", [("h90", "+", .40), ("h50", "+", .25), ("dens", "+", .25), ("grn", "-", .10)]),
    ("dense_midrise", [("dens", "+", .25), ("bk", "+", .20), ("inter", "+", .20), ("h50", "mid", .25), ("grn", "-", .10)]),
    ("walkable_mixed", [("street", "+", .30), ("ess800", "+", .25), ("inter", "+", .25), ("bus300", "+", .10), ("bk", "+", .10)]),
    ("transit_rich", [("rail800", "+", .50), ("bus300", "+", .20), ("cen", "-", .15), ("dens", "+", .15)]),
    ("green_spacious", [("grn", "+", .40), ("dens", "-", .30), ("bk", "-", .20), ("heat", "-", .10)]),
    ("lowrise_suburb", [("h50", "-", .30), ("cen", "+", .25), ("dens", "-", .15), ("street", "-", .15), ("rail800", "-", .15)]),
    ("edge_open", [("dens", "-", .35), ("cen", "+", .25), ("bk", "-", .20), ("street", "-", .10), ("inter", "-", .10)]),
    ("hot_paved", [("heat", "+", .50), ("grn", "-", .30), ("bk", "+", .20)]),
    ("hillside", [("slope", "+", .70), ("relief", "+", .30)]),
]

# ---- local archetypes from census concepts, ranked within the city: concept -> [(field, sign)] in order of preference
CONCEPTS = {
    "young": [("median_age", -1), ("mean_age", -1), ("p65", -1)],
    "old": [("p65", 1), ("median_age", 1), ("mean_age", 1)],
    "kids": [("u15", 1), ("u18", 1), ("kids", 1), ("couple_kids", 1)],
    "owner": [("owner", 1)],
    "renter": [("private_rent", 1), ("renter", 1), ("owner", -1)],
    "nocar": [("no_car", 1)],
    "degree": [("degree", 1), ("grad", 1)],
    "income": [("income", 1), ("income_hh", 1), ("rich", 1), ("top_q", 1), ("high_income", 1)],
    "lowinc": [("poverty", 1), ("low_income", 1), ("child_poverty", 1), ("social_rent", 1), ("income", -1), ("income_hh", -1)],
    "foreign": [("foreign_born", 1), ("foreign", 1), ("born_abroad", 1), ("immigrant", 1), ("foreign_bg", 1), ("migrant", 1)],
}
LOCAL = [
    ("young_renters", [("young", .5), ("renter", .5)]),
    ("family_owners", [("kids", .5), ("owner", .5)]),
    ("older_settled", [("old", .6), ("owner", .4)]),
    ("car_free_households", [("nocar", 1.0)]),
    ("degree_income", [("degree", .5), ("income", .5)]),
    ("lower_income", [("lowinc", 1.0)]),
    ("international", [("foreign", 1.0)]),
]
# ---- Ankara-only local archetypes (earthquake-code building age from the ABB report, voter roll growth from YSK registers)
ANKARA = [
    ("old_stock", [("pre2007", "+", .45), ("h50", "-", .30), ("bk", "+", .25)]),
    ("new_stock", [("code2018", "+", .60), ("h90", "+", .20), ("grn", "-", .20)]),
    ("fast_growth", [("growth", "+", .60), ("code2018", "+", .40)]),
]
LOCAL_INPUTS = {"pre2007": "share of buildings built before the 2007 earthquake code (ABB building report)",
                "code2018": "share of buildings built under the 2018 earthquake code (ABB building report)",
                "growth": "growth of registered voters 2014 to 2024 (YSK registers)"}
SCOPE_ANKARA = {"old_stock", "new_stock", "fast_growth"}
NAMES = {
    "centre_core": ("Central core", "Close to the centre, dense, many food places and shops, rail nearby, tall buildings"),
    "highrise": ("High-rise districts", "Tall buildings, dense, little green land use"),
    "dense_midrise": ("Dense mid-rise grid", "Dense and built-up with a connected street grid and mid-height buildings"),
    "walkable_mixed": ("Walkable and mixed", "Many food places and shops within walking distance, essentials within 800 m, a fine street grid"),
    "transit_rich": ("Transit-rich", "Most residents within 800 m of a rail station and 300 m of a bus stop"),
    "green_spacious": ("Green and spacious", "Much green land use, few people and buildings per km2, cooler in summer"),
    "lowrise_suburb": ("Low-rise suburb", "Low buildings, farther from the centre, few shops, little rail"),
    "edge_open": ("Edge and open land", "Very low density, far from the centre, few buildings and shops"),
    "hot_paved": ("Hot and paved", "Hotter than the city average in summer, little green land use, many buildings"),
    "hillside": ("Hillside", "Steep ground with a large elevation range"),
    "young_renters": ("Young renters", "Younger than the city and more households renting (census)"),
    "family_owners": ("Family homeowners", "More children and more owner-occupied homes than elsewhere in the city (census)"),
    "older_settled": ("Older and settled", "Older residents and more owner-occupied homes (census)"),
    "car_free_households": ("Car-free households", "More households without a car than elsewhere in the city (census)"),
    "degree_income": ("Degree and income", "More residents with a degree and higher incomes than elsewhere in the city (census)"),
    "lower_income": ("Lower income", "More poverty, low income or social renting than elsewhere in the city (census)"),
    "international": ("International mix", "More foreign-born residents than elsewhere in the city (census)"),
    "old_stock": ("Older low-rise stock", "Most buildings date from before the 2007 earthquake code, low and closely built; the nearest measured signal to self-built or pre-renewal areas (Ankara)"),
    "new_stock": ("Newest buildings", "A high share of buildings built under the 2018 earthquake code, taller and less green; the nearest measured signal to renewal (Ankara)"),
    "fast_growth": ("Fast-growing", "The registered-voter roll grew fastest 2014 to 2024 and the newest code share is high (Ankara)"),
}
LOCAL_LABEL = {"young": "median age (low) or share aged 65+ (low)", "old": "share aged 65+ or median age", "kids": "share of children",
               "owner": "owner-occupied households", "renter": "privately renting households (or not owner-occupied)",
               "nocar": "households without a car", "degree": "share with a degree", "income": "income or share of high-income households",
               "lowinc": "poverty, low income or social renting", "foreign": "foreign-born or immigrant residents"}


def g(d, *path):
    for k in path:
        if not isinstance(d, dict) or d.get(k) is None: return None
        d = d[k]
    return d


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def extract(root, slug, ank):
    """-> list of dicts: id, name, res, inputs {key: value|None}, local {field: value}, extra {pre2007, code2018, growth}"""
    d = Path(root) / slug
    mp, mt = load(d / "map.json"), load(d / "metrics.json")
    U = mp["u"]; rows = []
    for i, uid in enumerate(U["id"]):
        m = mt.get(uid) or {}
        b = m.get("urban") if ank else m.get("m")
        b = b or {}
        near = b.get("poi_near") or {}
        area = U["area_km2"][i]
        bk = (b.get("bldg") / area) if b.get("bldg") is not None and area else None
        acc = m.get("access") if ank else m.get("m")
        acc = acc or {}
        st = sum(near.get(k, 0) for k in EVERYDAY_STREET) if near else None
        v = {"dens": U["density"][i], "bk": bk, "h50": g(m, "ht", "m"), "h90": g(m, "ht", "m90"), "inter": b.get("inter_km2"), "street": st,
             "ess800": acc.get("ess800"), "bus300": acc.get("bus300"), "rail800": acc.get("rail800"), "cen": U["centre_km"][i],
             "grn": b.get("green_pct"), "heat": g(m, "land", "heat") if (g(m, "land", "passes") or 0) >= 3 or ank else None,
             "slope": g(m, "land", "slope"), "relief": g(m, "land", "relief_m")}
        ex = {}
        if ank:
            ex = {"pre2007": b.get("pre2007"), "code2018": b.get("code2018"), "growth": m.get("growth_14_24")}
        rows.append({"id": uid, "name": U["name"][i], "res": bool(U["res"][i]), "pop": U["pop"][i] or 0, "v": v, "local": m.get("local") or {}, "ex": ex})
    return rows


def tf(k, x):
    if x is None: return None
    x = float(x)
    if not math.isfinite(x): return None
    # Only rank matters. Keep the floors, but avoid log rounding that can
    # collapse adjacent values into different ties on macOS and Linux.
    if k in RANK_FLOORS: return max(x, RANK_FLOORS[k])
    return x


class Ranker:
    """Midrank percentile (0-100) of a value among a sorted pool."""
    def __init__(self, vals):
        self.s = np.sort(np.array(vals, float)) if len(vals) else np.array([0.0])

    def __call__(self, x):
        lo, hi = np.searchsorted(self.s, x, "left"), np.searchsorted(self.s, x, "right")
        return 100.0 * (lo + hi) / 2 / len(self.s)


def terms_score(terms, get):
    """terms: [(key, mode, weight)], get(key) -> percentile or None  ->  score or None"""
    num = den = tot = 0.0
    for k, mode, w in terms:
        tot += w; p = get(k)
        if p is None: continue
        t = p if mode == "+" else 100 - p if mode == "-" else 100 - 2 * abs(p - 50)
        num += w * t; den += w
    return None if tot == 0 or den / tot < MIN_WEIGHT else num / den


def concept_values(rows, conc):
    """-> {id: percentile within the city or None}, the field used, or None when fewer than half the residential units have it"""
    res = [r for r in rows if r["res"]]
    for field, sign in CONCEPTS[conc]:
        vals = [(r["id"], r["local"].get(field)) for r in res]
        ok = [(i, float(x)) for i, x in vals if x is not None]
        if len(ok) >= max(10, 0.5 * len(res)) if len(res) >= 20 else len(ok) >= 0.5 * max(1, len(res)):
            rk = Ranker([x for _, x in ok])
            return {i: (rk(x) if sign > 0 else 100 - rk(x)) for i, x in ok}, field
    return None, None


def build(root):
    root = Path(root)
    cities = load(root / "cities.json")["cities"]
    slugs = sorted(c["slug"] if isinstance(c, dict) else c for c in cities) if isinstance(cities, list) else sorted(cities)
    data = {s: extract(root, s, s == "ankara") for s in slugs if (root / s / "metrics.json").exists() and (root / s / "map.json").exists()}
    # pooled rankers over residential units of every city
    pool = {k: [] for k in INPUTS}
    for rows in data.values():
        for r in rows:
            if not r["res"]: continue
            for k in INPUTS:
                t = tf(k, r["v"][k])
                if t is not None: pool[k].append(t)
    rank = {k: Ranker(v) for k, v in pool.items()}
    out = {}
    for s, rows in data.items():
        ank = s == "ankara"
        res = [r for r in rows if r["res"]]
        # within-Ankara rankers for the Ankara-only inputs
        lrank = {}
        if ank:
            for k in LOCAL_INPUTS:
                vals = [tf("x", r["ex"].get(k)) for r in res]; vals = [x for x in vals if x is not None]
                lrank[k] = Ranker(vals)
        conc, used = {}, {}
        for c in CONCEPTS:
            cv, f = concept_values(rows, c)
            if cv is not None: conc[c] = cv; used[c] = f
        defs = [(a, "core", t) for a, t in CORE]
        for a, t in LOCAL:
            if all(c in conc for c, _ in t): defs.append((a, "local", t))
        if ank: defs += [(a, "local", t) for a, t in ANKARA]
        units = {}
        for r in res:
            sc = []
            for a, scope, t in defs:
                if scope == "core" or a in SCOPE_ANKARA:
                    def get(k, r=r):
                        if k in LOCAL_INPUTS:
                            x = tf("x", r["ex"].get(k)); return None if x is None else lrank[k](x)
                        x = tf(k, r["v"].get(k)); return None if x is None else rank[k](x)
                    val = terms_score(t, get)
                else:
                    num = den = 0.0
                    for c, w in t:
                        p = conc[c].get(r["id"])
                        if p is not None: num += w * p; den += w
                    val = num / den if den >= MIN_WEIGHT else None
                sc.append(None if val is None else int(round(val)))
            if any(x is not None for x in sc): units[r["id"]] = sc
        out[s] = {"defs": [{"id": a, "scope": scope, "formula": [list(x) for x in t]} for a, scope, t in defs],
                  "concepts": used, "u": units, "n": len(res)}
    return out, data


def write(root, out):
    root = Path(root)
    for s, o in out.items():
        doc = {"schema": 1, "pool": "all cities", "defs": o["defs"], "fields": o["concepts"],
               "u": {k: o["u"][k] for k in sorted(o["u"])}}
        (root / s / "arch2.json").write_text(json.dumps(doc, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    print(f"archetypes v2: {len(out)} cities, {sum(len(o['u']) for o in out.values())} neighbourhoods scored")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(HERE.parent.parent / "dist"))
    ap.add_argument("--report")
    a = ap.parse_args()
    out, data = build(a.dir)
    write(a.dir, out)
    if a.report:
        import archetypes2_report
        archetypes2_report.report(a.dir, out, data, a.report)


if __name__ == "__main__":
    main()
