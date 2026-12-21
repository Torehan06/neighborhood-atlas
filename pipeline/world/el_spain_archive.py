"""Spain (Madrid, Barcelona): citywide election results, 1979-2026, from the city councils' open data.

Sums the official per-section returns that section_archive.py already reads (same catalogue, same cached downloads):
  Madrid     datos.madrid.es, Subdirección General de Estadística (results by mesa, summed to sections)
  Barcelona  opendata-ajuntament.barcelona.cat (results by census section)
All sections count, including those outside the spatial join. Madrid 2007 uses the workbook's city total.
Votes are for lists; blank and null votes are left out, as in the other cities' city_elections.json.
Writes data/snapshots/<slug>/city_elections.json.gz, which the build stages as <slug>/city_elections.json.
"""
import json
from collections import Counter, defaultdict
from datetime import date

from section_archive import CATALOG, RAW, barcelona, madrid
from wcommon import ROOT, get, write_gz
from xls import read_xls

MUNICIPAL = ROOT / "data" / "raw" / "world" / "es_votes"
MAD_FILE = "https://datos.madrid.es/dataset/210285-0-elecciones-ayuntamiento-madrid/resource/{r}/download/{r}.{ext}"
MADRID_2007 = (2007, "210285-4-elecciones-ayuntamiento-madrid-xls", "xls")
BCN_PAGE = "https://opendata-ajuntament.barcelona.cat/data/en/dataset/est-eleccions-locals-seccio-censal"
BCN_API = "https://opendata-ajuntament.barcelona.cat/data/api/3/action/datastore_search?resource_id={rid}&limit=10000&offset={off}"
BARCELONA = [  # year, datastore resource id
    # 1991 is left out on purpose: the published file covers only 932 sections and 720,000 of the ~1.3 million electors.
    (1979, "fc396aac-8fb3-4be1-9f1a-4d3f6907f9f0"), (1983, "a8c1a639-b398-43dd-8c9c-361643117145"),
    (1987, "8c5f3eac-490c-4e6b-94e6-3a38abdc4d66"),
    (1995, "76f3496c-1a77-4c4f-8d69-cfb3fcb15800"), (1999, "c7b68afb-da89-4e76-b7bc-10d30112b965"),
    (2003, "85352c07-d9f8-4b9d-804c-9ffbaec68af4"), (2007, "cced2610-211f-4776-a052-2a2d8f0b7669"),
    (2011, "91a5ec11-5836-40b5-8b25-75f3e313e1d8"), (2015, "e8c2d9d8-9c35-4d30-86de-1ae148daad4b"),
    (2019, "fbd5912b-21c6-4fa4-a2b2-35d30ca1c864"), (2023, "6dded8d1-1768-4576-88fb-252d77ca756a"),
]


def num(v):
    return float(v) if v not in (None, "") else None


def madrid_total(year, resource, ext):
    path = get(MAD_FILE.format(r=resource, ext=ext), MUNICIPAL / f"{resource}.{ext}")
    rows = next(iter(read_xls(path).values()))
    at = next(i for i, r in enumerate(rows) if r and r[0] == "Ciudad de Madrid")
    tot = rows[at]
    head = next(r for r in reversed(rows[:at]) if sum(isinstance(x, str) and x.strip() != "" for x in r) >= 8)   # the row of list names
    names = [" ".join(str(x).split()) for x in head[[str(x).strip().lower() for x in head].index("total") + 1:] if x not in (None, "")]
    nums = [num(x) for x in tot[1:] if x not in (None, "")]
    census, abstention, cast, null, valid, blank, cand = nums[:7]
    parties = nums[7:]
    assert len(parties) == len(names), (year, len(parties), len(names))
    assert sum(parties) == cand == valid - blank and cast - null == valid and census - abstention == cast, year
    votes = {n: int(v) for n, v in sorted(zip(names, parties), key=lambda t: (-t[1], t[0])) if v > 0}
    return {"year": year, "label": f"{year} Ayuntamiento de Madrid municipal election", "url": MAD_FILE.format(r=resource, ext=ext), "votes": votes,
            "listed": int(cand)}


def fix(name):
    """The 1979 file has its field names mis-encoded (UTF-8 read as Latin-1); undo that."""
    try:
        return name.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return name


def barcelona_total(year, rid):
    rows, off, total = [], 0, None
    while total is None or off < total:
        p = get(BCN_API.format(rid=rid, off=off), MUNICIPAL / f"bcn_city_{rid[:8]}_{off}.json")
        j = json.loads(p.read_text(encoding="utf-8"))["result"]
        total = j["total"]; rows += j["records"]; off += len(j["records"])
        if not j["records"]:
            break
    assert len(rows) == total, (year, len(rows), total)
    by = defaultdict(float)
    for r in rows:
        by[fix(r["Camp"])] += float(r["Nombre"] or 0)
    skip = {"Electors", "Votants", "Vots vàlids", "Vots nuls", "Vots blancs", "Nuls", "Blancs"}
    parties = {k: v for k, v in by.items() if k not in skip}
    blank = by.get("Vots blancs", by.get("Blancs", 0.0)); valid = by["Vots vàlids"]
    gap = valid - blank - sum(parties.values())     # the published valid-vote total should equal the lists plus blanks
    if gap:
        print(f"  barcelona {year}: the source's valid votes exceed lists + blanks by {gap:.0f} ({100 * gap / valid:.2f}%)")
    assert abs(gap) <= 0.01 * valid, (year, sum(parties.values()), valid, blank)
    assert by["Votants"] >= valid > 0 and by["Electors"] >= by["Votants"], year
    votes = {k: int(v) for k, v in sorted(parties.items(), key=lambda t: (-t[1], t[0])) if v > 0}
    return {"year": year, "label": f"{year} Barcelona municipal election (Consell Municipal)", "url": BCN_PAGE, "votes": votes,
            "listed": int(sum(parties.values()))}



SNAP = ROOT / "data" / "snapshots"
BCN = "https://opendata-ajuntament.barcelona.cat/data/dataset/"
MAD = "https://datos.madrid.es/dataset/210278-0-elecciones-congreso-diputados/resource/210278-9-elecciones-congreso-diputados-xlsx/download/210278-9-elecciones-congreso-diputados-xlsx.xlsx"
# elections el_spain.py reads that the section archive does not carry
EXTRA = {
    "madrid": [{"label": "2023 · Congress · July", "url": MAD}],
    "barcelona": [
        {"label": "2023-05-28 · Municipal", "url": BCN + "78d2734c-35ee-49de-86c6-4bafef2e8e05", "id": "6dded8d1-1768-4576-88fb-252d77ca756a"},
        {"label": "2024-06-09 · European Parliament", "url": BCN + "5745630c-77c0-431b-873d-4e83e021ebea", "id": "a578fcfb-ac13-4134-ad8d-47d066e8264e"},
    ],
}


def title(slug, label):
    year = int(label[:4])
    name = label.split(" · ", 1)[1]
    if slug == "barcelona":
        d = date.fromisoformat(label[:10])
        return year, f"{year} {name.replace(' (partial source)', '')} ({d.day} {d.strftime('%b')})"
    return year, f"{year} {name}"


def merge_municipal(slug, rows, supplements):
    """Keep all other contests. Madrid's published 2007 total differs from the section sum."""
    events = list(rows)
    for event in supplements:
        year = event["year"]
        assert event["votes"] and sum(event["votes"].values()) == event["listed"]
        label = f"{year} Municipal"
        if slug == "madrid":
            if year == 2007:
                i = next(i for i, row in enumerate(events) if row["label"] == label)
                events[i] = dict(event, label=label)
        elif not any(row["label"].startswith(label) for row in events):
            events.append(dict(event, label=label))
    return sorted(events, key=lambda r: r["year"])


def build(slug, sources):
    out = []
    for event in sources + EXTRA[slug]:
        label = event["label"]
        if "partial" in label:
            continue      # the 1991 Barcelona file covers only part of the city, so no city total is derived from it
        votes = Counter()
        for _, _, _, _, parties in (madrid(event["url"]) if slug == "madrid" else barcelona(event["id"])):
            votes.update(parties)
        votes = {p: v for p, v in sorted(votes.items(), key=lambda x: (-x[1], x[0])) if v > 0}
        year, text = title(slug, label)
        out.append({"year": year, "label": text, "url": event["url"], "votes": votes, "listed": sum(votes.values()), "_k": label})
    out.sort(key=lambda r: r["_k"])
    for row in out:
        del row["_k"]
    MUNICIPAL.mkdir(parents=True, exist_ok=True)
    supplements = ([madrid_total(*MADRID_2007)] if slug == "madrid" else
                   [barcelona_total(y, rid) for y, rid in BARCELONA
                    if not any(r["label"].startswith(f"{y} Municipal") for r in out)])
    out = merge_municipal(slug, out, supplements)
    path = SNAP / slug / "city_elections.json.gz"
    write_gz(path, json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    print(f"{slug}: {len(out)} elections ({out[0]['year']}-{out[-1]['year']})")


if __name__ == "__main__":
    RAW.mkdir(exist_ok=True, parents=True)
    for slug, sources in json.loads(CATALOG.read_text()).items():
        build(slug, sources)
