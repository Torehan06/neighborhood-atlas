"""Compact deterministic geometry packing and sharding helpers for split atlas builds."""
import math
import zlib


def num_buckets(n_units, target=45, max_buckets=64):
    return max(1, min(max_buckets, math.ceil(n_units / target)))


def bucket_id(unit_id, n_buckets):
    if n_buckets <= 1:
        return "00"
    b = (zlib.crc32(unit_id.encode("utf-8")) & 0xFFFFFFFF) % n_buckets
    return f"{b:02d}"


def _iter_coords(geom):
    gtype = geom["type"]
    coords = geom["coordinates"]
    if gtype == "Polygon":
        polys = [coords]
    elif gtype == "MultiPolygon":
        polys = coords
    else:
        raise ValueError(f"Unsupported geometry type: {gtype}")
    for poly in polys:
        for ring in poly:
            for pt in ring:
                yield pt[0], pt[1]


def pack_polygons(geometries, scale=100000):
    """Quantize and delta-encode a list of GeoJSON Polygon/MultiPolygon dicts."""
    if not geometries:
        return {"scale": scale, "origin": [0.0, 0.0], "g": []}
    min_x = min(x for g in geometries for x, _ in _iter_coords(g))
    min_y = min(y for g in geometries for _, y in _iter_coords(g))
    ox = round(min_x, 5)
    oy = round(min_y, 5)
    ix0 = round(ox * scale)
    iy0 = round(oy * scale)

    packed = []
    for geom in geometries:
        polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
        enc_polys = []
        for poly in polys:
            enc_rings = []
            for ring in poly:
                pts = list(ring)
                if len(pts) > 1 and round(pts[-1][0] * scale) == round(pts[0][0] * scale) and round(pts[-1][1] * scale) == round(pts[0][1] * scale):
                    pts = pts[:-1]
                flat = []
                px = ix0
                py = iy0
                for lon, lat in pts:
                    qx = round(lon * scale)
                    qy = round(lat * scale)
                    flat.append(qx - px)
                    flat.append(qy - py)
                    px, py = qx, qy
                enc_rings.append(flat)
            enc_polys.append(enc_rings)
        packed.append(enc_polys)
    return {"scale": scale, "origin": [ox, oy], "g": packed}


def pack_rail(rail_obj, scale=100000):
    """Quantize and delta-encode rail polylines ([lat, lon]) and round stops."""
    lines = rail_obj.get("lines", [])
    coords = [pt for line in lines for seg in line.get("geometry", []) for pt in seg]
    if not coords:
        return {"scale": scale, "origin": [0.0, 0.0], "lines": []}
    olat = round(min(c[0] for c in coords), 5)
    olon = round(min(c[1] for c in coords), 5)
    ilat0 = round(olat * scale)
    ilon0 = round(olon * scale)

    out_lines = []
    for line in lines:
        enc_segs = []
        for seg in line.get("geometry", []):
            flat = []
            plat = ilat0
            plon = ilon0
            for lat, lon in seg:
                qlat = round(lat * scale)
                qlon = round(lon * scale)
                flat.append(qlat - plat)
                flat.append(qlon - plon)
                plat, plon = qlat, qlon
            enc_segs.append(flat)
        stops = [[s[0], round(s[1], 5), round(s[2], 5), *s[3:]] for s in line.get("stops", [])]
        rec = {
            "id": line.get("id"),
            "name": line.get("name"),
            "mode": line.get("mode"),
            "color": line.get("color"),
            "g": enc_segs,
            "stops": stops,
        }
        if line.get("ref"):
            rec["ref"] = line["ref"]
        if line.get("status") and line["status"] != "open":
            rec["status"] = line["status"]    # planned / under construction / disused lines are drawn dashed
        out_lines.append(rec)
    return {"scale": scale, "origin": [olat, olon], "lines": out_lines}
