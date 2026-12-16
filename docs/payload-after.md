# City Payload Baseline & Transfer Report

Measured against `dist` using headless Chrome + gzip (level 6) HTTP responses, cache disabled.
Each city is measured at two points: **Map-Ready** (compressed same-origin bytes received by the moment `#load` clears and Leaflet draws the choropleth) and **Startup Total** (all eager same-origin requests until initial network idle).

| City | Units | Reqs | Map-Ready (KB gz) | Startup Total (KB gz) | Baseline Startup (KB gz) | Startup Delta | Largest Startup File |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| london | 1002 | 20 | 415.3 | 415.3 | 1509.1 | -72.5% | `/london/map.json` (239.9 KB) |
| paris | 2752 | 20 | 344.4 | 344.4 | 2520.3 | -86.3% | `/paris/map.json` (211.6 KB) |
| tokyo | 939 | 20 | 266.4 | 266.4 | 775.1 | -65.6% | `/tokyo/map.json` (120.9 KB) |
| istanbul | 814 | 20 | 248.5 | 248.5 | 1436.2 | -82.7% | `/istanbul/map.json` (146.4 KB) |
| madrid | 2450 | 20 | 227.9 | 227.9 | 1367.6 | -83.3% | `/madrid/map.json` (120.8 KB) |
| ankara | 497 | 18 | 227.7 | 227.7 | 942.7 | -75.8% | `/ankara/map.json` (106.5 KB) |
| mexicocity | 1730 | 20 | 205.7 | 205.7 | 1109.6 | -81.5% | `/mexicocity/map.json` (115.1 KB) |
| berlin | 542 | 20 | 201.8 | 201.8 | 705.5 | -71.4% | `/berlin/map.json` (61.0 KB) |
| newyork | 262 | 20 | 186.2 | 186.2 | 445.1 | -58.2% | `/newyork/map.json` (60.2 KB) |
| melbourne | 250 | 20 | 186.1 | 186.1 | 446.0 | -58.3% | `/melbourne/map.json` (59.9 KB) |
| sydney | 253 | 20 | 182.4 | 182.4 | 475.0 | -61.6% | `/sydney/map.json` (72.3 KB) |
| osaka | 582 | 20 | 159.3 | 159.3 | 435.7 | -63.4% | `/osaka/map.json` (52.7 KB) |
| barcelona | 1068 | 20 | 158.3 | 158.3 | 716.2 | -77.9% | `/barcelona/map.json` (54.7 KB) |
| izmir | 388 | 20 | 148.7 | 148.7 | 669.4 | -77.8% | `/izmir/map.json` (58.7 KB) |
| amsterdam | 517 | 20 | 146.0 | 146.0 | 593.5 | -75.4% | `/amsterdam/map.json` (43.2 KB) |
| stockholm | 160 | 20 | 124.9 | 124.9 | 315.8 | -60.5% | `/stockholm/map.json` (25.5 KB) |
| bursa | 230 | 20 | 124.6 | 124.6 | 435.2 | -71.4% | `/bursa/map.json` (39.1 KB) |
| milan | 88 | 20 | 124.5 | 124.5 | 219.6 | -43.3% | `/milan/rail-q.json` (25.7 KB) |
| toronto | 158 | 20 | 122.0 | 122.0 | 271.9 | -55.1% | `/toronto/map.json` (23.0 KB) |
| philadelphia | 159 | 20 | 122.0 | 122.0 | 247.0 | -50.6% | `/philadelphia/map.json` (20.5 KB) |
| losangeles | 114 | 20 | 119.6 | 119.6 | 408.3 | -70.7% | `/losangeles/map.json` (30.2 KB) |
| chicago | 77 | 20 | 110.5 | 110.5 | 181.8 | -39.2% | `/chicago/index.html` (19.7 KB) |
| adana | 164 | 20 | 110.2 | 110.2 | 320.5 | -65.6% | `/adana/map.json` (27.6 KB) |
| almaty | 552 | 20 | 109.4 | 109.4 | 279.6 | -60.9% | `/almaty/map.json` (28.8 KB) |
| shymkent | 694 | 19 | 108.9 | 108.9 | 241.4 | -54.9% | `/shymkent/map.json` (29.0 KB) |
| sanfrancisco | 41 | 20 | 107.2 | 107.2 | 231.6 | -53.7% | `/sanfrancisco/index.html` (19.7 KB) |
| astana | 413 | 20 | 99.1 | 99.1 | 209.4 | -52.6% | `/astana/index.html` (19.7 KB) |
| washington | 46 | 20 | 98.3 | 98.3 | 155.1 | -36.7% | `/washington/index.html` (19.7 KB) |
| boston | 24 | 20 | 97.4 | 97.4 | 130.8 | -25.5% | `/boston/index.html` (19.7 KB) |
