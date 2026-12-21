"""Rail map for one city: metro, light rail, tram, monorail and suburban train lines from OpenStreetMap route relations.

  python3 w_rail.py <slug>     (after w_osm.py)  ->  data/world/<slug>/rail.json

One Overpass query per city (overpass-api.de, falling back to kumi.systems), with geometry clipped to the city's box.
Route relations are grouped into lines by their route_master (else by mode + ref/name). Long-distance, high-speed,
night and car-shuttle services are left out, and so are trains with fewer than 3 stops in the city's box
(intercity services that pass through). Track is the union of the routes' way members, merged and simplified;
stops are the routes' stop members, named from the station points w_osm.py collected (within 300 m).

rail.json: {"lines": [{"id", "name", "ref", "mode", "color", "geometry": [[[lat, lon], ...], ...], "stops": [[name, lat, lon], ...]}]}
"""
import json, re, sys, time
import numpy as np, requests, shapely
from shapely.geometry import LineString, MultiLineString
from shapely.ops import linemerge, unary_union
from wcommon import city, data_dir, raw_dir, load_units, UA

MODES = ("subway", "light_rail", "monorail", "tram", "train")
DEFAULT = {"subway": "#2b59c3", "light_rail": "#2f855a", "monorail": "#805ad5", "tram": "#c05621", "train": "#4a5568"}
SKIP_SERVICE = {"long_distance", "high_speed", "night", "car_shuttle", "tourism"}
ENDPOINTS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
STOP_ROLES = {"stop", "stop_entry_only", "stop_exit_only", "station"}


def overpass(q):
    last = None
    for attempt in range(10):
        url = ENDPOINTS[attempt % len(ENDPOINTS)]
        try:
            r = requests.post(url, data={"data": q}, headers=UA, timeout=400)
            if r.status_code == 200 and r.text.lstrip().startswith("{"): return r.json()
            last = f"{url}: HTTP {r.status_code} {r.text[:120]!r}"
        except requests.RequestException as e:
            last = f"{url}: {e}"
        time.sleep(min(600, 30 * 2 ** (attempt // 2)))     # both servers ask for exponential backoff when full
    raise RuntimeError(f"Overpass failed: {last}")


def colour(*tags):
    for t in tags:
        v = (t or {}).get("colour") or (t or {}).get("color")
        if not v: continue
        v = v.strip()
        if re.fullmatch(r"#?[0-9A-Fa-f]{6}|#?[0-9A-Fa-f]{3}", v): return v if v.startswith("#") else "#" + v
        if re.fullmatch(r"[A-Za-z]{3,20}", v): return v.lower()
    return None


def main(slug):
    c = city(slug); U = load_units(slug)
    x0, y0, x1, y1 = shapely.total_bounds([u["geometry"] for u in U])
    pad = 0.01; bb = f"{y0 - pad:.4f},{x0 - pad:.4f},{y1 + pad:.4f},{x1 + pad:.4f}"
    cache = raw_dir(slug) / "rail_overpass.json"
    if cache.exists(): data = json.loads(cache.read_text())
    else:
        q = (f'[out:json][timeout:300];rel["type"="route"]["route"~"^({"|".join(MODES)})$"]({bb})->.r;'
             f'.r out geom({bb});rel(br.r)["type"="route_master"];out body;')
        data = overpass(q); cache.write_text(json.dumps(data))
    els = data["elements"]
    routes = {e["id"]: e for e in els if e["type"] == "relation" and e.get("tags", {}).get("type") == "route"}
    masters = [e for e in els if e["type"] == "relation" and e.get("tags", {}).get("type") == "route_master"]
    named = json.load(open(raw_dir(slug) / "osm" / "named.json", encoding="utf-8"))["stations"]
    SP = np.array([(lo, la) for la, lo, *_ in named]) if named else np.zeros((0, 2))
    SN = [nm for _, _, nm, *_ in named]
    st_tree = shapely.STRtree(shapely.points(SP[:, 0], SP[:, 1])) if len(SP) else None
    kx = np.cos(np.radians((y0 + y1) / 2))

    groups, used = [], set()
    for m in masters:
        mem = [routes[x["ref"]] for x in m.get("members", []) if x["type"] == "relation" and x["ref"] in routes]
        mem = [r for r in mem if r["id"] not in used]
        if mem: groups.append((m.get("tags", {}), mem)); used.update(r["id"] for r in mem)
    loose = {}
    for rid, r in routes.items():
        if rid in used: continue
        t = r.get("tags", {})
        loose.setdefault((t.get("route"), t.get("ref") or t.get("name"), colour(t)), []).append(r)
    groups += [({}, mem) for mem in loose.values()]

    lines = []
    for mt, mem in groups:
        tags = [r.get("tags", {}) for r in mem]
        mem = [r for r, t in zip(mem, tags) if t.get("service") not in SKIP_SERVICE and t.get("route") in MODES
               and not any(t.get(k) for k in ("disused", "abandoned", "construction", "proposed"))]
        if not mem: continue
        t0 = mem[0].get("tags", {}); mode = mt.get("route_master") if mt.get("route_master") in MODES else t0.get("route")
        segs, stops = [], []
        for r in mem:
            for x in r.get("members", []):
                if x["type"] == "way" and x.get("geometry") and not x.get("role", "").startswith("platform"):
                    pts = [(p["lon"], p["lat"]) for p in x["geometry"] if p]
                    if len(pts) >= 2: segs.append(LineString(pts))
                elif x["type"] == "node" and x.get("role", "") in STOP_ROLES and "lat" in x:
                    stops.append((x["lon"], x["lat"]))
        if not segs: continue
        u = unary_union(segs)
        g = (linemerge(u) if u.geom_type == "MultiLineString" else u).simplify(0.00006)
        parts = [g] if isinstance(g, LineString) else list(getattr(g, "geoms", []))
        parts = [p for p in parts if isinstance(p, LineString) and p.length > 0.0005]
        if not parts: continue
        # stops: one per 150 m, named from the nearest collected station point
        st = []
        for lo, la in stops:
            if any(abs(lo - b) * kx * 111000 < 150 and abs(la - a) * 111000 < 150 for _, a, b in st): continue
            nm = ""
            if st_tree is not None:
                j = st_tree.nearest(shapely.Point(lo, la)); dx = (SP[j, 0] - lo) * kx * 111000; dy = (SP[j, 1] - la) * 111000
                if dx * dx + dy * dy < 300 ** 2: nm = SN[j]
            st.append((nm, round(la, 5), round(lo, 5)))
        if mode in ("train", "monorail") and len(st) < 3: continue     # through trains with a stop or two in town
        ref = mt.get("ref") or t0.get("ref") or ""
        name = mt.get("name:en") or mt.get("name") or t0.get("name:en") or t0.get("name") or ref or mode
        if len(mem) > 1 and not mt: name = re.split(r"\s*[:：]\s*|\s+[-–→]+>?\s+", name)[0] if ref else name
        lines.append({"id": f"r{mem[0]['id']}", "name": name, "ref": ref, "mode": mode,
                      "color": colour(mt, *[r.get("tags") for r in mem]) or DEFAULT[mode],
                      "geometry": [[[round(la, 5), round(lo, 5)] for lo, la in p.coords] for p in parts], "stops": st})
    order = {m: i for i, m in enumerate(("train", "subway", "monorail", "light_rail", "tram"))}
    lines.sort(key=lambda l: (order[l["mode"]], l["ref"], l["name"], l["id"]))
    from station_catalog import catalog
    source = catalog(slug)
    if source:
        supplied = {line["ref"] for line in source["lines"]}
        lines = [line for line in lines if line["ref"] not in supplied]
        for line in lines:
            line.pop("stops")
    json.dump({"lines": lines}, open(data_dir(slug) / "rail.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    by = {}
    for l in lines: by[l["mode"]] = by.get(l["mode"], 0) + 1
    print(f"{slug}: {len(lines)} lines {by}, {sum(len(l.get('stops', [])) for l in lines)} stops, "
          f"{(data_dir(slug) / 'rail.json').stat().st_size // 1024} KB")


if __name__ == "__main__":
    failed = []
    for s in sys.argv[1:]:
        try: main(s)
        except RuntimeError as e: print(f"{s}: {e}"); failed.append(s)
    if failed: sys.exit(f"rail failed for {' '.join(failed)}")
