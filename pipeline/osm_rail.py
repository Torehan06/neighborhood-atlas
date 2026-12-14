"""Build data/rail.json from the committed OSM snapshot (data/osm/).

Per line: stations in running order (from the route relation's stop members, snapped to the
OSM station element they serve) and the real track geometry (the relation's way members, merged).
Service parameters that OSM doesn't carry (colour, speed, headway) are kept from the previous
data/rail.json. Also writes data/osm/station_moves.json: how far each station moved compared with
the previous (hand-entered) rail.json, for review.

Schema (unchanged, plus `geometry`):
  lines[].stations  [[name, lat, lon], ...] in running order
  lines[].geometry  [[[lat, lon], ...], ...]  one or more polylines along the track
  transfers         [[name, [line ids]], ...]
"""
import gzip, json, math, sys
from shapely.geometry import LineString, Point, MultiLineString
from shapely.ops import linemerge, unary_union
from common import *

OSM = ROOT / "data" / "osm"
RAIL = ROOT / "data" / "rail.json"

prev = load_json(RAIL)
routes = load_json(OSM / "rail_routes.json")["elements"]
st_els = load_json(OSM / "rail_stations.json")["elements"]
con_els = load_json(OSM / "rail_construction.json")["elements"]


def m_dist(a, b):
    """metres between (lat, lon) pairs (equirectangular, fine at city scale)"""
    k = math.cos(math.radians((a[0] + b[0]) / 2))
    return 6371000 * math.hypot(math.radians(b[0] - a[0]), math.radians(b[1] - a[1]) * k)


def ll(e):
    if "lat" in e: return e["lat"], e["lon"]
    if "center" in e: return e["center"]["lat"], e["center"]["lon"]
    return None


# station elements: anything tagged as a station (stop_area relations give names for clusters)
STATIONS = []
for e in st_els:
    t = e.get("tags", {}); p = ll(e)
    if p is None or e["type"] == "relation" and t.get("public_transport") == "stop_area" and "center" not in e:
        continue
    if not t.get("name"): continue
    STATIONS.append({"id": f"{e['type'][0]}{e['id']}", "name": t["name"].strip(), "lat": p[0], "lon": p[1], "tags": t})


def nearest_station(p, within=400, kinds=None):
    best, bd = None, within
    for s in STATIONS:
        if kinds and not kinds(s["tags"]): continue
        d = m_dist(p, (s["lat"], s["lon"]))
        if d < bd: best, bd = s, d
    return best, bd


# ---------------------------------------------------------------- which relations make which line
def rtags(r): return r.get("tags", {})
def rtext(r): return " ".join(str(v) for v in rtags(r).values()).lower()

MATCH = {
    "A1": lambda r: rtags(r).get("ref") in ("A1", "A") or "ankaray" in rtext(r),
    "M1": lambda r: rtags(r).get("ref") == "M1",
    "M2": lambda r: rtags(r).get("ref") == "M2",
    "M3": lambda r: rtags(r).get("ref") == "M3",
    "M4": lambda r: rtags(r).get("ref") == "M4",
    "B":  lambda r: rtags(r).get("route") == "train" and ("başkentray" in rtext(r) or "baskentray" in rtext(r)),
    "T":  lambda r: rtags(r).get("route") == "aerialway" and ("şentepe" in rtext(r) or "sentepe" in rtext(r) or "yenimahalle" in rtext(r)),
    "M5": lambda r: rtags(r).get("ref") == "M5" or "natoyolu" in rtext(r),
}
STATION_KIND = {   # which station elements a line's stops may snap to
    "B": lambda t: t.get("railway") == "station" and t.get("station") not in ("subway", "light_rail") or t.get("train") == "yes",
    "T": lambda t: t.get("aerialway") == "station",
}
DEFAULT_KIND = lambda t: t.get("station") in ("subway", "light_rail") or t.get("subway") == "yes" or t.get("light_rail") == "yes" \
    or t.get("railway") == "station" or t.get("public_transport") == "station" or "construction" in " ".join(t)


def track(rels):
    """Merge the way members of the given relations into polylines (lat, lon)."""
    seen, lines = set(), []
    for r in rels:
        for m in r.get("members", []):
            if m["type"] != "way" or m.get("role", "") not in ("", "forward", "backward", "route", "main") or "geometry" not in m:
                continue
            if m["ref"] in seen: continue
            seen.add(m["ref"])
            pts = [(g["lon"], g["lat"]) for g in m["geometry"] if g]
            if len(pts) >= 2: lines.append(LineString(pts))
    if not lines: return []
    merged = linemerge(unary_union(lines))
    parts = list(merged.geoms) if isinstance(merged, MultiLineString) else [merged]
    out = []
    for g in parts:
        g = g.simplify(0.00002)   # ~2 m: drop redundant vertices, keep the curves
        out.append([[round(y, 5), round(x, 5)] for x, y in g.coords])
    return sorted(out, key=len, reverse=True)


def stops(rel, lid):
    """Ordered stations served by one route relation."""
    kind = STATION_KIND.get(lid, DEFAULT_KIND)
    res = []
    for m in rel.get("members", []):
        role = m.get("role", "")
        if not (role.startswith("stop") or role.startswith("platform")): continue
        if m["type"] == "node": p = (m["lat"], m["lon"])
        elif m.get("geometry"):
            g = [x for x in m["geometry"] if x]; p = (sum(x["lat"] for x in g) / len(g), sum(x["lon"] for x in g) / len(g))
        else: continue
        s, d = nearest_station(p, 400, kind)
        if s is None: continue
        if res and res[-1]["id"] == s["id"]: continue
        if any(r["id"] == s["id"] for r in res): continue
        res.append(s)
    return res


def stations_along(geom, lid, max_off=150):
    """Fallback when a relation has no stop members: station elements near the track, in track order."""
    kind = STATION_KIND.get(lid, DEFAULT_KIND)
    lines = [LineString([(x, y) for y, x in pl]) for pl in geom]
    main = max(lines, key=lambda g: g.length)
    res = []
    for s in STATIONS:
        if not kind(s["tags"]): continue
        p = Point(s["lon"], s["lat"])
        if main.distance(p) * 111000 * 0.8 < max_off:
            res.append((main.project(p), s))
    res.sort(key=lambda x: x[0])
    out = []
    for _, s in res:
        if out and (out[-1]["name"] == s["name"] or m_dist((out[-1]["lat"], out[-1]["lon"]), (s["lat"], s["lon"])) < 150):
            continue
        out.append(s)
    return out


report = {"lines": {}, "unmatched": []}
new_lines = []
for L in prev["lines"]:
    lid = L["id"]
    rels = [r for r in routes if r["type"] == "relation" and rtags(r).get("type") == "route" and MATCH[lid](r)]
    rels_open = [r for r in rels if not any(k in rtags(r) for k in ("disused", "construction", "proposed"))
                 and rtags(r).get("state") not in ("construction", "proposed")]
    status = L["status"]
    if lid == "M5":
        geom = track(rels) if rels else []
        if not geom:   # no route relation yet: use the track tagged railway=construction / construction=subway
            ways = [e for e in con_els if (e.get("tags", {}).get("construction") in ("subway", "light_rail", "rail") or
                                           e.get("tags", {}).get("construction:railway") in ("subway", "light_rail"))]
            fake = [{"members": [{"type": "way", "ref": w["id"], "role": "", "geometry": w["geometry"]} for w in ways]}]
            geom = track(fake)
        sts = max((stops(r, lid) for r in rels), key=len, default=[]) or (stations_along(geom, lid) if geom else [])
        status = "construction"
    else:
        if not rels_open:
            sys.exit(f"{lid}: no OSM route relation matched; candidates: "
                     + "; ".join(f"{r['id']} {rtags(r).get('name')}" for r in routes if r['type'] == 'relation'))
        geom = track(rels_open)
        cand = [stops(r, lid) for r in rels_open]
        sts = max(cand, key=len)
        if len(sts) < 2:
            sts = stations_along(geom, lid)
    report["lines"][lid] = {"relations": [r["id"] for r in rels], "stations": len(sts), "polylines": len(geom),
                            "track_km": round(sum(LineString([(b, a) for a, b in pl]).length for pl in geom) * 111 * 0.85, 1)}
    new_lines.append({**{k: v for k, v in L.items() if k not in ("stations", "geometry", "status")},
                      "status": status,
                      "stations": [[s["name"], round(s["lat"], 6), round(s["lon"], 6)] for s in sts],
                      "geometry": geom,
                      "osm": {"relations": [r["id"] for r in rels], "stations": [s["id"] for s in sts]}})

# ---------------------------------------------------------------- interchanges: one name per cluster
allst = [(L["id"], i, s) for L in new_lines for i, s in enumerate(L["stations"])]
clusters = []
for lid, i, s in allst:
    for c in clusters:
        if any(m_dist((s[1], s[2]), (t[1], t[2])) < 300 and (lid2 != lid) for lid2, _, t in c) and lid not in {x[0] for x in c}:
            c.append((lid, i, s)); break
    else:
        clusters.append([(lid, i, s)])
transfers = []
byid = {L["id"]: L for L in new_lines}
for c in clusters:
    if len({x[0] for x in c}) < 2: continue
    name = min((x[2][0] for x in c), key=len)          # shortest form, e.g. "Kızılay" over "Kızılay Metro"
    for lid, i, s in c:
        byid[lid]["stations"][i][0] = name
    transfers.append([name, sorted({x[0] for x in c})])

# ---------------------------------------------------------------- compare with the previous hand-entered positions
moves = []
old = {L["id"]: L["stations"] for L in prev["lines"]}
for L in new_lines:
    for name, la, lo in L["stations"]:
        cands = old.get(L["id"], [])
        same = [o for o in cands if norm(o[0]) == norm(name)]
        if same:
            o = same[0]
        elif cands:
            o = min(cands, key=lambda o: m_dist((la, lo), (o[1], o[2])))
            if m_dist((la, lo), (o[1], o[2])) > 1500: o = None
        else:
            o = None
        moves.append({"line": L["id"], "station": name, "old_name": o[0] if o else None,
                      "moved_m": round(m_dist((la, lo), (o[1], o[2]))) if o else None})
# 02_features.py routes commutes to these (line, station) nodes; they must survive the rename
NEEDED = [("M1", "Kızılay"), ("M2", "Kızılay"), ("A1", "Kızılay"), ("M1", "Ulus"), ("M2", "Söğütözü"),
          ("M2", "ODTÜ"), ("M2", "Bilkent")]
have = {(L["id"], s[0]) for L in new_lines for s in L["stations"]}
missing = [n for n in NEEDED if n not in have]
if missing:
    for lid, nm in missing:
        print(f"  {lid} has no '{nm}'; its stations:", [s[0] for s in byid[lid]["stations"]], file=sys.stderr)
    sys.exit(f"commute destinations missing from the OSM build: {missing}")

dump_json({"note": "distance from the hand-entered position in the previous data/rail.json", "moves": moves},
          OSM / "station_moves.json", indent=1)

out = {"_note": "Stations and track from OpenStreetMap (© OpenStreetMap contributors, ODbL), snapshot in data/osm/ "
                f"(OSM base {load_json(OSM / 'meta.json').get('osm_base')}). Built by pipeline/osm_rail.py; "
                "colour, speed and headway are service assumptions kept from the hand-entered version.",
       "lines": new_lines, "transfers": transfers}
json.dump(out, open(RAIL, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for lid, r in report["lines"].items():
    print(lid, r)
print("transfers:", transfers)
big = [m for m in moves if m["moved_m"] is not None and m["moved_m"] > 300]
print(f"stations moved > 300 m from the hand-entered position: {len(big)}")
for m in sorted(big, key=lambda m: -m["moved_m"]):
    print(f"  {m['line']:3} {m['station']:28} {m['moved_m']:5} m  (was '{m['old_name']}')")
