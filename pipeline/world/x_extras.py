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


# ---------------------------------------------------------------- Paris: INSEE census 2021, IRIS table "logement" (period of construction)
def paris_age(slug):
    """Share of main residences built before 1946, from INSEE's IRIS housing table (P21_RP_ACH19 + P21_RP_ACH45 of P21_RP_ACHTOT),
    copied for each IRIS (the atlas's neighbourhood id is the IRIS code)."""
    import csv, io, zipfile
    from adapters import INSEE
    path = INSEE["log"]
    zb = get(f"https://www.insee.fr/fr/statistiques/fichier/{path}", raw_dir(slug) / path.split("/")[1], headers={"User-Agent": "Mozilla/5.0 (neighborhood-atlas data pipeline)"}).read_bytes()
    z = zipfile.ZipFile(io.BytesIO(zb)); name = [n for n in z.namelist() if not n.lower().startswith("meta")][0]
    rd = csv.reader(io.TextIOWrapper(z.open(name), encoding="utf-8"), delimiter=";"); head = next(rd); ix = {h: i for i, h in enumerate(head)}
    need = ["P21_RP_ACHTOT", "P21_RP_ACH19", "P21_RP_ACH45"]
    if any(k not in ix for k in need): sys.exit(f"{slug}: INSEE columns missing; have {[h for h in head if 'ACH' in h]}")
    f = lambda r, k: float(r[ix[k]].replace(",", ".")) if r[ix[k]] not in ("", "s", "nd") else None
    ids = {u["id"] for u in load_units(slug)}; vals = {}
    for r in rd:
        i = r[ix["IRIS"]]
        if i not in ids: continue
        t, a, b = (f(r, k) for k in need)
        v = {}
        if t and t >= 20 and None not in (a, b): v["built_pre1945"] = round(100 * (a + b) / t)
        vals[i] = v
    save(slug, "insee", {"source": "INSEE Recensement de la population 2021, IRIS table logement (main residences by period of construction; IRIS with fewer than 20 main residences left out)",
                         "fields": [["built_pre1945", "Main residences built before 1946", "pct"]], "values": vals})


# ---------------------------------------------------------------- Toronto: City of Toronto 2021 Neighbourhood Profiles (Statistics Canada census)
def toronto_profile(slug):
    """Median monthly shelter cost of rented dwellings (rent plus utilities and fees, as the census defines it) and the share of
    dwellings built before 1961, from the same 158-neighbourhood profile workbook the atlas already uses."""
    from xlsx import read_xlsx
    T = "https://ckan0.cf.opendata.inter.prod-toronto.ca/dataset/"
    R = read_xlsx(get(T + "6e19a90f-971c-46b3-852c-0c48c436d1fc/resource/19d4a806-7385-4889-acf2-256f1e079060/download/nbhd_2021_census_profile_full_158model.xlsx", raw_dir(slug) / "profile2021.xlsx"))
    lab = lambda r: (r[0] or "").strip()
    idx = lambda pred, start=0: next((k for k in range(start, len(R)) if pred(lab(R[k]))), None)
    num = next(r for r in R if lab(r) == "Neighbourhood Number")
    col = {str(int(float(v))): j for j, v in enumerate(num) if j and v}
    shelter = idx(lambda l: l.startswith("Median monthly shelter costs for rented dwellings"))
    top = idx(lambda l: l.startswith("Total - Occupied private dwellings by period of construction"))
    if shelter is None or top is None:
        print([lab(r) for r in R if "shelter" in lab(r).lower() or "period of construction" in lab(r).lower()]); sys.exit(f"{slug}: profile rows not found")
    old = idx(lambda l: l == "1960 or before", top)
    num_ = lambda r, j: float(r[j]) if r[j] not in (None, "", "x", "F") else None
    vals = {}
    for u in load_units(slug):
        j = col.get(str(int(u["id"])))
        if j is None: continue
        v = {}
        s = num_(R[shelter], j)
        if s: v["rent"] = int(round(s, -1))
        t, o = num_(R[top], j), num_(R[old], j)
        if t and o is not None and t >= 100: v["built_pre1961"] = round(100 * o / t)
        vals[u["id"]] = v
    save(slug, "profile", {"source": "Statistics Canada 2021 Census via the City of Toronto Neighbourhood Profiles (25% sample); shelter cost is rent plus utilities and fees, for tenant households",
                           "fields": [["rent", "Median monthly shelter cost of rented dwellings (C$; rent plus utilities)", "cad"], ["built_pre1961", "Dwellings built in 1960 or before", "pct"]],
                           "values": vals})


def london_age(slug):
    """Council Tax stock of properties (Valuation Office Agency, 2024), table CTSOP4.1: dwellings by property build period for each MSOA
    (all Council Tax bands). Matched to the atlas's MSOAs by code; an MSOA whose code is not in the table is left without a value.
    Suppressed cells ("-") count as 0. The table has no 1940-44 band, so "before 1940" is the four bands up to 1939."""
    import csv, io, zipfile
    z = "66854c5eab5fc5929851b930/CTSOP4-1-2020-2024.zip"
    zf = zipfile.ZipFile(io.BytesIO(get("https://assets.publishing.service.gov.uk/media/" + z).content))
    ids = {u["id"] for u in load_units(slug)}; vals = {}
    old = ["bp_pre_1900", "bp_1900_1918", "bp_1919_1929", "bp_1930_1939"]
    new = ["bp_2000_2008", "bp_2009", "bp_2010", "bp_2011", "bp_2012", "bp_2013", "bp_2014", "bp_2015", "bp_2016", "bp_2017", "bp_2018", "bp_2019", "bp_2020", "bp_2021", "bp_2022_2024"]
    with zf.open("CTSOP4_1_2024_03_31.csv") as f:
        for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig")):
            if r["geography"] != "MSOA" or r["band"] != "All" or r["ecode"] not in ids: continue
            n = lambda k: float(r[k]) if r[k] not in ("-", "", "N/A") else 0.0
            tot = n("all_properties") - n("bp_unkw")
            if tot >= 500: vals[r["ecode"]] = {"built_pre1940": round(100 * sum(map(n, old)) / tot), "built_since2000": round(100 * sum(map(n, new)) / tot)}
    save(slug, "voa", {"source": "Valuation Office Agency, Council Tax stock of properties 2024 (table CTSOP4.1: dwellings by build period, by MSOA; dwellings of unknown age left out of the shares)",
                       "fields": [["built_pre1940", "Dwellings built before 1940", "pct"], ["built_since2000", "Dwellings built since 2000", "pct"]], "values": vals})
    print(f"{slug}: {len(vals)} of {len(ids)} MSOAs matched by code")


def probe(slug):
    """Print the open-data catalogue entries that could hold rent or building age for a city (writes nothing)."""
    import json as _j
    cat = {"barcelona": ("https://opendata-ajuntament.barcelona.cat/data/api/3/action/package_search", ["lloguer", "antiguitat edificis", "any construcció"]),
           "madrid": ("https://datos.madrid.es/egob/catalogo.json?", None),
           "milan": ("https://dati.comune.milano.it/api/3/action/package_search", ["epoca costruzione", "affitto", "canone"]),
           "berlin": ("https://daten.berlin.de/api/3/action/package_search", ["Baualter", "Mieten", "Angebotsmieten"]),
           "amsterdam": ("https://api.data.amsterdam.nl/v1/", None)}
    if slug == "barcelona":
        for u in ("https://opendata-ajuntament.barcelona.cat/data/dataset/61c678d0-76cc-4c58-8d60-cb83c3ee9de1/resource/50e0edf3-c999-464a-afc2-0af71140fd0b/download",
                  "https://opendata-ajuntament.barcelona.cat/data/dataset/4aa55f1c-da17-43bf-947e-33eb7797e8f2/resource/278d9f8e-2220-457e-a3ab-d6863914acae/download"):
            t = get(u).text.splitlines(); print(u[-60:], len(t)); print("\n".join(t[:6]))
        return
    if slug not in cat: return
    url, qs = cat[slug]
    for q in qs or []:
        try:
            d = get(url, params={"q": q, "rows": 12}).json()["result"]["results"]
            print(f"--- {slug} q={q}: {len(d)}")
            for r in d:
                print("*", r.get("title"), "|", r.get("name"), "|", [(x.get("format"), x.get("url")) for x in r.get("resources", [])][:4])
        except Exception as e: print(slug, q, e)


SOURCES = {s: [acs] for s in ("boston", "chicago", "losangeles", "newyork", "philadelphia", "sanfrancisco", "washington")}
SOURCES.update({"paris": [paris_age], "toronto": [toronto_profile], "london": [london_age], "barcelona": [probe], "milan": [probe], "berlin": [probe]})

if __name__ == "__main__":
    for fn in SOURCES.get(sys.argv[1], []): fn(sys.argv[1])
    if sys.argv[1] not in SOURCES: print(f"{sys.argv[1]}: no official rent or building-age source wired yet")
