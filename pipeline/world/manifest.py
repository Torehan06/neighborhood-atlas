"""Capability manifest: what each city's generated data actually contains.

  python3 pipeline/world/manifest.py [--dir dist]  ->  <dir>/<slug>/manifest.json for every city in <dir>/cities.json

Reads only built output (files and per-unit metrics), so a feature is "available" exactly when the data for it is
present. Nothing is assumed from the city's name. Schema: docs/manifest.md. Deterministic (sorted keys, no times).
Also called at the end of w_build.main().
"""
import argparse, json, os
from collections import Counter
from pathlib import Path

SCHEMA = 1
MIN_SHARE = 0.10   # a per-unit metric must be non-null for this share of units to count as present
ELEC_FILE_ROOT = {"ankara": "elections.json"}
REACH_IDS = Path(__file__).resolve().parents[2] / "data" / "reach-cities.json"   # atlas slug -> reach dataset id, where they differ


def _load(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _flat_counts(metrics):
    """{'a.b': non-null count} over every unit of a metrics.json (units are dicts of scalars or one-level dicts)."""
    c = Counter()
    for v in metrics.values():
        for k, x in v.items():
            if isinstance(x, dict):
                for kk, vv in x.items():
                    if vv is not None:
                        c[f"{k}.{kk}"] += 1
            elif x is not None:
                c[k] += 1
    return c


class View:
    """Uniform read access to one city's built data (world layout or the Ankara layout)."""

    def __init__(self, root, slug):
        self.root, self.slug = Path(root), slug
        self.d = self.root / slug
        self.world = (self.d / "atlas.json").exists()
        metrics = _load(self.d / "metrics.json") or {}
        self.n = len(metrics)
        self.counts = _flat_counts(metrics)
        self.map = _load(self.d / "map.json") or {}
        self.city = (self.map.get("city") or {}) if self.world else {}
        self.fields = [f[0] for f in self.city.get("fields", [])]
        # elections: per-city file for world cities, site-root file for Ankara (kept published for outside users)
        ep = self.d / "elections.json" if self.world else self.root / ELEC_FILE_ROOT.get(slug, "elections.json")
        self.el = _load(ep) if ep.exists() else None

    def has(self, *paths):
        """True when any listed metric path is non-null for >= MIN_SHARE of units."""
        need = max(1, int(self.n * MIN_SHARE))
        return any(self.counts.get(p, 0) >= need for p in paths)

    def local_count(self, key):
        """Units with a non-null value for one census/extra field (world layout: metrics.json `local`)."""
        return self.counts.get("local." + key, 0)

    def file(self, name):
        return (self.d / name).exists()

    def nonempty_dir(self, name):
        p = self.d / name
        return p.is_dir() and any(p.iterdir())


def _f(available, source=None, note=None):
    out = {"available": bool(available)}
    if source and available:
        out["source"] = source
    if note and available:
        out["note"] = note
    return out


def features(v):
    F = {}
    W = v.world
    ank = not W and v.slug == "ankara"
    census = v.city.get("source") if W else "TUIK (Turkish Statistical Institute) address-based population records"
    # --- core, measured the same way everywhere
    F["density"] = _f(bool(v.map.get("u", {}).get("density")) and any(x is not None for x in v.map["u"]["density"]), census)
    F["walkability"] = _f(v.has("walk.score"), "OpenStreetMap streets and places; derived score", "derived index, see About")
    F["amenities"] = _f(v.has("m.poi_near", "urban.poi_near"), "OpenStreetMap" + (" and Overture Maps places" if not ank else " merged with Overture Maps places"))
    F["street_connectivity"] = _f(v.has("m.junc_km2", "urban.junc_km2"), "OpenStreetMap street network; built-up land from ESA WorldCover 2021")
    F["walk_reach"] = _f(v.has("m.reach"), "OpenStreetMap streets, homes and places; Overture Maps places", "places an average resident reaches within 800 m on foot")
    F["walk_scores"] = _f(v.has("foot.errands"), "OpenStreetMap streets, homes and places; Overture Maps places", "errands and discovery scores from the 10-minute walk figures; how much is nearby, not how good a place is to live")
    F["green_space"] = _f(v.has("m.green_pct", "urban.green_pct"), "OpenStreetMap land use")
    F["building_cover"] = _f(v.has("m.cover", "urban.cover"), "OpenStreetMap buildings")
    F["footprints"] = _f(v.has("m.fp_med", "urban.fp_med"), "OpenStreetMap buildings")
    F["transit_access"] = _f(v.has("m.rail800", "m.bus300", "access.rail800", "access.bus300"), "OpenStreetMap stations/stops" + (" and EGO bus stops" if ank else ""), "share of residents within 800 m of rail / 300 m of a bus stop (model)")
    F["centre_distance"] = _f(any(x is not None for x in v.map.get("u", {}).get("centre_km", v.map.get("u", {}).get("dist_kizilay_km", []))), "distance to the city centre point")
    # --- land
    F["heat"] = _f(v.has("land.heat"), "Landsat 8/9 surface temperature", "summer pass average vs city average")
    hp = v.city.get("heat_partial")
    if hp and F["heat"]["available"]:     # too cloudy for a full map: say how much is covered and where the data is
        F["heat"].update(partial=True, covered_share=round(hp["share_pct"] / 100, 3), source_url=hp["source_url"], scenes=hp["scenes"],
                         note="partial coverage: only the neighbourhoods with enough clear satellite passes have a value, the rest are blank")
    F["terrain"] = _f(v.has("land.slope", "land.elev_m"), "Copernicus GLO-30 DEM")
    # --- buildings
    F["skyline"] = _f(v.has("ht.m"), "GHS-BUILT-H 2018 (EU JRC) building height", "modelled height, 100 m grid")
    F["floors"] = _f(v.has("ht.osm", "m.floors", "floors.typ"), "OpenStreetMap building:levels where well tagged")
    bfields = [k for k in v.fields if k.startswith("built_")]
    F["building_age"] = _f(v.has("urban.pre2007", "urban.code2018", "era") or bool(bfields) and any(v.local_count(k) >= max(1, int(v.n * MIN_SHARE)) for k in bfields),
                           "ABB building report by earthquake code" if ank else census, "share of buildings by construction period / earthquake code" if ank else "fields: " + ", ".join(bfields))
    F["earthquake_code"] = _f(v.has("urban.pre2007", "urban.code2018"), "ABB building report by earthquake code" if ank else None)
    F["hazards"] = _f(v.has("hazard.fault_km", "hazard.flood_calls"), "fault distance and flood call records" if ank else None)
    # --- people
    F["census"] = _f(bool(v.fields) or (ank and v.has("mix.migrants", "mix.students")), census, ("fields: " + ", ".join(v.fields)) if v.fields else "TUIK-based demographic mix")
    F["age"] = _f(v.has("local.median_age", "local.mean_age", "local.p65", "age.median"), census, "estimated" if ank else None)
    F["income"] = _f(any(k in v.fields for k in ("income", "income_hh", "high_income", "low_income", "rich")) or v.has("ses"), census, "estimated socio-economic score" if ank else None)
    F["housing_tenure"] = _f(any(k in v.fields for k in ("owner", "renter", "private_rent", "social_rent")), census)
    F["rent"] = _f(v.has("rent_m2") or "rent" in v.fields, "Emlakjet/Evdeger district averages spread by estimated wealth and era" if ank else census, "model, labelled as an estimate" if ank else None)
    F["archetypes"] = _f(v.has("arch.downtown", "arch.young_urban") and bool(v.map.get("archetypes")), "formulas in pipeline/02_features.py", "derived scores from measured fields")
    a2 = _load(v.d / "arch2.json") or {}
    a2n = sum(1 for sc in (a2.get("u") or {}).values() if any(x is not None for x in sc))
    loc = [d["id"] for d in a2.get("defs", []) if d.get("scope") == "local"]
    F["archetypes_v2"] = _f(a2n >= max(1, int(v.n * MIN_SHARE)), "measured inputs only, the same formulas in every city; see docs/archetypes-v2.md",
                            "derived scores from measured fields" + ("; local: " + ", ".join(loc) if loc else ""))
    ch = _load(v.d / "change.json") or {}
    ser = (ch.get("vote") or {}).get("series") or []
    F["change_flipped"] = _f(bool(ser), (ch.get("vote") or {}).get("source"),
                             "winner of the same kind of election, consecutive elections only: " + ", ".join(f"{x['kind']} {int(min(d for d in x['dates'] if d))}-{int(max(d for d in x['dates'] if d))}" for x in ser[:6] if any(x["dates"])))
    yrs = (ch.get("built") or {}).get("epochs") or []
    F["change_grew"] = _f(bool(yrs) or bool(ch.get("voters")), "; ".join(x for x in [(ch.get("built") or {}).get("source"), (ch.get("voters") or {}).get("source")] if x),
                          "built-up surface" + (f" {yrs[0]}-{yrs[-1]} in 5-year steps" if yrs else "") + ("; registered voters 2014, 2019, 2023, 2024" if ch.get("voters") else ""))
    F["change_densified"] = _f(bool(yrs), (ch.get("built") or {}).get("source"), "change of built-up share of the neighbourhood, where at least 10% was built at the start")
    F["commute"] = _f(v.has("commute.kizilay", "commute.ulus") and bool(v.map.get("dests")), "commute model on the rail network", "model")
    F["priorities_match"] = _f(F["archetypes"]["available"] and F["commute"]["available"] and F["rent"]["available"], "weights over measured fields and models")
    F["similar_places"] = _f(v.nonempty_dir("profiles"), "nearest neighbours on measured fields")
    # --- transit network
    rail = _load(v.d / "rail.json") if W else None
    has_lines = bool((rail or {}).get("lines")) if W else bool(v.map.get("rail"))
    F["rail"] = _f(has_lines, "OpenStreetMap" + (" with Ankara metro/rail inventory" if ank else ""))
    F["rail_q"] = _f(v.file("rail-q.json"), "OpenStreetMap")
    F["station_catchments"] = _f(ank and any("p800" in s for s in v.map.get("stations", [])), "TUIK residents within 800 m and 1.5 km of each station")
    # --- politics
    ne = len((v.el or {}).get("elections", []))
    F["elections"] = _f(ne > 0, str((v.el or {}).get("source") or "official results")[:160])
    em = (v.el or {}).get("m") or {}
    F["election_turnout"] = _f(any(isinstance(r, list) and r and r[0] is not None for m in em.values() if isinstance(m, dict) for r in m.values()), "official results")
    F["contests"] = _f(ne > 0 and (bool((v.city.get("el_meta") or {}).get("sub")) if W else v.has("ge2023.CHP", "el2024.shares")), "official results", "per-contest, per-choice vote layers")
    F["political_history"] = _f(ne >= 2 and (v.has("vhist") if ank else True), "official results")
    # --- cross-city and directory
    tw = _load(v.d / "twins.json")
    F["twins"] = _f(bool((tw or {}).get("twins")) and v.nonempty_dir("twins"), "nearest neighbours across cities on measures built the same way everywhere")
    pl = _load(v.d / "places.json")
    F["places"] = _f(bool(pl), "OpenStreetMap / Overture places by neighbourhood")
    F["websites"] = _f(bool(_load(v.d / "websites.json")), "Wikidata and official sites")
    root_off = _load(v.root / "officials.json") or {}
    F["directory"] = _f(v.slug in root_off and bool(root_off[v.slug].get("units")), "official registers and Wikidata")
    F["representatives"] = _f(v.file("seats.json") or v.file("city_elections.json") or v.file("district_elections.json"), "official results and rosters")
    # --- shared reach dataset (installed into the site by pipeline/fetch_reach.py, after the build)
    rid = (_load(REACH_IDS) or {}).get("map", {}).get(v.slug, v.slug)
    version = "v2" if (v.root / "reach/v2" / rid / "manifest.json").exists() else "v1"
    idx = _load(v.root / "reach" / version / "index.json") or {}
    ent = next((c for c in idx.get("cities", []) if c.get("id") == rid), None)
    F["reach"] = _f(bool(ent), f"shared reach dataset {version} (OpenStreetMap streets, stations and lines; GHSL GHS-POP 2025) and reach engine",
                    "walking and rail; ride times are modelled, not timetables")
    if ent:
        F["reach"].update({"id": rid, "bytes": ent.get("bytes"), "version": version})
    F["transit_reach_link"] = _f(F["reach"]["available"], f"link to the same city in Transit Reach, and its share of residents within 800 m of a station from the shared reach dataset {version}",
                                 "the number is the city's, the same one Transit Reach shows; the neighbourhood profile stays here and station analysis stays in Transit Reach")
    ct = _load(v.d / "commute.json") or {}
    F["centre_travel_time"] = _f(len(ct.get("min", {})) >= max(1, int(v.n * MIN_SHARE)), f"shared reach engine on the shared reach dataset {version} (walking and rail)",
                                 "model: modelled ride times, centroid of each neighbourhood to the centre point")
    F["where_live"] = _f(F["reach"]["available"] and F["centre_travel_time"]["available"] and F["density"]["available"],
                         "shared reach engine commute times plus the city's measured metrics", "model: a ranking from the weights you set, not a recommendation")
    pj = _load(v.d / "reach-poi.json") or {}
    F["reach_poi"] = _f(bool(pj.get("grocery")) and bool(pj.get("park")), "OpenStreetMap and Overture Maps places; OpenStreetMap public green areas",
                        "food shops and parks counted per reach area")
    return F


def build(root):
    root = Path(root)
    cities = _load(root / "cities.json") or {"cities": []}
    slugs = sorted(c["slug"] for c in cities["cities"])
    out = {}
    for s in slugs:
        if not (root / s).is_dir():
            continue
        m = {"schema": SCHEMA, "slug": s, "features": dict(sorted(features(View(root, s)).items()))}
        (root / s / "manifest.json").write_text(json.dumps(m, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
        out[s] = m
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="dist")
    a = ap.parse_args()
    res = build(a.dir)
    ids = sorted({k for m in res.values() for k in m["features"]})
    for k in ids:
        n = sum(1 for m in res.values() if m["features"][k]["available"])
        print(f"{k:22s} {n:2d}/{len(res)}")
