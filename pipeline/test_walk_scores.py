"""Errands and discovery scores (pipeline/walk_scores.py): the shape of the curves, the fixed scale, and the city ranking.
The tests on the built site need dist/ (python3 pipeline/world/w_build.py) and are skipped without it."""
import copy, gzip, json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import walk_scores as W

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"


def reach(grocery=0, cafe=0, bar=0, shops=0): return {"grocery": grocery, "cafe": cafe, "bar": bar, "shops": shops, "food": cafe + bar}


def scores(r): return W.foot(r, 5000, True)


def city(slug):
    """[(id, residents, residential, reach)] from the committed inputs."""
    walk = json.loads((ROOT / "data" / "walk" / f"{slug}.json").read_text(encoding="utf-8"))["units"]
    fc = json.loads(gzip.open(ROOT / "data" / "world" / slug / "units.geojson.gz", "rt", encoding="utf-8").read())
    return [(p["id"], p["pop"], p["res"], walk.get(p["id"], {}).get("reach")) for p in (f["properties"] for f in fc["features"])]


def write_site(root, cities):
    """The three built files the ranking reads, for {slug: [(id, pop, res, reach)]}."""
    (root / "cities.json").write_text(json.dumps({"cities": [{"slug": s} for s in cities]}))
    for s, units in cities.items():
        (root / s).mkdir(exist_ok=True)
        (root / s / "map.json").write_text(json.dumps({"u": {"id": [u[0] for u in units], "pop": [u[1] for u in units]}}))
        (root / s / "metrics.json").write_text(json.dumps({i: ({"foot": f} if (f := W.foot(r, p, res)) else {}) for i, p, res, r in units}))


class Curves(unittest.TestCase):
    def test_errands_has_diminishing_returns(self):
        e = lambda n: scores(reach(grocery=n))["errands"]
        self.assertEqual([e(0), e(2), e(7), e(20), e(23), e(96)], [0, 18, 50, 86, 90, 100])
        self.assertGreater(e(20) - e(2), 6 * (e(96) - e(23)))

    def test_discovery_levels_off_later_than_errands(self):
        s = lambda k: scores({"grocery": 7 * k, "cafe": 30 * k, "bar": 25 * k, "shops": (150 + 7) * k})
        self.assertEqual((s(1)["errands"], s(1)["discovery"]), (50, 50))
        self.assertEqual(s(4)["errands"], 94); self.assertEqual(s(4)["discovery"], 80)

    def test_scores_rise_with_every_kind_and_stay_in_range(self):
        for k in ("cafe", "bar", "shops"):
            v = [scores(reach(**{k: n}))["discovery"] for n in (0, 10, 100, 1000, 100000)]
            self.assertEqual(v, sorted(v)); self.assertLessEqual(v[-1], 33)       # no kind alone reaches the cutoff
        self.assertEqual(scores(reach(10**6, 10**6, 10**6, 10**7))["discovery"], 100)

    def test_groceries_do_not_count_as_discovery(self):
        self.assertEqual(scores(reach(grocery=80, shops=80))["discovery"], 0)
        self.assertEqual(scores(reach(grocery=5, shops=3))["discovery"], 0)       # two sources: never a negative count

    def test_a_bazaar_is_not_a_cafe_district(self):
        self.assertLess(scores(reach(20, 24, 7, 316))["discovery"], scores(reach(20, 120, 80, 282))["discovery"] - 20)

    def test_types(self):
        self.assertEqual([W.type_of(50, 50), W.type_of(50, 49), W.type_of(49, 50), W.type_of(49, 49)], list(W.TYPES))

    def test_unclassified(self):
        full = reach(50, 50, 50, 500)
        for r, pop, res in ((None, 5000, True), (full, 5000, False), (full, W.MIN_POP - 1, True), (full, None, True)):
            self.assertIsNone(W.foot(r, pop, res))
        self.assertIsNotNone(W.foot(full, W.MIN_POP, True))


class FixedScale(unittest.TestCase):
    def test_adding_a_city_leaves_every_score_unchanged(self):
        """Rank three cities, add one that beats and one that trails everything on record, rank again."""
        before = {s: city(s) for s in ("istanbul", "boston", "shymkent")}
        after = {**copy.deepcopy(before), "huge": [(f"h{i}", 9000, True, reach(5000, 9000, 9000, 90000)) for i in range(3000)],
                 "empty": [(f"e{i}", 9000, True, reach()) for i in range(3000)]}
        out = []
        for cities in (before, after):
            with tempfile.TemporaryDirectory() as d:
                write_site(Path(d), cities); table = W.build(d)
                out.append(({s: json.loads((Path(d) / s / "metrics.json").read_text()) for s in before}, {r["slug"]: r for r in table["cities"]}))
        self.assertEqual(out[0][0], out[1][0])
        for s in before: self.assertEqual(out[0][1][s], out[1][1][s])
        self.assertEqual(len(out[1][1]), 5)
        self.assertGreater(sum("foot" in m for c in out[0][0].values() for m in c.values()), 1000)


class Ranking(unittest.TestCase):
    def test_weighted_by_residents_and_without_the_unclassified(self):
        a, b = scores(reach(100, 500, 500, 5000)), scores(reach())
        r = W.city_row("x", [(9000, a), (1000, b), (5000, None)])
        self.assertEqual((r["share"]["both"], r["share"]["neither"]), (90.0, 10.0))
        self.assertEqual((r["residents"], r["classified"], r["errands"]), (15000, 10000, 90.0))

    def test_shares_always_add_up(self):
        for pops in ([1, 1, 1, 0], [1, 1, 1, 4], [333, 333, 334, 1], [7, 0, 0, 0]):
            self.assertEqual(round(10 * sum(W.shares(pops))), 1000)

    def test_a_city_without_classified_residents_is_left_out(self):
        self.assertEqual(W.order([W.city_row("x", [(100, None)])]), [])


@unittest.skipUnless((DIST / "foot.json").exists(), "needs a built dist/")
class Built(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.slugs = [c["slug"] for c in json.loads((DIST / "cities.json").read_text(encoding="utf-8"))["cities"]]
        cls.table = {r["slug"]: r for r in json.loads((DIST / "foot.json").read_text(encoding="utf-8"))["cities"]}

    def test_every_city_has_scores_types_and_shares_of_100(self):
        self.assertEqual(set(self.table), set(self.slugs)); self.assertEqual(len(self.slugs), 29)
        for s, r in self.table.items():
            self.assertEqual(round(10 * sum(r["share"].values())), 1000, s)
            self.assertEqual(sum(r["pop"].values()), r["classified"], s)
            self.assertGreater(r["units_classified"], 0, s)

    def test_published_scores_come_from_each_units_own_counts(self):
        """Recomputed one unit at a time, without the rest of the city or any other city."""
        for s in self.slugs:
            u = json.loads((DIST / s / "map.json").read_text(encoding="utf-8"))["u"]; m = json.loads((DIST / s / "metrics.json").read_text(encoding="utf-8"))
            for i, pop, res in zip(u["id"], u["pop"], u["res"]):
                self.assertEqual(m[i].get("foot"), W.foot(m[i].get("m", {}).get("reach"), pop, bool(res)), (s, i))


if __name__ == "__main__":
    unittest.main()
