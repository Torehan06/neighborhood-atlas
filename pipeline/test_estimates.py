"""The checker behind check_estimates.py must accept the current descriptions and reject misplaced ones.

Needs data/build/base.json (01_base.py) and data/rail.json (osm_rail.py)."""
import unittest
from common import *
from check_estimates import check, check_text, load_places


class Estimates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = load_json(BUILD / "base.json")
        cls.rail = load_json(ROOT / "data" / "rail.json")
        cls.areas = load_json(ROOT / "data" / "ankara" / "areas.json")["areas"]
        cls.polys, cls.places = load_places(cls.base, cls.rail, cls.areas)

    def errs(self, uid, text): return check_text(text, self.polys[uid], self.places)

    def test_current_file_is_clean(self):
        n, errs = check(ROOT / "data" / "estimates.psv", self.base, self.rail, self.areas)
        self.assertEqual(errs, [])
        self.assertGreater(n, 380)

    def test_wrong_part_of_the_city(self):
        for uid, text, place in [
            ("altindag-karacaoren", "Northern fringe, Siteler workshops nearby", "Siteler"),
            ("etimesgut-fatihsultan", "Newer sites in greater Eryaman", "Eryaman"),
            ("mamak-aksemsettin", "Newer blocks near Dikimevi side", "Dikimevi"),
            ("yenimahalle-serhat", "Towers near İvedik and Ankamall", "Ankamall"),
        ]:
            with self.subTest(text):
                e = self.errs(uid, text)
                self.assertEqual(len(e), 1, e)
                self.assertIn(place, e[0])

    def test_right_place_passes(self):
        self.assertEqual(self.errs("yenimahalle-gazi", "Ankamall, state land and a little housing"), [])
        self.assertEqual(self.errs("etimesgut-eryaman", "Eryaman's older blocks near Eryaman 5 station"), [])

    def test_unknown_place_is_an_error(self):
        self.assertTrue(self.errs("mamak-kayas", "Apartments near Nowhereköy, quiet"))
        self.assertTrue(self.errs("mamak-kayas", "Çıkmazköy side apartments, quiet"))


if __name__ == "__main__":
    unittest.main()
