# Neighborhood profile coverage

The January 2027 snapshot includes 29 cities. Of 16,966 mapped areas, 15,207 have 557,797 named places (including 27,563 Wikipedia tags and 45,189 Wikidata links), 13,708 have unit-level election returns (with additional section archives in Madrid/Barcelona, pre-2009 district archives in the 5 Turkish cities back to 1991, and ward archives in Tokyo and Osaka), and 5,138 have legislative district overlays. An area can be a census unit or grid cell. None of these numbers implies complete coverage of the people or places in an area.

## Election results

Open **Detailed results** for the vote shares in each available contest, including smaller parties, grouped choices, turnout and registration where supplied. The intended start is 1990. The earliest citywide records are from 1990 in Boston. District records begin in 1991 in Türkiye. Search detailed returns by year, contest or choice. The earliest general map layer is from 2002.

In Madrid and Barcelona, open **Historical election returns by section** to see original vote counts and shares. The archive covers 24 Madrid contests and 15 Barcelona contests, with 76,228 section returns across 31 districts. Choose the election and the original section within the district. The current code is preselected when available. Codes and boundaries change, so these historical records do not enter the map or the time series for today's boundaries. Barcelona’s 1991 source is partial. Unlocated rows are excluded. Zero-vote lists are omitted. Inconsistent totals remain visible with a warning. A missing Madrid valid-vote cell is calculated from cast minus invalid votes. Sources and dates are listed in [the archive catalog](../pipeline/world/section_sources.json). Run `python3 pipeline/world/section_archive.py` to rebuild. Some historic downloads intermittently return HTTP errors. The importer checks for complete pagination, unique source rows and vote totals before writing a city.

The separate **Citywide elections** panel has 25 contests for Madrid and 24 for Barcelona. The [Barcelona municipal series](https://opendata-ajuntament.barcelona.cat/data/en/dataset/est-eleccions-locals-seccio-censal) adds eight city totals from 1979 through 2019. The incomplete 1991 source remains excluded. For [Madrid’s 2007 municipal election](https://datos.madrid.es/dataset/210285-0-elecciones-ayuntamiento-madrid), the published city row lists 1,545,004 votes for candidacies, 39 more than the sum of the individual section returns. The citywide panel uses that row. Section results are unchanged.

Astana, Almaty and Shymkent include 7, 8 and 5 citywide returns respectively. The [city archive input](../pipeline/world/el_kazakhstan.py) links to the Central Election Commission resolutions and municipal notices for each election. Presidential and party-list vote counts cover the whole city. Shares use the sum of the published choices, including votes against all candidates where reported. Shymkent does not inherit earlier South Kazakhstan regional results. No Kazakh returns are assigned to individual grid cells.

For Ankara, Istanbul, İzmir, Bursa, and Adana, open **Historical district elections (1991–2007)** to view pre-2009 district-level returns across 9 YSK/TÜİK contests (1991, 1995, 1999, 2002, and 2007 general; 1994, 1999, and 2004 local district mayor; and the 2007 constitutional referendum) alongside the 2009–2024 mahalle-level results. Counts include valid votes and choices, plus ballots cast and ballot boxes where supplied. Six inconsistent source rows (two neighborhood and four district) carry warnings. Districts created in later administrative splits (such as 2008) appear from their first contest onward.

For Tokyo and Osaka, open **Ward election results** to inspect official ward-level returns: Tokyo covers 13 Tokyo Metropolitan Election Commission contests across all 23 Special Wards (2000–2026 House of Representatives PR and 2016–2024 Governor), and Osaka covers 20 Osaka City Election Commission contests across all 24 wards (2011–2026 Mayor, Governor, House of Representatives PR, House of Councillors PR, and the 2015 and 2020 Metropolis Plan referendums). Separate `city_elections.json` archives add 1991–1999 Tokyo gubernatorial totals (3 contests) and 1991–2008 Osaka mayoral and prefectural gubernatorial totals (10 contests). The [main source table](../README.md#world-cities) and each profile describe the geography and estimation methods. A precinct split by area gives an estimate, even when the source returns are official. Grouped shares cannot recover individual candidates or exact vote totals.

Los Angeles and San Francisco use precinct polygons and statements of vote from the [California Statewide Database](https://statewidedatabase.org/election.html). Los Angeles has 246 contests and San Francisco has 238 across the 2002–2024 general elections, including 131 propositions each. State Assembly, state Senate and other district offices are grouped by party across overlapping districts. State superintendent returns use the nonpartisan candidate order in county codebooks (2010–2022). Local races show candidate totals apportioned from precincts, including the 2022 Los Angeles mayoral contest and 2024 San Francisco supervisorial contests. These estimates do not model ranked-choice transfers. Precincts with suppressed local candidate totals are excluded for that contest. A proposition needs both numeric Yes and No fields in a precinct. Suppressed pairs are excluded and the atlas requires at least 20 apportioned votes per contest. Some contests have narrower coverage than others. The pre-2002 reports lack the matching files used by this adapter.

New York covers 19 City Board of Elections ED-level contests across 2014–2025 (presidential, U.S. Senate, governor, U.S. House, and 2017/2021/2025 mayoral). Boston covers 39 Massachusetts Election Stats precinct contests across 2002–2024 including attorney general, auditor, secretary and treasurer. Historical precincts are approximated using the 2017 boundaries through 2020. The separate [state election archive](https://electionstats.state.ma.us/) supplies 67 citywide general elections across 1990–2024. Each citywide table retains the published candidate or ticket counts, excluding blanks from shares. Earlier city totals do not populate neighborhood layers. Philadelphia covers 16 City division-level contests across 2014–2024 (presidential, U.S. Senate, governor, U.S. House, and 2015/2019/2023 mayoral). Washington covers 10 VEST and MEDSL precinct contests across 2016–2024 (presidential, House delegate, and 2018/2022 mayoral). Chicago covers 10 VEST and MEDSL precinct contests across 2016–2024. Separate citywide historical archives in `city_elections.json` extend Chicago (12 contests, 1991–2023), Los Angeles (13, 1993–2022), San Francisco (18, 1991–2019), New York City (12, 1992–2013), Philadelphia (12, 1991–2012), and Washington, D.C. (13, 1990–2014) back to 1990–1993.

Mexico City covers 6 INE casilla-level federal contests aggregated to 5,500+ secciones across 2018 and 2024 (presidency, Chamber of Deputies, and Senate), plus 4 citywide Federal District Head of Government contests across 1997–2012 in `city_elections.json`.

Sydney and Melbourne combine SA1-based Australian House of Representatives results for 2019–2025 with projected Voronoi polling-place tessellation for the 2007–2016 House elections and the 2023 Indigenous Voice Referendum, plus 1990–2004 state-level House of Representatives first-preference totals for New South Wales and Victoria in `city_elections.json`. Toronto combines 2015–2025 Elections Canada federal poll-by-poll returns with 2010–2026 City of Toronto mayoral poll-by-poll returns mapped onto voting-subdivision boundaries, plus 1991–2006 Toronto mayoral totals (6 contests) in `city_elections.json`.

Stockholm covers 18 Valmyndigheten valdistrikt contests across 2010–2026 (Riksdag, Region/Landsting, Kommun, and European Parliament), plus a separate **Historical municipal elections (1991–2009)** archive of 19 contests for Stockholm, Solna, and Sundbyberg from Statistics Sweden (Riksdag, County council, Municipal council, and European Parliament). Amsterdam covers 24 Gemeente Amsterdam O&S stembureau contests across 2006–2026 (Tweede Kamer, Gemeenteraad, Provinciale Staten, European Parliament, and the 2016 EU-Ukraine and 2024 Hoofdgroenstructuur referendums), plus a 16-contest Kiesraad citywide archive covering 1990–2005 (Gemeenteraad, Tweede Kamer, Provinciale Staten, European Parliament, and the 2005 EU Constitution referendum). Berlin covers 11 Landeswahlleiterin Wahlbezirk contests across 2016–2026 (Abgeordnetenhaus, BVV, Bundestag, European Parliament, and the 2017 Tegel Airport and 2023 Climate Neutrality 2030 referendums), plus an 11-contest citywide archive covering 1990–2014 (Abgeordnetenhaus 1990–2011 and the 2008–2014 state referendums).

London covers 16 unit-level contests across 2000–2024 (Mayor of London and London Assembly by ward for 2004–2021 and by Assembly constituency for 2000 and 2024, 2004 European Parliament by ward, the 2016 EU Referendum by borough, and the 2024 UK General Election by 2024 Westminster constituency), plus an 18-contest Greater London citywide archive covering UK General Elections (1992–2024) and London Borough Council elections (1990–2022). Paris covers 17 Ministère de l'Intérieur polling-station contests across 2002–2026 (presidential, European Parliament, municipal, legislative, and the 2005 EU Constitution referendum), plus a 5-contest citywide archive covering the 1992 Maastricht Treaty referendum and 1995/2001 Paris municipal elections. Milan covers 21 Comune di Milano sezione contests across 1999–2025 (Camera, European Parliament, Lombardy regional, mayor, and referendums), plus 1993 and 1997 Milan mayoral first-round and runoff totals in `city_elections.json`.

## People

**Representatives & party chairs** combines city, district and unit records. It lists office, name, affiliation and links where recorded. Party chairs are separate from public offices. French parliamentary groups are labelled as groups. A missing name or party does not indicate a vacancy or independence. Officeholders change and the sources have different update schedules.

- The seven US cities use 120th Congress districts from [TIGER 2026](https://www2.census.gov/geo/tiger/TIGER2026/CD/) (California redrew its House map), state legislative districts from [TIGER 2025](https://www2.census.gov/geo/tiger/TIGER2025/), [Congress Legislators](https://unitedstates.github.io/congress-legislators/) and [Open States](https://openstates.org/), plus municipal council overlays (Chicago 50 wards, New York 51 districts, Los Angeles 15 districts, San Francisco 11 supervisorial districts, Washington 8 wards plus Chair and At-Large, Philadelphia 10 districts plus At-Large, and Boston 9 districts plus At-Large). Washington has a House delegate. New York includes all five Borough Presidents and county Democratic/Republican chairs; Los Angeles, Chicago, San Francisco, Philadelphia, and Washington include local Democratic and Republican party chairs, and Boston includes Massachusetts Democratic and Republican state chairs. New York's seats follow the 207th Legislature, which took office on 1 January 2027, using the [Assembly directory](https://nyassembly.gov/mem/) and the [207th Legislature roster](https://en.wikipedia.org/wiki/207th_New_York_State_Legislature). An elected successor is listed as the holder from two weeks before taking office: the January 2027 snapshot already has the [120th Congress](https://en.wikipedia.org/wiki/120th_United_States_Congress), the new mayor and council of Washington, California's governor, San Francisco's supervisors, and the Illinois and Massachusetts legislatures. Winners were checked against [MultiState](https://www.multistate.us/elections/results/illinois-2026), the [DC Board of Elections](https://electionresults.dcboe.org/election_results/2026-General-Election) and Wikipedia's election articles. A seat without a holder has the name `Vacant`; the page translates it and shows no profile links.
- London includes the 11 Londonwide and 14 constituency [London Assembly members](https://www.london.gov.uk/who-we-are/what-london-assembly-does/london-assembly-members), showing the political groups published by City Hall, plus all 32 London Borough Council Leaders / Executive Mayors and the City of London Lady Mayor. Each borough maps to its constituency member and borough leader. London uses [ONS July 2024 constituencies](https://geoportal.statistics.gov.uk/) and [UK Parliament](https://members.parliament.uk/). Contains National Statistics data © Crown copyright and database right 2024 and OS data © Crown copyright and database right 2024. Parliamentary information licensed under the [Open Parliament Licence](https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/).
- Paris uses [legislative constituencies](https://www.data.gouv.fr/datasets/contours-geographiques-des-circonscriptions-legislatives/), the [November 2026 deputy roster](https://www.data.gouv.fr/datasets/deputes-actifs-de-lassemblee-nationale-informations-et-statistiques/), Île-de-France regional leadership, Paris arrondissement mayors, and 121 inner-suburb commune mayors from the [Répertoire National des Élus](https://www.data.gouv.fr/datasets/repertoire-national-des-elus-1/). Berlin includes all 12 Bezirksbürgermeister, and Mexico City includes its 13 mapped Alcaldía mayors. Toronto uses [Elections Canada](https://www.elections.ca/) polling divisions dissolved to federal ridings, the [House of Commons](https://www.ourcommons.ca/members/en/), and the 25-ward [Toronto City Council](https://www.toronto.ca/city-government/council/members-of-council/).
- Regional executives also cover Madrid, Catalonia (Barcelona), Lombardy (Milan), North Holland (Amsterdam), and Osaka Prefecture. Sydney and Melbourne include [AEC 2025 federal electorates](https://www.aec.gov.au/) and federal Senate/House rosters alongside state Premiers and Governors. Australian metro areas include multiple municipalities, so a central city mayor is not assigned across the metro.
- Every positive polygon intersection is retained. The percentages approximate area in the atlas coordinates, not the share of residents. Overlaps under 1% are grouped separately because independently simplified boundaries can create thin slivers. Check the official address lookup before relying on a district assignment.
- Ankara, Istanbul, İzmir, Bursa, and Adana include their [TBMM](https://www.tbmm.gov.tr/milletvekili/liste) parliamentary delegations by electoral region (multi-region provinces mapped district by district) and all 65 district mayors across the mapped atlas districts. Turkish metropolitan and district mayors and TBMM members of parliament include verified party-switch trails (`party_switch`) and kayyum trustee appointments (showing the elected mayor, party, trustee, and trustee's prior position). Ankara also includes the [metropolitan council](https://www.ankara.bel.tr/meclis/uyeler), six district councils and 477 matched muhtars (including Gölbaşı's municipal roster). [Bursa](https://www.bursa.bel.tr/muhtarlar) covers 230 of 230 atlas neighborhoods plus its [metropolitan council](https://www.bursa.bel.tr/meclis-uyeleri), and [İzmir](https://www.izmir.bel.tr/tr/Muhtarliklar/63) covers 386 of 388 plus its [metropolitan council](https://www.izmir.bel.tr/tr/MeclisUyeleri/29). District rosters take precedence over the [Ankara metropolitan directory](https://www.ankara.bel.tr/muhtarlar) where both list a name. Istanbul includes 263 [metropolitan councillors](https://ibb.istanbul/ibb/buyuksehir-belediye-meclisi/meclis-uyeleri/) across the 36 mapped districts, district councils in Kadıköy and Ataşehir, and 71 muhtars across those districts and [Üsküdar](https://www.uskudar.bel.tr/tr/main/mahalleler). Adana includes the Seyhan district council, 164 of 164 [muhtars](https://www.adana.bel.tr/tr/muhtarlar), and 61 [metropolitan councillors](https://www.adana.bel.tr/tr/meclis-ve-encumen/5) listed citywide because district and party fields are absent. Both metropolitan council counts exclude mayors. Provincial and district party chairs cover CHP, AK Parti, MHP, İYİ Parti, Anahtar Parti, Yeniden Refah, DEM Parti, Zafer Partisi, Yeni Parti, TİP, Saadet Partisi, BBP, DEVA Partisi, and Gelecek Partisi where public directories or verified 2026 records are published. Other offices remain incomplete.
- [Tokyo’s special ward mayors](https://www.tokyo23city-kuchokai.jp/gaiyo/kucho/) and [Osaka’s ward directors](https://www.city.osaka.lg.jp/shimin/page/0000185566.html) cover all 47 wards. Party fields are omitted where the public roster provides no affiliation.
- European, Canadian, and Australian parliamentary and municipal rosters include Amsterdam (`Tweede Kamer` 150 national members and `Eerste Kamer` 75 national senators), Berlin (`Abgeordnetenhaus` 153 members plus 24 `Bundestag` members with directly elected constituency winners mapped to Bezirke), Barcelona (`Parlament de Catalunya` 85 Barcelona constituency deputies and 32 `Congreso de los Diputados` deputies), Madrid (37 `Congreso de los Diputados` deputies and 135 `Asamblea de Madrid` deputies), Milan (`Consiglio Comunale` 48 councillors from Comune di Milano open data), Paris (`Sénat` delegations for departments 75, 92, 93, and 94 mapped to arrondissements and inner-suburb communes), Stockholm (`Riksdag` 34 `Stockholms kommun` members for Stockholm and 43 `Stockholms län` members for Solna and Sundbyberg, with `Finansborgarråd` scoped to Stockholm), Toronto (25 `Legislative Assembly of Ontario` Toronto MPPs), Sydney (93 `NSW Legislative Assembly` MPs), and Melbourne (88 `Victorian Legislative Assembly` MPs).
- Party chairs for Turkey cover every provincial organisation above and, for the four largest parties, all 65 districts. [`turkish_party_chairs.json`](../pipeline/world/turkish_party_chairs.json) keeps one source link per name, from official party rosters where they exist and local news otherwise. Where a court or ministry has suspended an elected mayor, both the acting and the suspended mayor are listed. Party-chair groups open by default, and Turkish offices link to a Google Maps search for the office.
- International city/regional party chairs and leaders cover major parties in Berlin, London, Paris, Amsterdam, Stockholm, Madrid, Barcelona, Milan, Toronto, Sydney, Melbourne, Tokyo, Osaka, Mexico City, Almaty, Astana, and Shymkent; Kazakhstan also includes all 19 district Akims across Almaty (8), Astana (6), and Shymkent (5).
- Other cities have selected leadership only.

## Places

The separate place directory contains 557,797 named points and areas, © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under ODbL. An area uses an interior point. Only records strictly within a single unit are included. Matching name, category and coordinates rounded to four decimals are deduplicated, preferring a Wikipedia tag. Maps links open coordinates. Wikipedia links require a language and title. Wikidata links use the place’s own item ID. Search by name or category, including historic sites, live music, parks, sports facilities, food shops and civic services. The source extracts vary in which categories they include. Empty listings indicate missing matches. The atlas's Overture-enhanced amenity counts use a different method.

## Updating the snapshots

The static site reads the committed JSON directly. Ordinary builds require no directory downloads. Run the following from the repository root with the pipeline requirements installed. The optional importers also need osmium, beautifulsoup4 and Shapely 2.1 or later.

```sh
python3 pipeline/world/fetch_directories.py councils us uk ca fr tr --refresh
python3 pipeline/world/representation.py losangeles sanfrancisco newyork philadelphia boston chicago washington london toronto paris sydney melbourne
node pipeline/world/istanbul_council.cjs  # requires playwright-core and Chrome
python3 pipeline/world/europe_rosters.py
python3 pipeline/world/world_rosters.py
python3 pipeline/world/party_chairs_and_leaders.py
python3 pipeline/world/turkish_rosters.py
python3 pipeline/world/directory.py london
python3 pipeline/world/enrich_wiki.py
python3 pipeline/world/w_elections.py losangeles sanfrancisco boston istanbul bursa izmir adana
python3 pipeline/world/el_amsterdam_archive.py
python3 pipeline/world/el_berlin_archive.py
python3 pipeline/world/el_boston_archive.py
python3 pipeline/world/el_kazakhstan.py
python3 pipeline/world/el_london_archive.py
python3 pipeline/world/el_sweden_archive.py
python3 pipeline/world/el_tr_history.py
python3 pipeline/world/el_us_archive.py
python3 pipeline/world/el_world_archive.py
python3 pipeline/world/w_build.py
python3 pipeline/world/check_directory.py
```

Review the links and dates in `data/leadership.json`, parliamentary term, boundaries, Turkish electoral regions and page counts before refreshing. The constituency join by surname is specific to the 2023 Ankara delegation. Inspect new source formats and changed membership before releasing. Raw rosters can contain unrelated contact details. Keep them under the ignored `data/raw/directory/` and export only public roles and profile links.

The place importer reads `data/raw/world/<slug>/city.osm.pbf` or a prepared `data/raw/directory/<slug>-filtered.osm.pbf`. The latter can be a full city extract or an extract filtered with osmium tags-filter for amenity, tourism, leisure and shop, retaining dependencies. Kazakhstan shares the Almaty-named country extract. Istanbul can use `data/raw/world/pbf/Istanbul-metro.osm.pbf`. Source URLs are in `pipeline/world/cities.json`. The snapshot also used BBBike Philadelphia and Paris and Geofabrik Turkey for Ankara.

### Bookstores and hobby shops

The directory displays OSM `shop=books` as bookstores. The additional retail categories in `HOBBY_SHOPS` include video games, games, collectibles, model making, toys, crafts and music. Search accepts the original category and the displayed label. “Hobby” searches across the new categories. Availability depends on local mapping and the extract boundary.

For an older extract filtered to selected shop values, prepare a supplement with `osmium tags-filter source.osm.pbf nwr/shop -o data/raw/directory/shops/<slug>.osm.pbf` before building places, accounts and websites. Use the Almaty filename for all three Kazakhstan cities. Keep referenced geometry. The supplement supplies only the new categories, preserving the existing bookstore and other place snapshots. Without a supplement the importer uses the main extract for all categories. Wikipedia links use direct tags and a small set of reviewed Wikidata sitelinks in `SHOP_ARTICLES`. Google Maps uses the mapped coordinates.

### Mexico City election boundaries

The [2018](https://computos2018.ine.mx/20180708_2130_CW.zip) and [2024](https://computos2024.ine.mx/20240608_2030_COMPUTOS.zip) INE files supply the federal votes. Totals below include null votes and exclude special casillas. The 2024 Chamber and Senate use acta types 4 and 3 respectively. The presidential tally retains INE's overseas records, coded 0 in 2018 and 4074 in 2024. The latter can distort neighborhood results near the counting site.

| Contest | INE votes after filters | Votes without a polygon | Votes in sections 5562–5625 |
| --- | ---: | ---: | ---: |
| 2018 presidency | 5,384,130 | 28,631 | — |
| 2018 Chamber | 5,355,846 | 4,811 | — |
| 2018 Senate | 5,381,839 | 27,254 | — |
| 2024 presidency | 5,563,815 | 0 | 93,006 |
| 2024 Chamber | 5,509,485 | 0 | 92,983 |
| 2024 Senate | 5,500,397 | 0 | 92,689 |

For 2018 the [INE 2021 layer mirrored by emagar](https://github.com/emagar/mxDistritos/tree/master/mapasComparados/sec/shp/sec2021/df) remains a proxy. Sections 3096 and 3600 lack polygons. Code 0 accounts for 23,842 presidential and 22,403 Senate votes.

For 2024 the adapter reads geometry and IDs from [Eriana-129’s archived election map](https://github.com/Eriana-129/Elecciones_alcaldias_2024_CDMX/tree/5d407d723943472fe0aa428a1e5a2a277bb2a423). The map matches [IECM’s documented change](https://www.iecm.mx/www/taip/cg/inf/2024/INF-041-24.pdf#page=158) from 5,535 to 5,575 sections, with 24 retired and 64 added. All 5,568 INE result IDs match. The [archived IECM KML](https://web.archive.org/web/20220819165919id_/https://datos.cdmx.gob.mx/dataset/e255db18-1f7a-46b4-b1ba-3f22a385e10f/resource/eb0dbaf5-d26e-4cb4-a903-e6a438e087d7/download/kml-1.rar) identifies its geography as 2021 and lacks all 64 new sections. The current live download remains unverified.

Only 30 of the 64 new sections overlap mapped AGEBs. Each AGEB receives the fraction of votes corresponding to its share of the full section area. Votes outside the atlas footprint remain outside the estimates.

### Representative profiles

Run `python3 pipeline/world/audit_profiles.py > coverage.csv` to check every area against the same city, district, unit and overlapping seat lists as the profile panel. Counts include repeated offices and suspended elected mayors. A named citywide record does not establish full local coverage.

`site/profiles.json` supplements the generated rosters. The December 2026 lookup uses Wikipedia titles, resolved redirects and reviewed disambiguations. Account arrays contain the handle and, where present, a Wikidata item (P2002) or a Bioguide ID from [Congress Legislators](https://unitedstates.github.io/congress-legislators/). Local handles come from the Pennsylvania and New York Open States roster exports. Some Turkish profiles use manually collected public handles. Validate handles again when refreshing the snapshot. A link does not establish current control of an account. Twitter/X links are shown only when a verified direct profile or office handle exists (no X search-bar fallback).

### Place accounts

The places panel links to X only when the snapshot has a direct account match. The atlas does not use brand, operator or namesake searches, and omits chain/brand handles attached to individual branches. OpenStreetMap contact tags take priority over Wikidata. An account listed in either source can change owners or disappear.

1. Run `pipeline/world/place_accounts.py` from an empty scratch directory using the directory pipeline environment and PBF inputs. Each cached city file contains only name, category, coordinates and public handle. Copy the resulting `place-accounts.json` to `site/`.
2. Run `pipeline/world/place_wikidata.py` in the scratch directory and copy `place-wikidata.json` to `site/`. This uses Wikidata P2002 for unique item IDs. Repeated handles and multiple candidate values are omitted. Clear the query cache when refreshing the same IDs.
3. Run `python3 pipeline/world/verify_places.py` to check both files against every current place row. Refresh both snapshots when place rows change.

### Websites

Run `python pipeline/world/websites.py` in the directory environment with the same PBFs as the place build. Each city's optional websites.json joins website and contact:website tags by area, name, category and coordinates. Conflicting URLs are omitted. An operator may list a shared homepage for several branches.

Run `python pipeline/world/official_sites.py` to rebuild official-sites.json from Wikipedia-linked human Wikidata items (P856). Clear the wd_*.json profile cache first for a fresh lookup. The snapshot excludes deprecated and ended claims, shared URLs and common government domains. It can include campaign sites. The Source link is still the roster citation. These public listings do not establish current domain ownership or availability.

### Place finder

Open `places/` to compare category counts across cities. A URL such as `places/?city=london&type=place_of_worship&district=Westminster` opens a filtered list and map. The optional `area` parameter uses the atlas unit ID and `q` searches names, categories and area labels. Counts cover the named directory only. Each result belongs to its existing atlas unit and uses that unit's district or local grouping. A city with one group offers the unit filter directly.

Run `python pipeline/world/place_areas.py` after changing listings or boundaries. The world build also refreshes the category counts and per-city area indexes. The finder loads only the selected city's listings and websites. Map markers group nearby results at the current zoom. The list remains usable without Leaflet.

### Rebuilding the place finder from full extracts

In December 2026, 13 city extracts still used the original subset of categories. The repair retained existing listings (including separately imported hotels, hostels and hobby shops) and joined missing categories from the BBBike city extracts and Geofabrik Berlin listed in `cities.json`. As in `directory.py`, a named place must fall within exactly one unit. A venue mapped in multiple roles can appear in multiple categories. Counts describe mapped listings and do not establish how many venues are open.

For a fresh import, save a full city PBF under `data/raw/directory/complete/<slug>.osm.pbf`. This file takes precedence over both older filtered files and shop supplements for places, websites and accounts. To reduce its size, run the following from the repository root with the source path and city slug set. The filter derives all values from the importer and retains geometry dependencies.

```sh
mkdir -p data/raw/directory/complete
PYTHONPATH=pipeline/world python3 - "$source" "$slug" <<'PY'
import subprocess, sys
from directory import CATEGORIES, RAW
filters = [f"nwr/{key}=" + ",".join(values) for key, values in CATEGORIES.items()]
subprocess.run(["osmium", "tags-filter", sys.argv[1], *filters,
                "-o", RAW / "complete" / (sys.argv[2] + ".osm.pbf")], check=True)
PY
```

Recreate filtered files when categories change. Run `check_directory.py` and `verify_places.py` against the built site before release.
