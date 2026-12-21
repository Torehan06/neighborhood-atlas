"""Materialize Atlas rail markers from Transit Reach rows and route memberships."""
import json
from wcommon import ROOT, data_dir

KINDS = {"m": "subway", "c": "train", "t": "tram"}


def catalog(slug):
    mapping = json.loads((ROOT / "data/reach-cities.json").read_text())["map"]
    path = ROOT / "data/network" / (mapping.get(slug, slug) + ".json")
    return json.loads(path.read_text()) if path.exists() else None


def rail_map(slug, data):
    tracks = json.loads((data_dir(slug) / "rail.json").read_text())["lines"]
    rows = data["stations"]
    routes = json.loads((ROOT / "data/reach/v2" / data["city"] / "lines.json").read_text())["lines"]
    used = set()
    for track in tracks:
        ref = track["ref"]
        track["stops"] = []
        if not ref:
            continue
        ids = dict.fromkeys(i for route in routes if route["ref"] == ref for i in route["stops"])
        for i in ids:
            _, mode, name, lon, lat, _ = rows[i]
            if mode in KINDS or mode == "u":
                track["stops"].append([name, lat, lon])
                used.add(i)
    for line in data["lines"]:
        stops = []
        for s in line["stops"]:
            if s["status"] == "open":
                i = s["id"]
                _, _, name, lon, lat, _ = rows[i]
                used.add(i)
            else:
                name, lat, lon = s["name"], s["lat"], s["lon"]
            stops.append([name, lat, lon, s["status"], s.get("transfer", "")])
        tracks.append(dict(id=line["ref"], ref=line["ref"], mode=KINDS[line["mode"]],
                           name=line["name"], color="#99aa18", stops=stops,
                           geometry=line["geometry"]))
    # Some OSM stations have no route relation. Keep their markers without
    # inventing a line assignment. The map remains a rail-only overlay.
    for mode, kind in KINDS.items():
        stops = [[n, y, x] for i, m, n, x, y, inside in rows if m == mode and inside and i not in used]
        if stops:
            tracks.append(dict(id="other-"+mode, ref="", mode=kind, name="İstanbul",
                               color="#516779", stops=stops, geometry=[]))
    return {"lines": tracks}
