# Station ownership

Transit Reach owns the station inventory. Files in data/network and data/reach/v2
are generated mirrors. The visible exclusion list is data/network/pending.json.
Use matching PR branch names on both repositories. From this checkout run

    python3 pipeline/station_sync.py ../transit-reach --update
    python3 pipeline/world/w_measure.py istanbul
    python3 pipeline/world/w_build.py
    python3 pipeline/verify_build.py --update
    python3 pipeline/station_sync.py ../transit-reach

The measurement step uses the same cached buildings, bus, street, park, place
and POI snapshots as the original city build. An ordinary build needs only the
committed measures. Istanbul rail.json holds track geometry. The world build
joins active station IDs through the shared routes and generates both map files.
Stations without a route get a marker without an invented line. M12 also
carries two display-only points. Neither is passed to the measurement or
walking engine. v1 remains available at its original URL.

M12 opening status and transfers come from [Metro İstanbul](https://www.metro.istanbul/Hatlarimiz/HatDetay?hat=M12).
Station locations and tracks © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)
(ODbL), Geofabrik Turkey 2026-12-19, relations 23131333 and 23131334.

On scheduled drift, the parity check stays red. A separate job stages a validated
mirror update on a review branch and attempts to create a draft PR. If the
repository disallows Actions-created PRs, the job summary links to the branch.
Regenerate the residential measures and checksums before merging. No automatic
merge, deployment or changes to repository permissions are involved.
