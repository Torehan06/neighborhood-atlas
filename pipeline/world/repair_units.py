"""Make every polygon in data/world/<slug>/units.geojson.gz valid (issue #79).

The build (w_build.load_city) already runs each source geometry through common.ensure_valid_polygonal;
this script applies that exact repair to the committed sources, so the built output does not change.
Only invalid features are touched: ids, properties, feature order and the JSON layout stay as written
by wcommon.save_units, and the gzip is deterministic (mtime=0). Rerunnable: a clean source is a no-op.

    python pipeline/world/repair_units.py            # repair in place
    python pipeline/world/repair_units.py --check    # report only, exit 1 if any source is invalid
"""
import json, sys
from pathlib import Path
import shapely
from shapely.geometry import shape

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
from wcommon import ROOT, read_gz, write_gz
from common import ensure_valid_polygonal


def repair_collection(fc):
    """Repair invalid features in place. Returns [(id, area_change)] for each repaired feature."""
    done = []
    for f in fc["features"]:
        old = shape(f["geometry"])
        if old.is_valid:
            continue
        new_geom = ensure_valid_polygonal(old)
        new = shape(new_geom)
        assert new.is_valid and new.geom_type in ("Polygon", "MultiPolygon") and not new.is_empty, f["properties"]["id"]
        # what the build makes of the old source must equal what it makes of the repaired source
        again = shape(ensure_valid_polygonal(new))
        assert shapely.symmetric_difference(new, again).area <= 1e-9, f["properties"]["id"]
        f["geometry"] = new_geom
        done.append((f["properties"]["id"], shapely.symmetric_difference(new, shapely.make_valid(old)).area))
    return done


def main(check=False):
    bad = 0
    for gz in sorted((ROOT / "data" / "world").glob("*/units.geojson.gz")):
        fc = json.loads(read_gz(gz))
        done = repair_collection(fc)
        if not done:
            continue
        bad += len(done)
        print(f"{gz.parent.name}: {len(done)} invalid" + ("" if check else " -> repaired"))
        if not check:
            write_gz(gz, json.dumps(fc, ensure_ascii=False, separators=(",", ":")))
    return 1 if (check and bad) else 0


if __name__ == "__main__":
    sys.exit(main("--check" in sys.argv))
