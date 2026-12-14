"""Official boundaries, population and census fields per city -> data/world/<slug>/units.geojson.gz + meta.json.

  python3 adapters.py london|newyork|tokyo

Every adapter returns units with: id, name, group (borough / ward), pop (official count), res (has a resident
population worth describing), local {field: value} and geometry (lon/lat). FIELDS lists what local holds, for the site.
"""
import csv, io, json, re, struct, sys, zipfile
from collections import defaultdict
import numpy as np, shapely
from shapely.geometry import shape, Polygon, MultiPolygon
from wcommon import city, raw_dir, get, save_units, median_from_bins, pct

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
    age_e = [0, 5, 10, 15, 18, 20, 21, 22, 25, 30, 35, 40, 45, 50, 55, 60, 62, 65, 67, 70, 75, 80, 85, 95]
    inc_e = [0, 10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 75, 100, 125, 150, 200, 300]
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

def read_shp(zbytes):
    z = zipfile.ZipFile(io.BytesIO(zbytes))
    shp = z.read(next(n for n in z.namelist() if n.endswith(".shp"))); dbf = z.read(next(n for n in z.namelist() if n.endswith(".dbf")))
    nrec, hlen, rlen = struct.unpack("<IHH", dbf[4:12])
    flds, o = [], 32
    while dbf[o] != 0x0D:
        flds.append((dbf[o:o + 11].split(b"\0")[0].decode(), dbf[o + 16])); o += 32
    recs = []
    for i in range(nrec):
        r = dbf[hlen + i * rlen + 1: hlen + (i + 1) * rlen]; d, p = {}, 0
        for nm, ln in flds: d[nm] = r[p:p + ln].decode("cp932", "replace").strip(); p += ln
        recs.append(d)
    geoms, o = [], 100
    while o < len(shp):
        _, ln = struct.unpack(">ii", shp[o:o + 8]); c = shp[o + 8:o + 8 + 2 * ln]; o += 8 + 2 * ln
        if struct.unpack("<i", c[:4])[0] == 0: geoms.append(None); continue
        npart, npt = struct.unpack("<ii", c[36:44]); parts = list(struct.unpack(f"<{npart}i", c[44:44 + 4 * npart])) + [npt]
        pts = np.frombuffer(c[44 + 4 * npart:44 + 4 * npart + 16 * npt], "<f8").reshape(-1, 2)
        rings = [pts[parts[k]:parts[k + 1]] for k in range(npart)]
        outer = [Polygon(r) for r in rings if shapely.LinearRing(r).is_ccw is False]
        holes = [Polygon(r) for r in rings if shapely.LinearRing(r).is_ccw]
        g = shapely.union_all([shapely.make_valid(x) for x in outer])
        for h in holes: g = g.difference(h)
        geoms.append(g)
    return list(zip(recs, geoms))

def tokyo(c):
    raw = raw_dir(c["slug"])
    tabs = {}
    for t in ("T001081", "T001082", "T001083", "T001084", "T001085", "T001086"):
        zb = get(f"https://www.e-stat.go.jp/gis/statmap-search/data?statsId={t}&code=13&downloadType=2", raw / f"{t}.zip").read_bytes()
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


if __name__ == "__main__":
    c = city(sys.argv[1])
    units, meta = globals()[c["slug"]](c)
    save_units(c["slug"], units, {**meta, "source": c["source"]})
