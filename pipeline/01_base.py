"""Step 1: mahalle polygons (ABB MAKS layer) + TÜİK 2023 population + YSK voter/election data.

Outputs data/build/base.json (list of mahalle records with geometry in WGS84).
"""
import csv, re, math
from collections import defaultdict
from shapely.geometry import shape, mapping
from shapely.ops import transform, unary_union
from pyproj import Transformer
from common import *

to_m = Transformer.from_crs(4326, 32636, always_xy=True).transform

ref = {r["id"]: r["ad"] for r in load_json(RAW / "ankara-ilce-referans.json")}
gj = load_json(RAW / "ankara-mahalle-sinirlari.geojson")
want = {norm(d): d for d in DISTRICTS}

# --- polygons -------------------------------------------------------------
recs = {}
for f in gj["features"]:
    dist = want.get(norm(ref.get(f["properties"]["ilceid"], "")))
    if not dist:
        continue
    name = title_tr(f["properties"]["ad"])
    key = norm(name)
    key = ALIASES.get((dist, key), key)
    g = shape(f["geometry"]).buffer(0)
    k = (dist, key)
    if k in recs:
        recs[k]["geom"] = unary_union([recs[k]["geom"], g])
    else:
        recs[k] = {"district": dist, "name": name, "key": key, "geom": g,
                   "osb": "osb" in key}

# --- TÜİK population (ADNKS 31.12.2023, via NVİ/TÜİK scrape in furkanipek/turkiye-veritabani)
pop = {}
pat = re.compile(r"Ankara\(([^/]+)/[^/]*/(.+?) Mah\.\)-\d+\|([\d.]+)")
for line in open(RAW / "tuik_mahalle_nufus_2023.csv", encoding="utf-8-sig"):
    m = pat.match(line.strip())
    if not m:
        continue
    d, n, p = m.group(1), m.group(2), float(m.group(3))
    dd = want.get(norm(d))
    if dd:
        pop[(dd, norm(n))] = pop.get((dd, norm(n)), 0) + int(p)

# --- YSK mahalle election data (hamikumbasar/turkiye-secim-haritasi, CC BY-SA 4.0)
names = load_json(RAW / "secim" / "mahalle_names_06.json")
dist_ids = {}
for r in load_json(RAW / "yerlesimler.json"):
    if r["province_name"] == "Ankara" and r["district_name"] in DISTRICTS:
        dist_ids[r["district_id"]] = r["district_name"]

def load_secim(fn):
    d = load_json(RAW / "secim" / fn)
    out = {}
    for did, dname in dist_ids.items():
        for rid, v in d.get(did, {}).items():
            nm = names.get(did, {}).get(rid, {}).get("ad")
            if not nm:
                continue
            out[(dname, norm(nm))] = v
    return out

el = {fn: load_secim(fn + ".json") for fn in
      ["2014yerel", "2019yerel", "2023cb2tur", "2024yerel", "2023"]}

def share(v, *parties):
    tot = v.get("gecerliOy") or 0
    if not tot:
        return None
    return round(100 * sum(v["oy"].get(p, {}).get("oy", 0) for p in parties) / tot, 1)

out = []
miss_pop, miss_el = [], []
for (dist, key), r in sorted(recs.items()):
    g = r["geom"]
    gm = transform(to_m, g)
    area = gm.area / 1e6
    c = g.representative_point()
    rec = {
        "id": f"{norm(dist)}-{key}", "district": dist, "name": r["name"], "key": key,
        "osb": r["osb"], "area_km2": round(area, 3),
        "lat": round(c.y, 5), "lon": round(c.x, 5),
        "pop2023": pop.get((dist, key)),
        "geometry": mapping(g),
    }
    if rec["pop2023"] is None and not r["osb"]:
        miss_pop.append((dist, r["name"]))
    v24 = el["2024yerel"].get((dist, key))
    v14 = el["2014yerel"].get((dist, key))
    v19 = el["2019yerel"].get((dist, key))
    cb = el["2023cb2tur"].get((dist, key))
    ge = el["2023"].get((dist, key))
    rec["voters2014"] = v14["secmen"] if v14 else None
    rec["voters2019"] = v19["secmen"] if v19 else None
    rec["voters2024"] = v24["secmen"] if v24 else None
    if v24:
        rec["el2024"] = {"winner": v24["kazanan"], "turnout": v24["katilim"],
                          "shares": {p: x["oran"] for p, x in sorted(v24["oy"].items(), key=lambda t: -t[1]["oran"])}}
    if cb:
        rec["cb2023_r2"] = {"turnout": cb["katilim"], "shares": {p: x["oran"] for p, x in cb["oy"].items()}}
        rec["voters2023"] = cb["secmen"]
    if ge:
        rec["ge2023"] = {p: x["oran"] for p, x in sorted(ge["oy"].items(), key=lambda t: -t[1]["oran"])[:8]}
    if not v24 and not r["osb"]:
        miss_el.append((dist, r["name"]))
    out.append(rec)

dump_json(out, BUILD / "base.json")
print("mahalle:", len(out), " with pop:", sum(1 for r in out if r["pop2023"]))
print("missing pop:", miss_pop)
print("missing 2024 election:", miss_el)
print("total pop:", sum(r["pop2023"] or 0 for r in out))
