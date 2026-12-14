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

# 2. TÜİK ADNKS 2023 mahalle population (furkanipek/turkiye-veritabani)
git clone -q --depth 1 https://github.com/furkanipek/turkiye-veritabani "$TMP/tv"
cp "$TMP/tv/rawData/20240301/nufus/mahalle.csv" "$RAW/tuik_mahalle_nufus_2023.csv"

# 3. YSK ballot-box results by mahalle, all 15 votes since 2009 (hamikumbasar/turkiye-secim-haritasi, CC BY-SA 4.0)
git clone -q --depth 1 --filter=blob:none --no-checkout https://github.com/hamikumbasar/turkiye-secim-haritasi "$TMP/ts"
for f in 2009yerel 2010referandum 2011 2014yerel 2014cb 2015Haziran 2015Kasim 2017referandum 2018 2018cb 2019yerel 2023 2023cb1tur 2023cb2tur 2024yerel; do git -C "$TMP/ts" checkout HEAD -- "data/normalized/mahalle/$f.json"; cp "$TMP/ts/data/normalized/mahalle/$f.json" "$RAW/secim/"; done
git -C "$TMP/ts" checkout HEAD -- geo/normalized/mahalle_geo.json
python3 - "$TMP/ts/geo/normalized/mahalle_geo.json" "$RAW/secim/mahalle_names_06.json" <<'PY'
import json,sys
g=json.load(open(sys.argv[1]))
json.dump({k:{r:{'ad':v['ad']} for r,v in g[k].items()} for k in g if k.startswith('TR-D-06')},open(sys.argv[2],'w'),ensure_ascii=False)
PY
rm -rf "$TMP"; echo "raw data ready in $RAW"
