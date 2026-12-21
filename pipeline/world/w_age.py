"""Building age per neighbourhood from OpenStreetMap start_date tags, for one world city.

  python3 w_age.py <slug>     (after w_osm.py)   ->  data/world/<slug>/age-osm.json

Only buildings that carry a year are counted, so the numbers are shares OF DATED BUILDINGS, and a neighbourhood is reported only
when most of its residential buildings are dated (MIN_COVER, MIN_DATED): tagging in OpenStreetMap leans towards old and notable
buildings, so a thinly dated area would give a biased answer, and it is left out rather than guessed. Buildings are the residential-
looking ones the reach and density code uses (not industrial, religious, ...; 30 to 20,000 m2).
"""
import json, sys
import numpy as np, shapely
from wcommon import data_dir, raw_dir, load_units, NONRES

MIN_COVER, MIN_DATED = 0.5, 30


def main(slug):
    U = load_units(slug)
    b = np.load(raw_dir(slug) / "osm" / "buildings.npz", allow_pickle=False)
    res = np.array([k not in NONRES for k in b["kind"]]) & (b["area"] >= 30) & (b["area"] <= 20000)
    lon, lat, yr = b["lon"][res], b["lat"][res], b["yr"][res]
    tree = shapely.STRtree([u["geometry"] for u in U])
    pi, gi = tree.query(shapely.points(lon, lat), predicate="within")
    own = np.full(len(lon), -1); own[pi] = gi
    out, kept = {}, 0
    for i, u in enumerate(U):
        m = own == i; n = int(m.sum()); y = yr[m]; y = y[np.isfinite(y)]
        row = {"n": n, "dated": int(len(y))}
        if len(y) >= MIN_DATED and n and len(y) / n >= MIN_COVER:
            row.update({"pre1945": round(100 * float((y < 1945).mean())), "since2000": round(100 * float((y >= 2000).mean())), "median": int(np.median(y))})
            kept += 1
        out[u["id"]] = row
    tot, dated = int(sum(r["n"] for r in out.values())), int(sum(r["dated"] for r in out.values()))
    doc = {"src": "OpenStreetMap start_date tags", "min_cover": MIN_COVER, "min_dated": MIN_DATED, "buildings": tot, "dated": dated, "units_reported": kept, "u": out}
    (data_dir(slug) / "age-osm.json").write_text(json.dumps(doc, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    print(f"{slug}: {dated:,} of {tot:,} residential buildings dated ({100 * dated / max(tot, 1):.0f}%); {kept} of {len(U)} neighbourhoods reported")


if __name__ == "__main__":
    main(sys.argv[1])
