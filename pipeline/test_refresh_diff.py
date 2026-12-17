"""Unit tests for the refresh data diff and the PR gate (small in-memory fixtures; run in CI)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import data_diff as dd
import refresh_gate as gate

CFG = json.loads((Path(__file__).resolve().parent / "refresh_anomalies.json").read_text(encoding="utf-8"))


def unit(uid, bldg=1000, pop=5000, walk=50, poi=100):
    return {"name": uid.upper(), "m": {"m.bldg": bldg, "pop": pop, "walk.score": walk, "m.poi.cafe": poi, "area_km2": 2.0}}


def city(units, lines):
    return {"units": units, "lines": {lid: {"name": n, "stations": [(s, la, lo) for s, la, lo in st]}
                                      for lid, (n, st) in lines.items()}}


LINE = ("M1", [("Alpha", 40.0, 30.0), ("Beta", 40.01, 30.0), ("Gamma", 40.02, 30.0), ("Delta", 40.03, 30.0)])


def base():
    return city({f"u{i}": unit(f"u{i}") for i in range(20)}, {"l1": ("Line 1", LINE[1])})


def rules(res):
    return sorted(a["rule"] for a in res["anomalies"])


class DiffTests(unittest.TestCase):
    def test_identical_has_no_changes(self):
        r = dd.compare_city("x", base(), base(), CFG)
        self.assertEqual(r["anomalies"], [])
        self.assertFalse(dd._city_changed(r))

    def test_small_noise_is_not_an_anomaly(self):
        a = base()
        a["units"]["u1"]["m"]["m.bldg"] = 1030
        a["units"]["u2"]["m"]["m.poi.cafe"] = 110
        r = dd.compare_city("x", base(), a, CFG)
        self.assertEqual(r["anomalies"], [])
        self.assertTrue(dd._city_changed(r))
        self.assertEqual(len(r["units"]["metrics"]["m.bldg"]["changed"]), 1)

    def test_big_metric_swing_flags(self):
        a = base()
        a["units"]["u3"]["m"]["m.bldg"] = 1800   # +80%, +800
        r = dd.compare_city("x", base(), a, CFG)
        self.assertIn("neighbourhood metric swing", rules(r))

    def test_pct_swing_on_tiny_count_ignored(self):
        b = base(); a = base()
        b["units"]["u3"]["m"]["m.bldg"] = 10
        a["units"]["u3"]["m"]["m.bldg"] = 40       # +300% but only 30 buildings
        r = dd.compare_city("x", b, a, CFG)
        self.assertEqual(r["anomalies"], [])

    def test_points_metric_uses_absolute_limit(self):
        a = base()
        a["units"]["u4"]["m"]["walk.score"] = 80
        self.assertIn("neighbourhood metric swing", rules(dd.compare_city("x", base(), a, CFG)))

    def test_city_total_move(self):
        a = base()
        for u in a["units"].values():
            u["m"]["m.bldg"] = 1000 + 150   # +15% everywhere, each unit under the per-unit limit
        r = dd.compare_city("x", base(), a, CFG)
        self.assertEqual(rules(r), ["city-wide total moved"])

    def test_units_added_or_removed(self):
        a = base()
        del a["units"]["u0"]
        self.assertIn("neighbourhood removed", rules(dd.compare_city("x", base(), a, CFG)))
        a = base()
        a["units"]["new"] = unit("new")
        self.assertIn("neighbourhood added", rules(dd.compare_city("x", base(), a, CFG)))

    def test_station_vanished(self):
        a = base()
        a["lines"]["l1"]["stations"] = [s for s in a["lines"]["l1"]["stations"] if s[0] != "Beta"]
        r = dd.compare_city("x", base(), a, CFG)
        self.assertEqual(r["stations"]["removed"], ["Beta"])
        self.assertIn("station vanished", rules(r))

    def test_station_renamed_nearby_is_not_an_anomaly(self):
        a = base()
        a["lines"]["l1"]["stations"] = [("Beta Central", 40.0101, 30.0) if s[0] == "Beta" else s
                                        for s in a["lines"]["l1"]["stations"]]
        r = dd.compare_city("x", base(), a, CFG)
        self.assertEqual(r["stations"]["renamed"][0][:2], ("Beta", "Beta Central"))
        self.assertEqual(r["stations"]["removed"], [])
        self.assertNotIn("station vanished", rules(r))

    def test_station_replaced_far_away_is_vanished(self):
        a = base()
        a["lines"]["l1"]["stations"] = [("Elsewhere", 41.0, 31.0) if s[0] == "Beta" else s
                                        for s in a["lines"]["l1"]["stations"]]
        self.assertIn("station vanished", rules(dd.compare_city("x", base(), a, CFG)))

    def test_line_vanished_and_matched_by_name(self):
        a = base()
        a["lines"] = {}
        self.assertIn("line vanished", rules(dd.compare_city("x", base(), a, CFG)))
        a = base()
        a["lines"] = {"l9": a["lines"]["l1"]}      # new id, same name: not vanished
        r = dd.compare_city("x", base(), a, CFG)
        self.assertNotIn("line vanished", rules(r))

    def test_line_loses_many_stations(self):
        a = base()
        a["lines"]["l1"]["stations"] = a["lines"]["l1"]["stations"][:1]
        r = dd.compare_city("x", base(), a, CFG)
        self.assertIn("line lost stations", rules(r))

    def test_rendering_is_bounded_and_mentions_anomalies(self):
        a = base()
        a["units"]["u3"]["m"]["m.bldg"] = 1800
        res = [dd.compare_city("x", base(), a, CFG)]
        md = dd.render(res, CFG, "t", "summary", max_chars=5000)
        self.assertLess(len(md), 5000)
        self.assertIn("anomaly", md)
        self.assertIn("<details>", md)

    def test_rail_format_and_flatten(self):
        lines = dd._lines_from_rail({"lines": [{"id": "A", "name": "A1", "stations": [["S", 1.0, 2.0]]},
                                               {"id": "r1", "name": "R", "stops": [["T", 1.0, 2.0]]}]})
        self.assertEqual(lines["A"]["stations"], [("S", 1.0, 2.0)])
        self.assertEqual(lines["r1"]["stations"], [("T", 1.0, 2.0)])
        self.assertEqual(dd._flat({"a": {"b": 1, "c": "x", "d": True}, "id": 5, "l": [1]}), {"a.b": 1})

    def test_end_to_end_cli(self):
        def write(root, mult):
            (root / "atlas.json").parent.mkdir(parents=True, exist_ok=True)
            feats = [{"properties": {"id": f"u{i}", "name": f"U{i}", "urban": {"bldg": 1000 * mult}}} for i in range(5)]
            (root / "atlas.json").write_text(json.dumps({"mahalle": {"features": feats}}))
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            write(t / "b", 1); write(t / "a", 2)
            rail = t / "rail.json"; rail.write_text(json.dumps({"lines": []}))
            rc = dd.main(["--before", str(t / "b"), "--after", str(t / "a"), "--before-rail", str(rail),
                          "--after-rail", str(rail), "--out-dir", str(t / "o"), "--name", "n", "--summary-out", str(t / "s.md")])
            self.assertEqual(rc, 0)
            rep = json.loads((t / "o" / "n.json").read_text())
            self.assertTrue(any(a["rule"] == "city-wide total moved" for a in rep["anomalies"]))
            self.assertTrue((t / "o" / "n.md").exists() and (t / "s.md").exists())


class GateTests(unittest.TestCase):
    def reader(self, n):
        return lambda p: {"anomalies": [{}] * n}

    def test_clean_report_passes(self):
        ok, _, _ = gate.evaluate(["data/refresh-reports/2026-01-05.json", "data/osm/meta.json"], [], self.reader(0))
        self.assertTrue(ok)

    def test_anomaly_blocks(self):
        ok, msg, _ = gate.evaluate(["data/refresh-reports/2026-01-05.json"], [], self.reader(2))
        self.assertFalse(ok)
        self.assertIn("2 data anomalies", msg)

    def test_label_overrides(self):
        ok, _, _ = gate.evaluate(["data/refresh-reports/2026-01-05.json"], ["anomaly-reviewed"], self.reader(2))
        self.assertTrue(ok)
        ok, _, _ = gate.evaluate(["data/refresh-reports/2026-01-05.json"], ["data-anomaly"], self.reader(2))
        self.assertFalse(ok)

    def test_ack_file_overrides_only_its_own_report(self):
        f = ["data/refresh-reports/2026-01-05.json", "data/refresh-reports/2026-01-05.ack"]
        self.assertTrue(gate.evaluate(f, [], self.reader(1))[0])
        f = ["data/refresh-reports/2026-01-05.json", "data/refresh-reports/2025-12-29.ack"]
        self.assertFalse(gate.evaluate(f, [], self.reader(1))[0])

    def test_missing_report_fails(self):
        self.assertFalse(gate.evaluate(["data/osm/meta.json"], [], self.reader(0))[0])


if __name__ == "__main__":
    unittest.main()
