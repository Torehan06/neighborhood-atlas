"""Madrid and Barcelona: citywide municipal (council) election results, from the two city councils' own open data.

  python3 el_spain_city.py   ->  data/snapshots/{madrid,barcelona}/city_elections.json.gz   (staged to dist/<slug>/city_elections.json)

Same shape as the other cities' city_elections.json: [{year, label, url, votes: {list: votes}, listed}], oldest first, where
`listed` is the sum of the votes for candidacies (blank and null votes left out).

  Madrid     datos.madrid.es, Subdirección General de Estadística, "Elecciones al Ayuntamiento de Madrid": the "Ciudad de Madrid" total row
             of each results-by-mesa file (2007-2023; the 1983-1999 files carry no total row and are left out; Barcelona 1991 is left out, its published file covers only about half the electors).
  Barcelona  opendata-ajuntament.barcelona.cat, dataset est-eleccions-locals-seccio-censal: results by census section of every
             Consell Municipal election 1979-2023, summed over the sections.
Raw files are cached under data/raw/world/es_votes. Every election is checked: votes for candidacies must add up to the published figure (Madrid exactly; Barcelona within 1%, the gap is printed).
"""
import json
import re
from collections import defaultdict

from wcommon import ROOT, get, write_gz
from xls import read_xls
from xlsx import read_xlsx

RAW = ROOT / "data" / "raw" / "world" / "es_votes"
SNAP = ROOT / "data" / "snapshots"
MAD_PAGE = "https://datos.madrid.es/dataset/210285-0-elecciones-ayuntamiento-madrid"
MAD = "https://datos.madrid.es/dataset/210285-0-elecciones-ayuntamiento-madrid/resource/{r}/download/{r}.{ext}"
MADRID = [  # year, resource, extension (published file names)
    (2007, "210285-4-elecciones-ayuntamiento-madrid-xls", "xls"),
    (2011, "210285-3-elecciones-ayuntamiento-madrid-xls", "xls"),
    (2015, "210285-0-elecciones-ayuntamiento-madrid-xls", "xls"),
    (2019, "210285-2-elecciones-ayuntamiento-madrid-xls", "xls"),
    (2023, "210285-1-elecciones-ayuntamiento-madrid-xlsx", "xlsx"),
]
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


def madrid(year, resource, ext):
    path = get(MAD.format(r=resource, ext=ext), RAW / f"{resource}.{ext}")
    rows = read_xlsx(path) if ext == "xlsx" else next(iter(read_xls(path).values()))
    at = next(i for i, r in enumerate(rows) if r and r[0] == "Ciudad de Madrid")
    tot = rows[at]
    head = next(r for r in reversed(rows[:at]) if sum(isinstance(x, str) and x.strip() != "" for x in r) >= 8)   # the row of list names
    names = [" ".join(str(x).split()) for x in head[[str(x).strip().lower() for x in head].index("total") + 1:] if x not in (None, "")]
    names = [n.replace(".", "") if re.fullmatch(r"[A-Z.+]+", n) else n for n in names]      # 2019 prints P.S.O.E., P.P.
    nums = [num(x) for x in tot[1:] if x not in (None, "")]
    census, abstention, cast, null, valid, blank, cand = nums[:7]
    parties = nums[7:]
    assert len(parties) == len(names), (year, len(parties), len(names))
    assert sum(parties) == cand == valid - blank and cast - null == valid and census - abstention == cast, year
    votes = {n: int(v) for n, v in sorted(zip(names, parties), key=lambda t: (-t[1], t[0])) if v > 0}
    return {"year": year, "label": f"{year} Ayuntamiento de Madrid municipal election", "url": MAD_PAGE, "votes": votes,
            "listed": int(cand)}


def fix(name):
    """The 1979 file has its field names mis-encoded (UTF-8 read as Latin-1); undo that."""
    try:
        return name.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return name


def barcelona(year, rid):
    rows, off, total = [], 0, None
    while total is None or off < total:
        p = get(BCN_API.format(rid=rid, off=off), RAW / f"bcn_city_{rid[:8]}_{off}.json")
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


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    for slug, events in (("madrid", [madrid(*m) for m in MADRID]), ("barcelona", [barcelona(*b) for b in BARCELONA])):
        assert all(e["votes"] and sum(e["votes"].values()) == e["listed"] for e in events)
        out = SNAP / slug; out.mkdir(parents=True, exist_ok=True)
        write_gz(out / "city_elections.json.gz", json.dumps(events, ensure_ascii=False, separators=(",", ":")))
        print(f"{slug}: {len(events)} elections {events[0]['year']}-{events[-1]['year']}, top 2023: {list(events[-1]['votes'].items())[:3]}")


if __name__ == "__main__":
    main()
