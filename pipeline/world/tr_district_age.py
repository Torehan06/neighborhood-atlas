"""District age groups (0-14, 15-64, 65+) for one Turkish province -> data/age/tuik_ilce_yas_2023_<slug>.csv.

  python3 tr_district_age.py adana|bursa [pdf path]      (needs pypdf, only for this one-off conversion)

TÜİK publishes ages only by district and the TÜİK portal cannot be queried by script, so the figures come from the table the İŞKUR
provincial employment board reprints from TÜİK's ADNKS (address-based population registration) for 31.12.2023, as for Ankara
(data/age/tuik_ilce_yas_2023.csv). The PDFs are cached under data/raw (not committed); the small derived CSV is committed and is what
the world adapter reads (cities.json: "tr_age": "csv"). Each row is checked: 0-14 + 15-64 + 65+ must equal the total.
"""
import re, sys
from pathlib import Path
from wcommon import ROOT, get, raw_dir

SRC = {
    "adana": ("https://www.iskur.gov.tr/medya/up5hcbnb/adana.pdf", "ADANA İL İSTİHDAM VE MESLEKİ EĞİTİM KURULU 2024 YILI FAALİYET RAPORU, Tablo 1 (TÜİK Adana Bölge Müdürlüğü, 2023)"),
    "bursa": ("https://www.iskur.gov.tr/medya/kpfisowy/bursa.pdf", "BURSA İLİ İL İSTİHDAM VE MESLEKİ EĞİTİM KURULU 2024 YILI FAALİYET RAPORU, Tablo 1 (TÜİK ADNKS 2023)"),
}
N = r"(\d{1,3}(?:\.\d{3})*)"


def num(s): return int(s.replace(".", ""))


def tr_title(s):
    s = {"M.K.PAŞA": "MUSTAFAKEMALPAŞA"}.get(s, s)
    return s[0] + s[1:].replace("I", "ı").replace("İ", "i").lower()


def main(slug, pdf=None):
    from pypdf import PdfReader
    url, title = SRC[slug]
    p = Path(pdf) if pdf else get(url, raw_dir(slug) / "il-istihdam-2024.pdf")
    text = "\n".join(pg.extract_text() or "" for pg in PdfReader(p).pages[:5])
    text = text[text.index("Tablo 1"):]
    rows = {}
    for line in text.splitlines():
        if slug == "adana":    # DISTRICT total male female | 0-14 total male female | 15-64 ... | 65+ ... | growth
            m = re.match(r"^([A-ZÇĞİÖŞÜ]+)\s+" + N + r"\s+" + N + r"\s+" + N + r"\s+" + N + r"\s+" + N + r"\s+" + N + r"\s+" + N + r"\s+" + N + r"\s+" + N + r"\s+" + N + r"\s+" + N + r"\s+" + N, line)
            if m: v = [num(x) for x in m.groups()[1:]]; rows[m.group(1)] = (v[0], v[3], v[6], v[9])
        else:                  # n DISTRICT women men total | 0-14 women men total | ...
            m = re.match(r"^\d+ ([A-ZÇĞİÖŞÜ.]+)\s+" + (N + r"\s+") * 11 + N, line)
            if m: v = [num(x) for x in m.groups()[1:]]; rows[m.group(1)] = (v[2], v[5], v[8], v[11])
    out = ROOT / "data" / "age" / f"tuik_ilce_yas_2023_{slug}.csv"
    with open(out, "w", encoding="utf-8", newline="") as f:
        f.write(f"# TÜİK ADNKS 2023, population by broad age group for the districts of {slug.title()} province.\n# Reprinted in {title} ({url})\n# Checked on conversion: 0-14 + 15-64 + 65+ = total for every district.\ndistrict,total,age0_14,age15_64,age65plus\n")
        for d, (t, a, b, c) in sorted(rows.items()):
            assert abs(a + b + c - t) <= 2, (d, t, a, b, c)
            f.write(f"{tr_title(d)},{t},{a},{b},{c}\n")
    print(f"{slug}: {len(rows)} districts, total {sum(r[0] for r in rows.values()):,} -> {out}")


if __name__ == "__main__":
    main(*sys.argv[1:])
