"""Berlin residents by age band per LOR planning area -> data/age/berlin_plr_age.csv (the small derived input the Berlin adapter reads).

  python3 berlin_age.py [xlsx path]

Source: Amt für Statistik Berlin-Brandenburg, Statistischer Bericht A I 16 (Einwohnerregisterstatistik, LOR-Planungsräume), table 2
"Einwohnerinnen und Einwohner nach LOR-Planungsräumen und Altersgruppen", Einwohnerregister Berlin, main residence. The report's download
links change with every release (https://www.statistik-berlin-brandenburg.de/a-i-16-hj lists the current XLSX); the machine-readable
open-data CSV (EWR_*_Matrix.csv) is no longer served. Licence: Creative Commons Namensnennung 3.0 Deutschland (CC BY 3.0 DE), as stated in the report imprint.
The raw XLSX is cached under data/raw (not committed).
"""
import csv, sys
from pathlib import Path
from wcommon import ROOT, get, raw_dir
from xlsx import read_xlsx

URL = "https://download.statistik-berlin-brandenburg.de/1df9da7ea6dbfa3a/f6ac408f14cd/SB_A01-16-00_2025h02_BE.xlsx"   # A I 16 - hj 2/25, 31.12.2025
BANDS = ["u6", "a6_14", "a15_17", "a18_26", "a27_44", "a45_54", "a55_64", "a65p"]
OUT = ROOT / "data" / "age" / "berlin_plr_age.csv"


def main(path=None):
    p = Path(path) if path else get(URL, raw_dir("berlin") / "SB_A01-16-00_2025h02_BE.xlsx")
    rows = []
    for r in read_xlsx(p, 6):
        if len(r) < 14 or not (r[0] and r[0].isdigit() and len(r[0]) == 2 and len(r[3] or "") == 2): continue
        v = [int(float(x)) for x in r[4:13]]
        assert abs(sum(v[1:]) - v[0]) <= 3, (r[:4], v)       # the bands add up to the total
        rows.append(["".join(r[:4])] + v[:9])
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        f.write("# Amt für Statistik Berlin-Brandenburg, Statistischer Bericht A I 16 - hj 2/25, table 2: residents of Berlin (Einwohnerregister, main residence) at 31.12.2025\n"
                "# by LOR-Planungsraum (LOR 2021 ids) and age band. Bands are from ... to under ... years. Licence: CC BY 3.0 DE (Amt für Statistik Berlin-Brandenburg).\n")
        w = csv.writer(f, lineterminator="\n"); w.writerow(["plr_id", "total"] + BANDS); w.writerows(rows)
    print(f"{len(rows)} planning areas, {sum(r[1] for r in rows):,} residents -> {OUT}")


if __name__ == "__main__":
    main(*sys.argv[1:])
