# City Payload Baseline & Transfer Report

Measured against `site` using headless Chrome + gzip (level 6) HTTP responses, cache disabled.
Each city is measured at two points: **Map-Ready** (compressed same-origin bytes received by the moment `#load` clears and Leaflet draws the choropleth) and **Startup Total** (all eager same-origin requests until initial network idle).

| City | Units | Reqs | Map-Ready (KB gz) | Startup Total (KB gz) | Startup Raw (KB) | Largest File (KB gz) |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| paris | 2752 | 21 | 2520.3 | 2520.3 | 14942.5 | `/paris/atlas.json` (1069.1 KB) |
| london | 1002 | 21 | 1509.1 | 1509.1 | 8250.6 | `/london/atlas.json` (902.8 KB) |
| istanbul | 814 | 21 | 1436.2 | 1436.2 | 6956.3 | `/istanbul/atlas.json` (591.5 KB) |
| madrid | 2450 | 21 | 1367.6 | 1367.6 | 9167.8 | `/madrid/atlas.json` (742.3 KB) |
| mexicocity | 1730 | 21 | 1109.6 | 1109.6 | 7225.4 | `/mexicocity/atlas.json` (597.7 KB) |
| ankara | 497 | 18 | 942.7 | 942.7 | 4507.8 | `/atlas.json` (531.8 KB) |
| tokyo | 939 | 20 | 775.1 | 775.1 | 4287.2 | `/tokyo/atlas.json` (473.0 KB) |
| barcelona | 1068 | 21 | 716.2 | 716.2 | 4722.6 | `/barcelona/atlas.json` (332.5 KB) |
| berlin | 542 | 21 | 705.5 | 705.5 | 3463.6 | `/berlin/atlas.json` (305.1 KB) |
| izmir | 388 | 21 | 669.4 | 669.4 | 3222.0 | `/izmir/elections.json` (261.4 KB) |
| amsterdam | 517 | 21 | 593.5 | 593.5 | 3238.3 | `/amsterdam/elections.json` (241.7 KB) |
| sydney | 253 | 21 | 475.0 | 475.0 | 2190.6 | `/sydney/atlas.json` (268.5 KB) |
| melbourne | 250 | 21 | 446.0 | 446.0 | 2079.8 | `/melbourne/atlas.json` (230.4 KB) |
| newyork | 262 | 21 | 445.1 | 445.1 | 2151.2 | `/newyork/atlas.json` (224.4 KB) |
| osaka | 582 | 20 | 435.7 | 435.7 | 2412.0 | `/osaka/atlas.json` (237.2 KB) |
| bursa | 230 | 21 | 435.2 | 435.2 | 2017.6 | `/bursa/elections.json` (155.6 KB) |
| losangeles | 114 | 21 | 408.3 | 408.3 | 2302.1 | `/losangeles/elections.json` (205.9 KB) |
| adana | 164 | 21 | 320.5 | 320.5 | 1475.2 | `/adana/elections.json` (115.4 KB) |
| stockholm | 160 | 21 | 315.8 | 315.8 | 1348.2 | `/stockholm/atlas.json` (87.2 KB) |
| almaty | 552 | 20 | 279.6 | 279.6 | 1714.7 | `/almaty/atlas.json` (133.0 KB) |
| toronto | 158 | 21 | 271.9 | 271.9 | 1232.3 | `/toronto/atlas.json` (104.2 KB) |
| philadelphia | 159 | 21 | 247.0 | 247.0 | 1142.4 | `/philadelphia/atlas.json` (83.5 KB) |
| shymkent | 694 | 19 | 241.4 | 241.4 | 1788.3 | `/shymkent/atlas.json` (126.2 KB) |
| sanfrancisco | 41 | 21 | 231.6 | 231.6 | 1133.4 | `/sanfrancisco/elections.json` (77.8 KB) |
| milan | 88 | 21 | 219.6 | 219.6 | 875.0 | `/milan/atlas.json` (49.0 KB) |
| astana | 413 | 20 | 209.4 | 209.4 | 1227.3 | `/astana/atlas.json` (86.4 KB) |
| chicago | 77 | 21 | 181.8 | 181.8 | 727.9 | `/chicago/atlas.json` (52.6 KB) |
| washington | 46 | 21 | 155.1 | 155.1 | 585.6 | `/washington/atlas.json` (42.0 KB) |
| boston | 24 | 21 | 130.8 | 130.8 | 485.5 | `/boston/atlas.json` (24.2 KB) |
