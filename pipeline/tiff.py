"""Minimal single-band GeoTIFF reader (numpy + zlib only), enough for Copernicus DEM and Landsat Collection 2 COGs.

Supports: tiled or stripped layout, no compression or Deflate (and LZW in window_from_bytes), predictor 1/2/3, uint8/16, int16, float32/64,
north-up georeferencing from ModelPixelScale + ModelTiepoint. Reads the full-resolution image only.
"""
import struct, zlib
import numpy as np

TYPES = {1: "B", 2: "s", 3: "H", 4: "I", 5: "II", 6: "b", 7: "B", 8: "h", 9: "i", 11: "f", 12: "d", 16: "Q"}
SIZES = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 11: 4, 12: 8, 16: 8}

def _ifd(buf, e, off, big):
    if big:
        (n,) = struct.unpack_from(e + "Q", buf, off); off += 8; ent, cnt_fmt, voff = 20, "Q", 12
    else:
        (n,) = struct.unpack_from(e + "H", buf, off); off += 2; ent, cnt_fmt, voff = 12, "I", 8
    tags = {}
    for k in range(n):
        p = off + k * ent
        tag, typ = struct.unpack_from(e + "HH", buf, p)
        (cnt,) = struct.unpack_from(e + cnt_fmt, buf, p + 4)
        size = SIZES.get(typ, 1) * cnt
        if size <= (8 if big else 4):
            data_off = p + voff
        else:
            (data_off,) = struct.unpack_from(e + ("Q" if big else "I"), buf, p + voff)
        if typ == 2:
            val = buf[data_off:data_off + cnt].rstrip(b"\0").decode("latin-1")
        elif typ in (5, 10):
            raw = struct.unpack_from(e + "I" * (2 * cnt), buf, data_off); val = [raw[i] / raw[i + 1] for i in range(0, 2 * cnt, 2)]
        else:
            val = list(struct.unpack_from(e + TYPES[typ] * cnt, buf, data_off))
        tags[tag] = val
    return tags

def read(path):
    """Returns (array, (x0, dx, y0, dy), nodata) where pixel (r, c) has its top-left corner at x0 + c*dx, y0 + r*dy."""
    buf = open(path, "rb").read()
    e = "<" if buf[:2] == b"II" else ">"
    (magic,) = struct.unpack_from(e + "H", buf, 2)
    big = magic == 43
    off = struct.unpack_from(e + "Q", buf, 8)[0] if big else struct.unpack_from(e + "I", buf, 4)[0]
    t = _ifd(buf, e, off, big)
    W, H = t[256][0], t[257][0]
    bits, comp = t.get(258, [8])[0], t.get(259, [1])[0]
    pred, fmt = t.get(317, [1])[0], t.get(339, [1])[0]
    if t.get(277, [1])[0] != 1: raise ValueError("only single-band images")
    if comp not in (1, 8, 32946): raise ValueError(f"compression {comp} not supported")
    kind = {1: "u", 2: "i", 3: "f"}[fmt]
    dt = np.dtype(f"{e}{kind}{bits // 8}")
    if 322 in t:
        tw, th, offs, cnts = t[322][0], t[323][0], t[324], t[325]
    else:
        tw, th, offs, cnts = W, t.get(278, [H])[0], t[273], t[279]
    out = np.zeros((H, W), dt.newbyteorder("="))
    per_row = (W + tw - 1) // tw
    for k, (o, n) in enumerate(zip(offs, cnts)):
        if n == 0: continue
        raw = buf[o:o + n]
        if comp in (8, 32946): raw = zlib.decompress(raw)
        r0, c0 = (k // per_row) * th, (k % per_row) * tw
        rows = min(th, H - r0) if 322 not in t else th
        if pred == 3:
            b = np.frombuffer(raw, np.uint8)[: rows * tw * dt.itemsize].reshape(rows, tw * dt.itemsize)
            b = np.cumsum(b, axis=1, dtype=np.uint8)
            b = b.reshape(rows, dt.itemsize, tw).transpose(0, 2, 1)       # bytes are stored most significant first
            a = np.ascontiguousarray(b).view(np.dtype(f">{kind}{dt.itemsize}")).reshape(rows, tw)
        else:
            a = np.frombuffer(raw, dt)[: rows * tw].reshape(rows, tw)
            if pred == 2: a = np.cumsum(a, axis=1, dtype=a.dtype)
        rr, cc = min(rows, H - r0), min(tw, W - c0)
        out[r0:r0 + rr, c0:c0 + cc] = a[:rr, :cc]
    sx, sy = t[33550][0], t[33550][1]
    tp = t[33922]
    x0, y0 = tp[3] - tp[0] * sx, tp[4] + tp[1] * sy
    nodata = float(t[42113]) if 42113 in t else None
    return out, (x0, sx, y0, -sy), nodata, t.get(34737, "")


def read_window(url, xmin, ymin, xmax, ymax, session=None, head=1 << 20):
    """Read only the tiles of a remote tiled GeoTIFF (COG) that cover [xmin, xmax] x [ymin, ymax] in the file's own
    coordinates, with HTTP range requests. Returns (array, (x0, dx, y0, dy), nodata) for the window."""
    import requests
    s = session or requests.Session()
    def rng(a, b):
        r = s.get(url, headers={"Range": f"bytes={a}-{b - 1}"}, timeout=120); r.raise_for_status(); return r.content
    buf = rng(0, head)
    e = "<" if buf[:2] == b"II" else ">"
    big = struct.unpack_from(e + "H", buf, 2)[0] == 43
    off = struct.unpack_from(e + "Q", buf, 8)[0] if big else struct.unpack_from(e + "I", buf, 4)[0]
    t = _ifd(buf, e, off, big)
    W, H = t[256][0], t[257][0]
    bits, comp, pred, fmt = t.get(258, [8])[0], t.get(259, [1])[0], t.get(317, [1])[0], t.get(339, [1])[0]
    kind = {1: "u", 2: "i", 3: "f"}[fmt]; dt = np.dtype(f"{e}{kind}{bits // 8}")
    tw, th, offs, cnts = t[322][0], t[323][0], t[324], t[325]
    sx, sy = t[33550][0], t[33550][1]; tp = t[33922]
    X0, Y0 = tp[3] - tp[0] * sx, tp[4] + tp[1] * sy
    c0 = max(0, int((xmin - X0) / sx)); c1 = min(W, int((xmax - X0) / sx) + 1)
    r0 = max(0, int((Y0 - ymax) / sy)); r1 = min(H, int((Y0 - ymin) / sy) + 1)
    if c1 <= c0 or r1 <= r0: return None
    per_row = (W + tw - 1) // tw
    tc0, tc1, tr0, tr1 = c0 // tw, (c1 - 1) // tw, r0 // th, (r1 - 1) // th
    out = np.zeros(((tr1 - tr0 + 1) * th, (tc1 - tc0 + 1) * tw), dt.newbyteorder("="))
    for tr in range(tr0, tr1 + 1):
        ks = [tr * per_row + tc for tc in range(tc0, tc1 + 1)]
        a0 = min(offs[k] for k in ks if cnts[k]) if any(cnts[k] for k in ks) else None
        if a0 is None: continue
        a1 = max(offs[k] + cnts[k] for k in ks if cnts[k])
        blob = rng(a0, a1)                                   # tiles of one row sit next to each other in a COG
        for j, k in enumerate(ks):
            if not cnts[k]: continue
            raw = blob[offs[k] - a0: offs[k] - a0 + cnts[k]]
            if comp in (8, 32946): raw = zlib.decompress(raw)
            a = np.frombuffer(raw, dt)[: th * tw].reshape(th, tw)
            if pred == 2: a = np.cumsum(a, axis=1, dtype=a.dtype)
            out[(tr - tr0) * th:(tr - tr0 + 1) * th, j * tw:(j + 1) * tw] = a
    nodata = float(t[42113]) if 42113 in t else None
    return out, (X0 + tc0 * tw * sx, sx, Y0 - tr0 * th * sy, -sy), nodata


def lzw_decode(data):
    """TIFF LZW (MSB-first codes, 'early change')."""
    out = bytearray(); dic = [bytes([i]) for i in range(256)] + [b"", b""]
    width, pos, nbits, prev = 9, 0, len(data) * 8, None
    data = bytes(data) + b"\0\0\0\0"
    while pos + width <= nbits:
        b = pos >> 3
        code = (int.from_bytes(data[b:b + 4], "big") >> (32 - (pos & 7) - width)) & ((1 << width) - 1); pos += width
        if code == 256: dic = dic[:258]; width = 9; prev = None; continue
        if code == 257: break
        if prev is None: entry = dic[code]
        elif code < len(dic): entry = dic[code]; dic.append(prev + entry[:1])
        else: entry = prev + prev[:1]; dic.append(entry)
        out += entry; prev = entry
        if len(dic) >= (1 << width) - 1 and width < 12: width += 1
    return bytes(out)


def window_from_bytes(buf, xmin, ymin, xmax, ymax):
    """Like read_window, for a tiled GeoTIFF already in memory; also handles LZW. Returns (array, (x0, dx, y0, dy), nodata)."""
    e = "<" if buf[:2] == b"II" else ">"
    big = struct.unpack_from(e + "H", buf, 2)[0] == 43
    off = struct.unpack_from(e + "Q", buf, 8)[0] if big else struct.unpack_from(e + "I", buf, 4)[0]
    t = _ifd(buf, e, off, big)
    W, H = t[256][0], t[257][0]
    bits, comp, pred, fmt = t.get(258, [8])[0], t.get(259, [1])[0], t.get(317, [1])[0], t.get(339, [1])[0]
    kind = {1: "u", 2: "i", 3: "f"}[fmt]; dt = np.dtype(f"{e}{kind}{bits // 8}")
    tw, th, offs, cnts = t[322][0], t[323][0], t[324], t[325]
    sx, sy = t[33550][0], t[33550][1]; tp = t[33922]
    X0, Y0 = tp[3] - tp[0] * sx, tp[4] + tp[1] * sy
    c0 = max(0, int((xmin - X0) / sx)); c1 = min(W, int((xmax - X0) / sx) + 1)
    r0 = max(0, int((Y0 - ymax) / sy)); r1 = min(H, int((Y0 - ymin) / sy) + 1)
    if c1 <= c0 or r1 <= r0: return None
    per_row = (W + tw - 1) // tw
    tc0, tc1, tr0, tr1 = c0 // tw, (c1 - 1) // tw, r0 // th, (r1 - 1) // th
    out = np.zeros(((tr1 - tr0 + 1) * th, (tc1 - tc0 + 1) * tw), dt.newbyteorder("="))
    for tr in range(tr0, tr1 + 1):
        for j, tc in enumerate(range(tc0, tc1 + 1)):
            k = tr * per_row + tc
            if not cnts[k]: continue
            raw = buf[offs[k]: offs[k] + cnts[k]]
            if comp in (8, 32946): raw = zlib.decompress(raw)
            elif comp == 5: raw = lzw_decode(raw)
            elif comp != 1: raise ValueError(f"compression {comp} not supported")
            a = np.frombuffer(raw, dt)[: th * tw].reshape(th, tw)
            if pred == 2: a = np.cumsum(a, axis=1, dtype=a.dtype)
            out[(tr - tr0) * th:(tr - tr0 + 1) * th, j * tw:(j + 1) * tw] = a
    nodata = float(t[42113]) if 42113 in t else None
    return out, (X0 + tc0 * tw * sx, sx, Y0 - tr0 * th * sy, -sy), nodata
