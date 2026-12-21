"""Official boundaries, population and census fields per city -> data/world/<slug>/units.geojson.gz + meta.json.

  python3 adapters.py london|newyork|tokyo

Every adapter returns units with: id, name, group (borough / ward), pop (official count), res (has a resident
population worth describing), local {field: value} and geometry (lon/lat). FIELDS lists what local holds, for the site.
"""
import csv, io, json, re, struct, sys, zipfile
from collections import defaultdict
from pathlib import Path
import numpy as np, shapely
from shapely.geometry import shape, Polygon, MultiPolygon
from wcommon import ROOT, city, raw_dir, get, save_units, median_from_bins, pct, polygonal

# ------------------------------------------------------------------ London: Census 2021 by MSOA
NOMIS = "https://www.nomisweb.co.uk/api/v01/dataset/{d}.data.csv?date=latest&geography=2013265927TYPE152&measures=20100&select=GEOGRAPHY_CODE,{dim}_NAME,OBS_VALUE&RecordOffset={o}"
def nomis(d, dim):
    out, o = defaultdict(dict), 0
    while True:
        rows = list(csv.DictReader(io.StringIO(get(NOMIS.format(d=d, dim=dim, o=o)).text)))
        for r in rows: out[r["GEOGRAPHY_CODE"]][r[f"{dim}_NAME"]] = float(r["OBS_VALUE"])
        if len(rows) < 25000: return out
        o += 25000

def london(c):
    raw = raw_dir(c["slug"])
    names = {r["msoa21cd"]: r for r in csv.DictReader(io.StringIO(get("https://houseofcommonslibrary.github.io/msoanames/MSOA-Names-2.2.csv").content.decode("utf-8-sig")))}
    pop = nomis("NM_2021_1", "C2021_RESTYPE_3"); age = nomis("NM_2027_1", "C2021_AGE_102")
    qual = nomis("NM_2084_1", "C2021_HIQUAL_8"); ten = nomis("NM_2072_1", "C2021_TENURE_9")
    cob = nomis("NM_2024_1", "C2021_COB_12"); car = nomis("NM_2063_1", "C2021_CARS_5")
    codes = sorted(pop)
    geoms = {}
    svc = "https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/MSOA_2021_EW_BFE_V8_RUC/FeatureServer/3/query"
    for k in range(0, len(codes), 100):
        q = {"where": "MSOA21CD IN (" + ",".join(f"'{x}'" for x in codes[k:k + 100]) + ")", "outFields": "MSOA21CD", "outSR": 4326,
             "f": "geojson", "geometryPrecision": 6, "maxAllowableOffset": 0.00002}
        for f in get(svc, params=q).json()["features"]: geoms[f["properties"]["MSOA21CD"]] = shape(f["geometry"])
    ages = [f"Aged {n} years" for n in range(1, 100)]
    units = []
    for cd in codes:
        a = age[cd]; single = [a.get("Aged under 1 year", 0)] + [a.get(k, a.get(k.replace("years", "year"), 0)) for k in ages] + [a.get("Aged 100 years and over", 0)]
        tot = sum(single)
        nm = names.get(cd, {})
        units.append({"id": cd, "name": nm.get("msoa21hclnm") or cd, "alt": nm.get("msoa21nm", ""), "group": nm.get("localauthorityname", ""),
                      "pop": int(pop[cd]["Total: All usual residents"]), "res": True, "geometry": geoms[cd],
                      "local": {"median_age": round(median_from_bins(list(range(0, 102)), single), 1), "p65": pct(sum(single[65:]), tot),
                                "u15": pct(sum(single[:15]), tot),
                                "degree": pct(qual[cd]["Level 4 qualifications or above"], qual[cd]["Total: All usual residents aged 16 years and over"]),
                                "owner": pct(ten[cd]["Owned"] + ten[cd].get("Shared ownership", 0), ten[cd]["Total: All households"]),
                                "social_rent": pct(ten[cd]["Social rented"], ten[cd]["Total: All households"]),
                                "private_rent": pct(ten[cd]["Private rented"], ten[cd]["Total: All households"]),
                                "foreign_born": pct(cob[cd]["Total: All usual residents"] - cob[cd]["Europe: United Kingdom"], cob[cd]["Total: All usual residents"]),
                                "no_car": pct(car[cd]["No cars or vans in household"], car[cd]["Total: All households"])}})
    fields = [("median_age", "Median age", "age"), ("p65", "Aged 65+", "pct"), ("u15", "Under 15", "pct"),
              ("degree", "Degree-level qualification (Level 4+, of 16+)", "pct"), ("owner", "Households owning their home", "pct"),
              ("social_rent", "Social renters (council / housing association)", "pct"), ("private_rent", "Private renters", "pct"),
              ("foreign_born", "Born outside the UK", "pct"), ("no_car", "Households without a car", "pct")]
    return units, {"census": "ONS Census 2021, usual residents", "fields": fields}

# ------------------------------------------------------------------ New York: ACS 2019-23 by tract, summed to NTA 2020
COUNTIES = {"005": "Bronx", "047": "Brooklyn", "061": "Manhattan", "081": "Queens", "085": "Staten Island"}
TABLES = ["B01001", "B15003", "B25003", "B05002", "B08201", "B19001"]

AGE_E = [0, 5, 10, 15, 18, 20, 21, 22, 25, 30, 35, 40, 45, 50, 55, 60, 62, 65, 67, 70, 75, 80, 85, 95]
INC_E = [0, 10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 75, 100, 125, 150, 200, 300]
ACS_FIELDS = [("median_age", "Median age", "age"), ("p65", "Aged 65+", "pct"), ("u18", "Under 18", "pct"),
              ("degree", "Bachelor's degree or higher (of 25+)", "pct"), ("grad", "Graduate degree (of 25+)", "pct"),
              ("income", "Median household income (USD; 200,000 = 200k or more)", "usd"), ("owner", "Households owning their home", "pct"),
              ("foreign_born", "Born outside the US", "pct"), ("no_car", "Households without a car", "pct")]

def acs_local(a):
    col = lambda t, i: a.get(f"{t}{i:03d}", 0)
    ages = [col("B01001", i) + col("B01001", i + 24) for i in range(3, 26)]
    P = col("B01001", 1); inc = [col("B19001", i) for i in range(2, 18)]
    med_inc = median_from_bins(INC_E, inc)
    return P, {"median_age": round(median_from_bins(AGE_E, ages), 1) if P else None,
               "p65": pct(sum(ages[17:]), P), "u18": pct(sum(ages[:4]), P),
               "degree": pct(sum(col("B15003", i) for i in range(22, 26)), col("B15003", 1)),
               "grad": pct(sum(col("B15003", i) for i in range(23, 26)), col("B15003", 1)),
               "owner": pct(col("B25003", 2), col("B25003", 1)), "foreign_born": pct(col("B05002", 13), col("B05002", 1)),
               "no_car": pct(col("B08201", 2), col("B08201", 1)),
               "income": None if med_inc is None or col("B19001", 1) < 200 else (int(round(med_inc * 1000, -3)) if med_inc < 200 else 200000)}

def acs_tracts(state, counties):
    out, release = {}, None
    for cty in counties:
        for t in TABLES:
            d = get(f"https://api.censusreporter.org/1.0/data/show/latest?table_ids={t}&geo_ids=140|05000US{state}{cty}").json()
            release = d["release"]["name"]
            for gid, v in d["data"].items():
                out.setdefault(gid.split("US")[1], {}).update({k: (x or 0) for k, x in v[t]["estimate"].items()})
    return out, release

def us(c):
    """Any US city: ACS tracts apportioned to the city's own neighbourhood polygons by the share of each tract's area."""
    from pyproj import Transformer
    cfg = c["us"]; raw = raw_dir(c["slug"])
    zb = get(f"https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_{cfg['state']}_tract_500k.zip", raw / "tracts.zip").read_bytes()
    tracts = [(r["GEOID"], g) for r, g in read_shp(zb) if g is not None and r["COUNTYFP"] in cfg["counties"]]
    nb = get(cfg["url"]).json()["features"]
    tr = Transformer.from_crs(4326, 5070, always_xy=True)          # US equal-area
    m = lambda g: shapely.transform(g, lambda p: np.column_stack(tr.transform(p[:, 0], p[:, 1])))
    NB = []
    for f in nb:
        p = f["properties"]; g = shapely.make_valid(shape(f["geometry"]))
        nm = p[cfg["name"]]
        if cfg.get("title"): nm = nm.title()
        if cfg.get("names_field") and p.get(cfg["names_field"]):
            parts = [x.strip() for x in p[cfg["names_field"]].split(",")]; nm = ", ".join(parts[:3]) + (" …" if len(parts) > 3 else "")
        NB.append({"name": nm, "alt": p.get(cfg.get("alt"), "") if cfg.get("alt") else "", "g": g, "gm": m(g)})
    acs, release = acs_tracts(cfg["state"], cfg["counties"])
    tree = shapely.STRtree([n["gm"] for n in NB])
    sums = [defaultdict(float) for _ in NB]
    for gid, g in tracts:
        if gid not in acs: continue
        gm = m(g); A = gm.area
        for j in tree.query(gm, predicate="intersects"):
            w = gm.intersection(NB[j]["gm"]).area / A
            if w > 0.001:
                for k, v in acs[gid].items(): sums[j][k] += w * v
    units, seen = [], set()
    for j, n in enumerate(NB):
        P, loc = acs_local(sums[j])
        uid = re.sub(r"[^a-z0-9]+", "-", n["name"].lower()).strip("-")[:48]
        while uid in seen: uid += "-2"
        seen.add(uid)
        units.append({"id": uid, "name": n["name"], "alt": n["alt"], "group": cfg.get("group", c["name"]), "pop": int(round(P)),
                      "res": P >= 500, "geometry": n["g"], "local": loc})
    return units, {"census": f"US Census Bureau {release}, census tracts apportioned to neighbourhoods by area", "fields": ACS_FIELDS}

def osm_admin(pbf, levels):
    """Administrative areas from an OSM extract: {level: [(tags, geometry)]}."""
    import osmium
    wkb = osmium.geom.WKBFactory(); out = defaultdict(list)
    fp = osmium.FileProcessor(str(pbf)).with_areas().with_filter(osmium.filter.TagFilter(("boundary", "administrative")))
    for o in fp:
        if not isinstance(o, osmium.osm.Area) or o.from_way(): continue
        lv = o.tags.get("admin_level")
        if lv in levels:
            try: g = shapely.make_valid(shapely.from_wkb(wkb.create_multipolygon(o)))
            except Exception: continue
            out[lv].append((dict(o.tags), g))
    return out

def istanbul(c):
    return turkey(c)

def turkey(c):
    """Turkish cities: TÜİK ADNKS 2023 mahalle population and the YSK voter roll, on OpenStreetMap mahalle boundaries
    (no open mahalle layer is published). Config: tr_province, tr_plate, optional include (district list) or exclude,
    tr_age (where district age groups come from: "ibb", "izmir" or none) and tr_aid ("ibb")."""
    sys.path.insert(0, str(ROOT / "pipeline")); from common import norm
    raw = ROOT / "data" / "raw"; pbf = ROOT / "data" / "raw" / "world" / "pbf" / c["pbf_file"]
    adm = osm_admin(pbf, {"6", "8"})
    import subprocess
    hb = subprocess.run(["osmium", "fileinfo", "-g", "header.boxes", str(pbf)], capture_output=True, text=True).stdout.strip()
    x0, y0, x1, y1 = (float(v) for v in hb.replace("(", "").replace(")", "").split(",")[:4]) if hb else c["bbox"]   # streamed extracts have no header box
    bbox = shapely.box(x0, y0, x1, y1).buffer(-0.002)
    dists = [(t, g) for t, g in adm["6"] if t.get("name") and g.area > 0]
    pop = {}
    prov = c["tr_province"]; plate = c["tr_plate"]
    pat = re.compile(re.escape(prov) + r"\(([^/]+)/[^/]*/(.+?) Mah\.\)-\d+\|([\d.]+)")
    for line in open(raw / "tuik_mahalle_nufus_2023.csv", encoding="utf-8-sig"):
        m = pat.match(line.strip())
        if m: pop[(norm(m.group(1)), norm(m.group(2)))] = pop.get((norm(m.group(1)), norm(m.group(2))), 0) + int(float(m.group(3)))
    ist = {d for d, _ in pop}                               # the province's own districts (drops neighbours in the extract)
    inc = {norm(x) for x in c["include"]} if c.get("include") else None
    if inc: ist &= inc
    keep = {t["name"]: g for t, g in dists if bbox.intersects(g) and t["name"] not in c.get("exclude", []) and norm(t["name"]) in ist}
    names = json.load(open(raw / "secim" / f"mahalle_names_{plate}.json"))
    did = {}
    for r in json.load(open(raw / "yerlesimler.json")):
        if r["province_name"] == prov: did[r["district_id"]] = r["district_name"]
    def sec(fn):
        d = json.load(open(raw / "secim" / fn)); out = {}
        for k, dn in did.items():
            for rid, v in d.get(k, {}).items():
                nm = names.get(k, {}).get(rid, {}).get("ad")
                if nm: out[(norm(dn), norm(nm))] = v
        return out
    g23 = sec("2023.json")                                  # the 2023 voter roll, same year as the population
    from xlsx import read_xlsx
    agesh = {}
    if c.get("tr_age") == "ibb":                            # TÜİK district age groups (via İBB open data, MEDAS)
      X = read_xlsx(get("https://data.ibb.gov.tr/dataset/6646992d-e1cf-4d5b-bb79-3f92dcc3fc38/resource/da5a16eb-50a2-4264-88d1-92e4a859a8f7/download/nufus-bilgileri.xlsx",
                      raw_dir(c["slug"]) / "nufus-bilgileri.xlsx"))
      hdr = X[0]; young = [j for j, h in enumerate(hdr) if re.search(r"ve (0-4|5-9|10-14)$", h)]
      old = [j for j, h in enumerate(hdr) if re.search(r"ve (6[5-9]|[7-8]\d)-\d+$|ve 90\+$", h)]
      allc = [j for j, h in enumerate(hdr) if " ve " in h]
      for r in X[1:]:
        if r[0] != "2023": continue
        t = sum(float(r[j]) for j in allc)
        agesh[norm(r[1])] = (sum(float(r[j]) for j in young) / t, sum(float(r[j]) for j in old) / t)
    elif c.get("tr_age") == "izmir":                        # TÜİK district age groups via İzmir BB open data
      import csv as _csv
      fp = get("https://acikveri.bizizmir.com/dataset/6014c8d3-1b53-47f0-b3bd-eeaf7d4949e5/resource/4997334a-7f03-42c4-b924-a4607a05ee98/download/ilceler-yas-grubu-sayilari.csv",
               raw_dir(c["slug"]) / "ilceler-yas-grubu-sayilari.csv")
      acc = {}
      for r in _csv.DictReader(open(fp, encoding="utf-8-sig"), delimiter=";"):
        n = int(r["ERKEK"] or 0) + int(r["KADIN"] or 0); lo = int(re.match(r"\d+", r["YAS_GRUBU"]).group())
        a = acc.setdefault(norm(r["ILCE"]), [0, 0, 0]); a[0] += n; a[1] += n * (lo < 15); a[2] += n * (lo >= 65)
      agesh = {d: (a[1] / a[0], a[2] / a[0]) for d, a in acc.items() if a[0]}
    elif c.get("tr_age") == "csv":                          # TÜİK district age groups reprinted by the provincial İŞKUR board (tr_district_age.py)
      import csv as _csv
      for r in _csv.DictReader(l for l in open(ROOT / "data" / "age" / f"tuik_ilce_yas_2023_{c['slug']}.csv", encoding="utf-8") if not l.startswith("#")):
        t = float(r["total"]); agesh[norm(r["district"])] = (float(r["age0_14"]) / t, float(r["age65plus"]) / t)
    aid = {}
    if c.get("tr_aid") == "ibb":                            # İBB monthly cash support (Sosyal Destek İstanbulkart), households per mahalle
      A = read_xlsx(get("https://data.ibb.gov.tr/dataset/1f92165c-d8f4-4020-a858-3fd9cf6d00b7/resource/7d35492c-255c-46d7-b640-c0e60b3b2d3b/download/mahallelere-gore-sosyal-yardm-alan-istanbulkart-hane-says_2024.xlsx",
                      raw_dir(c["slug"]) / "sosyal_yardim_2024.xlsx"))
      aid = {(norm(r[0]), norm(r[1])): float(r[2]) for r in A[1:] if r[2] not in ("", None)}
    dtree = shapely.STRtree(list(keep.values())); dnames = list(keep)
    excl = {norm(x) for x in c.get("exclude", [])}
    missing = ist - {norm(x) for x in keep} - excl
    dname = {}
    for line in open(raw / "tuik_mahalle_nufus_2023.csv", encoding="utf-8-sig"):
        m = pat.match(line.strip())
        if m: dname[norm(m.group(1))] = m.group(1)
    units, seen, miss = [], set(), []
    for t, g in adm["8"]:
        nm = t.get("name", "")
        if not nm.endswith("Mahallesi") or not bbox.contains(g): continue
        hit = [dnames[j] for j in dtree.query(g.representative_point(), predicate="within")]
        if hit: dn = hit[0]
        else:                       # district polygon cut by the extract edge: match the mahalle name within the districts that are missing
            cand = [d for d, m in pop if m == norm(nm) and d in missing]
            if len(cand) != 1: continue
            dn = dname[cand[0]]
        k = (norm(dn), norm(nm))
        if k in seen: continue
        seen.add(k)
        P = pop.get(k); v23 = g23.get(k)
        if P is None: miss.append(f"{dn}/{nm}")
        h = aid.get(k)
        loc = {"aid": round(1000 * h / P, 1) if h is not None and P and P >= 500 else None} if aid else {}
        units.append({"id": f"{norm(dn)}-{norm(nm)}", "name": nm.replace(" Mahallesi", ""), "alt": "", "group": dn,
                      "pop": P or 0, "res": (P or 0) >= 500, "geometry": g, "local": loc, "_v23": v23["secmen"] if v23 else 0, "_d": norm(dn)})
    from age import estimate_units
    if agesh:
        est = estimate_units([{"id": u["id"], "group": u["_d"], "pop": u["pop"], "voters": u["_v23"]} for u in units], agesh)
    for u in units:
        v = u.pop("_v23"); u.pop("_d")
        if agesh:
            e = est.get(u["id"]); ok = e and e["conf"] != "district"
            u["local"] = {"median_age": e["median"] if ok else None, "p65": e["p65"] if ok else None,
                          "nonvoter": e["nonvoter"] if e else None, **u["local"]}
            if ok and e.get("check"): u["local"]["age_check"] = e["check"]    # implausible estimate (pipeline/age.py age_checks): keep the numbers, flag them
        else:                                               # no district age groups: only the voter-roll gap, from the counts
            P = u["pop"]
            u["local"] = {"nonvoter": round(100 * max(0.0, 1 - v / P), 1) if P >= 500 and v and v <= P * 1.05 else None, **u["local"]}
    print(f"{c['slug']}: {len(keep)} districts, {len(units)} mahalle, {len(miss)} without a TÜİK match: {miss[:12]}")
    src = {"ibb": "2023 district age groups (via İBB)", "izmir": "district age groups (TÜİK via İzmir BB open data)",
           "csv": "2023 district age groups (TÜİK ADNKS, reprinted by the provincial İŞKUR employment board)"}.get(c.get("tr_age"))
    census = "TÜİK ADNKS 31.12.2023 mahalle population" + (f" and {src}" if src else "") + "; YSK 2023 voter roll via hamikumbasar/turkiye-secim-haritasi" \
             + ("; İBB social support 2024" if aid else "") + "; mahalle boundaries from OpenStreetMap"
    fields = ([("median_age", "Median age (estimate)", "age"), ("p65", "Aged 65+ (estimate)", "pct")] if agesh else []) \
             + [("nonvoter", "Residents not on the voter roll (mostly under-18s)", "pct")] \
             + ([("aid", "Households on İBB monthly cash support, per 1,000 residents (2024)", "num")] if aid else [])
    return units, {"census": census, "fields": fields}

def cbs(c):
    """Netherlands: CBS Kerncijfers wijken en buurten (PDOK WFS), buurten of one gemeente."""
    cfg = c["nl"]; raw = raw_dir(c["slug"])
    F = f"<Filter><PropertyIsEqualTo><PropertyName>gemeentecode</PropertyName><Literal>{cfg['gm']}</Literal></PropertyIsEqualTo></Filter>"
    def wfs(y):
        import urllib.parse
        q = urllib.parse.urlencode({"service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": "wijkenbuurten:buurten",
                                    "outputFormat": "json", "srsName": "EPSG:4326", "filter": F})
        return json.loads(get(f"https://service.pdok.nl/cbs/wijkenbuurten/{y}/wfs/v1_0?{q}", raw / f"buurten{y}.json").read_text())["features"]
    cur = wfs(cfg["year"])
    ok = lambda v: v if isinstance(v, (int, float)) and v >= 0 else None
    # education is only in older editions, whose buurten may differ: apportion its counts by overlapping area
    olds = [(shapely.make_valid(shape(f["geometry"])), [ok(f["properties"].get(k)) for k in ("opleidingsniveauLaag", "opleidingsniveauMiddelbaar", "opleidingsniveauHoog")])
            for f in wfs(cfg["edu_year"])]
    olds = [(g, e) for g, e in olds if None not in e]
    otree = shapely.STRtree([g for g, _ in olds])
    def edu(g):
        tot = np.zeros(3)
        for j in otree.query(g, predicate="intersects"):
            og, e = olds[j]
            if og.area > 0: tot += np.array(e, float) * og.intersection(g).area / og.area
        return tot
    units = []
    for f in cur:
        p = f["properties"]; P = ok(p["aantalInwoners"]) or 0
        if str(p.get("water", "")).upper().startswith("J") and not P: continue
        geom = shapely.make_valid(shape(f["geometry"])); ed = edu(geom)
        fb = [ok(p.get(k)) for k in ("percGebBuitenNlMetHerkomstlndInEuropaExNl", "percGebBuitenNlMetHerkomstlndBuitenEuropa")]
        wv = ok(p.get("gemiddeldeWoningwaarde"))
        loc = {"p65": ok(p["percentagePersonen65JaarEnOuder"]), "u15": ok(p["percentagePersonen0Tot15Jaar"]),
               "one_person": ok(p["percentageEenpersoonshuishoudens"]), "kids": ok(p["percentageHuishoudensMetKinderen"]),
               "foreign_born": round(fb[0] + fb[1], 1) if None not in fb else None,
               "degree": pct(ed[2], ed.sum()) if ed.sum() >= 50 else None,
               "owner": ok(p["percentageKoopwoningen"]), "social_rent": ok(p["percHuurwoningenInBezitWoningcorporaties"]),
               "high_income": ok(p["percentageHuishoudensMetHoogInkomen"]), "low_income": ok(p["percentageHuishoudensMetLaagInkomen"]),
               "home_value": wv * 1000 if wv else None, "cars": ok(p["personenautosPerHuishouden"])}
        units.append({"id": p["buurtcode"].lower(), "name": p["buurtnaam"], "alt": "", "group": cfg["groups"].get(p["wijkcode"][6:7], "Other"),
                      "pop": int(P), "res": P >= 200, "geometry": geom, "local": loc})
    return units, {"census": f"CBS Kerncijfers wijken en buurten {cfg['year']} (education from the {cfg['edu_year']} edition, apportioned by area where buurten changed)",
                   "fields": [("p65", "Aged 65+", "pct"), ("u15", "Under 15", "pct"), ("one_person", "One-person households", "pct"),
                              ("kids", "Households with children", "pct"), ("foreign_born", "Born outside the Netherlands", "pct"),
                              ("degree", "Higher education (HBO/university), of 15–75", "pct"), ("owner", "Owner-occupied homes", "pct"),
                              ("social_rent", "Homes owned by housing associations", "pct"),
                              ("high_income", "Households in the top 20% of national income", "pct"), ("low_income", "Households in the bottom 40% of national income", "pct"),
                              ("home_value", "Average home value (WOZ, €)", "eur"), ("cars", "Cars per household", "num")]}

INSEE = {"pop": "8268806/base-ic-evol-struct-pop-2021_csv.zip", "log": "8268838/base-ic-logement-2021_csv.zip",
         "dip": "8268840/base-ic-diplomes-formation-2021_csv.zip", "act": "8268843/base-ic-activite-residents-2021_csv.zip",
         "filo": "8229323/BASE_TD_FILO_IRIS_2021_DEC_CSV.zip"}

def insee(c):
    """France: INSEE Recensement 2021 IRIS tables and Filosofi 2021, on IRIS boundaries (IGN, via OpenDataSoft georef)."""
    raw = raw_dir(c["slug"]); deps = c["fr"]["deps"]
    want = {"pop": ["P21_POP", "P21_POP0014", "P21_POP65P", "P21_POP_IMM"], "log": ["P21_LOG", "P21_RP", "P21_RSECOCC", "P21_LOGVAC", "P21_RP_PROP", "P21_RP_LOCHLMV", "P21_RP_VOIT1P", "P21_RP_M30M2"],
            "dip": ["P21_NSCOL15P", "P21_NSCOL15P_SUP34", "P21_NSCOL15P_SUP5"], "act": ["P21_ACT1564", "P21_CHOM1564"], "filo": ["DEC_MED21"]}
    D = defaultdict(dict)
    for k, path in INSEE.items():
        zb = get(f"https://www.insee.fr/fr/statistiques/fichier/{path}", raw / path.split("/")[1], headers={"User-Agent": "Mozilla/5.0 (neighborhood-atlas data pipeline)"}).read_bytes()
        z = zipfile.ZipFile(io.BytesIO(zb)); name = [n for n in z.namelist() if not n.lower().startswith("meta")][0]
        rd = csv.reader(io.TextIOWrapper(z.open(name), encoding="utf-8"), delimiter=";"); head = next(rd); ix = {h: i for i, h in enumerate(head)}
        for r in rd:
            if r[ix["IRIS"]][:2] not in deps: continue
            for col in want[k]:
                v = r[ix[col]].replace(",", ".")
                try: D[r[ix["IRIS"]]][col] = float(v)
                except ValueError: pass
    units, miss = [], 0
    for dep in deps:
        gj = json.loads(get(f"https://public.opendatasoft.com/api/explore/v2.1/catalog/datasets/georef-france-iris/exports/geojson?refine=dep_code%3A{dep}", raw / f"iris{dep}.geojson").read_text())
        for f in gj["features"]:
            p = f["properties"]; code = p["iris_code"][0]; d = D.get(code)
            if d is None: miss += 1; d = {}
            P = d.get("P21_POP", 0); g = lambda k: d.get(k)
            q = lambda a, b: pct(g(a), g(b)) if g(a) is not None and g(b) else None
            loc = {"p65": q("P21_POP65P", "P21_POP"), "u15": q("P21_POP0014", "P21_POP"), "immigrant": q("P21_POP_IMM", "P21_POP"),
                   "degree": pct(g("P21_NSCOL15P_SUP34") + g("P21_NSCOL15P_SUP5"), g("P21_NSCOL15P")) if g("P21_NSCOL15P") and g("P21_NSCOL15P_SUP5") is not None else None,
                   "grad": q("P21_NSCOL15P_SUP5", "P21_NSCOL15P"), "unemployed": q("P21_CHOM1564", "P21_ACT1564"),
                   "income": int(round(g("DEC_MED21"), -2)) if g("DEC_MED21") else None,
                   "owner": q("P21_RP_PROP", "P21_RP"), "social_rent": q("P21_RP_LOCHLMV", "P21_RP"),
                   "small_home": q("P21_RP_M30M2", "P21_RP"),
                   "no_car": round(100 - 100 * g("P21_RP_VOIT1P") / g("P21_RP"), 1) if g("P21_RP") and g("P21_RP_VOIT1P") is not None else None,
                   "empty": pct((g("P21_RSECOCC") or 0) + (g("P21_LOGVAC") or 0), g("P21_LOG")) if g("P21_LOG") else None}
            com = p["com_arm_name"][0] if p.get("com_arm_name") else p["com_name"][0]
            com = re.sub(r"^Paris (\d+)(?:er|e) Arrondissement$", lambda m: f"Paris {m.group(1)}e", com).replace("Paris 1e", "Paris 1er")
            units.append({"id": code, "name": p["iris_name"][0] if p["iris_name"][0] != com else com, "alt": "", "group": com,
                          "pop": int(round(P)), "res": P >= 300, "geometry": shapely.make_valid(shape(f["geometry"])), "local": loc})
    print(f"{c['slug']}: {miss} IRIS without census rows")
    return units, {"census": "INSEE Recensement de la population 2021 (IRIS tables) and Filosofi 2021 (IRIS); IRIS boundaries from IGN via OpenDataSoft",
                   "fields": [("p65", "Aged 65+", "pct"), ("u15", "Under 15", "pct"), ("immigrant", "Immigrants (born abroad, not French at birth)", "pct"),
                              ("degree", "Bac+3 or higher (of non-students 15+)", "pct"), ("grad", "Bac+5 or higher (of non-students 15+)", "pct"),
                              ("unemployed", "Unemployed (of the labour force 15–64)", "pct"), ("income", "Median disposable income per consumption unit (€/year)", "eur"),
                              ("owner", "Households owning their home", "pct"), ("social_rent", "Households in social housing (HLM)", "pct"),
                              ("small_home", "Homes under 30 m²", "pct"), ("no_car", "Households without a car", "pct"),
                              ("empty", "Vacant or second homes", "pct")]}

def wfs_json(base, layer, path, **extra):
    import urllib.parse
    q = urllib.parse.urlencode({"service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": layer,
                                "outputFormat": "application/json", "srsName": "EPSG:4326", **extra})
    return json.loads(get(f"{base}?{q}", path).read_text())["features"]

def berlin_age_fields(a):
    """Age shares from the Einwohnerregister age bands of one planning area (data/age/berlin_plr_age.csv, see berlin_age.py)."""
    T = int(a["total"]) if a else 0
    n = lambda *ks: sum(int(a[k]) for k in ks)
    if T < 100: return {"p65": None, "u15": None, "young_adults": None}
    return {"p65": pct(n("a65p"), T), "u15": pct(n("u6", "a6_14"), T), "young_adults": pct(n("a18_26", "a27_44"), T)}

def berlin(c):
    """Berlin: Monitoring Soziale Stadtentwicklung 2025 (Senate department, data 31.12.2024) on the 542 LOR planning areas."""
    raw = raw_dir(c["slug"]); B = "https://gdi.berlin.de/services/wfs/"
    plr = wfs_json(B + "lor_2021", "lor_2021:a_lor_plr_2021", raw / "plr.json")
    idx = {f["properties"]["plr_id"]: f["properties"] for f in wfs_json(B + "mss_2025", "mss_2025:mss2025_indexind_542", raw / "mss_idx.json")}
    ctx = {f["properties"]["plr_id"]: f["properties"] for f in wfs_json(B + "mss_2025", "mss_2025:mss2025_kontextind_542", raw / "mss_ctx.json")}
    ok = lambda v: None if v is None or v <= -999 else round(v, 1)
    age = {r["plr_id"]: r for r in csv.DictReader(l for l in open(ROOT / "data" / "age" / "berlin_plr_age.csv", encoding="utf-8") if not l.startswith("#"))}
    units = []
    for f in plr:
        p = f["properties"]; i, k = idx.get(p["plr_id"], {}), ctx.get(p["plr_id"], {})
        P = i.get("ew") or 0; valid = i.get("kom") == "gültig"
        loc = {"unemployed": ok(i.get("s1")), "transfer": ok(i.get("s3")), "child_poverty": ok(i.get("s4")),
               "single_parent": ok(k.get("ki_02")), "old_poverty": ok(k.get("ki_03")), "migration": ok(k.get("ki_05")),
               "foreign": ok(k.get("ki_16")), "city_owned": ok(k.get("ki_08")), "stayers": ok(k.get("ki_10")), "space": ok(k.get("ki_15"))}
        if not valid: loc = {x: None for x in loc}
        loc = {**berlin_age_fields(age.get(p["plr_id"])), **loc}
        units.append({"id": p["plr_id"], "name": p["plr_name"], "alt": p["bzr_name"], "group": p["bez"].split(" - ", 1)[-1],
                      "pop": int(P), "res": valid and P >= 300, "geometry": shapely.make_valid(shape(f["geometry"])), "local": loc})
    return units, {"census": "Monitoring Soziale Stadtentwicklung 2025 (Senatsverwaltung für Stadtentwicklung, register data 31.12.2024) and Einwohnerregisterstatistik A I 16 (Amt für Statistik Berlin-Brandenburg, age bands at 31.12.2025, CC BY 3.0 DE), LOR 2021 planning areas",
                   "fields": [("p65", "Aged 65+", "pct"), ("u15", "Under 15", "pct"), ("young_adults", "Aged 18–44", "pct"),
                              ("unemployed", "Registered unemployed (of 15–65)", "pct"), ("transfer", "Receiving welfare transfers (SGB II/XII)", "pct"),
                              ("child_poverty", "Children under 15 in households on SGB II", "pct"), ("single_parent", "Single-parent households (of households with children)", "pct"),
                              ("old_poverty", "Aged 65+ receiving basic income support", "pct"), ("migration", "Migration background", "pct"),
                              ("foreign", "Foreign nationals", "pct"), ("city_owned", "Homes owned by the city's housing companies", "pct"),
                              ("stayers", "Living at the same address 5+ years", "pct"), ("space", "Living space per person (m²)", "num")]}

def scb_query(table, regions, sel, raw, name):
    """SCB PxWeb v1: latest year, the given regions and selections -> {(region, *keys): value}."""
    import requests
    q = {"query": [{"code": "Region", "selection": {"filter": "item", "values": regions}}] +
                  [{"code": k, "selection": {"filter": "all", "values": ["*"]} if v == "*" else {"filter": "item", "values": v}} for k, v in sel.items()] +
                  [{"code": "Tid", "selection": {"filter": "top", "values": ["1"]}}], "response": {"format": "json"}}
    path = raw / f"{name}.json"
    if not path.exists():
        r = requests.post(f"https://api.scb.se/OV0104/v1/doris/en/ssd/{table}", json=q, timeout=300, headers={"User-Agent": "neighborhood-atlas data pipeline"})
        r.raise_for_status(); path.write_text(r.text)
    d = json.loads(path.read_text()); out = {}; year = None
    cc = [col["code"] for col in d["columns"] if col.get("type") == "c"]
    for row in d["data"]:
        k = row["key"]; year = k[-1]
        for c, v in zip(cc, row["values"]):
            try: v = float(v)
            except ValueError: v = None
            out[tuple(k[:-1]) + ((c,) if len(cc) > 1 else ())] = v
    return out, year

def scb(c):
    """Sweden: SCB statistics for RegSO areas (2025 division) of the given municipalities."""
    raw = raw_dir(c["slug"]); kom = c["se"]["kommuner"]
    feats = [f for f in wfs_json("https://geodata.scb.se/geoserver/stat/wfs", "stat:RegSO_2025", raw / "regso.json") if f["properties"]["kommunkod"] in kom]
    codes = [f["properties"]["regsokod"] + "_RegSO2025" for f in feats]
    age, y1 = scb_query("BE/BE0101/BE0101Y/FolkmDesoAldKon", codes, {"Kon": ["1+2"], "Alder": "*"}, raw, "age")
    bak, _ = scb_query("BE/BE0101/BE0101Y/FolkmDesoBakgrKon", codes, {"Kon": ["1+2"], "UtlBakgrund": ["1", "SA"]}, raw, "bakgr")
    land, _ = scb_query("BE/BE0101/BE0101Y/FolkmDesoLandKon", codes, {"Kon": ["1+2"], "Fodelseregion": ["sv", "tot"]}, raw, "land")
    hh, _ = scb_query("BE/BE0101/BE0101Y/HushallDesoTyp", codes, {"Hushallstyp": ["SBMB", "ESMB", "ESUB", "TOTALT"]}, raw, "hh")
    inc, y2 = scb_query("HE/HE0110/HE0110I/Tab3InkDesoRegso", codes, {"ContentsCode": ["000008AB", "000008A9"]}, raw, "inc")
    pov, _ = scb_query("HE/HE0110/HE0110I/Tab4InkDesoRegso", codes, {"Alder": ["tot"], "ContentsCode": ["000008AC"]}, raw, "pov")
    edu, y3 = scb_query("UF/UF0506/UF0506D/UtbSUNBefDesoRegsoN", codes, {"UtbildningsNiva": ["21", "3+4", "5", "6"]}, raw, "edu")
    bins = [k[1] for k in age if k[0] == codes[0] and k[1] != "totalt"]
    edges = [int(re.match(r"\d+", b).group()) if re.match(r"\d+", b) else 0 for b in bins] + [100]
    units = []
    for f, code in zip(feats, codes):
        p = f["properties"]; g = lambda d, *k: d.get((code, *k))
        P = g(age, "totalt", "1+2") or 0
        counts = [g(age, b, "1+2") or 0 for b in bins]
        e = [g(edu, k) or 0 for k in ("21", "3+4", "5", "6")]
        H = g(hh, "TOTALT")
        loc = {"median_age": round(median_from_bins(edges, counts), 1) if P else None,
               "p65": pct(sum(n for b, n in zip(edges, counts) if b >= 65), P), "u15": pct(sum(n for b, n in zip(edges, counts) if b < 15), P),
               "foreign_bg": pct(g(bak, "1", "1+2"), g(bak, "SA", "1+2")),
               "born_abroad": round(100 - 100 * g(land, "sv", "1+2") / g(land, "tot", "1+2"), 1) if g(land, "tot", "1+2") else None,
               "one_person": pct(g(hh, "ESUB"), H), "kids": pct((g(hh, "SBMB") or 0) + (g(hh, "ESMB") or 0), H),
               "degree": pct(e[3], sum(e)) if sum(e) else None,
               "income": int(g(inc, "000008AB") * 1000) if g(inc, "000008AB") else None, "top_q": g(inc, "000008A9"),
               "poverty": g(pov, "tot")}
        nm = p["regsonamn"]
        units.append({"id": p["regsokod"].lower(), "name": nm, "alt": "", "group": c["se"]["names"].get(p["kommunkod"], p["kommunkod"]),
                      "pop": int(P), "res": P >= 300, "geometry": shapely.make_valid(shape(f["geometry"])), "local": loc})
    return units, {"census": f"Statistics Sweden (SCB) RegSO statistics: population {y1}, income {y2}, education {y3}; RegSO 2025 boundaries",
                   "fields": [("median_age", "Median age", "age"), ("p65", "Aged 65+", "pct"), ("u15", "Under 15", "pct"),
                              ("foreign_bg", "Foreign background (born abroad, or both parents born abroad)", "pct"), ("born_abroad", "Born outside Sweden", "pct"),
                              ("one_person", "Single-person households without children", "pct"), ("kids", "Households with children", "pct"),
                              ("degree", "3+ years of post-secondary education (of 25–65)", "pct"),
                              ("income", "Median equivalised disposable income (SEK/year)", "sek"), ("top_q", "In the national top income quartile", "pct"),
                              ("poverty", "At risk of poverty (below 60% of the national median)", "pct")]}

def toronto(c):
    """Toronto: City of Toronto 2021 Neighbourhood Profiles (Statistics Canada census, 158 social planning neighbourhoods)."""
    from xlsx import read_xlsx
    raw = raw_dir(c["slug"]); T = "https://ckan0.cf.opendata.inter.prod-toronto.ca/dataset/"
    R = read_xlsx(get(T + "6e19a90f-971c-46b3-852c-0c48c436d1fc/resource/19d4a806-7385-4889-acf2-256f1e079060/download/nbhd_2021_census_profile_full_158model.xlsx", raw / "profile2021.xlsx"))
    nb = json.loads(get(T + "fc443770-ef0a-4025-9c2c-2cb558bfab00/resource/0719053b-28b7-48ea-b863-068823a93aaa/download/neighbourhoods-4326.geojson", raw / "nbhd.geojson").read_text())["features"]
    def row(label, start=0):
        for r in R[start:]:
            if (r[0] or "") == label: return r
        raise KeyError(label)
    def at(label, start=0):
        i = next(k for k in range(start, len(R)) if (R[k][0] or "") == label); return i
    num = row("Neighbourhood Number")
    col = {int(float(v)): j for j, v in enumerate(num) if j and v}
    rows = {"P": row("Total - Age groups of the population - 25% sample data"), "u15": row("  0 to 14 years"), "p65": row("  65 years and over"),
            "age": row("Median age of the population"), "hh": row("Total - Private households by household size - 25% sample data"),
            "one": row("  One-person households"), "inc": row("  Median total income of household in 2020 ($)"),
            "own": row("  Owner"), "rent": row("  Renter"), "lim": row("Prevalence of low income based on the Low-income measure, after tax (LIM-AT) (%)"),
            "imm": row("  Immigrants", at("Total - Immigrant status and period of immigration for the population in private households - 25% sample data")),
            "vm": row("  Total visible minority population"),
            "ed": R[at("Total - Highest certificate, diploma or degree for the population aged 25 to 64 years in private households - 25% sample data")],
            "bach": row("    Bachelor’s degree or higher", at("Total - Highest certificate, diploma or degree for the population aged 25 to 64 years in private households - 25% sample data")),
            "com": R[next(k for k in range(len(R)) if (R[k][0] or "").startswith("Total - Main mode of commuting"))],
            "transit": row("  Public transit"), "walk": row("  Walked")}
    units = []
    for f in nb:
        p = f["properties"]; j = col[int(p["AREA_SHORT_CODE"])]
        v = lambda k: float(rows[k][j]) if rows[k][j] not in (None, "") else None
        P = v("P") or 0
        loc = {"median_age": v("age"), "p65": pct(v("p65"), P), "u15": pct(v("u15"), P), "degree": pct(v("bach"), v("ed")),
               "income": v("inc"), "low_income": round(v("lim"), 1) if v("lim") is not None else None,
               "owner": pct(v("own"), (v("own") or 0) + (v("rent") or 0)), "one_person": pct(v("one"), v("hh")),
               "immigrant": pct(v("imm"), P), "minority": pct(v("vm"), P), "transit": pct(v("transit"), v("com")), "walk": pct(v("walk"), v("com"))}
        units.append({"id": p["AREA_SHORT_CODE"], "name": p["AREA_NAME"], "alt": "", "group": "Toronto", "pop": int(P), "res": P >= 500,
                      "geometry": shapely.make_valid(shape(f["geometry"])), "local": loc})
    return units, {"census": "Statistics Canada 2021 Census via the City of Toronto Neighbourhood Profiles (158 neighbourhoods; 25% sample data)",
                   "fields": [("median_age", "Median age", "age"), ("p65", "Aged 65+", "pct"), ("u15", "Under 15", "pct"),
                              ("degree", "Bachelor's degree or higher (of 25–64)", "pct"), ("income", "Median household income, 2020 (C$)", "cad"),
                              ("low_income", "Low income (LIM-AT)", "pct"), ("owner", "Households owning their home", "pct"),
                              ("one_person", "One-person households", "pct"), ("immigrant", "Immigrants", "pct"),
                              ("minority", "Visible minority", "pct"), ("transit", "Commute by public transit", "pct"), ("walk", "Walk to work", "pct")]}

def pbf_box(c):
    """The extract's own bounds (downloads the city extract if needed)."""
    import subprocess
    pbf = ROOT / "data" / "raw" / "world" / "pbf" / (c.get("pbf_file") or Path(c["pbf"]).name)
    if not pbf.exists(): get(c["pbf"], pbf)
    hb = subprocess.run(["osmium", "fileinfo", "-g", "header.boxes", str(pbf)], capture_output=True, text=True).stdout.strip()
    return tuple(float(v) for v in hb.replace("(", "").replace(")", "").split(",")[:4])

def abs_au(c):
    """Australia: ABS Census 2021 General Community Profile (Data API) for SA2 areas inside the city extract."""
    import urllib.parse
    raw = raw_dir(c["slug"]); x0, y0, x1, y1 = pbf_box(c); box = shapely.box(x0, y0, x1, y1).buffer(-0.002)
    feats, off = [], 0
    while True:
        q = urllib.parse.urlencode({"where": "1=1", "geometry": f"{x0},{y0},{x1},{y1}", "geometryType": "esriGeometryEnvelope", "inSR": 4326,
                                    "spatialRel": "esriSpatialRelIntersects", "outFields": "sa2_code_2021,sa2_name_2021,sa3_name_2021,sa4_name_2021",
                                    "outSR": 4326, "f": "geojson", "resultOffset": off, "resultRecordCount": 500})
        fs = json.loads(get(f"https://geo.abs.gov.au/arcgis/rest/services/ASGS2021/SA2/MapServer/0/query?{q}", raw / f"sa2_{off}.json").read_text())["features"]
        feats += fs; off += len(fs)
        if len(fs) < 500: break
    feats = [f for f in feats if f["geometry"] and box.contains(shape(f["geometry"]))]
    want = {f["properties"]["sa2_code_2021"] for f in feats}
    D = defaultdict(dict)
    for t in ("G01", "G02", "G37"):
        path = get(f"https://data.api.abs.gov.au/rest/data/C21_{t}_SA2/all", raw.parent / f"abs_{t}.csv", headers={"Accept": "application/vnd.sdmx.data+csv;labels=both", "User-Agent": "neighborhood-atlas data pipeline"})
        with open(path, encoding="utf-8") as fh:
            rd = csv.reader(fh); h = next(rd); ix = {k.split(":")[0]: i for i, k in enumerate(h)}
            for r in rd:
                reg = r[ix["REGION"]].split(":")[0]
                if reg not in want: continue
                if t == "G01":
                    if r[ix["SEXP"]].split(":")[0] != "3": continue
                    key = r[ix["PCHAR"]].split(":")[0]
                elif t == "G02": key = "M" + r[ix["MEDAVG"]].split(":")[0]
                else: key = "T" + r[ix["TENLLD"]].split(":")[0] + "_" + r[ix["STRD"]].split(":")[0]
                try: D[reg][key] = float(r[ix["OBS_VALUE"]])
                except ValueError: pass
    units = []
    for f in feats:
        p = f["properties"]; d = D.get(p["sa2_code_2021"], {}); v = d.get
        P = v("P_1") or 0
        loc = {"median_age": v("M1"), "p65": pct(sum(v(k) or 0 for k in ("65_74", "75_84", "GE85")), P), "u15": pct((v("0_4") or 0) + (v("5_14") or 0), P),
               "born_abroad": pct(v("B_O"), (v("B_11") or 0) + (v("B_O") or 0)), "other_lang": pct(v("L_O"), (v("L_1201") or 0) + (v("L_O") or 0)),
               "income": round(v("M4") * 52, -2) if v("M4") else None, "rent": v("M6"),
               "owner": pct((v("T1__T") or 0) + (v("T2__T") or 0), (v("T_T__T") or 0) - (v("T_N__T") or 0)) if v("T_T__T") else None,
               "renter": pct(v("TR_T__T"), (v("T_T__T") or 0) - (v("T_N__T") or 0)) if v("T_T__T") else None,
               "social_rent": pct((v("T4__T") or 0) + (v("T5__T") or 0), (v("T_T__T") or 0) - (v("T_N__T") or 0)) if v("T_T__T") else None,
               "flat": pct(v("T_T_3"), (v("T_T__T") or 0) - (v("T_T__N") or 0)) if v("T_T__T") else None, "hh_size": v("M8")}
        units.append({"id": p["sa2_code_2021"], "name": p["sa2_name_2021"], "alt": "", "group": p["sa3_name_2021"], "pop": int(P), "res": P >= 300,
                      "geometry": shapely.make_valid(shape(f["geometry"])), "local": loc})
    return units, {"census": "Australian Bureau of Statistics, Census 2021 General Community Profile (G01, G02, G37) for SA2 areas; ASGS 2021 boundaries. SA2s that reach beyond the city extract are left out.",
                   "fields": [("median_age", "Median age", "age"), ("p65", "Aged 65+", "pct"), ("u15", "Under 15", "pct"),
                              ("born_abroad", "Born overseas", "pct"), ("other_lang", "Speak a language other than English at home", "pct"),
                              ("income", "Median household income (A$/year, from weekly)", "aud"), ("rent", "Median rent (A$/week)", "aud"),
                              ("owner", "Homes owned (outright or with a mortgage)", "pct"), ("renter", "Homes rented", "pct"),
                              ("social_rent", "Social housing (state or community)", "pct"), ("flat", "Homes that are flats or apartments", "pct"),
                              ("hh_size", "Average household size", "num")]}

def osm_place_namer(pbf, kinds=("neighbourhood", "suburb", "quarter")):
    """Nearest OSM place node of the given kinds (within 1.5 km) -> name; for units that have only codes."""
    import osmium
    from pyproj import Geod
    pts = []
    for o in osmium.FileProcessor(str(pbf), osmium.osm.NODE).with_filter(osmium.filter.KeyFilter("place")):
        if o.tags.get("place") in kinds and o.tags.get("name"): pts.append((o.tags["name"], o.location.lon, o.location.lat))
    tree = shapely.STRtree([shapely.Point(x, y) for _, x, y in pts])
    def f(pt):
        if not pts: return None
        j = tree.nearest(pt); nm, x, y = pts[j]
        return nm if abs(x - pt.x) < 0.015 and abs(y - pt.y) < 0.0135 else None
    return f

def inegi(c):
    """Mexico: INEGI Censo de Población y Vivienda 2020, results by urban AGEB; Marco Geoestadístico 2020 boundaries.
    AGEBs are named after the nearest OpenStreetMap colonia (place node)."""
    from pyproj import CRS, Transformer
    raw = raw_dir(c["slug"]); ent = c["mx"]["ent"]
    zc = zipfile.ZipFile(get(f"https://www.inegi.org.mx/contenidos/programas/ccpv/2020/datosabiertos/ageb_manzana/ageb_mza_urbana_{ent}_cpv2020_csv.zip", raw / f"ageb{ent}.zip"))
    name = next(n for n in zc.namelist() if n.endswith(".csv") and "conjunto_de_datos_ageb" in n)
    D = {}; munname = {}
    for r in csv.DictReader(io.TextIOWrapper(zc.open(name), encoding="utf-8-sig")):
        if r["MZA"] != "000" or r["AGEB"] == "0000": continue
        D[r["ENTIDAD"] + r["MUN"] + r["LOC"] + r["AGEB"]] = r; munname[r["MUN"]] = r["NOM_MUN"]
    zm = get(c["mx"]["mg"], raw / f"mg{ent}.zip")
    zz = zipfile.ZipFile(zm); prj = zz.read(f"conjunto_de_datos/{ent}a.prj").decode()
    sub = io.BytesIO()
    with zipfile.ZipFile(sub, "w") as w:
        for ext in ("shp", "dbf"): w.writestr(f"{ent}a.{ext}", zz.read(f"conjunto_de_datos/{ent}a.{ext}"))
    shp = read_shp(sub.getvalue(), enc="latin-1")
    tr = Transformer.from_crs(CRS.from_wkt(prj), 4326, always_xy=True)
    x0, y0, x1, y1 = pbf_box(c); box = shapely.box(x0, y0, x1, y1).buffer(-0.002)
    namer = osm_place_namer(ROOT / "data" / "raw" / "world" / "pbf" / Path(c["pbf"]).name)
    num = lambda r, k: float(r[k]) if r and r.get(k) not in (None, "", "*", "N/D") else None
    units = []
    for rec, g in shp:
        if g is None: continue
        g = shapely.make_valid(shapely.transform(g, lambda a: np.column_stack(tr.transform(a[:, 0], a[:, 1]))))
        if not box.contains(g): continue
        code = rec["CVEGEO"]; r = D.get(code); P = num(r, "POBTOT") or 0
        q = lambda a, b: pct(num(r, a), num(r, b)) if num(r, a) is not None and num(r, b) else None
        loc = {"p65": q("POB65_MAS", "POBTOT"), "u15": q("POB0_14", "POBTOT"), "school": num(r, "GRAPROES"),
               "migrant": q("PNACOE", "POBTOT"), "uninsured": q("PSINDER", "POBTOT"), "unemployed": q("PDESOCUP", "PEA"),
               "car": q("VPH_AUTOM", "TVIVPARHAB"), "internet": q("VPH_INTER", "TVIVPARHAB"), "occupants": num(r, "PROM_OCUP")}
        nm = namer(g.representative_point())
        nm = re.sub(r"^Colonia ", "", nm) if nm else nm
        units.append({"id": code, "name": f"{nm or 'AGEB'} · {code[-4:]}", "alt": "", "group": munname.get(code[2:5], code[2:5]),
                      "pop": int(P), "res": P >= 300, "geometry": g, "local": loc})
    return units, {"census": "INEGI Censo de Población y Vivienda 2020, results by urban AGEB; Marco Geoestadístico 2020; colonia names from OpenStreetMap",
                   "fields": [("p65", "Aged 65+", "pct"), ("u15", "Under 15", "pct"), ("school", "Average years of schooling (15+)", "num"),
                              ("migrant", "Born in another state", "pct"), ("uninsured", "No health insurance", "pct"),
                              ("unemployed", "Unemployed (of the economically active 12+)", "pct"), ("car", "Homes with a car", "pct"),
                              ("internet", "Homes with internet", "pct"), ("occupants", "People per home", "num")]}

def milan(c):
    """Milan: Comune di Milano population register by NIL (age x citizenship, household types), latest year; NIL boundaries (PGT 2030)."""
    raw = raw_dir(c["slug"]); B = "https://dati.comune.milano.it/dataset/"
    nil = json.loads(get(B + "e8e765fc-d882-40b8-95d8-16ff3d39eb7c/resource/9c4e0776-56fc-4f3d-8a90-f4992a3be426/download/ds964_nil_wm.geojson", raw / "nil.geojson").read_text())["features"]
    zc = zipfile.ZipFile(get(B + "36ee65f6-c1a2-4734-84e9-50135bf63b34/resource/6fd7172e-4c9a-48ee-b866-2c74c401c214/download/ds27_pop_sto_quartiere.zip", raw / "cit.zip"))
    zf = zipfile.ZipFile(get(B + "b0be8c6b-0fa9-4e58-b424-702f295df74a/resource/9d311de2-a5d4-415e-89a6-900485221489/download/ds1441_popolazione_famiglie_tipologia_quartiere.zip", raw / "fam.zip"))
    rows = list(csv.DictReader(io.TextIOWrapper(zc.open(zc.namelist()[0]), encoding="utf-8-sig"), delimiter=";"))
    year = max(r["Anno"] for r in rows)
    ages = defaultdict(lambda: np.zeros(101)); foreign = defaultdict(float)
    for r in rows:
        if r["Anno"] != year: continue
        k = int(r["IdNil"]); n = float(r["Residenti"]); a = 100 if r["Eta"].startswith("100") else int(r["Eta"])
        ages[k][a] += n
        if r["Cittadinanza"] != "Italia": foreign[k] += n
    fam = defaultdict(lambda: defaultdict(float)); fy = None
    frows = list(csv.DictReader(io.TextIOWrapper(zf.open(zf.namelist()[0]), encoding="utf-8-sig"), delimiter=";"))
    fy = max(r["Anno"] for r in frows)
    for r in frows:
        if r["Anno"] != fy: continue
        k = int(re.search(r"\((\d+)\)\s*$", r["Quartiere"]).group(1)); fam[k][r["Tipologia_familiare"]] += float(r["Famiglie"]); fam[k]["_"] += float(r["Famiglie"])
    edges = list(range(0, 101)) + [105]
    units = []
    for f in nil:
        p = f["properties"]; k = int(p["ID_NIL"]); a = ages.get(k, np.zeros(101)); P = float(a.sum()); F = fam.get(k, {})
        loc = {"median_age": round(median_from_bins(edges, list(a)), 1) if P else None, "p65": pct(a[65:].sum(), P), "u15": pct(a[:15].sum(), P),
               "foreign": pct(foreign.get(k, 0), P), "one_person": pct(F.get("Monocomponente"), F.get("_")),
               "couple_kids": pct(F.get("Coppia sposata con figli"), F.get("_")),
               "single_parent": pct((F.get("Monogenitore con uno o più figli") or 0) + (F.get("Monogenitore con uno o più figli e almeno un convivente") or 0), F.get("_"))}
        units.append({"id": str(k), "name": p["NIL"].title().replace(" - ", " – "), "alt": "", "group": "Milano", "pop": int(P), "res": P >= 300,
                      "geometry": shapely.make_valid(shape(f["geometry"])), "local": loc})
    return units, {"census": f"Comune di Milano population register by NIL, {year} (households {fy}); NIL boundaries PGT 2030",
                   "fields": [("median_age", "Median age", "age"), ("p65", "Aged 65+", "pct"), ("u15", "Under 15", "pct"),
                              ("foreign", "Foreign nationals", "pct"), ("one_person", "One-person households", "pct"),
                              ("couple_kids", "Married couples with children", "pct"), ("single_parent", "Single parents with children", "pct")]}

def newyork(c):
    nta = get("https://data.cityofnewyork.us/resource/9nt8-h7nd.geojson?$limit=1000").json()["features"]
    tr = get("https://data.cityofnewyork.us/resource/63ge-mke6.json?$select=geoid,nta2020&$limit=5000").json()
    t2n = {r["geoid"]: r["nta2020"] for r in tr}
    acs, release = defaultdict(lambda: defaultdict(float)), None
    for cty in COUNTIES:
        for t in TABLES:
            d = get(f"https://api.censusreporter.org/1.0/data/show/latest?table_ids={t}&geo_ids=140|05000US36{cty}").json()
            release = d["release"]["name"]
            for gid, v in d["data"].items():
                n = t2n.get(gid.split("US")[1])
                if n is None: continue
                for col, x in v[t]["estimate"].items(): acs[n][col] += x or 0
    age_e, inc_e = AGE_E, INC_E
    units = []
    for f in nta:
        p = f["properties"]; n = p["nta2020"]; a = acs[n]
        col = lambda t, i: a[f"{t}{i:03d}"]
        ages = [col("B01001", i) + col("B01001", i + 24) for i in range(3, 26)]
        P = col("B01001", 1)
        inc = [col("B19001", i) for i in range(2, 18)]
        med_inc = median_from_bins(inc_e, inc)
        units.append({"id": n, "name": p["ntaname"], "alt": "", "group": p["boroname"], "pop": int(P),
                      "res": p["ntatype"] == "0" and P >= 500, "geometry": shape(f["geometry"]),
                      "local": {"median_age": round(median_from_bins(age_e, ages), 1) if P else None,
                                "p65": pct(sum(ages[17:]), P), "u18": pct(sum(ages[:4]), P),
                                "degree": pct(sum(col("B15003", i) for i in range(22, 26)), col("B15003", 1)),
                                "grad": pct(sum(col("B15003", i) for i in range(23, 26)), col("B15003", 1)),
                                "owner": pct(col("B25003", 2), col("B25003", 1)),
                                "foreign_born": pct(col("B05002", 13), col("B05002", 1)),
                                "no_car": pct(col("B08201", 2), col("B08201", 1)),
                                "income": None if med_inc is None or col("B19001", 1) < 200 else (int(round(med_inc * 1000, -3)) if med_inc < 200 else 200000)}})
    fields = [("median_age", "Median age", "age"), ("p65", "Aged 65+", "pct"), ("u18", "Under 18", "pct"),
              ("degree", "Bachelor's degree or higher (of 25+)", "pct"), ("grad", "Graduate degree (of 25+)", "pct"),
              ("income", "Median household income (USD; 200,000 = 200k or more)", "usd"), ("owner", "Households owning their home", "pct"),
              ("foreign_born", "Born outside the US", "pct"), ("no_car", "Households without a car", "pct")]
    return units, {"census": f"US Census Bureau {release}, summed from census tracts", "fields": fields}

# ------------------------------------------------------------------ Tokyo: 2020 census small areas, 丁目 grouped into towns (23 wards)
WARDS = {13101: "Chiyoda", 13102: "Chūō", 13103: "Minato", 13104: "Shinjuku", 13105: "Bunkyō", 13106: "Taitō", 13107: "Sumida",
         13108: "Kōtō", 13109: "Shinagawa", 13110: "Meguro", 13111: "Ōta", 13112: "Setagaya", 13113: "Shibuya", 13114: "Nakano",
         13115: "Suginami", 13116: "Toshima", 13117: "Kita", 13118: "Arakawa", 13119: "Itabashi", 13120: "Nerima", 13121: "Adachi",
         13122: "Katsushika", 13123: "Edogawa"}

def read_shp(zbytes, enc="cp932", keep=None):
    z = zipfile.ZipFile(io.BytesIO(zbytes)) if isinstance(zbytes, bytes) else zipfile.ZipFile(zbytes)
    shp = z.read(next(n for n in z.namelist() if n.lower().endswith(".shp"))); dbf = z.read(next(n for n in z.namelist() if n.lower().endswith(".dbf")))
    nrec, hlen, rlen = struct.unpack("<IHH", dbf[4:12])
    flds, o = [], 32
    while dbf[o] != 0x0D:
        flds.append((dbf[o:o + 11].split(b"\0")[0].decode(), dbf[o + 16])); o += 32
    recs = []
    for i in range(nrec):
        r = dbf[hlen + i * rlen + 1: hlen + (i + 1) * rlen]; d, p = {}, 0
        for nm, ln in flds: d[nm] = r[p:p + ln].decode(enc, "replace").strip(); p += ln
        recs.append(d)
    geoms, o, i = [], 100, -1
    while o < len(shp):
        _, ln = struct.unpack(">ii", shp[o:o + 8]); c = shp[o + 8:o + 8 + 2 * ln]; o += 8 + 2 * ln; i += 1
        if struct.unpack("<i", c[:4])[0] == 0 or (keep and not keep(recs[i])): geoms.append(None); continue
        npart, npt = struct.unpack("<ii", c[36:44]); parts = list(struct.unpack(f"<{npart}i", c[44:44 + 4 * npart])) + [npt]
        pts = np.frombuffer(c[44 + 4 * npart:44 + 4 * npart + 16 * npt], "<f8").reshape(-1, 2)
        rings = [pts[parts[k]:parts[k + 1]] for k in range(npart)]
        outer = [Polygon(r) for r in rings if shapely.LinearRing(r).is_ccw is False]
        holes = [Polygon(r) for r in rings if shapely.LinearRing(r).is_ccw]
        g = shapely.union_all([shapely.make_valid(x) for x in outer])
        for h in holes: g = g.difference(h)
        geoms.append(g)
    out = list(zip(recs, geoms))
    return [x for x in out if keep(x[0])] if keep else out

def ine_es(c):
    """Spain: INE Atlas de distribución de renta de los hogares (ADRH) by census section, INE section boundaries;
    sections are named after the OpenStreetMap barrio (admin_level 10) and district (admin_level 9) they sit in."""
    from pyproj import Transformer
    raw = raw_dir(c["slug"]); cfg = c["es"]; mun = cfg["mun"]
    vals = defaultdict(dict)
    for tid in cfg["tables"]:
        path = get(f"https://www.ine.es/jaxiT3/files/t/es/csv_bdsc/{tid}.csv", raw / f"adrh_{tid}.csv")
        with open(path, encoding="utf-8-sig") as fh:
            rd = csv.reader(fh, delimiter=";"); head = next(rd)
            for r in rd:
                if not r[0].startswith(mun) or not r[2]: continue
                sec = r[2].split()[0]
                if len(head) == 7:
                    if r[3] != "Total": continue
                    ind, yr, v = r[4], r[5], r[6]
                else: ind, yr, v = r[3], r[4], r[5]
                if not v.strip() or v.strip() == ".": continue
                v = float(v.replace(".", "").replace(",", "."))
                if ind not in vals[sec] or yr > vals[sec][ind][0]: vals[sec][ind] = (yr, v)
    zpath = get("https://www.ine.es/prodyser/cartografia/seccionado_2024.zip", ROOT / "data" / "raw" / "world" / "seccionado_2024.zip")
    secs = read_shp(open(zpath, "rb"), enc="utf-8", keep=lambda r: r["CUMUN"] == mun)
    tr = Transformer.from_crs(25830, 4326, always_xy=True)
    pbf = ROOT / "data" / "raw" / "world" / "pbf" / Path(c["pbf"]).name
    if not pbf.exists(): get(c["pbf"], pbf)
    adm = osm_admin(pbf, {"9", "10"})
    def namer(level):
        items = [(t["name"], g) for t, g in adm[level] if t.get("name")]
        tree = shapely.STRtree([g for _, g in items])
        def f(pt):
            hit = [items[j][0] for j in tree.query(pt, predicate="within")]
            return hit[0] if hit else None
        return f
    barrio, distrito = namer("10"), namer("9")
    years = set(); units = []
    for rec, g in secs:
        if g is None: continue
        g = shapely.make_valid(shapely.transform(g, lambda a: np.column_stack(tr.transform(a[:, 0], a[:, 1]))))
        code = rec["CUSEC"]; d = vals.get(code, {}); v = lambda k: d.get(k, (None, None))[1]
        for k, (y, _) in d.items(): years.add((k, y))
        P = v("Población") or 0; pt = g.representative_point()
        b, di = barrio(pt), distrito(pt)
        loc = {"median_age": None, "mean_age": v("Edad media de la población"), "p65": v("Porcentaje de población de 65 y más años"),
               "u18": v("Porcentaje de población menor de 18 años"),
               "foreign": round(100 - v("Porcentaje de población española"), 1) if v("Porcentaje de población española") is not None else None,
               "one_person": v("Porcentaje de hogares unipersonales"), "hh_size": v("Tamaño medio del hogar"),
               "income": v("Mediana de la renta por unidad de consumo"), "income_hh": v("Renta neta media por hogar"),
               "poverty": v("Población con ingresos por unidad de consumo por debajo 60% de la mediana"),
               "rich": v("Población con ingresos por unidad de consumo por encima 200% de la mediana")}
        loc.pop("median_age")
        units.append({"id": code, "name": f"{b or di or rec.get('NMUN', '')} · {rec['CDIS']}-{rec['CSEC']}", "alt": "", "group": di or f"Distrito {rec['CDIS']}",
                      "pop": int(P), "res": P >= 300, "geometry": g, "local": loc})
    yr = max((y for _, y in years), default="?")
    return units, {"census": f"INE Atlas de distribución de renta de los hogares (census sections; latest year {yr}); INE census section boundaries 2024; barrio names from OpenStreetMap",
                   "fields": [("mean_age", "Mean age", "age"), ("p65", "Aged 65+", "pct"), ("u18", "Under 18", "pct"), ("foreign", "Foreign nationals", "pct"),
                              ("one_person", "One-person households", "pct"), ("hh_size", "Average household size", "num"),
                              ("income", "Median income per consumption unit (€/year)", "eur"), ("income_hh", "Average net household income (€/year)", "eur"),
                              ("poverty", "Below 60% of the national median income", "pct"), ("rich", "Above 200% of the national median income", "pct")]}

def tokyo(c):
    return japan({**c, "jp": {"pref": "13", "wards": WARDS}})

def japan(c):
    raw = raw_dir(c["slug"]); WARDS = {int(k): v for k, v in c["jp"]["wards"].items()}; pref = c["jp"]["pref"]
    tabs = {}
    for t in ("T001081", "T001082", "T001083", "T001084", "T001085", "T001086"):
        zb = get(f"https://www.e-stat.go.jp/gis/statmap-search/data?statsId={t}&code={pref}&downloadType=2", raw / f"{t}.zip").read_bytes()
        z = zipfile.ZipFile(io.BytesIO(zb)); txt = z.read(z.namelist()[0]).decode("cp932")
        lines = list(csv.reader(io.StringIO(txt))); rows = {r[0]: r for r in lines[2:]}
        kids = defaultdict(list)
        for k, r in rows.items():
            if len(k) == 11: kids[k[:9]].append(r)
        tabs[t] = (lines[1][7:], rows, kids)
    num = lambda v: 0.0 if v in ("-", "") else (np.nan if v in ("X", "x", "…") else float(v))
    def town(t, key):
        hdr, rows, kids = tabs[t]
        if key in rows: return [num(v) for v in rows[key][7:]], rows[key][3]
        sub = kids.get(key, [])
        if not sub: return None, None
        return list(np.nansum([[num(v) for v in r[7:]] for r in sub], 0)), re.sub(r"[一二三四五六七八九十]+丁目$", "", sub[0][3])
    parts = defaultdict(list)
    for code in WARDS:
        zb = get(f"https://www.e-stat.go.jp/gis/statmap-search/data?dlserveyId=A002005212020&code={code}&coordSys=1&format=shape&downloadType=5&datum=2011",
                 raw / f"b{code}.zip").read_bytes()
        for rec, g in read_shp(zb):
            if g is None or g.is_empty or rec.get("HCODE") == "8154": continue      # 8154 = water
            parts[rec["KEY_CODE"][:9]].append(g)
    units = []
    for key, gs in parts.items():
        v1, name = town("T001081", key)
        if v1 is None: continue
        a, _ = town("T001082", key); h, _ = town("T001083", key); fam, _ = town("T001084", key)
        ten, _ = town("T001085", key); bt, _ = town("T001086", key)
        P = v1[0]
        five = a[1:16] + [a[19]]                            # 0-4 ... 70-74, 75+
        edges = list(range(0, 80, 5)) + [95]
        units.append({"id": key, "name": name, "alt": "", "group": WARDS[int(key[:5])], "pop": int(P), "res": P >= 100,
                      "geometry": shapely.union_all(gs),
                      "local": {"median_age": round(median_from_bins(edges, five), 1) if sum(five) else None,
                                "p65": pct(a[18], a[0]), "u15": pct(a[16], a[0]),
                                "one_person": pct(h[1], h[0]), "couple_kids": pct(fam[4], fam[0]),
                                "owner": pct(ten[1], ten[0]), "private_rent": pct(ten[2], ten[0]),
                                "detached": pct(bt[1], bt[0]), "highrise": pct(bt[7], bt[0])}})
    fields = [("median_age", "Median age (5-year bands)", "age"), ("p65", "Aged 65+", "pct"), ("u15", "Under 15", "pct"),
              ("one_person", "One-person households", "pct"), ("couple_kids", "Couples with children", "pct"),
              ("owner", "Households owning their home", "pct"), ("private_rent", "Private renters", "pct"),
              ("detached", "Households in detached houses", "pct"), ("highrise", "Households in buildings of 11+ floors", "pct")]
    return units, {"census": "2020 Population Census, small-area tables (e-Stat)", "fields": fields}


# ------------------------------------------------------------------ Kazakhstan: district totals + GHSL population on a ~1 km2 hexagon grid
GHS_POP = ("https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/GHS_POP_GLOBE_R2023A/GHS_POP_E2020_GLOBE_R2023A_4326_3ss/V1-0/tiles/"
           "GHS_POP_E2020_GLOBE_R2023A_4326_3ss_V1_0_R{r}_C{c}.zip")

def city_extract(c):
    """The city's own OSM extract (data/raw/world/<slug>/city.osm.pbf, the file w_osm.py reads), cut from the Geofabrik country file."""
    import subprocess
    small = raw_dir(c["slug"]) / "city.osm.pbf"
    if small.exists(): return small
    big = ROOT / "data" / "raw" / "world" / "pbf" / Path(c["pbf"]).name; big.parent.mkdir(parents=True, exist_ok=True)
    if not big.exists():
        subprocess.run(["curl", "-fsSL", "--retry", "5", "--retry-all-errors", "-A", "neighborhood-atlas data pipeline", "-o", str(big) + ".part", c["pbf"]], check=True)
        Path(str(big) + ".part").rename(big)
    w, s, e, n = c["kz"]["extract"]
    subprocess.run(["osmium", "extract", "--overwrite", "-s", "smart", "-b", f"{w},{s},{e},{n}", str(big), "-o", str(small)], check=True)
    return small

def osm_relation_polygons(pbf, ids):
    """Boundary relations -> polygons from their member ways (osmium's own area assembly drops some of these). {id: (tags, geometry)}."""
    import osmium
    from shapely.geometry import LineString
    from shapely.ops import polygonize, unary_union
    rels = {o.id: (dict(o.tags), [(m.ref, m.role) for m in o.members if m.type == "w"]) for o in osmium.FileProcessor(str(pbf), osmium.osm.RELATION) if o.id in ids}
    need = {w for _, ms in rels.values() for w, _ in ms}; ways = {}
    for o in osmium.FileProcessor(str(pbf), osmium.osm.NODE | osmium.osm.WAY).with_locations():
        if o.is_way() and o.id in need: ways[o.id] = LineString([(n.lon, n.lat) for n in o.nodes if n.location.valid()])
    out = {}
    for rid, (tags, ms) in rels.items():
        miss = [w for w, _ in ms if w not in ways]
        if miss: sys.exit(f"relation {rid} ({tags.get('name')}): {len(miss)} member ways missing from the extract")
        g = unary_union(list(polygonize(unary_union([ways[w] for w, r in ms if r != "inner"]))))
        inn = [ways[w] for w, r in ms if r == "inner"]
        if inn: g = g.difference(unary_union(list(polygonize(unary_union(inn)))))
        if g.is_empty: sys.exit(f"relation {rid} ({tags.get('name')}): the boundary ways do not close")
        out[rid] = (tags, shapely.make_valid(g))
    return out

def osm_place_shapes(pbf):
    """Named neighbourhood-like places in OSM: (name, name:en, polygon or point). Polygons: place=suburb|neighbourhood|quarter|city_block
    and named landuse=residential; points: the same place values on nodes."""
    import osmium
    wkb = osmium.geom.WKBFactory(); polys, pts = [], []
    keys = osmium.filter.KeyFilter("place", "landuse")
    for o in osmium.FileProcessor(str(pbf)).with_areas().with_filter(keys):
        t = o.tags; nm = t.get("name")
        if not nm: continue
        place = t.get("place") in ("suburb", "neighbourhood", "quarter", "city_block")
        if isinstance(o, osmium.osm.Node):
            if place and o.location.valid(): pts.append((nm, t.get("name:en", ""), shapely.Point(o.location.lon, o.location.lat)))
        elif isinstance(o, osmium.osm.Area) and (place or t.get("landuse") == "residential"):
            try: g = shapely.make_valid(shapely.from_wkb(wkb.create_multipolygon(o)))
            except Exception: continue
            if g.geom_type in ("Polygon", "MultiPolygon") and not g.is_empty: polys.append((nm, t.get("name:en", ""), g))
    return polys, pts

def hexagons(bounds, area_m2):
    """Pointy-top hexagon tiling (equal-area cells) over a metre box: {(col, row): polygon}."""
    a = (2 * area_m2 / (3 * 3 ** 0.5)) ** 0.5; w = 3 ** 0.5 * a; x0, y0, x1, y1 = bounds
    ang = np.radians(np.arange(6) * 60 + 30); out = {}
    for row in range(int((y1 - y0) / (1.5 * a)) + 2):
        for col in range(int((x1 - x0) / w) + 2):
            cx, cy = x0 + w * (col + 0.5 * (row % 2)), y0 + 1.5 * a * row
            out[(col, row)] = Polygon(np.column_stack([cx + a * np.cos(ang), cy + a * np.sin(ang)]))
    return out

def largest_remainder(total, weights):
    w = np.asarray(weights, float); q = total * w / w.sum(); n = np.floor(q).astype(int)
    for j in np.argsort(-(q - n), kind="stable")[: int(total - n.sum())]: n[j] += 1
    return n

def kazakhstan(c):
    """Almaty, Astana, Shymkent. The Bureau of National Statistics publishes population only by city district, and OSM has district
    boundaries but only patchy neighbourhood polygons, so the units are ~1 km2 hexagons clipped to the districts. Each hexagon's
    population is its share of the district's GHSL GHS-POP (2020, 3 arc-second), scaled so the district adds up to the official total."""
    from pyproj import Transformer
    from w_height import ghsl_window
    k = c["kz"]; pbf = city_extract(c)
    fwd = Transformer.from_crs(4326, c["epsg"], always_xy=True); back = Transformer.from_crs(c["epsg"], 4326, always_xy=True)
    m = lambda g: shapely.transform(g, lambda p: np.column_stack(fwd.transform(p[:, 0], p[:, 1])))
    ll = lambda g: shapely.transform(g, lambda p: np.column_stack(back.transform(p[:, 0], p[:, 1])))
    rel = osm_relation_polygons(pbf, {d["rel"] for d in k["districts"]})
    D, taken = [], None                                     # district polygons in metres, made disjoint
    for d in k["districts"]:
        tags, g = rel[d["rel"]]; g = polygonal(m(g))
        if taken is not None: g = polygonal(g.difference(taken))
        taken = g if taken is None else shapely.union_all([taken, g])
        D.append({**d, "name": tags["name"], "en": tags.get("name:en", ""), "g": g})
    x0, y0, x1, y1 = taken.bounds
    # GHS-POP cells (centres) over the districts
    lo0, la0 = back.transform(x0, y0); lo1, la1 = back.transform(x1, y1)
    A, cx0, cy0, dd = ghsl_window(lo0 - 0.01, la0 - 0.01, lo1 + 0.01, la1 + 0.01, GHS_POP)
    rr, cc = np.nonzero(A > 0)
    P = np.column_stack(fwd.transform(cx0 + cc * dd, cy0 - rr * dd)); val = A[rr, cc].astype(float)
    cells = shapely.points(P[:, 0], P[:, 1]); ctree = shapely.STRtree(cells)
    # pieces: hexagon x district; slivers (< 0.25 km2) join the district neighbour they share most boundary with
    HX = hexagons((x0 - 2000, y0 - 2000, x1 + 2000, y1 + 2000), k.get("cell_km2", 1.0) * 1e6)
    htree = shapely.STRtree(list(HX.values())); hkeys = list(HX)
    pieces = []
    for di, d in enumerate(D):
        for j in htree.query(d["g"], predicate="intersects"):
            g = polygonal(HX[hkeys[j]].intersection(d["g"]))
            if g.area > 0: pieces.append({"d": di, "hex": hkeys[j], "g": g})
    pieces.sort(key=lambda p: (p["d"], p["hex"][1], p["hex"][0]))
    small = [p for p in pieces if p["g"].area < 0.25e6]
    for p in sorted(small, key=lambda p: p["g"].area):
        best, bl = None, 0.0
        for q in pieces:
            if q is p or q["d"] != p["d"] or q.get("gone"): continue
            L = p["g"].intersection(q["g"]).length
            if L > bl: best, bl = q, L
        if best is not None and bl > 0: best["g"] = polygonal(shapely.union_all([best["g"], p["g"]])); p["gone"] = True
    pieces = [p for p in pieces if not p.get("gone")]
    # GHS-POP in each piece
    own = np.full(len(cells), -1)
    ptree = shapely.STRtree([p["g"] for p in pieces]); pi, gi = ptree.query(cells, predicate="within"); own[pi] = gi
    ghs = np.bincount(own[own >= 0], weights=val[own >= 0], minlength=len(pieces))
    keep = ghs >= k.get("min_ghs", 20)
    kept_hex = {pieces[i]["hex"] for i in np.nonzero(keep)[0]}
    nb = lambda col, row: [(col - 1, row), (col + 1, row)] + [(col + dc, row + dr) for dr in (-1, 1) for dc in ((-1, 0) if row % 2 else (0, 1))]
    for i, p in enumerate(pieces):                          # fill holes inside the built-up area (parks, rail yards, airfields)
        if not keep[i] and sum(h in kept_hex for h in nb(*p["hex"])) >= 4: keep[i] = True
    idx = np.nonzero(keep)[0]
    # population: official district total shared by GHS-POP
    pop = np.zeros(len(pieces), int)
    for di, d in enumerate(D):
        ii = [i for i in idx if pieces[i]["d"] == di]
        pop[ii] = largest_remainder(d["pop"], ghs[ii])
    # names: OSM place polygon containing the centre, else the nearest named place within 600 m
    polys, pts = osm_place_shapes(pbf)
    pg = [(nm, en, m(g)) for nm, en, g in polys if g.area < 0.02]; pp = [(nm, en, m(g)) for nm, en, g in pts]
    ptree2 = shapely.STRtree([g for _, _, g in pg]); ntree = shapely.STRtree([g for _, _, g in pp]) if pp else None
    units, used, seq = [], defaultdict(int), defaultdict(int)
    for i in idx:
        p = pieces[i]; d = D[p["d"]]; rp = p["g"].representative_point()
        hit = sorted(ptree2.query(rp, predicate="within"), key=lambda j: pg[j][2].area)
        nm = en = None
        if hit: nm, en = pg[hit[0]][0], pg[hit[0]][1]
        elif ntree is not None:
            j = int(ntree.nearest(rp))
            if rp.distance(pp[j][2]) <= 600: nm, en = pp[j][0], pp[j][1]
        seq[d["key"]] += 1
        if not nm: nm, en = f"{d['name']} {seq[d['key']]}", ""
        used[nm] += 1
        if used[nm] > 1: nm = f"{nm} ({used[nm]})"
        units.append({"id": f"{d['key']}-{p['hex'][0]}-{p['hex'][1]}", "name": nm, "alt": en or "", "group": d["name"], "pop": int(pop[i]),
                      "res": bool(pop[i] >= 100), "geometry": ll(p["g"]), "local": {}})
    ids = [u["id"] for u in units]
    for u in units:
        if ids.count(u["id"]) > 1: sys.exit(f"duplicate id {u['id']}")
    for di, d in enumerate(D):
        tot = sum(u["pop"] for u in units if u["group"] == d["name"]); assert tot == d["pop"], (d["name"], tot, d["pop"])
        print(f"  {d['name']}: {sum(1 for u in units if u['group'] == d['name'])} units, {tot:,} residents (official {d['pop']:,})")
    return units, {"census": k["census"], "fields": []}


if __name__ == "__main__":
    c = city(sys.argv[1])
    units, meta = globals()[c.get("adapter", c["slug"])](c)
    save_units(c["slug"], units, {**meta, "source": c["source"]})
