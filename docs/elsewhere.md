# Elsewhere

An experimental tab at `/elsewhere/`, marked as such in the header of every page and on the page itself. The atlas measures every neighbourhood in 29 cities the same way, then shows them in 29 separate maps. Elsewhere puts
them on one landscape where distance is difference: two places side by side are alike, even with an ocean between them.

| Feature | Address | Question it answers |
| --- | --- | --- |
| Doubles | `#london/E02000001` | Where else is like this? Or: I am moving to that city, where is my kind of place? |
| Change it | sliders on a place | If it were greener and quieter, which real place would it be? Does such a place exist at all? |
| Read one city through another | `#read=london~tokyo` | What is this unknown city like, in terms of one I know? With a third part, `~tokyo/<id>`: where is this place *here*? |
| Walk | `#walk=<place>~<place>` | What lies between two very different places? |
| Choose without names | from the home page | What do I like when reputation is out of the way? |
| Build a city | `#mine=<place>~<place>...` | What would a city of these nine parts be like, and which real one comes closest? |
| 1975 to 2020 | `#years` | Which kinds of place are new? |

## Run it

```sh
python3 pipeline/elsewhere.py --site dist     # after 03_build.py and world/w_build.py, about 20 seconds, needs only numpy
node pipeline/elsewhere_test.mjs --site dist                 # checks the arithmetic with the page's own modules
```

The deploy workflow runs both after the atlas is built and verified, so the atlas's own checksums do not cover this folder and nothing in the
atlas depends on it. To take the tab down, remove `extra` in `site/ui/brand-atlas.js` and the workflow step.

## How it works

- **Measures.** Twelve, all made the same way everywhere (`MEASURES` in `pipeline/elsewhere.py`). Census fields are left out because
  countries define them differently. Ground built on and age come from satellite data (GHS-BUILT-S), because OpenStreetMap has few buildings
  in several cities.
- **Fair sizes.** Units range from 0.04 to over 7 km². Area measures are averaged over the unit and its neighbours (Gaussian, 350 m), so
  values can differ slightly from the city atlas.
- **Likeness.** Weighted root mean square difference of the standardised measures. Every city counts equally in the scale. The weights are
  a judgement, not a finding.
- **Landscape.** A self-sorting map on a hexagonal grid. The spare cells go to the frame and to the lines of most abrupt change, so inland
  water marks a break in likeness. Same input, same landscape. New data can move places.
- **Words for a match** ("a true double", "close", "a loose match", "not really alike") are cut at the 50th, 90th and 97th percentile of the distance
  between a place and its best match in another city.
- **The model** of a 240 m square takes its built share, heights, green, places to eat, residents and age from the data. The street plan is invented.
- **Taste** is a logistic choice model with a prior, asked about the pair that would teach it most. In simulation, twelve choices predict about
  79% of new pairs.

## Limits

- It says how places are built and served, not how they feel, what they cost, or whether they are safe.
- OpenStreetMap is thinner in some cities, most of all for green space in Kazakhstan. Some likeness is shared under-mapping.
- `KINDS` names twelve clusters by hand. The build prints a warning if a refresh moves one too far from its name.
- English only. The other 25 languages and right-to-left layout are not done.
