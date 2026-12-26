# Street intersections and the 10-minute walk

Both measures use one definition in every city, Ankara included. They are computed outside CI, because the raw files are large, and the
results are committed in `data/walk/<city>.json`. `sources` in each file names the exact inputs.

## Street intersections per km² of built-up land

`pipeline/world/walknet.py` (the count) and `pipeline/world/w_junctions.py` (per neighbourhood).

**Streets that count**: every OpenStreetMap road except motorways, their ramps and motorroads, plus pedestrian streets, alleys, stairs and
footpaths that lead somewhere. Driveways, parking aisles, ways closed to walkers and paths that dead-end do not count.

**Sidewalks**: ways tagged as sidewalks or crossings are left out, and so are untagged footways that run alongside a road. Some cities map
them as separate lines and others don't, so counting them would measure the mapping. A path that ends on such a sidewalk is
joined to the road beside it, within 25 m.

**A junction** is a place where these streets leave in three or more directions. Points within 15 m are one junction. So are the corners
of a divided road (up to 40 m) and of a roundabout or small square (up to 150 m). Two arms less than 30° apart are one direction.

**Built-up land**: a 10 m pixel of ESA WorldCover 2021 counts where at least a quarter of the land within 100 m is built-up. The distance
keeps streets, yards and small parks between buildings in; fields and large parks stay out. Water never counts. Only junctions on
built-up land are counted, so tracks through fields don't raise a village's figure. A unit with less than 0.01 km² of built-up land has
no value. `jn_all` in the data files is the count over the whole area.

`m.junc_km2` is the figure, `m.junc_n` the junctions and `m.built_km2` the built-up land.

**The older count** (`m.inter_km2`: nodes where three or more segments of public roads meet, no footpaths or stairs, per km² of the whole
area) stays as an input of walkability, the archetypes, "similar" and the twins. The page never shows it as a density.

## Places within a 10-minute walk

`pipeline/world/w_reach.py`. For each neighbourhood, how many places an average resident reaches within 800 m along the walkable network:
restaurants, cafés and bars together, cafés, bars and pubs, groceries, and shops. The categories are the ones the atlas already uses.

* **Where people live**: residential-looking OpenStreetMap buildings, weighted by floor area, in 25 m cells. A building
  with no type of its own that is tagged as a mall, school, office or the like is not a home. The figure is the weighted mean over
  those cells. A neighbourhood has no value when nobody lives there or its homes are hardly mapped: fewer than 20 of them, with less
  than 10 m² of floor area per resident.
* **Network**: everything open to people on foot, sidewalks, crossings, service roads and tracks included. Homes and places join it at the
  nearest point, and that straight stretch is part of the 800 m.
* **Borders don't matter**: places in the next neighbourhood, or past the city limits, count.
* **Two sources**: OpenStreetMap and Overture Maps are counted separately and the higher figure is kept.

Shops and places to eat are mapped more completely in some cities than in others, so part of a difference between cities comes from the
map data. The atlas says so in the Lab, where cities are compared, and on each city's About tab.

`m.reach` holds the five figures. The counts inside the neighbourhood and within 500 m of its edge (`m.poi`, `m.poi_near`) are unchanged.

## Running it again

The committed figures use the OpenStreetMap planet file of 21 December 2026 (`s3://osm-planet-eu-central-1/planet/pbf/`), Overture Maps
release 2026-12-16.0 (`s3://overturemaps-us-west-2/release/`) and ESA WorldCover 2021 v200 (`s3://esa-worldcover/`, CC BY 4.0, read by the script).
All three are public. The weekly data refresh does not redo these two measures.

```
osmium extract -b <west,south,east,north> -s simple planet.osm.pbf -o data/raw/world/<city>/city.osm.pbf
python3 pipeline/01_base.py                            # Ankara's boundaries
python3 pipeline/world/w_junctions.py <city> ...       # needs osmium
python3 pipeline/world/w_reach.py <city> ...           # needs osmium, scipy and numba
```
