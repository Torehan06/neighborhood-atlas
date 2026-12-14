"""Build data/rail.json from the committed OSM snapshot (data/osm/).

Per line: stations in running order (from the route relation's stop members, snapped to the
OSM station element they serve) and the real track geometry (the relation's way members, merged).
Service parameters that OSM doesn't carry (colour, speed, headway) are kept from the previous
data/rail.json. Also writes data/osm/station_moves.json: how far each station moved compared with
the hand-entered positions (data/rail_hand_entered.json, the rail.json this replaced), for review.

Schema (unchanged, plus `geometry`):
  lines[].stations  [[name, lat, lon], ...] in running order
  lines[].geometry  [[[lat, lon], ...], ...]  one or more polylines along the track
  transfers         [[name, [line ids]], ...]
"""
import gzip, json, math, re, sys, unicodedata
from shapely.geometry import LineString, Point, MultiLineString
from shapely.ops import linemerge, unary_union
from common import *

OSM = ROOT / "data" / "osm"
RAIL = ROOT / "data" / "rail.json"
HAND = ROOT / "data" / "rail_hand_entered.json"   # frozen baseline, so re-runs keep reporting the same moves

prev = load_json(RAIL)
hand = load_json(HAND) if HAND.exists() else prev
routes = load_json(OSM / "rail_routes.json")["elements"]
st_els = load_json(OSM / "rail_stations.json")["elements"]
con_els = load_json(OSM / "rail_construction.json")["elements"]
aw_els = load_json(OSM / "rail_aerialway.json")["elements"] if (OSM / "rail_aerialway.json").exists() else []


def m_dist(a, b):
    """metres between (lat, lon) pairs (equirectangular, fine at city scale)"""
    k = math.cos(math.radians((a[0] + b[0]) / 2))
    return 6371000 * math.hypot(math.radians(b[0] - a[0]), math.radians(b[1] - a[1]) * k)


def ll(e):
    if "lat" in e: return e["lat"], e["lon"]
    if "center" in e: return e["center"]["lat"], e["center"]["lon"]
    return None


def snorm(s):
    """normalise a station name for matching (unlike norm(), keeps words like 'Mahallesi')"""
    s = unicodedata.normalize("NFKD", tr_lower(s).replace("ı", "i"))
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in s if not unicodedata.combining(c)))


def label(t):
    """Display name: short_name if mapped; the old name when the current one only extends it
    ("15 Temmuz Kızılay Millî İrade", old_name "Kızılay"); otherwise the name."""
    name = t["name"].strip()
    if t.get("short_name"): return t["short_name"].strip()
    old = t.get("old_name", "").strip()
    if old and snorm(old) in snorm(name) and len(old) < len(name): return old
    return name


# station elements: anything tagged as a station (stop_area relations give names for clusters)
STATIONS = []
for e in st_els:
    t = e.get("tags", {}); p = ll(e)
    if p is None or e["type"] == "relation" and t.get("public_transport") == "stop_area" and "center" not in e:
        continue
    if not t.get("name") or t.get("public_transport") == "stop_area": continue
    STATIONS.append({"id": f"{e['type'][0]}{e['id']}", "name": label(t), "lat": p[0], "lon": p[1], "tags": t})
# a station node named "Ankara" inside the stop area "Ankara Garı": use the stop area's fuller name
AREAS = [(e["tags"]["name"].strip(), ll(e)) for e in st_els
         if e.get("tags", {}).get("public_transport") == "stop_area" and e.get("tags", {}).get("name") and ll(e)]
for s_ in STATIONS:
    if s_["name"] != s_["tags"]["name"].strip(): continue
    for an, ap in AREAS:
        if an.startswith(s_["name"] + " ") and "(" not in an and m_dist(ap, (s_["lat"], s_["lon"])) < 150:
            s_["name"] = an; break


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
    "M5": lambda r: "natoyolu" in rtext(r),
}
STATION_KIND = {   # which station elements a line's stops may snap to
    "B": lambda t: t.get("railway") in ("station", "halt") and (t.get("train") == "yes" or t.get("station") not in ("subway", "light_rail")),
    # cable-car stations here are plain public_transport=station (no railway=*) or aerialway=station
    "T": lambda t: t.get("aerialway") == "station" or (t.get("public_transport") == "station" and "railway" not in t
                                                        and "station" not in t and "subway" not in t),
}
# metro / light-rail stops snap only to rail-tagged stations (not bus terminals sharing a name)
DEFAULT_KIND = lambda t: t.get("station") in ("subway", "light_rail") or t.get("subway") == "yes" or t.get("light_rail") == "yes"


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
    u = unary_union(lines)
    merged = linemerge(u) if isinstance(u, MultiLineString) else u   # a single line needs no merging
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
    rels = [r for r in routes if r["type"] == "relation" and rtags(r).get("type") == "route"
            and rtags(r).get("route") in ("subway", "light_rail", "train", "aerialway") and MATCH[lid](r)]
    rels_open = [r for r in rels if not any(k in rtags(r) for k in ("disused", "construction", "proposed"))
                 and rtags(r).get("state") not in ("construction", "proposed")]
    status = L["status"]
    if lid == "M5":
        geom = track(rels) if rels else []
        if not geom:   # no route relation yet: use the track tagged railway=construction / construction=subway
            ways = [e for e in con_els if "natoyolu" in e.get("tags", {}).get("name", "").lower()
                    and e.get("tags", {}).get("railway") == "construction"]
            fake = [{"members": [{"type": "way", "ref": w["id"], "role": "", "geometry": w["geometry"]} for w in ways]}]
            geom = track(fake)
        # the construction track starts ~190 m short of the Dikimevi station point, hence the wider net
        sts = max((stops(r, lid) for r in rels), key=len, default=[]) or (stations_along(geom, lid, max_off=250) if geom else [])
        status = "construction"
    elif lid == "T" and not rels_open:
        # Yenimahalle–Şentepe has no route relation: start from the cable-car ways that end near
        # Şentepe, follow the chain of connected cables, then put stations in order along it
        sen = [s for s in STATIONS if s["name"].startswith("Şentepe")]
        def ends(w): return [(w["geometry"][k]["lat"], w["geometry"][k]["lon"]) for k in (0, -1)]
        chain = [w for w in aw_els if any(m_dist(e, (s["lat"], s["lon"])) < 300 for s in sen for e in ends(w))]
        grew = True
        while grew:
            grew = False
            for w in aw_els:
                if w in chain: continue
                if any(m_dist(a, b) < 120 for c in chain for a in ends(w) for b in ends(c)):
                    chain.append(w); grew = True
        geom = track([{"members": [{"type": "way", "ref": w["id"], "role": "", "geometry": w["geometry"]} for w in chain]}])
        if not geom:
            sys.exit("T: no cable-car ways near Şentepe in data/osm/rail_aerialway.json (run fetch_osm.py --only aerialway)")
        sts = stations_along(geom, lid, max_off=120)
        # OSM lifecycle tags decide whether it runs: aerialway=* open, disused:aerialway=* not
        if not any(w.get("tags", {}).get("aerialway") for w in chain):
            status = "disused"
        if sts and sts[0]["name"].startswith("Şentepe"): sts = sts[::-1]   # run Yenimahalle → Şentepe
        rels = []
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
    new_lines.append({**{k: v for k, v in L.items() if k not in ("stations", "geometry", "status", "osm")},
                      "status": status,
                      "stations": [[s["name"], round(s["lat"], 6), round(s["lon"], 6)] for s in sts],
                      "geometry": geom,
                      "osm": {"relations": [r["id"] for r in rels], "stations": [s["id"] for s in sts]}})

# ---------------------------------------------------------------- sanity: stations sit on their own track
far = []
for L in new_lines:
    tr = [LineString([(b, a) for a, b in pl]) for pl in L["geometry"]]
    for nm, la, lo in L["stations"]:
        d = min(g.distance(Point(lo, la)) for g in tr) * 111000 * 0.85
        if d > 200: far.append(f"{L['id']} {nm} {d:.0f} m")
if far:
    sys.exit(f"stations more than 200 m from their own line's track: {far}")

# ---------------------------------------------------------------- interchanges: one name per cluster
allst = [(L["id"], i, s) for L in new_lines for i, s in enumerate(L["stations"])]
clusters = []
for lid, i, s in allst:
    for c in clusters:
        # same interchange: close together and the same name (or one name inside the other: Gar / Ankara Gar)
        if lid not in {x[0] for x in c} and any(
                m_dist((s[1], s[2]), (t[1], t[2])) < 400 and (snorm(s[0]) in snorm(t[0]) or snorm(t[0]) in snorm(s[0]))
                for lid2, _, t in c):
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
old = {L["id"]: L["stations"] for L in hand["lines"]}
BYID = {s["id"]: s for s in STATIONS}
for L in new_lines:
    for (name, la, lo), sid in zip(L["stations"], L["osm"]["stations"]):
        cands = old.get(L["id"], [])
        t = BYID[sid]["tags"] if sid in BYID else {}
        names = {snorm(x) for x in (name, t.get("name", ""), t.get("alt_name", ""), t.get("short_name", ""), t.get("old_name", "")) if x}
        # match by name only (exact after normalising, incl. alt/old names, or one name inside the
        # other: "Devlet Mahallesi" / "Devlet Mahallesi/1910 Ankaragücü"); never by nearest neighbour
        same = [o for o in cands if snorm(o[0]) in names] or \
               [o for o in cands if any(snorm(o[0]) in n or n in snorm(o[0]) for n in names)]
        o = same[0] if same else None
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

matched_old = {(m["line"], m["old_name"]) for m in moves if m["old_name"]}
dropped = [{"line": lid, "station": o[0]} for lid, ol in old.items() for o in ol if (lid, o[0]) not in matched_old]
dump_json({"note": "distance from the hand-entered position in data/rail_hand_entered.json",
           "moves": moves, "not_in_osm": dropped},
          OSM / "station_moves.json", indent=1)

_meta = load_json(OSM / "meta.json")
rail_base = _meta.get("osm_base_by_section", {}).get("routes") or _meta.get("osm_base")
out = {"_note": "Stations and track from OpenStreetMap (© OpenStreetMap contributors, ODbL), snapshot in data/osm/ "
                f"(OSM base {rail_base}). Built by pipeline/osm_rail.py; "
                "colour, speed and headway are service assumptions kept from the hand-entered version.",
       "lines": new_lines, "transfers": transfers}
json.dump(out, open(RAIL, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for lid, r in report["lines"].items():
    print(lid, r)
print("transfers:", transfers)
big = [m for m in moves if m["moved_m"] is not None and m["moved_m"] > 300]
print("new in OSM (no hand-entered counterpart):", [f"{m['line']} {m['station']}" for m in moves if m["old_name"] is None])
print("hand-entered stations with no OSM counterpart:", [f"{d['line']} {d['station']}" for d in dropped])
print(f"stations moved > 300 m from the hand-entered position: {len(big)}")
for m in sorted(big, key=lambda m: -m["moved_m"]):
    print(f"  {m['line']:3} {m['station']:28} {m['moved_m']:5} m  (was '{m['old_name']}')")
