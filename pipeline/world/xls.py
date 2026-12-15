"""Minimal .xls (BIFF8 in an OLE2 container) reader, standard library only: enough for plain tables of text and numbers.

read_xls(path) -> {sheet name: [row lists, None for empty cells]}
"""
import struct


def _ole_stream(data, want="Workbook"):
    ss = 1 << struct.unpack_from("<H", data, 30)[0]
    mss = 1 << struct.unpack_from("<H", data, 32)[0]
    nfat, dir0, _, cutoff, mini0, nmini, dif0, ndif = struct.unpack_from("<8I", data, 44)
    sec = lambda n: data[(n + 1) * ss:(n + 2) * ss]
    difat = list(struct.unpack_from("<109I", data, 76))
    while dif0 < 0xFFFFFFFA and ndif:
        b = sec(dif0); vals = struct.unpack("<%dI" % (ss // 4), b); difat += vals[:-1]; dif0 = vals[-1]; ndif -= 1
    fat = []
    for s in difat:
        if s < 0xFFFFFFFA: fat += struct.unpack("<%dI" % (ss // 4), sec(s))
    def chain(n):
        out = []
        while n < 0xFFFFFFFA: out.append(n); n = fat[n]
        return out
    d = b"".join(sec(n) for n in chain(dir0))
    ents = []
    for i in range(len(d) // 128):
        e = d[i * 128:(i + 1) * 128]; nl = struct.unpack_from("<H", e, 64)[0]
        ents.append((e[:max(nl - 2, 0)].decode("utf-16le"), struct.unpack_from("<I", e, 116)[0], struct.unpack_from("<I", e, 120)[0], e[66]))
    root = ents[0]
    for name, start, size, typ in ents:
        if name == want:
            if size >= cutoff: return b"".join(sec(n) for n in chain(start))[:size]
            minifat = b"".join(sec(n) for n in chain(mini0)); mf = struct.unpack("<%dI" % (len(minifat) // 4), minifat)
            ministream = b"".join(sec(n) for n in chain(root[1]))
            out = []; n = start
            while n < 0xFFFFFFFA: out.append(ministream[n * mss:(n + 1) * mss]); n = mf[n]
            return b"".join(out)[:size]
    raise ValueError("no Workbook stream")


def _rk(v):
    if v & 2: x = float(struct.unpack("<i", struct.pack("<I", v))[0] >> 2)
    else: x = struct.unpack("<d", struct.pack("<Q", (v & 0xFFFFFFFC) << 32))[0]
    return x / 100 if v & 1 else x


def read_xls(path):
    wb = _ole_stream(open(path, "rb").read())
    recs = []; i = 0
    while i + 4 <= len(wb):
        t, n = struct.unpack_from("<HH", wb, i); recs.append((t, wb[i + 4:i + 4 + n])); i += 4 + n
    sst = []; sheets = []; out = {}; cur = None; k = -1
    j = 0
    while j < len(recs):
        t, b = recs[j]
        if t == 0x00FC:                                    # SST: strings may continue across CONTINUE records
            parts = [b]; j2 = j + 1
            while j2 < len(recs) and recs[j2][0] == 0x003C: parts.append(recs[j2][1]); j2 += 1
            j = j2 - 1
            nuniq = struct.unpack_from("<I", parts[0], 4)[0]
            pi, pos = 0, 8
            def take(n):                                   # n raw bytes, crossing record boundaries
                nonlocal pi, pos
                out_ = b""
                while n > 0:
                    if pos >= len(parts[pi]): pi += 1; pos = 0
                    c = min(n, len(parts[pi]) - pos); out_ += parts[pi][pos:pos + c]; pos += c; n -= c
                return out_
            for _ in range(nuniq):
                cch, fl = struct.unpack("<HB", take(3)); rich = fl & 8; ext = fl & 4
                nr = struct.unpack("<H", take(2))[0] if rich else 0
                ne = struct.unpack("<I", take(4))[0] if ext else 0
                wide = fl & 1; s = ""; left = cch
                while left > 0:
                    if pos >= len(parts[pi]): pi += 1; pos = 0; wide = parts[pi][0] & 1; pos = 1
                    avail = (len(parts[pi]) - pos) // (2 if wide else 1); c = min(left, avail)
                    raw = parts[pi][pos:pos + c * (2 if wide else 1)]; pos += len(raw)
                    s += raw.decode("utf-16le" if wide else "cp1252"); left -= c
                take(4 * nr + ne); sst.append(s)
        elif t == 0x0085: sheets.append(b[8:8 + 2 * b[6]].decode("utf-16le") if b[7] & 1 else b[8:8 + b[6]].decode("cp1252"))
        elif t == 0x0809:
            if struct.unpack_from("<H", b, 2)[0] == 0x0010:   # worksheet substream
                k += 1; cur = {}; out[sheets[k]] = cur
        elif cur is not None:
            if t == 0x00FD: r, c, _, idx = struct.unpack_from("<HHHI", b); cur[(r, c)] = sst[idx]
            elif t == 0x0203: r, c, _ = struct.unpack_from("<HHH", b); cur[(r, c)] = struct.unpack_from("<d", b, 6)[0]
            elif t == 0x027E: r, c, _, v = struct.unpack_from("<HHHI", b); cur[(r, c)] = _rk(v)
            elif t == 0x00BD:
                r, c0 = struct.unpack_from("<HH", b); c1 = struct.unpack_from("<H", b, len(b) - 2)[0]
                for q, c in enumerate(range(c0, c1 + 1)): cur[(r, c)] = _rk(struct.unpack_from("<I", b, 4 + 6 * q + 2)[0])
            elif t == 0x0204:
                r, c, _, n = struct.unpack_from("<HHHH", b); cur[(r, c)] = b[8:8 + n].decode("cp1252")
            elif t == 0x0006 and b[12:14] != b"\xff\xff": r, c, _ = struct.unpack_from("<HHH", b); cur[(r, c)] = struct.unpack_from("<d", b, 6)[0]
        j += 1
    res = {}
    for name, cells in out.items():
        if not cells: res[name] = []; continue
        nr = max(r for r, _ in cells) + 1; nc = max(c for _, c in cells) + 1
        res[name] = [[cells.get((r, c)) for c in range(nc)] for r in range(nr)]
    return res
