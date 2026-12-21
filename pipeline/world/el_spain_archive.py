"""Spain (Madrid, Barcelona): citywide election results, 1991-2026, from the city councils' open data.

Sums the official per-section returns that section_archive.py already reads (same catalogue, same cached downloads):
  Madrid     datos.madrid.es, Subdirección General de Estadística (results by mesa, summed to sections)
  Barcelona  opendata-ajuntament.barcelona.cat (results by census section)
Every section in each file is added, matched to the atlas units or not, so the totals are the city totals.
Votes are for lists; blank and null votes are left out, as in the other cities' city_elections.json.
Writes data/snapshots/<slug>/city_elections.json.gz, which the build stages as <slug>/city_elections.json.
"""
import gzip
import json
import re
from collections import Counter
from datetime import date

from section_archive import CATALOG, RAW, barcelona, madrid
from wcommon import ROOT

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
    out.sort(key=lambda r: (r["year"], r.pop("_k")))
    path = SNAP / slug / "city_elections.json.gz"
    with gzip.open(path, "wt", encoding="utf-8", compresslevel=9) as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{slug}: {len(out)} elections ({out[0]['year']}-{out[-1]['year']})")


if __name__ == "__main__":
    RAW.mkdir(exist_ok=True, parents=True)
    for slug, sources in json.loads(CATALOG.read_text()).items():
        build(slug, sources)
