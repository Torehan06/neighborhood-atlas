#!/usr/bin/env bash
# Pulls the raw inputs into data/raw/. Needs git + python3. ~2 min, ~250 MB of sparse clones.
set -euo pipefail
cd "$(dirname "$0")/.."
RAW=data/raw; TMP=$(mktemp -d); mkdir -p "$RAW/secim"

# 1. ABB mahalle boundaries + official mahalle list (ttezer/turkiye-harita-verisi, CC BY 4.0 for the Ankara layer)
git clone -q --depth 1 --filter=blob:none --no-checkout https://github.com/ttezer/turkiye-harita-verisi "$TMP/thv"
git -C "$TMP/thv" checkout HEAD -- source/yayinlanabilir/municipal/06-ankara/mahalle dist/json/yerlesimler.json
cp "$TMP"/thv/source/yayinlanabilir/municipal/06-ankara/mahalle/raw/* "$RAW/"
cp "$TMP/thv/dist/json/yerlesimler.json" "$RAW/"
# The district id -> name table left that repository on 2026-12-31; its manifest still records the checksum of this copy.
cp pipeline/ankara-ilce-referans.json "$RAW/"

# 2. TÜİK ADNKS 2023 mahalle population (furkanipek/turkiye-veritabani)
git clone -q --depth 1 https://github.com/furkanipek/turkiye-veritabani "$TMP/tv"
cp "$TMP/tv/rawData/20240301/nufus/mahalle.csv" "$RAW/tuik_mahalle_nufus_2023.csv"

# 3. YSK ballot-box results by mahalle, all 15 votes since 2009 (hamikumbasar/turkiye-secim-haritasi, CC BY-SA 4.0). That repository is
# no longer public, so the part the atlas uses is kept in data/secim/ankara.json.gz: Ankara's nine districts, taken back from the counts
# the atlas had published from it. A build from this file is identical to one from the original.
python3 - data/secim/ankara.json.gz "$RAW/secim" <<'PY'
import gzip,json,sys
for name,d in json.load(gzip.open(sys.argv[1],"rt",encoding="utf-8")).items():
    json.dump(d,open(f"{sys.argv[2]}/{name}.json","w",encoding="utf-8"),ensure_ascii=False)
PY
rm -rf "$TMP"; echo "raw data ready in $RAW"
