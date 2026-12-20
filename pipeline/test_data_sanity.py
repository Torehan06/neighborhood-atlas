"""Comprehensive data sanity tests for elections, officials/rosters, geometries, and joins.

Reads built outputs from ATLAS_SITE_DIR (default: dist/ if built, else site/) and
committed world source inputs from data/world/. Known upstream data issues are tracked
with GitHub issue links, guarded against regressions, and paired with expectedFailure
strict tests so CI fails on any new bad data while pointing directly to open issues.
"""
from collections import Counter, defaultdict
import gzip
import json
import os
from pathlib import Path
import re
import unittest
from urllib.parse import urlsplit

import shapely
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parent.parent
DATA_WORLD = ROOT / "data" / "world"

ISSUE_TURNOUT = "https://github.com/Torehan06/neighborhood-atlas/issues/75"
ISSUE_COUNTS = "https://github.com/Torehan06/neighborhood-atlas/issues/76"
ISSUE_BOSTON_URL = "https://github.com/Torehan06/neighborhood-atlas/issues/77"
ISSUE_PROFILE_CASE = "https://github.com/Torehan06/neighborhood-atlas/issues/78"
ISSUE_RAW_GEOM = "https://github.com/Torehan06/neighborhood-atlas/issues/79"
ISSUE_DUP_HANDLE = "https://github.com/Torehan06/neighborhood-atlas/issues/80"

RESERVED_HANDLES = {
    "search", "home", "intent", "share", "explore", "hashtag",
    "i", "twitter", "x", "status", "tos", "privacy",
}
HANDLE_RE = re.compile(r"^[A-Za-z0-9_]{1,15}$")
SINGLE_HOLDER_RE = re.compile(
    r"\b(mayor|governor|vali|kaymakam|muhtar|president|premier|prime minister|"
    r"alcalde|sindaco|bürgermeister|burgemeester|maire|akim|finansborgarråd|"
    r"council leader|leader of)\b",
    re.I,
)
MULTI_EXCLUSION_RE = re.compile(
    r"\b(deputy|vice|assistant|council member|assembly|parliament|tbmm|"
    r"candidate|former|party leader|party chair|secretary general|spokesperson|"
    r"co-spokesperson|co-chair)\b",
    re.I,
)

# Exact known upstream anomalies linked to open GitHub issues:
KNOWN_TURNOUT_CITY_CONTESTS = {
    ("berlin", "agh16"): 12,
    ("berlin", "bt17"): 46,
    ("berlin", "bvv16"): 8,
    ("berlin", "ve17"): 19,
    ("milan", "eu04"): 1,
    ("milan", "eu09"): 1,
    ("milan", "pol06"): 1,
    ("milan", "pol08"): 1,
    ("milan", "pol13"): 1,
    ("milan", "pol18"): 1,
    ("milan", "pol22"): 1,
    ("milan", "ref16"): 1,
    ("milan", "reg18"): 1,
    ("stockholm", "rd10"): 1,
}
KNOWN_UNIT_COUNT_MISMATCHES = {
    ("ankara", "yenimahalle-yenibati", "2009yerel"),
    ("istanbul", "kadikoy-caferaga", "2009yerel"),
}
KNOWN_DISTRICT_COUNT_MISMATCHES = {
    ("ankara", "Sincan", "2002"),
    ("ankara", "Çankaya", "1995"),
    ("istanbul", "Adalar", "1999"),
    ("istanbul", "Tuzla", "1995"),
}
KNOWN_ARCHIVE_CAST_GT_REG = {
    ("madrid", "11.json", "1995 · Regional Assembly", "104"),
}
KNOWN_BAD_URLS = {
    ("boston", "seats.json", "State legislature · Second Suffolk District",
     "https://malegislature.gov/Legislators/Profile/L M0"),
}
KNOWN_PROFILE_ORPHANS = {
    ("istanbul", "articles", "Mesut Kösedağı"),
}
KNOWN_DUP_ACCOUNT_OFFICE = {
    ("en:Adriano Espaillat", "repespaillat"),
    ("en:Brian Fitzpatrick (American politician)", "repbrianfitz"),
    ("en:Danny Davis (Illinois politician)", "repdannydavis"),
    ("en:Delia Ramirez", "repdeliaramirez"),
    ("en:Dwight Evans (politician)", "repdwightevans"),
    ("en:George Latimer (New York politician)", "repglatimer"),
    ("en:George T. Whitesides", "rep_whitesides"),
    ("en:Gregory Meeks", "repgregorymeeks"),
    ("en:Hakeem Jeffries", "repjeffries"),
    ("en:Jake Auchincloss", "repauchincloss"),
    ("en:Jerry Nadler", "repjerrynadler"),
    ("en:Jimmy Gomez", "repjimmygomez"),
    ("en:Judy Chu", "repjudychu"),
    ("en:Julia Brownley", "repbrownley"),
    ("en:Katherine Clark", "repkclark"),
    ("en:Kevin Mullin", "repkevinmullin"),
    ("en:Mary Gay Scanlon", "repmgs"),
    ("en:Mike Quigley", "repmikequigley"),
    ("en:Nancy Pelosi", "speakerpelosi"),
    ("en:Nanette Barragán", "repbarragan"),
    ("en:Raja Krishnamoorthi", "congressmanraja"),
    ("en:Robin Kelly", "reprobinkelly"),
    ("en:Stephen Lynch (politician)", "repstephenlynch"),
}


def resolve_site_dir():
    env = os.environ.get("ATLAS_SITE_DIR")
    if env:
        return (ROOT / env).resolve() if not os.path.isabs(env) else Path(env)
    dist = ROOT / "dist"
    if (dist / "cities.json").exists():
        return dist
    return ROOT / "site"


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def is_valid_http_url(url):
    if not isinstance(url, str) or not url.strip():
        return False
    if re.search(r'[\s<>"\\]', url):
        return False
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    return parts.scheme in ("http", "https") and bool(parts.hostname) and "." in parts.hostname


def load_city_atlas(site_dir, slug):
    path = site_dir / ("atlas.json" if slug == "ankara" else f"{slug}/atlas.json")
    data = load_json(path)
    key = "mahalle" if slug == "ankara" else "units"
    feats = data[key]["features"]
    dists = (data.get("districts") or {}).get("features", [])
    return feats, dists


class DataSanityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.site = resolve_site_dir()
        cls.cities_meta = load_json(cls.site / "cities.json")
        cls.cities = [c["slug"] for c in cls.cities_meta["cities"]]
        cls.atlases = {}
        for slug in cls.cities:
            cls.atlases[slug] = load_city_atlas(cls.site, slug)

    # ------------------------------------------------------------------ Elections
    def test_elections_shares_valid_and_add_up(self):
        for slug in self.cities:
            el_path = self.site / ("elections.json" if slug == "ankara" else f"{slug}/elections.json")
            if el_path.exists():
                el = load_json(el_path)
                for uid, races in el.get("m", {}).items():
                    for eid, row in races.items():
                        shares = row[2]
                        self.assertTrue(shares, f"{slug}/{uid}/{eid}: empty shares")
                        for party, val in shares.items():
                            self.assertIsNotNone(val, f"{slug}/{uid}/{eid}/{party}: None share")
                            self.assertTrue(0 <= val <= 100, f"{slug}/{uid}/{eid}/{party}: {val}")
                        total = sum(shares.values())
                        self.assertTrue(
                            95.0 <= total <= 101.0,
                            f"{slug}/{uid}/{eid}: share sum {total:.2f} outside [95, 101]",
                        )
            de_path = self.site / slug / "district_elections.json"
            if de_path.exists():
                de = load_json(de_path)
                for dist, races in de.get("districts", {}).items():
                    for eid, row in races.items():
                        shares = row[2]
                        self.assertTrue(shares, f"{slug}/{dist}/{eid}: empty district shares")
                        for party, val in shares.items():
                            self.assertTrue(0 <= val <= 100, f"{slug}/{dist}/{eid}/{party}: {val}")
                        total = sum(shares.values())
                        self.assertTrue(
                            95.0 <= total <= 102.0,
                            f"{slug}/{dist}/{eid}: district share sum {total:.2f}",
                        )

    def test_elections_no_negative_counts(self):
        for slug in self.cities:
            el_path = self.site / ("elections.json" if slug == "ankara" else f"{slug}/elections.json")
            if el_path.exists():
                el = load_json(el_path)
                for uid, races in el.get("m", {}).items():
                    for eid, row in races.items():
                        if row[1] is not None:
                            self.assertGreaterEqual(row[1], 0, f"{slug}/{uid}/{eid}: neg reg {row[1]}")
                for uid, races in el.get("counts", {}).items():
                    for eid, rec in races.items():
                        for k in ("valid", "cast", "listed", "boxes"):
                            if rec.get(k) is not None:
                                self.assertGreaterEqual(rec[k], 0, f"{slug}/{uid}/{eid}/{k}: {rec[k]}")
                        for p, v in rec.get("votes", {}).items():
                            self.assertGreaterEqual(v, 0, f"{slug}/{uid}/{eid}/{p}: {v}")
            ce_path = self.site / slug / "city_elections.json"
            if ce_path.exists():
                for i, rec in enumerate(load_json(ce_path)):
                    for k in ("valid", "cast", "listed"):
                        if rec.get(k) is not None:
                            self.assertGreaterEqual(rec[k], 0, f"{slug}/city_el[{i}]/{k}")
                    for p, v in rec.get("votes", {}).items():
                        self.assertGreaterEqual(v, 0, f"{slug}/city_el[{i}]/{p}")
            de_path = self.site / slug / "district_elections.json"
            if de_path.exists():
                de = load_json(de_path)
                for dist, races in de.get("districts", {}).items():
                    for eid, row in races.items():
                        if row[1] is not None:
                            self.assertGreaterEqual(row[1], 0, f"{slug}/{dist}/{eid}: neg reg")
                for dist, races in de.get("counts", {}).items():
                    for eid, rec in races.items():
                        for k in ("valid", "cast", "listed", "boxes"):
                            if rec.get(k) is not None:
                                self.assertGreaterEqual(rec[k], 0, f"{slug}/{dist}/{eid}/{k}")
                        for p, v in rec.get("votes", {}).items():
                            self.assertGreaterEqual(v, 0, f"{slug}/{dist}/{eid}/{p}")
            arch_dir = self.site / slug / "archive"
            if arch_dir.exists():
                for af in sorted(arch_dir.glob("*.json")):
                    for ev, payload in load_json(af).items():
                        for sec, (reg, cast, valid, counts) in payload.get("sections", {}).items():
                            self.assertGreaterEqual(reg, 0, f"{slug}/{af.name}/{ev}/{sec}: reg")
                            self.assertGreaterEqual(cast, 0, f"{slug}/{af.name}/{ev}/{sec}: cast")
                            self.assertGreaterEqual(valid, 0, f"{slug}/{af.name}/{ev}/{sec}: valid")
                            for p, v in counts.items():
                                self.assertGreaterEqual(v, 0, f"{slug}/{af.name}/{ev}/{sec}/{p}")

    def test_elections_years_plausible(self):
        for slug in self.cities:
            el_path = self.site / ("elections.json" if slug == "ankara" else f"{slug}/elections.json")
            if el_path.exists():
                el = load_json(el_path)
                for e in el.get("elections", []):
                    if e.get("year") is not None:
                        self.assertTrue(1950 <= e["year"] <= 2026, f"{slug}/{e['id']}: year {e['year']}")
                    if e.get("date") is not None:
                        self.assertTrue(1950 <= e["date"] <= 2027, f"{slug}/{e['id']}: date {e['date']}")
            ce_path = self.site / slug / "city_elections.json"
            if ce_path.exists():
                for i, rec in enumerate(load_json(ce_path)):
                    self.assertTrue(1950 <= rec["year"] <= 2026, f"{slug}/city_el[{i}]: {rec['year']}")
            de_path = self.site / slug / "district_elections.json"
            if de_path.exists():
                for e in load_json(de_path).get("elections", []):
                    self.assertTrue(1950 <= e["year"] <= 2026, f"{slug}/dist_el/{e['id']}: {e['year']}")
            arch_dir = self.site / slug / "archive"
            if arch_dir.exists():
                for af in sorted(arch_dir.glob("*.json")):
                    for ev in load_json(af):
                        m = re.match(r"^(19\d\d|20\d\d)\b", ev)
                        self.assertIsNotNone(m, f"{slug}/{af.name}: missing year in '{ev}'")
                        self.assertTrue(1950 <= int(m.group(1)) <= 2026, f"{slug}/{af.name}: {ev}")

    def _collect_turnout_anomalies(self):
        bad = []
        for slug in self.cities:
            el_path = self.site / ("elections.json" if slug == "ankara" else f"{slug}/elections.json")
            if el_path.exists():
                el = load_json(el_path)
                for uid, races in el.get("m", {}).items():
                    for eid, row in races.items():
                        t = row[0]
                        if t is not None and not (0 <= t <= 100):
                            bad.append((slug, eid, uid, t))
            de_path = self.site / slug / "district_elections.json"
            if de_path.exists():
                for dist, races in load_json(de_path).get("districts", {}).items():
                    for eid, row in races.items():
                        t = row[0]
                        if t is not None and not (0 <= t <= 100):
                            bad.append((slug, eid, dist, t))
        return bad

    def test_elections_turnout_in_range_no_new_regressions(self):
        counts = Counter((slug, eid) for slug, eid, _, _ in self._collect_turnout_anomalies())
        for (slug, eid), cnt in counts.items():
            allowed = KNOWN_TURNOUT_CITY_CONTESTS.get((slug, eid), 0)
            self.assertLessEqual(
                cnt, allowed,
                f"New turnout>100 or <0 anomaly in {slug}/{eid}: {cnt} > {allowed} (see {ISSUE_TURNOUT})",
            )

    @unittest.expectedFailure
    def test_elections_turnout_strict_known_issue_75(self):
        """Strict turnout in [0, 100] check — fails on known data tracked in issue #75."""
        bad = self._collect_turnout_anomalies()
        self.assertEqual(bad, [], f"See {ISSUE_TURNOUT}: {len(bad)} turnout anomalies")

    def _collect_count_mismatches(self):
        bad = []
        for slug in self.cities:
            el_path = self.site / ("elections.json" if slug == "ankara" else f"{slug}/elections.json")
            if el_path.exists():
                el = load_json(el_path)
                for uid, races in el.get("counts", {}).items():
                    for eid, rec in races.items():
                        base = rec.get("listed") if rec.get("listed") is not None else rec.get("valid")
                        if rec.get("cast") is not None and rec.get("valid") is not None and rec["cast"] < rec["valid"]:
                            bad.append(("unit_cast_lt_valid", slug, uid, eid))
                        if base is not None and sum(rec["votes"].values()) != base:
                            bad.append(("unit_sum", slug, uid, eid))
            ce_path = self.site / slug / "city_elections.json"
            if ce_path.exists():
                for i, rec in enumerate(load_json(ce_path)):
                    base = rec.get("listed") if rec.get("listed") is not None else rec.get("valid")
                    if rec.get("cast") is not None and rec.get("valid") is not None and rec["cast"] < rec["valid"]:
                        bad.append(("city_cast_lt_valid", slug, str(i), str(rec.get("year"))))
                    if base is not None and sum(rec["votes"].values()) != base:
                        bad.append(("city_sum", slug, str(i), str(rec.get("year"))))
            de_path = self.site / slug / "district_elections.json"
            if de_path.exists():
                for dist, races in load_json(de_path).get("counts", {}).items():
                    for eid, rec in races.items():
                        base = rec.get("listed") if rec.get("listed") is not None else rec.get("valid")
                        if rec.get("cast") is not None and rec.get("valid") is not None and rec["cast"] < rec["valid"]:
                            bad.append(("dist_cast_lt_valid", slug, dist, eid))
                        if base is not None and sum(rec["votes"].values()) != base:
                            bad.append(("dist_sum", slug, dist, eid))
            arch_dir = self.site / slug / "archive"
            if arch_dir.exists():
                for af in sorted(arch_dir.glob("*.json")):
                    for ev, payload in load_json(af).items():
                        for sec, (reg, cast, valid, counts) in payload.get("sections", {}).items():
                            if valid > cast:
                                bad.append(("arch_valid_gt_cast", slug, af.name, f"{ev}:{sec}"))
                            if sum(counts.values()) > valid:
                                bad.append(("arch_sum_gt_valid", slug, af.name, f"{ev}:{sec}"))
                            if reg > 0 and cast > reg:
                                bad.append(("arch_cast_gt_reg", slug, af.name, ev, sec))
        return bad

    def test_elections_totals_add_up_no_new_regressions(self):
        unexpected = []
        for item in self._collect_count_mismatches():
            kind = item[0]
            if kind == "unit_sum" and item[1:] in KNOWN_UNIT_COUNT_MISMATCHES:
                continue
            if kind == "dist_sum" and item[1:] in KNOWN_DISTRICT_COUNT_MISMATCHES:
                continue
            if kind == "arch_cast_gt_reg" and item[1:] in KNOWN_ARCHIVE_CAST_GT_REG:
                continue
            unexpected.append(item)
        self.assertEqual(unexpected, [], f"New election count mismatches (see {ISSUE_COUNTS}): {unexpected[:5]}")

    @unittest.expectedFailure
    def test_elections_totals_strict_known_issue_76(self):
        """Strict vote-count & cast<=registered check — fails on known data tracked in issue #76."""
        bad = self._collect_count_mismatches()
        self.assertEqual(bad, [], f"See {ISSUE_COUNTS}: {bad}")

    # ------------------------------------------------------- Officials & Rosters
    def test_officials_no_duplicate_person_per_seat(self):
        officials = load_json(self.site / "officials.json")
        for slug, data in officials.items():
            buckets = [("city", data.get("city", []))]
            buckets += [(f"group:{g}", recs) for g, recs in data.get("groups", {}).items()]
            buckets += [(f"unit:{u}", recs) for u, recs in data.get("units", {}).items()]
            sp = self.site / slug / "seats.json"
            if sp.exists():
                sd = load_json(sp)
                buckets.append(("seats.city", sd.get("city", [])))
                for uid, matches in sd.get("units", {}).items():
                    seat_ids = [s for s, _ in matches]
                    self.assertEqual(len(seat_ids), len(set(seat_ids)), f"{slug}/seats.units/{uid} duplicate seat")
            for scope, recs in buckets:
                seen = Counter()
                for r in recs:
                    name = (r.get("name") or "").strip()
                    role = (r.get("role") or "").strip()
                    self.assertTrue(name, f"{slug}/{scope}: empty official name")
                    self.assertTrue(role, f"{slug}/{scope}: empty official role for {name}")
                    seen[(role.casefold(), name.casefold())] += 1
                dups = {k: v for k, v in seen.items() if v > 1}
                self.assertEqual(dups, {}, f"{slug}/{scope}: duplicate person per seat {dups}")

    def test_officials_handles_valid(self):
        profiles = load_json(self.site / "profiles.json")
        handles = []
        for k, rec in profiles.get("accounts", {}).items():
            handles.append((f"profiles.accounts[{k}]", rec[0] if isinstance(rec, list) else rec))
        for k, h in profiles.get("offices", {}).items():
            handles.append((f"profiles.offices[{k}]", h))
        for sec in ("local", "institutions", "localOffices"):
            for slug, mapping in profiles.get(sec, {}).items():
                for k, h in mapping.items():
                    handles.append((f"profiles.{sec}[{slug}][{k}]", h))
        for slug, units in load_json(self.site / "place-accounts.json").items():
            for uid, rows in units.items():
                for row in rows:
                    handles.append((f"place-accounts[{slug}][{uid}][{row[0]}]", row[4]))
        for qid, h in load_json(self.site / "place-wikidata.json").items():
            handles.append((f"place-wikidata[{qid}]", h))
        for where, h in handles:
            self.assertIsInstance(h, str, f"{where}: handle not str")
            self.assertRegex(h, HANDLE_RE, f"{where}: invalid handle {h!r}")
            self.assertNotIn(h.lower(), RESERVED_HANDLES, f"{where}: reserved handle {h!r}")

    def _collect_bad_urls(self):
        bad = []
        officials = load_json(self.site / "officials.json")
        for slug, data in officials.items():
            for scope, recs in [("city", data.get("city", []))] + list(data.get("groups", {}).items()) + list(data.get("units", {}).items()):
                for r in recs:
                    if r.get("url") and not is_valid_http_url(r["url"]):
                        bad.append((slug, "officials.json", f"{scope}:{r.get('name')}", r["url"]))
        for sp in sorted(self.site.glob("*/seats.json")):
            slug = sp.parent.name
            sd = load_json(sp)
            for r in sd.get("city", []):
                if r.get("url") and not is_valid_http_url(r["url"]):
                    bad.append((slug, "seats.json", r.get("name"), r["url"]))
            for sid, r in sd.get("seats", {}).items():
                if r.get("url") and not is_valid_http_url(r["url"]):
                    bad.append((slug, "seats.json", sid, r["url"]))
        for wiki_key, urls in load_json(self.site / "official-sites.json").items():
            for u in urls:
                if not is_valid_http_url(u):
                    bad.append(("global", "official-sites.json", wiki_key, u))
        for wf in sorted(self.site.glob("*/websites.json")):
            slug = wf.parent.name
            for uid, rows in load_json(wf).items():
                for row in rows:
                    if not is_valid_http_url(row[4]):
                        bad.append((slug, "websites.json", f"{uid}:{row[0]}", row[4]))
        for slug in self.cities:
            ce = self.site / slug / "city_elections.json"
            if ce.exists():
                for i, r in enumerate(load_json(ce)):
                    if r.get("url") and not is_valid_http_url(r["url"]):
                        bad.append((slug, "city_elections.json", str(i), r["url"]))
            de = self.site / slug / "district_elections.json"
            if de.exists():
                dd = load_json(de)
                if dd.get("source_url") and not is_valid_http_url(dd["source_url"]):
                    bad.append((slug, "district_elections.json", "source_url", dd["source_url"]))
                for e in dd.get("elections", []):
                    if e.get("url") and not is_valid_http_url(e["url"]):
                        bad.append((slug, "district_elections.json", e["id"], e["url"]))
        return bad

    def test_officials_urls_valid_no_new_regressions(self):
        unexpected = [x for x in self._collect_bad_urls() if x not in KNOWN_BAD_URLS]
        self.assertEqual(unexpected, [], f"Invalid URLs found (see {ISSUE_BOSTON_URL}): {unexpected}")

    @unittest.expectedFailure
    def test_officials_urls_strict_known_issue_77(self):
        """Strict URL format check — fails on Boston seat URL tracked in issue #77."""
        bad = self._collect_bad_urls()
        self.assertEqual(bad, [], f"See {ISSUE_BOSTON_URL}: {bad}")

    def test_officials_no_current_holder_conflicts(self):
        officials = load_json(self.site / "officials.json")
        conflicts = []
        for slug, data in officials.items():
            buckets = [("city", "city", data.get("city", []))]
            buckets += [("group", g, recs) for g, recs in data.get("groups", {}).items()]
            buckets += [("unit", u, recs) for u, recs in data.get("units", {}).items()]
            for scope, key, recs in buckets:
                by_role = defaultdict(list)
                for r in recs:
                    role = (r.get("role") or "").strip()
                    name = (r.get("name") or "").strip()
                    if r.get("kayyum") and r["kayyum"].get("elected_mayor") == name:
                        conflicts.append((slug, scope, key, role, "kayyum == elected_mayor"))
                    by_role[role].append(name)
                for role, names in by_role.items():
                    if len(names) > 1 and SINGLE_HOLDER_RE.search(role) and not MULTI_EXCLUSION_RE.search(role):
                        conflicts.append((slug, scope, key, role, names))
        self.assertEqual(conflicts, [], f"Current-holder conflicts: {conflicts}")

    # --------------------------------------------------------------- Geo & Joins
    def test_geo_built_geometries_valid(self):
        for slug in self.cities:
            feats, dists = self.atlases[slug]
            for f in feats:
                uid = f["properties"]["id"]
                g = shape(f["geometry"])
                self.assertFalse(g.is_empty, f"{slug}/{uid}: empty geometry")
                self.assertGreater(g.area, 0, f"{slug}/{uid}: zero area")
                self.assertTrue(g.is_valid, f"{slug}/{uid}: {shapely.is_valid_reason(g)}")
                minx, miny, maxx, maxy = g.bounds
                self.assertTrue(-180 <= minx <= maxx <= 180 and -90 <= miny <= maxy <= 90, f"{slug}/{uid}: oob")
            for df in dists:
                g = shape(df["geometry"])
                self.assertFalse(g.is_empty, f"{slug} district {df['properties'].get('name')}: empty")
                self.assertTrue(g.is_valid, f"{slug} district {df['properties'].get('name')}: {shapely.is_valid_reason(g)}")

    def _count_raw_invalid_geoms(self):
        counts = Counter()
        for gz in sorted(DATA_WORLD.glob("*/units.geojson.gz")):
            slug = gz.parent.name
            fc = json.loads(gzip.open(gz, "rt", encoding="utf-8").read())
            for f in fc["features"]:
                if not shape(f["geometry"]).is_valid:
                    counts[slug] += 1
        return counts

    def test_geo_raw_units_valid(self):
        """Every committed units.geojson.gz polygon is valid (repair with pipeline/world/repair_units.py)."""
        counts = self._count_raw_invalid_geoms()
        self.assertEqual(dict(counts), {}, f"Invalid raw geometry (see {ISSUE_RAW_GEOM}): {dict(counts)}")

    def test_geo_unique_ids(self):
        slugs = [c["slug"] for c in self.cities_meta["cities"]]
        self.assertEqual(len(slugs), len(set(slugs)), "Duplicate city slugs in cities.json")
        for slug in self.cities:
            feats, dists = self.atlases[slug]
            ids = [f["properties"]["id"] for f in feats]
            self.assertEqual(len(ids), len(set(ids)), f"{slug}: duplicate unit IDs")
            dnames = [d["properties"]["name"] for d in dists]
            self.assertEqual(len(dnames), len(set(dnames)), f"{slug}: duplicate district names")

    def test_joins_elections_resolve(self):
        for slug in self.cities:
            feats, _ = self.atlases[slug]
            id_set = {f["properties"]["id"] for f in feats}
            groups = {f["properties"].get("district" if slug == "ankara" else "group") for f in feats}
            el_path = self.site / ("elections.json" if slug == "ankara" else f"{slug}/elections.json")
            if el_path.exists():
                el = load_json(el_path)
                contests = {e["id"] for e in el.get("elections", [])}
                self.assertTrue(set(el.get("m", {})) <= id_set, f"{slug}: orphan elections.m unit IDs")
                self.assertTrue(set(el.get("d", {})) <= id_set, f"{slug}: orphan elections.d unit IDs")
                self.assertTrue(set(el.get("counts", {})) <= id_set, f"{slug}: orphan elections.counts unit IDs")
                for uid, races in el.get("m", {}).items():
                    self.assertTrue(set(races) <= contests, f"{slug}/{uid}: unknown contest ID")
            de_path = self.site / slug / "district_elections.json"
            if de_path.exists():
                de = load_json(de_path)
                self.assertEqual(set(de.get("districts", {})), groups, f"{slug}: district_elections groups mismatch")

    def test_joins_places_resolve(self):
        place_accounts = load_json(self.site / "place-accounts.json")
        place_wikidata = load_json(self.site / "place-wikidata.json")
        place_counts = load_json(self.site / "places" / "counts.json")
        self.assertEqual(set(place_accounts), set(self.cities))
        self.assertEqual(set(place_counts), set(self.cities))
        seen_qids = set()
        for slug in self.cities:
            feats, _ = self.atlases[slug]
            id_set = {f["properties"]["id"] for f in feats}
            places = load_json(self.site / slug / "places.json")
            areas = load_json(self.site / slug / "place-areas.json")["areas"]
            websites = load_json(self.site / slug / "websites.json")
            self.assertEqual(set(areas), id_set, f"{slug}: place-areas keys mismatch")
            self.assertTrue(set(places) <= id_set, f"{slug}: orphan places unit IDs")
            self.assertTrue(set(websites) <= set(places), f"{slug}: orphan websites unit IDs")
            self.assertTrue(set(place_accounts[slug]) <= set(places), f"{slug}: orphan place-accounts unit IDs")
            self.assertEqual(place_counts[slug], dict(Counter(r[1] for rows in places.values() for r in rows)))
            for uid, rows in places.items():
                keys = {tuple(r[:4]) for r in rows}
                for wrow in websites.get(uid, []):
                    self.assertIn(tuple(wrow[:4]), keys, f"{slug}/{uid}: website row missing from places.json")
                for arow in place_accounts[slug].get(uid, []):
                    self.assertIn(tuple(arow[:4]), keys, f"{slug}/{uid}: account row missing from places.json")
                for r in rows:
                    if len(r) > 5 and r[5] in place_wikidata:
                        seen_qids.add(r[5])
        self.assertEqual(seen_qids, set(place_wikidata), "Orphan QIDs in place-wikidata.json")

    def _collect_profile_orphans(self):
        officials = load_json(self.site / "officials.json")
        profiles = load_json(self.site / "profiles.json")
        orphans = []
        for slug in self.cities:
            data = officials[slug]
            names = set()
            for b in [data.get("city", [])] + list(data.get("groups", {}).values()) + list(data.get("units", {}).values()):
                for r in b:
                    if r.get("name"):
                        names.add(r["name"])
                    if r.get("kayyum", {}).get("elected_mayor"):
                        names.add(r["kayyum"]["elected_mayor"])
            sp = self.site / slug / "seats.json"
            if sp.exists():
                sd = load_json(sp)
                for r in sd.get("city", []) + list(sd.get("seats", {}).values()):
                    if r.get("name"):
                        names.add(r["name"])
            for sec in ("articles", "local", "localOffices"):
                for name in profiles.get(sec, {}).get(slug, {}):
                    if name not in names:
                        orphans.append((slug, sec, name))
        return orphans

    def test_joins_officials_twins_and_profiles_no_new_regressions(self):
        officials = load_json(self.site / "officials.json")
        profiles = load_json(self.site / "profiles.json")
        osites = load_json(self.site / "official-sites.json")
        self.assertEqual(set(officials), set(self.cities))
        unit_ids_by_city = {}
        known_wikis = set(profiles.get("redirects", {})) | set(profiles.get("redirects", {}).values())
        for slug in self.cities:
            feats, _ = self.atlases[slug]
            id_set = {f["properties"]["id"] for f in feats}
            groups = {f["properties"].get("district" if slug == "ankara" else "group") for f in feats}
            unit_ids_by_city[slug] = id_set
            data = officials[slug]
            self.assertTrue(set(data.get("units", {})) <= id_set, f"{slug}: orphan officials.units")
            self.assertTrue(set(data.get("groups", {})) <= groups, f"{slug}: orphan officials.groups")
            for b in [data.get("city", [])] + list(data.get("groups", {}).values()) + list(data.get("units", {}).values()):
                for r in b:
                    if r.get("wiki"):
                        known_wikis.add(r["wiki"])
                    if r.get("kayyum", {}).get("elected_wiki"):
                        known_wikis.add(r["kayyum"]["elected_wiki"])
            sp = self.site / slug / "seats.json"
            if sp.exists():
                sd = load_json(sp)
                self.assertEqual(set(sd.get("units", {})), id_set, f"{slug}: seats.units mismatch")
                seat_ids = set(sd.get("seats", {}))
                for uid, matches in sd.get("units", {}).items():
                    for sid, _ in matches:
                        self.assertIn(sid, seat_ids, f"{slug}/{uid}: missing seat {sid}")
                for r in sd.get("city", []) + list(sd.get("seats", {}).values()):
                    if r.get("wiki"):
                        known_wikis.add(r["wiki"])
        for m in profiles.get("articles", {}).values():
            known_wikis.update(m.values())
        self.assertEqual(set(osites) - known_wikis, set(), "Orphan wiki keys in official-sites.json")

        # Twins cross-city join
        for slug in self.cities:
            if slug == "ankara":
                continue
            tw = load_json(self.site / slug / "twins.json")
            self.assertTrue(set(tw.get("twins", {})) <= unit_ids_by_city[slug], f"{slug}: orphan twins keys")
            for uid, peers in tw.get("twins", {}).items():
                for target_city, target_ids in peers.items():
                    self.assertIn(target_city, unit_ids_by_city, f"{slug}/{uid}: unknown twin city {target_city}")
                    for tid in target_ids:
                        self.assertIn(tid, unit_ids_by_city[target_city], f"{slug}/{uid}: missing twin {target_city}/{tid}")
                        self.assertIn(tid, tw["names"][target_city], f"{slug}/{uid}: missing twin name {target_city}/{tid}")

        unexpected_orphans = [x for x in self._collect_profile_orphans() if x not in KNOWN_PROFILE_ORPHANS]
        self.assertEqual(unexpected_orphans, [], f"New profile join orphans (see {ISSUE_PROFILE_CASE}): {unexpected_orphans}")

    @unittest.expectedFailure
    def test_joins_profiles_strict_known_issue_78(self):
        """Strict profiles.json name join check — fails on Istanbul case mismatch tracked in issue #78."""
        orphans = self._collect_profile_orphans()
        self.assertEqual(orphans, [], f"See {ISSUE_PROFILE_CASE}: {orphans}")

    def _collect_dup_account_office_handles(self):
        officials = load_json(self.site / "officials.json")
        profiles = load_json(self.site / "profiles.json")
        dups = set()
        for slug in self.cities:
            data = officials[slug]
            sp = self.site / slug / "seats.json"
            seats = load_json(sp) if sp.exists() else {}
            city_people = list(data.get("city", []))
            all_people = (
                city_people
                + [r for rs in data.get("groups", {}).values() for r in rs]
                + [r for rs in data.get("units", {}).values() for r in rs]
                + list(seats.get("city", []))
                + list(seats.get("seats", {}).values())
            )
            for p in list(all_people):
                if p.get("kayyum"):
                    old = p["kayyum"]
                    all_people.append({"name": old["elected_mayor"], "wiki": old.get("elected_wiki"), "role": ""})
            for p in all_people:
                name = (p.get("name") or "").strip()
                tag = p.get("wiki") or profiles.get("articles", {}).get(slug, {}).get(name)
                tag = profiles.get("redirects", {}).get(tag, tag)
                account = (profiles.get("accounts", {}).get(tag, [None])[0]
                           or profiles.get("local", {}).get(slug, {}).get(name))
                office = (profiles.get("offices", {}).get(tag)
                          or profiles.get("localOffices", {}).get(slug, {}).get(name))
                if p in city_people:
                    office = office or profiles.get("institutions", {}).get(slug, {}).get(p.get("role"))
                if account and office and account.lower() == office.lower():
                    dups.add((tag or f"{slug}:{name}", account.lower()))
        return sorted(dups)

    def test_officials_no_duplicate_account_and_office_handle_no_new_regressions(self):
        unexpected = [x for x in self._collect_dup_account_office_handles() if x not in KNOWN_DUP_ACCOUNT_OFFICE]
        self.assertEqual(
            unexpected, [],
            f"Duplicate individual/office handle (see {ISSUE_DUP_HANDLE}): {unexpected}",
        )

    @unittest.expectedFailure
    def test_officials_no_duplicate_account_and_office_handle_strict_known_issue_80(self):
        """Strict duplicate account/office handle check — fails on entry tracked in issue #80."""
        dups = self._collect_dup_account_office_handles()
        self.assertEqual(dups, [], f"See {ISSUE_DUP_HANDLE}: {dups}")


class AgeCheckTests(unittest.TestCase):
    """local.age_check (pipeline/age.py age_checks) flags implausible age ESTIMATES only; official ages are never flagged."""
    ESTIMATED = {"istanbul", "izmir", "bursa", "adana"}      # Ankara's estimate lives in the build, not in data/world

    def _units(self, slug):
        fc = json.loads(gzip.open(DATA_WORLD / slug / "units.geojson.gz", "rt", encoding="utf-8").read())
        return [f["properties"] for f in fc["features"]]

    def test_flags_only_on_estimated_units(self):
        flagged = {}
        for gz in sorted(DATA_WORLD.glob("*/units.geojson.gz")):
            slug = gz.parent.name
            for p in self._units(slug):
                chk = p["local"].get("age_check")
                if chk is None: continue
                self.assertIn(slug, self.ESTIMATED, f"{slug}: age_check on a city whose age is official")
                self.assertEqual(chk, "low_confidence", f"{slug}/{p['id']}")
                self.assertIsNotNone(p["local"].get("median_age"), f"{slug}/{p['id']}: flag without an estimate")
                flagged[slug] = flagged.get(slug, 0) + 1
        for slug in self.ESTIMATED:
            self.assertGreater(flagged.get(slug, 0), 0, f"{slug}: expected some flagged units")
            self.assertLess(flagged[slug], 0.1 * len(self._units(slug)), f"{slug}: far too many flagged")

    def test_rule(self):
        import sys
        sys.path.insert(0, str(ROOT / "pipeline"))
        from age import age_checks
        rows = [(f"u{i}", 35.0 + (i % 3), 25.0, 5000) for i in range(30)]
        self.assertEqual(age_checks(rows), set())
        self.assertEqual(age_checks(rows + [("hi", 55.0, 20.0, 800)]), {"hi"})            # far from the district
        self.assertEqual(age_checks(rows + [("nv", 36.0, 5.0, 800)]), {"nv"})             # roll covers almost everyone
        self.assertEqual(age_checks(rows + [("few", 36.0, 52.0, 800)]), {"few"})          # roll covers far too few


if __name__ == "__main__":
    unittest.main()
