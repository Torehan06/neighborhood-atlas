"""What counts as a street junction (pipeline/world/walknet.py), on small made-up street plans. Coordinates are metres."""
import sys, unittest
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent / "world"))
from walknet import junctions


def plan(*ways):
    """ways: (tags, [(x, y), ...]); the same coordinates are the same OSM node."""
    ids = {}
    return [(t if isinstance(t, dict) else {"highway": t}, [ids.setdefault(p, len(ids)) for p in pts], np.array(pts, float)) for t, pts in ways]


def n(*ways): return len(junctions(plan(*ways)))


ONE = {"highway": "secondary", "oneway": "yes"}
EAST, WEST = [(-200, 0), (0, 0), (200, 0)], [(200, 20), (0, 20), (-200, 20)]


class Junctions(unittest.TestCase):
    def test_t_junction_split_or_not(self):
        side = ("residential", [(0, 0), (0, 100)])
        self.assertEqual(n(("residential", [(-100, 0), (0, 0), (100, 0)]), side), 1)
        self.assertEqual(n(("residential", [(-100, 0), (0, 0)]), ("residential", [(0, 0), (100, 0)]), side), 1)

    def test_bend_and_split_way_are_not_junctions(self):
        self.assertEqual(n(("residential", [(-100, 0), (0, 0)]), ("residential", [(0, 0), (0, 100)])), 0)

    def test_pedestrian_street_and_through_stairs_count(self):
        street = [("residential", [(-100, y), (0, y), (100, y)]) for y in (0, 80)]
        for kind in ("pedestrian", "steps", "footway"):
            self.assertEqual(n(*street, (kind, [(0, 0), (0, 80)])), 2, kind)

    def test_dead_end_path_does_not_count_but_cul_de_sac_does(self):
        street = ("residential", [(-100, 0), (0, 0), (100, 0)])
        self.assertEqual(n(street, ("footway", [(0, 0), (0, 60)])), 0)
        self.assertEqual(n(street, ("residential", [(0, 0), (0, 60)])), 1)

    def test_divided_road_crossing_is_one(self):
        self.assertEqual(n((ONE, EAST), (ONE, WEST), ("residential", [(0, -100), (0, 0), (0, 20), (0, 120)])), 1)

    def test_u_turn_gap_is_none(self):
        self.assertEqual(n((ONE, EAST), (ONE, WEST), ("residential", [(0, 0), (0, 20)])), 0)

    def test_road_that_divides_is_none(self):
        self.assertEqual(n(("secondary", [(-200, 0), (0, 0)]), (ONE, [(0, 0), (20, 6), (200, 6)]), (ONE, [(200, -6), (20, -6), (0, 0)])), 0)

    def test_roundabout_is_one(self):
        ring = [(20, 0), (0, 20), (-20, 0), (0, -20), (20, 0)]
        arms = [("residential", [p, (p[0] * 8, p[1] * 8)]) for p in ring[:4]]
        self.assertEqual(n(({"highway": "residential", "junction": "roundabout"}, ring), *arms), 1)

    def test_separate_sidewalks_change_nothing(self):
        roads = [("residential", [(-150, 0), (0, 0), (150, 0)]), ("residential", [(0, -150), (0, 0), (0, 150)])]
        for tags in ({"highway": "footway", "footway": "sidewalk"}, {"highway": "footway"}):
            walks = [(tags, [(-150, y), (-7, y), (7, y), (150, y)]) for y in (7, -7)] + [(tags, [(x, -150), (x, -7), (x, 7), (x, 150)]) for x in (7, -7)]
            self.assertEqual(n(*roads, *walks), 1)

    def test_path_ending_on_a_sidewalk_still_meets_the_street(self):
        """The same path counts the same whether or not the city's sidewalks are mapped."""
        roads = [("residential", [(-150, y), (0, y), (150, y)]) for y in (0, 100)]
        walks = [({"highway": "footway", "footway": "sidewalk"}, [(-150, y), (0, y), (150, y)]) for y in (6, 94)]
        self.assertEqual(n(*roads, ("footway", [(0, 0), (0, 100)])), 2)
        self.assertEqual(n(*roads, *walks, ("footway", [(0, 6), (0, 94)])), 2)

    def test_private_and_motorway_left_out(self):
        self.assertEqual(n(("residential", [(-100, 0), (0, 0), (100, 0)]), ({"highway": "residential", "access": "private"}, [(0, 0), (0, 90)])), 0)
        self.assertEqual(n(("motorway", [(-100, 0), (0, 0), (100, 0)]), ("residential", [(0, 0), (0, 90)])), 0)

    def test_bridge_is_not_a_junction(self):
        self.assertEqual(n(("residential", [(-100, 0), (100, 0)]), ("residential", [(0, -100), (0, 100)])), 0)


if __name__ == "__main__":
    unittest.main()
