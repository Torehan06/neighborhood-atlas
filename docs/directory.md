# Neighborhood profile coverage

The December 2026 snapshot includes 29 cities. Of 16,966 mapped areas, 14,722 have named places, 13,682 have some election returns and 5,138 have legislative district overlays. An area can be a census unit or grid cell. None of these numbers implies complete coverage of the people or places in an area.

## Election results

Open **Detailed results** for the vote shares in each available contest, including smaller parties, grouped choices, turnout and registration where supplied. The intended start is 1990. The oldest records are from 1991. The earliest general map layer is from 2002.

In Madrid and Barcelona, open **Historical election returns by section** to see original vote counts and shares. The archive covers 24 Madrid contests and 15 Barcelona contests, with 76,228 section returns across 31 districts. Choose the election and the original section within the district. The current code is preselected when available. Codes and boundaries change, so these historical records do not enter the map or the time series for today's boundaries. Barcelona’s 1991 source is partial. Unlocated rows are excluded. Zero-vote lists are omitted. Inconsistent totals remain visible with a warning. A missing Madrid valid-vote cell is calculated from cast minus invalid votes. Sources and dates are listed in [the archive catalog](../pipeline/world/section_sources.json). Run `python3 pipeline/world/section_archive.py` to rebuild. Some historic downloads intermittently return HTTP errors. The importer checks for complete pagination, unique source rows and vote totals before writing a city. Tokyo, Osaka, Astana, Almaty and Shymkent have no matched election returns. The [main source table](../README.md#world-cities) and each profile describe the geography and estimation methods. A precinct split by area gives an estimate, even when the source returns are official. Grouped shares cannot recover individual candidates or exact vote totals.

Los Angeles and San Francisco use precinct polygons and statements of vote from the [California Statewide Database](https://statewidedatabase.org/election.html). Each has 154 contests across the 2002–2024 general elections, including 124 propositions. A proposition needs both numeric Yes and No fields in a precinct. Suppressed pairs are excluded and the atlas requires at least 20 apportioned votes per contest. Some contests have narrower coverage than others. The pre-2002 reports lack the matching files used by this adapter.

## People

**Representatives & party chairs** combines city, district and unit records. It lists office, name, affiliation and links where recorded. Party chairs are separate from public offices. French parliamentary groups are labelled as groups. A missing name or party does not indicate a vacancy or independence. Officeholders change and the sources have different update schedules.

- The seven US cities use 119th Congress and state legislative districts from [TIGER 2025](https://www2.census.gov/geo/tiger/TIGER2025/), [Congress Legislators](https://unitedstates.github.io/congress-legislators/) and [Open States](https://openstates.org/), plus municipal council overlays (Chicago 50 wards, New York 51 districts, Los Angeles 15 districts, San Francisco 11 supervisorial districts, Washington 8 wards plus Chair and At-Large, Philadelphia 10 districts plus At-Large, and Boston 9 districts plus At-Large). Washington has a House delegate. Los Angeles includes [Democratic](https://www.lacdp.org/leadership) and [Republican](https://www.lagop.org/executive-board) county chairs.
- London uses [ONS July 2024 constituencies](https://geoportal.statistics.gov.uk/) and [UK Parliament](https://members.parliament.uk/). Contains National Statistics data © Crown copyright and database right 2024 and OS data © Crown copyright and database right 2024. Parliamentary information licensed under the [Open Parliament Licence](https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/).
- Paris uses [legislative constituencies](https://www.data.gouv.fr/datasets/contours-geographiques-des-circonscriptions-legislatives/) and the [November 2026 deputy roster](https://www.data.gouv.fr/datasets/deputes-actifs-de-lassemblee-nationale-informations-et-statistiques/). The Paris mayor is scoped to Paris proper. Toronto uses [Elections Canada](https://www.elections.ca/) polling divisions dissolved to federal ridings, the [House of Commons](https://www.ourcommons.ca/members/en/), and the 25-ward [Toronto City Council](https://www.toronto.ca/city-government/council/members-of-council/).
- Sydney and Melbourne include [AEC 2025 federal electorates](https://www.aec.gov.au/) and federal Senate/House rosters alongside state Premiers and Governors. Australian metro areas include multiple municipalities, so a central city mayor is not assigned across the metro.
- Every positive polygon intersection is retained. The percentages approximate area in the atlas coordinates, not the share of residents. Overlaps under 1% are grouped separately because independently simplified boundaries can create thin slivers. Check the official address lookup before relying on a district assignment.
- Ankara combines the [TBMM list](https://www.tbmm.gov.tr/milletvekili/liste) with [2023 electoral regions](https://halktv.com.tr/secim-2024/ankarada-hangi-parti-kac-milletvekili-cikardi-14-mayis-2023-genel-secimleri-739185h), [metropolitan council](https://www.ankara.bel.tr/meclis/uyeler), four district councils and 415 matched muhtars. [Bursa](https://www.bursa.bel.tr/muhtarlar) covers 230 of 230 atlas neighborhoods and [İzmir](https://www.izmir.bel.tr/tr/Muhtarliklar/63) covers 386 of 388. District rosters take precedence over the [Ankara metropolitan directory](https://www.ankara.bel.tr/muhtarlar) where both list a name. Adana includes its parliamentary delegation. Kadıköy includes the [district council](https://www.kadikoy.bel.tr/belediye-meclisi) and 21 muhtars from the [2025 municipal report, printed page 13](https://kadikoyapi.kadikoy.bel.tr/28d612a883874d09ae6a673f3b4d3e73.pdf#page=14). CHP provincial and district lists cover the five Turkish cities. Istanbul also has AK Parti provincial and district records. Other parties and offices remain incomplete.
- Other cities have selected leadership only.

## Places

The separate place directory contains 380,764 named points and areas, © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under ODbL. An area uses an interior point. Only records strictly within a single unit are included. Matching name, category and coordinates rounded to four decimals are deduplicated, preferring a Wikipedia tag. Maps links open coordinates. Wikipedia links require a language and title. Empty listings indicate missing matches. The atlas's Overture-enhanced amenity counts use a different method.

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
