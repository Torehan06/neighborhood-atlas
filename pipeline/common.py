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
