"""Official rent and building-age tables for the world cities -> data/world/<slug>/extras-<name>.json (see w_build.add_extras).

  python3 x_extras.py <slug>      run by .github/workflows/official-extras.yml (needs the open-data hosts, which Actions can reach)

One function per source; SOURCES maps a city to the functions that apply. Values are copied from the official table (or, where a
table is published on a different geography, apportioned with the stated rule) and never estimated; a city with no entry here has
no official source found yet (BLOCKERS.md).
"""
import json, sys
from collections import defaultdict
import numpy as np, shapely
from shapely.geometry import shape
from wcommon import CITIES, city, data_dir, raw_dir, get, load_units, ROOT


def save(slug, name, doc):
    p = data_dir(slug) / f"extras-{name}.json"
    p.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    n = {k: sum(1 for v in doc["values"].values() if v.get(k) is not None) for k, _, _ in doc["fields"]}
    print(f"{slug}: {p.name}: {n} of {len(doc['values'])} neighbourhoods")


# ---------------------------------------------------------------- United States: ACS tables by census tract, apportioned by area
NYC = {"state": "36", "counties": ["005", "047", "061", "081", "085"]}


def acs(slug):
    """ACS 5-year (latest via Census Reporter): median gross rent B25064, year structure built B25034, renter households B25003.
    Tracts are apportioned to the city's neighbourhood polygons by the share of each tract's area (the rule us() in adapters.py uses).
    Rent: mean of tract medians weighted by the apportioned renter households. Building age: shares of homes."""
    from pyproj import Transformer
    from adapters import read_shp
    cfg = CITIES[slug].get("us") or NYC
    U = load_units(slug)
    zb = get(f"https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_{cfg['state']}_tract_500k.zip", raw_dir(slug) / "tracts.zip").read_bytes()
    tracts = [(r["GEOID"], g) for r, g in read_shp(zb) if g is not None and r["COUNTYFP"] in cfg["counties"]]
    tr = Transformer.from_crs(4326, 5070, always_xy=True)
    m = lambda g: shapely.transform(g, lambda p: np.column_stack(tr.transform(p[:, 0], p[:, 1])))
    data, labels, release = {}, {}, None
    for cty in cfg["counties"]:
        for t in ("B25064", "B25034", "B25003"):
            d = get(f"https://api.censusreporter.org/1.0/data/show/latest?table_ids={t}&geo_ids=140|05000US{cfg['state']}{cty}").json()
            release = d["release"]["name"]
            labels[t] = {k: v["name"] for k, v in d["tables"][t]["columns"].items()}
            for gid, v in d["data"].items(): data.setdefault(gid.split("US")[1], {}).update(v[t]["estimate"])
    L = labels["B25034"]
    find = lambda frag: [k for k, n in L.items() if frag in n]
    old = find("1939 or earlier") + find("1940 to 1949")
    new = find("2020 or later") + find("2010 to 2019") + find("2000 to 2009")
    if len(old) != 2 or len(new) != 3: sys.exit(f"{slug}: unexpected B25034 columns {L}")
    tot = "B25034001"
    UM = [m(u["geometry"]) for u in U]; tree = shapely.STRtree(UM)
    S = [defaultdict(float) for _ in U]
    for gid, g in tracts:
        a = data.get(gid)
        if not a: continue
        gm = m(g); A = gm.area
        rent, rh = a.get("B25064001"), a.get("B25003003") or 0
        for j in tree.query(gm, predicate="intersects"):
            w = gm.intersection(UM[j]).area / A
            if w <= 0.001: continue
            if rent and rent > 0 and rh > 0: S[j]["rent_w"] += w * rh; S[j]["rent_x"] += w * rh * rent
            S[j]["tot"] += w * (a.get(tot) or 0)
            S[j]["old"] += w * sum(a.get(k) or 0 for k in old); S[j]["new"] += w * sum(a.get(k) or 0 for k in new)
    vals = {}
    for u, s in zip(U, S):
        v = {}
        if s["rent_w"] >= 50: v["rent"] = int(round(s["rent_x"] / s["rent_w"], -1))
        if s["tot"] >= 200: v["built_pre1950"] = round(100 * s["old"] / s["tot"]); v["built_since2000"] = round(100 * s["new"] / s["tot"])
        vals[u["id"]] = v
    save(slug, "acs", {"source": f"US Census Bureau {release}, tables B25064 (median gross rent), B25034 (year structure built) and B25003 (tenure), census tracts apportioned to neighbourhoods by area; rent is the mean of tract medians weighted by renter households",
                       "fields": [["rent", "Median gross rent (USD per month, renter households)", "usd"],
                                  ["built_pre1950", "Homes built before 1950", "pct"], ["built_since2000", "Homes built since 2000", "pct"]],
                       "values": vals})


SOURCES = {s: [acs] for s in ("boston", "chicago", "losangeles", "newyork", "philadelphia", "sanfrancisco", "washington")}

if __name__ == "__main__":
    for fn in SOURCES.get(sys.argv[1], []): fn(sys.argv[1])
    if sys.argv[1] not in SOURCES: print(f"{sys.argv[1]}: no official rent or building-age source wired yet")
