# Neighborhood profile coverage

The December 2026 snapshot includes 29 cities. Of 16,966 mapped areas, 14,986 have 482,537 named places (including 15,388 Wikipedia tags and 33,961 Wikidata links), 13,708 have unit-level election returns (with additional section archives in Madrid/Barcelona, pre-2009 district archives in the 5 Turkish cities back to 1991, and ward archives in Tokyo and Osaka), and 5,138 have legislative district overlays. An area can be a census unit or grid cell. None of these numbers implies complete coverage of the people or places in an area.

## Election results

Open **Detailed results** for the vote shares in each available contest, including smaller parties, grouped choices, turnout and registration where supplied. The intended start is 1990. The oldest records are from 1991. The earliest general map layer is from 2002.

In Madrid and Barcelona, open **Historical election returns by section** to see original vote counts and shares. The archive covers 24 Madrid contests and 15 Barcelona contests, with 76,228 section returns across 31 districts. Choose the election and the original section within the district. The current code is preselected when available. Codes and boundaries change, so these historical records do not enter the map or the time series for today's boundaries. Barcelona’s 1991 source is partial. Unlocated rows are excluded. Zero-vote lists are omitted. Inconsistent totals remain visible with a warning. A missing Madrid valid-vote cell is calculated from cast minus invalid votes. Sources and dates are listed in [the archive catalog](../pipeline/world/section_sources.json). Run `python3 pipeline/world/section_archive.py` to rebuild. Some historic downloads intermittently return HTTP errors. The importer checks for complete pagination, unique source rows and vote totals before writing a city. Astana, Almaty and Shymkent have no matched election returns.

For Ankara, Istanbul, İzmir, Bursa, and Adana, open **Historical district elections (1991–2007)** to view pre-2009 district-level returns across 9 YSK/TÜİK contests (1991, 1995, 1999, 2002, and 2007 general; 1994, 1999, and 2004 local district mayor; and the 2007 constitutional referendum) alongside the 2009–2024 mahalle-level results. Districts created in later administrative splits (such as 2008) appear from their first contest onward.

For Tokyo and Osaka, open **Ward election results** to inspect official ward-level returns: Tokyo covers 13 Tokyo Metropolitan Election Commission contests across all 23 Special Wards (2000–2026 House of Representatives PR and 2016–2024 Governor), and Osaka covers 20 Osaka City Election Commission contests across all 24 wards (2011–2026 Mayor, Governor, House of Representatives PR, House of Councillors PR, and the 2015 and 2020 Metropolis Plan referendums). The [main source table](../README.md#world-cities) and each profile describe the geography and estimation methods. A precinct split by area gives an estimate, even when the source returns are official. Grouped shares cannot recover individual candidates or exact vote totals.

Los Angeles and San Francisco use precinct polygons and statements of vote from the [California Statewide Database](https://statewidedatabase.org/election.html). Each has 154 contests across the 2002–2024 general elections, including 124 propositions. A proposition needs both numeric Yes and No fields in a precinct. Suppressed pairs are excluded and the atlas requires at least 20 apportioned votes per contest. Some contests have narrower coverage than others. The pre-2002 reports lack the matching files used by this adapter.

New York covers 19 City Board of Elections ED-level contests across 2014–2025 (presidential, U.S. Senate, governor, U.S. House, and 2017/2021/2025 mayoral). Boston covers 21 Massachusetts Election Stats precinct contests across 2002–2024 (presidential, governor, U.S. Senate, and 2022 U.S. House). Philadelphia covers 16 City division-level contests across 2014–2024 (presidential, U.S. Senate, governor, U.S. House, and 2015/2019/2023 mayoral). Washington covers 10 VEST and MEDSL precinct contests across 2016–2024 (presidential, House delegate, and 2018/2022 mayoral). Chicago covers 10 VEST and MEDSL precinct contests across 2016–2024.

Mexico City covers 6 INE casilla-level federal contests aggregated to 5,500+ secciones across 2018 and 2024 (presidency, Chamber of Deputies, and Senate).

Sydney and Melbourne combine SA1-based Australian House of Representatives results for 2019–2025 with projected Voronoi polling-place tessellation for the 2007–2016 House elections and the 2023 Indigenous Voice Referendum. Toronto combines 2015–2025 Elections Canada federal poll-by-poll returns with 2010–2026 City of Toronto mayoral poll-by-poll returns mapped onto voting-subdivision boundaries.

Stockholm covers 18 Valmyndigheten valdistrikt contests across 2010–2026 (Riksdag, Region/Landsting, Kommun, and European Parliament). Amsterdam covers 24 Gemeente Amsterdam O&S stembureau contests across 2006–2026 (Tweede Kamer, Gemeenteraad, Provinciale Staten, European Parliament, and the 2016 EU-Ukraine and 2024 Hoofdgroenstructuur referendums). Berlin covers 11 Landeswahlleiterin Wahlbezirk contests across 2016–2026 (Abgeordnetenhaus, BVV, Bundestag, European Parliament, and the 2017 Tegel Airport and 2023 Climate Neutrality 2030 referendums).

London covers 15 London Elects and London Datastore contests across 2000–2024 (Mayor of London and London Assembly by ward for 2004–2021 and by Assembly constituency for 2000 and 2024, 2004 European Parliament by ward, and the 2016 EU Referendum by borough). Paris covers 17 Ministère de l'Intérieur polling-station contests across 2002–2026 (presidential, European Parliament, municipal, legislative, and the 2005 EU Constitution referendum). Milan covers 21 Comune di Milano sezione contests across 1999–2025 (Camera, European Parliament, Lombardy regional, mayor, and referendums).

## People

**Representatives & party chairs** combines city, district and unit records. It lists office, name, affiliation and links where recorded. Party chairs are separate from public offices. French parliamentary groups are labelled as groups. A missing name or party does not indicate a vacancy or independence. Officeholders change and the sources have different update schedules.

- The seven US cities use 119th Congress and state legislative districts from [TIGER 2025](https://www2.census.gov/geo/tiger/TIGER2025/), [Congress Legislators](https://unitedstates.github.io/congress-legislators/) and [Open States](https://openstates.org/), plus municipal council overlays (Chicago 50 wards, New York 51 districts, Los Angeles 15 districts, San Francisco 11 supervisorial districts, Washington 8 wards plus Chair and At-Large, Philadelphia 10 districts plus At-Large, and Boston 9 districts plus At-Large). Washington has a House delegate. New York includes all five Borough Presidents and county Democratic/Republican chairs; Los Angeles, Chicago, San Francisco, Philadelphia, and Washington include local Democratic and Republican party chairs, and Boston includes Massachusetts Democratic and Republican state chairs.
- London uses [ONS July 2024 constituencies](https://geoportal.statistics.gov.uk/) and [UK Parliament](https://members.parliament.uk/). Contains National Statistics data © Crown copyright and database right 2024 and OS data © Crown copyright and database right 2024. Parliamentary information licensed under the [Open Parliament Licence](https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/).
- Paris uses [legislative constituencies](https://www.data.gouv.fr/datasets/contours-geographiques-des-circonscriptions-legislatives/), the [November 2026 deputy roster](https://www.data.gouv.fr/datasets/deputes-actifs-de-lassemblee-nationale-informations-et-statistiques/), Île-de-France regional leadership, Paris arrondissement mayors, and 121 inner-suburb commune mayors from the [Répertoire National des Élus](https://www.data.gouv.fr/datasets/repertoire-national-des-elus-1/). Berlin includes all 12 Bezirksbürgermeister, and Mexico City includes its 13 mapped Alcaldía mayors. Toronto uses [Elections Canada](https://www.elections.ca/) polling divisions dissolved to federal ridings, the [House of Commons](https://www.ourcommons.ca/members/en/), and the 25-ward [Toronto City Council](https://www.toronto.ca/city-government/council/members-of-council/).
- Regional executives also cover Madrid, Catalonia (Barcelona), Lombardy (Milan), North Holland (Amsterdam), and Osaka Prefecture. Sydney and Melbourne include [AEC 2025 federal electorates](https://www.aec.gov.au/) and federal Senate/House rosters alongside state Premiers and Governors. Australian metro areas include multiple municipalities, so a central city mayor is not assigned across the metro.
- Every positive polygon intersection is retained. The percentages approximate area in the atlas coordinates, not the share of residents. Overlaps under 1% are grouped separately because independently simplified boundaries can create thin slivers. Check the official address lookup before relying on a district assignment.
- Ankara, Istanbul, İzmir, Bursa, and Adana include their [TBMM](https://www.tbmm.gov.tr/milletvekili/liste) parliamentary delegations by electoral region (multi-region provinces mapped district by district) and all 65 district mayors across the mapped atlas districts. Turkish metropolitan and district mayors and TBMM members of parliament include verified party-switch trails (`party_switch`) and kayyum trustee appointments (showing the elected mayor, party, trustee, and trustee's prior position). Ankara also includes the [metropolitan council](https://www.ankara.bel.tr/meclis/uyeler), six district councils and 425 matched muhtars (including Gölbaşı's municipal roster). [Bursa](https://www.bursa.bel.tr/muhtarlar) covers 230 of 230 atlas neighborhoods plus its [metropolitan council](https://www.bursa.bel.tr/meclis-uyeleri), and [İzmir](https://www.izmir.bel.tr/tr/Muhtarliklar/63) covers 386 of 388 plus its [metropolitan council](https://www.izmir.bel.tr/tr/MeclisUyeleri/29). District rosters take precedence over the [Ankara metropolitan directory](https://www.ankara.bel.tr/muhtarlar) where both list a name. Kadıköy and Ataşehir include their district councils and 38 matched Istanbul muhtars, and Adana includes the Seyhan district council. Provincial and district party chairs cover CHP, AK Parti, MHP, İYİ Parti, Anahtar Parti, Yeniden Refah, DEM Parti, Zafer Partisi, Yeni Parti, TİP, Saadet Partisi, BBP, DEVA Partisi, and Gelecek Partisi where public directories or verified 2026 records are published. Other offices remain incomplete.
- Other cities have selected leadership only.

## Places

The separate place directory contains 482,537 named points and areas, © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under ODbL. An area uses an interior point. Only records strictly within a single unit are included. Matching name, category and coordinates rounded to four decimals are deduplicated, preferring a Wikipedia tag. Maps links open coordinates. Wikipedia links require a language and title. Wikidata links use the place’s own item ID. Search by name or category, including historic sites, live music, parks, sports facilities, food shops and civic services. The source extracts vary in which categories they include. Empty listings indicate missing matches. The atlas's Overture-enhanced amenity counts use a different method.

## Updating the snapshots

The static site reads the committed JSON directly. Ordinary builds require no directory downloads. Run the following from the repository root with the pipeline requirements installed. The optional importers also need osmium, beautifulsoup4 and Shapely 2.1 or later.

```sh
python3 pipeline/world/fetch_directories.py councils us uk ca fr tr --refresh
python3 pipeline/world/representation.py losangeles sanfrancisco newyork philadelphia boston chicago washington london toronto paris sydney melbourne
python3 pipeline/world/turkish_rosters.py
python3 pipeline/world/directory.py london
python3 pipeline/world/w_elections.py losangeles sanfrancisco
python3 pipeline/world/w_build.py
python3 pipeline/world/check_directory.py
```

Review the links and dates in `data/leadership.json`, parliamentary term, boundaries, Turkish electoral regions and page counts before refreshing. The constituency join by surname is specific to the 2023 Ankara delegation. Inspect new source formats and changed membership before releasing. Raw rosters can contain unrelated contact details. Keep them under the ignored `data/raw/directory/` and export only public roles and profile links.

The place importer reads `data/raw/world/<slug>/city.osm.pbf` or a prepared `data/raw/directory/<slug>-filtered.osm.pbf`. The latter can be a full city extract or an extract filtered with osmium tags-filter for amenity, tourism, leisure and shop, retaining dependencies. Kazakhstan shares the Almaty-named country extract. Istanbul can use `data/raw/world/pbf/Istanbul-metro.osm.pbf`. Source URLs are in `pipeline/world/cities.json`. The snapshot also used BBBike Philadelphia and Paris and Geofabrik Turkey for Ankara.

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
