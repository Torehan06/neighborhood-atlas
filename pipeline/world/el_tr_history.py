"""Turkey pre-2009 district-level historical election archives (1991-2007).

Fetches verified YSK / TUIK district ('ilceler') JSONs from
hamikumbasar/turkiye-secim-haritasi (CC BY-SA 4.0) and writes
site/<slug>/district_elections.json for ankara, istanbul, izmir, bursa, and adana.
"""
import json
import sys
from pathlib import Path

from wcommon import ROOT, get

sys.path.insert(0, str(ROOT / "pipeline"))

REPO = "https://raw.githubusercontent.com/hamikumbasar/turkiye-secim-haritasi/main"
SOURCE_PAGE = "https://github.com/hamikumbasar/turkiye-secim-haritasi"
RAW = ROOT / "data" / "raw" / "world" / "tr_history"

ELECTIONS = [
    ("1991", "1991 general (district total)", 1991, f"data/normalized/elections/genel/1991.json"),
    ("1994yerel", "1994 local (district mayor)", 1994, f"data/normalized/elections/yerel/1994yerel.json"),
    ("1995", "1995 general (district total)", 1995, f"data/normalized/elections/genel/1995.json"),
    ("1999", "1999 general (district total)", 1999, f"data/normalized/elections/genel/1999.json"),
    ("1999yerel", "1999 local (district mayor)", 1999, f"data/normalized/elections/yerel/1999yerel.json"),
    ("2002", "2002 general (district total)", 2002, f"data/normalized/elections/genel/2002.json"),
    ("2004yerel", "2004 local (district mayor)", 2004, f"data/normalized/elections/yerel/2004yerel.json"),
    ("2007", "2007 general (district total)", 2007, f"data/normalized/elections/genel/2007.json"),
    ("2007referandum", "2007 constitutional referendum (district total)", 2007, f"data/normalized/elections/referandum/2007referandum.json"),
]


# Districts created in the 2008 splits have no returns under their own name before then.
# Each maps to the pre-2008 districts that held its area (English Wikipedia district articles,
# "In 2008 the district X was created from part(s) of ..."). Only parents that exist as present
# districts in the atlas can be shown. Başakşehir is left out: no source found for its parents.
PREDECESSORS = {
    "adana": {"Çukurova": ["Seyhan"], "Sarıçam": ["Yüreğir"]},
    "izmir": {"Bayraklı": ["Karşıyaka"], "Karabağlar": ["Konak"]},
    "istanbul": {
        "Arnavutköy": ["Çatalca", "Gaziosmanpaşa"],
        "Ataşehir": ["Kadıköy", "Üsküdar", "Ümraniye", "Kartal"],
        "Sultangazi": ["Gaziosmanpaşa", "Eyüpsultan", "Esenler"],
        "Esenyurt": ["Büyükçekmece"],
        "Beylikdüzü": ["Büyükçekmece"],
        "Sancaktepe": ["Kartal", "Ümraniye"],
        "Çekmeköy": ["Ümraniye"],
    },
}


def load_city_districts(slug):
    """Return {norm_name: exact_group_name} from the committed site atlas."""
    from common import norm

    base = ROOT / "site" if slug == "ankara" else ROOT / "site" / slug
    feats = json.loads((base / "atlas.json").read_text(encoding="utf-8"))["mahalle" if slug == "ankara" else "units"]["features"]
    groups = sorted({f["properties"].get("district") or f["properties"].get("group") for f in feats})
    return {norm(g): g for g in groups}, base


def build_all():
    from common import norm

    RAW.mkdir(parents=True, exist_ok=True)
    cities = json.loads((ROOT / "pipeline/world/cities.json").read_text(encoding="utf-8"))
    plates = {
        "ankara": 6,
        "istanbul": int(cities["istanbul"]["tr_plate"]),
        "izmir": int(cities["izmir"]["tr_plate"]),
        "bursa": int(cities["bursa"]["tr_plate"]),
        "adana": int(cities["adana"]["tr_plate"]),
    }

    parsed_events = {}
    for eid, label, year, rel in ELECTIONS:
        path = get(f"{REPO}/{rel}", RAW / f"{eid}.json")
        raw = json.loads(path.read_text(encoding="utf-8"))
        by_plate = {}
        for rec in raw.get("ilceler", []):
            pl = rec.get("plaka")
            valid = rec.get("gecerliOy") or 0
            if not pl or valid <= 0:
                continue
            votes = {}
            for party, info in (rec.get("oy") or {}).items():
                cnt = info.get("oy") if isinstance(info, dict) else info
                if cnt and cnt > 0:
                    votes[party] = cnt
            if not votes:
                continue
            rem = valid - sum(votes.values())
            if rem > 0:
                votes["Unrecorded / other"] = rem
            shares = {
                p: round(100 * c / valid, 1)
                for p, c in sorted(votes.items(), key=lambda t: (-t[1], t[0]))
                if round(100 * c / valid, 1) > 0
            }
            turn = rec.get("katilim")
            turn_val = round(float(turn), 1) if turn is not None and 0 <= float(turn) <= 100 else None
            sec = rec.get("secmen")
            reg_val = int(sec) if sec is not None and sec >= 0 else None
            counts = {"votes": votes, "valid": valid, "cast": rec.get("oyKullanan"), "boxes": rec.get("sandik")}
            by_plate.setdefault(int(pl), {})[norm(rec["ad"])] = ([turn_val, reg_val, shares], counts)
        parsed_events[eid] = by_plate

    for slug, plate in plates.items():
        dmap, _ = load_city_districts(slug)
        districts = {name: {} for name in dmap.values()}
        counts = {name: {} for name in dmap.values()}
        present_eids = []
        for eid, label, year, rel in ELECTIONS:
            pdata = parsed_events[eid].get(plate, {})
            matched_any = False
            for dnorm, dname in dmap.items():
                if dnorm in pdata:
                    districts[dname][eid], counts[dname][eid] = pdata[dnorm]
                    matched_any = True
            if matched_any:
                present_eids.append(
                    {"id": eid, "label": label, "year": year, "url": f"{SOURCE_PAGE}/blob/main/{rel}"}
                )
        out = {
            "scope": "District-level historical returns (1991–2007)",
            "note": "Official YSK/TÜİK returns aggregated by present district (ilçe). Neighbourhood-level digital ballot records begin in 2009; districts created in later administrative splits (e.g. 2008) appear from their first contest onward.",
            "source_name": "Türkiye Seçim Haritası (YSK / TÜİK, CC BY-SA 4.0)",
            "source_url": SOURCE_PAGE,
            "elections": present_eids,
            "districts": districts,
            "counts": counts,
        }
        pred = {d: [x for x in parents if x in districts] for d, parents in PREDECESSORS.get(slug, {}).items()
                if d in districts and not districts[d]}
        pred = {d: x for d, x in pred.items() if x}
        if pred:
            out["predecessors"] = pred
        (ROOT / "site" / slug / "district_elections.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
        matched_counts = [sum(1 for d in districts.values() if e["id"] in d) for e in present_eids]
        print(f"  {slug}: {len(present_eids)} elections written -> district matches per contest {matched_counts}")


if __name__ == "__main__":
    build_all()
