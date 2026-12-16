"""Shared helpers for the Ankara mahalle atlas pipeline."""
import json, re, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
BUILD = ROOT / "data" / "build"
BUILD.mkdir(parents=True, exist_ok=True)

DISTRICTS = ["Çankaya", "Altındağ", "Keçiören", "Mamak", "Yenimahalle",
             "Etimesgut", "Sincan", "Pursaklar", "Gölbaşı"]

def tr_lower(s: str) -> str:
    return s.replace("İ", "i").replace("I", "ı").lower()

def norm(s: str) -> str:
    """Normalise a mahalle name for joining across sources."""
    s = tr_lower(s)
    s = re.sub(r"\b(mahallesi|mah\.?|mh\.?)\b", "", s)
    s = s.replace(".", " ")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.replace("ı", "i")
    s = re.sub(r"[^a-z0-9]", "", s)
    return s

def title_tr(s: str) -> str:
    words = tr_lower(s).split()
    out = []
    for w in words:
        if not w:
            continue
        first = w[0]
        first = {"i": "İ", "ı": "I"}.get(first, first.upper())
        out.append(first + w[1:])
    return " ".join(out)

# Manual name aliases: ABB polygon name (normalised) -> canonical normalised key used by TÜİK / YSK
ALIASES = {
}

def load_json(p):
    return json.load(open(p, encoding="utf-8"))

def dump_json(obj, p, **kw):
    json.dump(obj, open(p, "w", encoding="utf-8"), ensure_ascii=False, **kw)


def ballot_counts(record):
    """Published Turkish counts, keyed like the share table. Never infer counts from percentages."""
    votes = {name: item["oy"] for name, item in record["oy"].items()}
    return {"votes": votes, "valid": record["gecerliOy"], "cast": record.get("oyKullanan"),
            "boxes": record.get("sandik")}


def ensure_valid_polygonal(geom, decimals=5):
    """Return a valid Polygon/MultiPolygon GeoJSON geometry dict with rounded coordinates."""
    import shapely
    from shapely.geometry import MultiPolygon, Polygon, mapping, shape

    def rnd(c):
        if not c:
            return []
        if isinstance(c[0], (float, int)):
            return [round(float(c[0]), decimals), round(float(c[1]), decimals)]
        return [rnd(x) for x in c]

    def only_polys(g):
        polys = []
        def collect(x):
            if x.is_empty:
                return
            if x.geom_type == "Polygon":
                if x.area > 0:
                    polys.append(x)
            elif hasattr(x, "geoms"):
                for sub in x.geoms:
                    collect(sub)
        collect(g)
        if not polys:
            return Polygon()
        return polys[0] if len(polys) == 1 else MultiPolygon(polys)

    gm = mapping(geom)
    out = {"type": gm["type"], "coordinates": rnd(gm["coordinates"])}
    test = shape(out)
    if test.is_valid and not test.is_empty and test.geom_type in ("Polygon", "MultiPolygon"):
        return out
    grid = 10 ** (-decimals)
    fixed = only_polys(shapely.make_valid(geom))
    snapped = only_polys(shapely.make_valid(shapely.set_precision(fixed, grid)))
    if not snapped.is_empty:
        fixed = snapped
    raw = mapping(fixed)
    out = {"type": raw["type"], "coordinates": rnd(raw["coordinates"])}
    test = shape(out)
    if not test.is_valid or test.is_empty or test.geom_type not in ("Polygon", "MultiPolygon"):
        buf = only_polys(shapely.make_valid(fixed.buffer(0)))
        if not buf.is_empty:
            raw = mapping(buf)
            out = {"type": raw["type"], "coordinates": rnd(raw["coordinates"])}
    return out
