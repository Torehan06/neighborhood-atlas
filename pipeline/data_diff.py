#!/usr/bin/env python3
"""Human-readable data diff between two atlas builds, plus anomaly detection for the weekly refresh.

The weekly refresh builds the atlas twice on the runner: once from the committed snapshot (the "before" build, which is
what is live) and once after re-pulling OSM, ABB and Overture (the "after" build). This script compares the two
outputs and writes

  * a full markdown report (committed with the refresh PR under data/refresh-reports/),
  * a short summary for the PR body (well under GitHub's 65,536 character limit),
  * a small JSON file with the anomaly list, which the PR gate (refresh_gate.py) reads.

Per city it reports stations and lines added, removed and renamed, per-neighbourhood metric swings (absolute and %),
how many neighbourhoods changed per metric and building / mapped-place totals before and after. Anomaly rules and
thresholds live in refresh_anomalies.json and are documented there.

Usage:
  python3 pipeline/data_diff.py --before dist-before --after dist \
      --before-rail rail-before.json --after-rail data/rail.json --out-dir data/refresh-reports --name 2026-01-05-0317

Only numbers that exist in the build outputs are compared; nothing is estimated here.
"""
import argparse
import fnmatch
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_CONFIG = HERE / "refresh_anomalies.json"
SKIP_KEYS = {"similar", "story", "vhist", "top_arch", "desc", "id", "name", "alt", "res", "en", "group"}
EPS = 1e-9


# ---------------------------------------------------------------- loading

def _flat(d, prefix=""):
    """Numeric leaves of a nested dict as {'a.b.c': value}. Lists, strings, booleans and null are skipped."""
    out = {}
    for k, v in d.items():
        if k in SKIP_KEYS or isinstance(v, bool) or v is None:
            continue
        if isinstance(v, (int, float)):
            if isinstance(v, float) and not math.isfinite(v):
                continue
            out[prefix + str(k)] = v
        elif isinstance(v, dict):
            out.update(_flat(v, prefix + str(k) + "."))
    return out


def _read(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _unit_features(doc):
    """Neighbourhood features of an atlas document: Ankara uses 'mahalle', world cities 'units'."""
    for key in ("mahalle", "units"):
        v = doc.get(key)
        if isinstance(v, dict) and isinstance(v.get("features"), list):
            return v["features"]
    return []


def _units(doc):
    units = {}
    for f in _unit_features(doc):
        p = f.get("properties") or {}
        uid = str(p.get("id", ""))
        if uid:
            units[uid] = {"name": str(p.get("name", uid)), "m": _flat(p)}
    return units


def _lines_from_rail(doc):
    """Lines from either rail format: Ankara's data/rail.json ('stations') or a world city's rail.json ('stops')."""
    lines = {}
    for ln in doc.get("lines", []):
        stops = ln.get("stations", ln.get("stops", [])) or []
        pts = []
        for s in stops:
            if isinstance(s, (list, tuple)) and len(s) >= 3 and s[0]:
                pts.append((str(s[0]), float(s[1]), float(s[2])))
            elif isinstance(s, dict) and s.get("name"):
                pts.append((str(s["name"]), float(s.get("lat", s.get("la", 0))), float(s.get("lon", s.get("lo", 0)))))
        lid = str(ln.get("id") or ln.get("ref") or ln.get("name"))
        lines[lid] = {"name": str(ln.get("name") or lid), "stations": pts}
    return lines


def load_city(dist, slug, rail_path=None):
    """Model of one city's build: {'units': {id: {...}}, 'lines': {id: {...}}}. None when the city has no atlas."""
    dist = Path(dist)
    if slug == "ankara":
        atlas_path = dist / "atlas.json"
        rail_file = Path(rail_path) if rail_path else None
    else:
        atlas_path = dist / slug / "atlas.json"
        rail_file = dist / slug / "rail.json"
    if not atlas_path.exists():
        return None
    model = {"units": _units(_read(atlas_path)), "lines": {}}
    if rail_file and rail_file.exists():
        model["lines"] = _lines_from_rail(_read(rail_file))
    return model


def list_cities(*dists):
    slugs = set()
    for d in dists:
        d = Path(d)
        if (d / "atlas.json").exists():
            slugs.add("ankara")
        if d.is_dir():
            for p in d.iterdir():
                if p.is_dir() and p.name != "ankara" and (p / "atlas.json").exists():
                    slugs.add(p.name)
    return sorted(slugs)


# ---------------------------------------------------------------- comparison helpers

def _hav_m(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371000 * 2 * math.asin(math.sqrt(h))


def _station_points(lines):
    pts = {}
    for ln in lines.values():
        for n, la, lo in ln["stations"]:
            pts.setdefault(n, []).append((la, lo))
    return pts


def _match(patterns, key):
    return any(fnmatch.fnmatchcase(key, p) for p in patterns)


def _rule_for(rules, key):
    for pat, rule in rules.items():
        if fnmatch.fnmatchcase(key, pat):
            return rule
    return None


def _pct(b, a):
    if abs(b) < EPS:
        return None
    return (a - b) / abs(b) * 100.0


def _fmt(v):
    if v is None:
        return "-"
    if isinstance(v, float) and not float(v).is_integer():
        return f"{v:,.2f}".rstrip("0").rstrip(".")
    return f"{int(round(v)):,}"


def _fmtp(p):
    return "new" if p is None else f"{p:+.1f}%"


def _total(units, patterns):
    s, seen = 0.0, False
    for u in units.values():
        for k, v in u["m"].items():
            if _match(patterns, k):
                s += v
                seen = True
    return s if seen else None


def compare_stations(before, after, cfg):
    radius = cfg["stations"]["replace_radius_m"]
    bp, ap = _station_points(before["lines"]), _station_points(after["lines"])
    removed_names = sorted(bp.keys() - ap.keys())
    added_names = sorted(ap.keys() - bp.keys())
    renamed, vanished, added_left = [], [], set(added_names)
    for n in removed_names:
        best = None
        for m in sorted(added_left):
            d = min(_hav_m(p, q) for p in bp[n] for q in ap[m])
            if d <= radius and (best is None or d < best[0]):
                best = (d, m)
        if best:
            renamed.append((n, best[1], round(best[0])))
            added_left.discard(best[1])
        else:
            vanished.append(n)
    return {"added": sorted(added_left), "removed": vanished, "renamed": renamed,
            "n_before": len(bp), "n_after": len(ap)}


def compare_lines(before, after, cfg):
    bl, al = before["lines"], after["lines"]
    a_by_name = {}
    for lid, ln in al.items():
        a_by_name.setdefault(ln["name"], lid)
    matched, vanished, changed = {}, [], []
    for lid, ln in bl.items():
        other = lid if lid in al else a_by_name.get(ln["name"])
        if other is None:
            vanished.append(ln["name"])
            continue
        matched[lid] = other
    b_matched = set(matched.values())
    added = sorted(ln["name"] for lid, ln in al.items() if lid not in b_matched)
    st = cfg["stations"]
    shrunk = []
    for lid, other in matched.items():
        bs = {s[0] for s in bl[lid]["stations"]}
        as_ = {s[0] for s in al[other]["stations"]}
        if bs != as_:
            changed.append({"name": al[other]["name"], "added": sorted(as_ - bs), "removed": sorted(bs - as_),
                            "n_before": len(bs), "n_after": len(as_)})
            loss = len(bs) - len(as_)
            if bs and loss >= st["line_min_loss"] and loss / len(bs) * 100 > st["line_max_loss_pct"]:
                shrunk.append((al[other]["name"], len(bs), len(as_)))
    return {"added": added, "removed": sorted(vanished), "changed": changed, "shrunk": shrunk,
            "n_before": len(bl), "n_after": len(al)}


def compare_units(before, after, cfg):
    bu, au = before["units"], after["units"]
    res = {"added": sorted(au.keys() - bu.keys()), "removed": sorted(bu.keys() - au.keys()),
           "n_before": len(bu), "n_after": len(au)}
    common = sorted(bu.keys() & au.keys())
    metrics = {}
    for uid in common:
        b, a = bu[uid]["m"], au[uid]["m"]
        for k in b.keys() & a.keys():
            if abs(a[k] - b[k]) > EPS * max(1.0, abs(b[k])):
                m = metrics.setdefault(k, {"changed": [], "n_total": 0})
                m["changed"].append((uid, au[uid]["name"], b[k], a[k]))
    for k, m in metrics.items():
        m["n_total"] = sum(1 for uid in common if k in bu[uid]["m"] and k in au[uid]["m"])
    res["metrics"] = metrics
    res["n_common"] = len(common)
    res["n_units_changed"] = len({c[0] for m in metrics.values() for c in m["changed"]})
    res["names"] = {uid: u["name"] for uid, u in {**bu, **au}.items()}
    return res


def totals(before, after, cfg):
    rows = []
    for t in cfg["city_totals"]:
        b, a = _total(before["units"], t["metric"]), _total(after["units"], t["metric"])
        if b is None or a is None:
            continue
        rows.append({"label": t["label"], "before": b, "after": a, "pct": _pct(b, a),
                     "max_pct": t["max_pct"], "min_abs": t.get("min_abs", 0)})
    # per-category mapped places, informational
    cats = {}
    for tag, pat in (("urban.poi.", None), ("m.poi.", None)):
        for u_side, key in ((before, "b"), (after, "a")):
            for u in u_side["units"].values():
                for k, v in u["m"].items():
                    if k.startswith(tag):
                        cats.setdefault(k[len(tag):], {"b": 0.0, "a": 0.0})[key] += v
    cat_rows = [{"label": c, "before": v["b"], "after": v["a"], "pct": _pct(v["b"], v["a"])}
                for c, v in sorted(cats.items()) if abs(v["a"] - v["b"]) > EPS]
    return rows, cat_rows


def compare_city(slug, before, after, cfg):
    """Everything about one city: the structured diff plus the list of anomalies it triggers."""
    units = compare_units(before, after, cfg)
    stations = compare_stations(before, after, cfg)
    lines = compare_lines(before, after, cfg)
    tot, cats = totals(before, after, cfg)
    anomalies = []

    def add(rule, detail):
        anomalies.append({"city": slug, "rule": rule, "detail": detail})

    uc = cfg["units"]
    if len(units["removed"]) > uc["max_removed"]:
        add("neighbourhood removed", f"{len(units['removed'])} neighbourhood(s) no longer in the build: "
            + ", ".join(units["removed"][:8]))
    if len(units["added"]) > uc["max_added"]:
        add("neighbourhood added", f"{len(units['added'])} new neighbourhood id(s): " + ", ".join(units["added"][:8]))

    min_units = cfg.get("min_units", 1)
    for key, m in sorted(units["metrics"].items()):
        rule = _rule_for(cfg["unit_metrics"], key)
        if not rule:
            continue
        flagged = []
        for uid, name, b, a in m["changed"]:
            d = abs(a - b)
            p = _pct(b, a)
            over_pct = "max_pct" in rule and d >= rule.get("min_abs", 0) and (p is None or abs(p) > rule["max_pct"])
            over_abs = "max_abs" in rule and d > rule["max_abs"]
            if over_pct or over_abs:
                flagged.append((uid, name, b, a, p))
        m["flagged"] = flagged
        if len(flagged) >= rule.get("min_units", min_units):
            lim = []
            if "max_pct" in rule:
                lim.append(f">{rule['max_pct']}% and >={rule.get('min_abs', 0)}")
            if "max_abs" in rule:
                lim.append(f">{rule['max_abs']} points")
            worst = max(flagged, key=lambda f: abs(f[3] - f[2]))
            add("neighbourhood metric swing",
                f"`{key}`: {len(flagged)} neighbourhood(s) beyond {' or '.join(lim)}; largest: {worst[1]} "
                f"{_fmt(worst[2])} to {_fmt(worst[3])}")

    for t in tot:
        d = abs(t["after"] - t["before"])
        if t["pct"] is not None and abs(t["pct"]) > t["max_pct"] and d >= t["min_abs"]:
            add("city-wide total moved", f"{t['label']}: {_fmt(t['before'])} to {_fmt(t['after'])} ({_fmtp(t['pct'])}, "
                f"limit {t['max_pct']}%)")

    sc = cfg["stations"]
    for n in stations["removed"]:
        add("station vanished", f"`{n}` is gone and no station appeared within {sc['replace_radius_m']} m")
    for n in lines["removed"]:
        add("line vanished", f"`{n}` is gone (no line with the same id or name)")
    for n, b, a in lines["shrunk"]:
        add("line lost stations", f"`{n}` went from {b} to {a} stations")
    nb, na = stations["n_before"], stations["n_after"]
    if nb and abs(na - nb) >= sc["min_abs_total"] and abs(na - nb) / nb * 100 > sc["max_pct_total"]:
        add("station count moved", f"{nb} to {na} stations ({(na - nb) / nb * 100:+.1f}%)")
    lb, la = lines["n_before"], lines["n_after"]
    if lb and abs(la - lb) >= sc["min_abs_total"] and abs(la - lb) / lb * 100 > sc["max_pct_total"]:
        add("line count moved", f"{lb} to {la} lines ({(la - lb) / lb * 100:+.1f}%)")

    return {"slug": slug, "units": units, "stations": stations, "lines": lines, "totals": tot, "categories": cats,
            "anomalies": anomalies}


# ---------------------------------------------------------------- rendering

def _table(header, rows):
    if not rows:
        return ""
    out = ["| " + " | ".join(header) + " |", "|" + "|".join(["---"] * len(header)) + "|"]
    out += ["| " + " | ".join(str(c).replace("|", "\\|") for c in r) + " |" for r in rows]
    return "\n".join(out) + "\n\n"


def _city_changed(c):
    s, ln, u = c["stations"], c["lines"], c["units"]
    return bool(u["metrics"] or u["added"] or u["removed"] or s["added"] or s["removed"] or s["renamed"]
                or ln["added"] or ln["removed"] or ln["changed"])


def _list(names, limit=12):
    if not names:
        return "none"
    shown = ", ".join(f"`{n}`" for n in names[:limit])
    return shown + (f" and {len(names) - limit} more" if len(names) > limit else "")


def render_city(c, cfg, rows):
    u, s, ln = c["units"], c["stations"], c["lines"]
    out = []
    flag = f" ({len(c['anomalies'])} anomaly)" if len(c["anomalies"]) == 1 else (
        f" ({len(c['anomalies'])} anomalies)" if c["anomalies"] else "")
    out.append(f"<details><summary><b>{c['slug']}</b>: {u['n_units_changed']} of {u['n_common']} neighbourhoods changed, "
               f"stations +{len(s['added'])}/-{len(s['removed'])}/renamed {len(s['renamed'])}{flag}</summary>\n")
    if c["anomalies"]:
        out.append("**Anomalies**\n")
        out.extend(f"- {a['rule']}: {a['detail']}" for a in c["anomalies"])
        out.append("")
    out.append("**Totals before to after**\n")
    trs = [(t["label"], _fmt(t["before"]), _fmt(t["after"]), _fmtp(t["pct"])) for t in c["totals"]]
    trs += [("Neighbourhoods", u["n_before"], u["n_after"], ""), ("Stations", s["n_before"], s["n_after"], ""),
            ("Lines", ln["n_before"], ln["n_after"], "")]
    out.append(_table(["Total", "Before", "After", "Change"], trs))
    if c["categories"]:
        out.append("**Mapped places by category (sum over neighbourhoods)**\n")
        out.append(_table(["Category", "Before", "After", "Change"],
                          [(r["label"], _fmt(r["before"]), _fmt(r["after"]), _fmtp(r["pct"])) for r in c["categories"]][:rows * 2]))
    out.append("**Stations and lines**\n")
    out.append(f"- Added: {_list(s['added'])}")
    out.append(f"- Removed (no replacement nearby): {_list(s['removed'])}")
    out.append(f"- Renamed or replaced nearby: {_list([f'{a} to {b} ({d} m)' for a, b, d in s['renamed']])}")
    out.append(f"- Lines added: {_list(ln['added'])}; lines removed: {_list(ln['removed'])}")
    for ch in ln["changed"][:rows]:
        out.append(f"- Line `{ch['name']}`: {ch['n_before']} to {ch['n_after']} stations"
                   + (f"; added {_list(ch['added'], 5)}" if ch["added"] else "")
                   + (f"; removed {_list(ch['removed'], 5)}" if ch["removed"] else ""))
    if len(ln["changed"]) > rows:
        out.append(f"- and {len(ln['changed']) - rows} more changed lines")
    out.append("")
    if u["metrics"]:
        mrows = sorted(u["metrics"].items(), key=lambda kv: -len(kv[1]["changed"]))
        out.append("**Neighbourhoods changed per metric**\n")
        out.append(_table(["Metric", "Changed", "Of", "Share"],
                          [(f"`{k}`", len(m["changed"]), m["n_total"], f"{len(m['changed']) / m['n_total'] * 100:.1f}%")
                           for k, m in mrows[:rows * 2]]))
        if len(mrows) > rows * 2:
            out.append(f"_and {len(mrows) - rows * 2} more metrics_\n")
        allsw = [(k, uid, name, b, a) for k, m in u["metrics"].items() for uid, name, b, a in m["changed"]]
        pct_rows = sorted(((k, uid, name, b, a, _pct(b, a)) for k, uid, name, b, a in allsw if abs(b) >= 10),
                          key=lambda r: -abs(r[5]))[:rows]
        abs_rows = sorted(allsw, key=lambda r: -abs(r[4] - r[3]))[:rows]
        out.append("**Largest swings in %** (before at least 10)\n")
        out.append(_table(["Neighbourhood", "Metric", "Before", "After", "Change"],
                          [(name, f"`{k}`", _fmt(b), _fmt(a), _fmtp(p)) for k, uid, name, b, a, p in pct_rows]))
        out.append("**Largest absolute swings**\n")
        out.append(_table(["Neighbourhood", "Metric", "Before", "After", "Change"],
                          [(name, f"`{k}`", _fmt(b), _fmt(a), f"{a - b:+,.2f}".rstrip("0").rstrip(".")) for k, uid, name, b, a in abs_rows]))
    out.append("</details>\n")
    return "\n".join(out)


def render(results, cfg, date, mode="full", link=None, max_chars=60000):
    rows = cfg.get("table_rows", 10) if mode == "full" else min(5, cfg.get("table_rows", 10))
    anomalies = [a for c in results for a in c["anomalies"]]
    changed = [c for c in results if _city_changed(c)]
    out = [f"## Data diff for the {date} refresh\n"]
    if anomalies:
        out.append(f"**{len(anomalies)} anomaly(ies) found. The `refresh-anomaly-gate` status is red until a maintainer "
                   f"reviews them and adds the `anomaly-reviewed` label or an `.ack` file next to the report.**\n")
        out.append(_table(["City", "Rule", "Detail"], [(a["city"], a["rule"], a["detail"]) for a in anomalies[:40]]))
        if len(anomalies) > 40:
            out.append(f"_and {len(anomalies) - 40} more anomalies in the full report_\n")
    else:
        out.append("No anomalies: no station or line vanished and no metric moved beyond its threshold.\n")
    out.append(f"{len(results)} cities compared, {len(changed)} changed.\n")
    srows = [(c["slug"], f"{c['units']['n_units_changed']}/{c['units']['n_common']}",
              f"+{len(c['stations']['added'])} / -{len(c['stations']['removed'])} / ~{len(c['stations']['renamed'])}",
              f"+{len(c['lines']['added'])} / -{len(c['lines']['removed'])} / ~{len(c['lines']['changed'])}",
              len(c["anomalies"])) for c in changed]
    out.append(_table(["City", "Neighbourhoods changed", "Stations +/-/renamed", "Lines +/-/changed", "Anomalies"], srows))
    if link:
        out.append(f"Full report: {link}\n")
    body = "\n".join(out)
    budget = max_chars - len(body) - 400
    parts, omitted = [], 0
    for c in sorted(changed, key=lambda c: (-len(c["anomalies"]), c["slug"])):
        sec = render_city(c, cfg, rows)
        if len(sec) > budget:
            omitted += 1
            continue
        budget -= len(sec)
        parts.append(sec)
    body += "\n" + "\n".join(parts)
    if omitted:
        body += f"\n_{omitted} city section(s) left out to keep this under the size limit; see the full report._\n"
    return body


def build_json(results, date):
    return {"date": date, "cities": len(results),
            "cities_changed": [c["slug"] for c in results if _city_changed(c)],
            "anomalies": [a for c in results for a in c["anomalies"]]}


def run(before_dist, after_dist, before_rail, after_rail, cfg):
    results = []
    for slug in list_cities(before_dist, after_dist):
        b = load_city(before_dist, slug, before_rail)
        a = load_city(after_dist, slug, after_rail)
        if b is None and a is None:
            continue
        if b is None or a is None:
            results.append({"slug": slug, "units": {"added": [], "removed": [], "n_before": 0, "n_after": 0, "metrics": {},
                                                    "n_common": 0, "n_units_changed": 0, "names": {}},
                            "stations": {"added": [], "removed": [], "renamed": [], "n_before": 0, "n_after": 0},
                            "lines": {"added": [], "removed": [], "changed": [], "shrunk": [], "n_before": 0, "n_after": 0},
                            "totals": [], "categories": [],
                            "anomalies": [{"city": slug, "rule": "city appeared or disappeared",
                                           "detail": "present in only one of the two builds"}]})
            continue
        results.append(compare_city(slug, b, a, cfg))
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--before", required=True, help="dist directory of the build from the committed snapshot")
    ap.add_argument("--after", required=True, help="dist directory of the build from the refreshed snapshot")
    ap.add_argument("--before-rail", help="data/rail.json as it was before the refresh (Ankara)")
    ap.add_argument("--after-rail", default=str(HERE.parent / "data" / "rail.json"))
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--name", required=True, help="report name, e.g. 2026-01-05-0317")
    ap.add_argument("--summary-out", help="where to write the PR-body summary (default: <out-dir>/../refresh-summary.md is not used)")
    ap.add_argument("--link", help="URL or repo path of the committed full report, shown in the summary")
    a = ap.parse_args(argv)
    cfg = _read(a.config)
    results = run(a.before, a.after, a.before_rail, a.after_rail, cfg)
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{a.name}.md").write_text(render(results, cfg, a.name, "full", max_chars=250000), encoding="utf-8")
    (out / f"{a.name}.json").write_text(json.dumps(build_json(results, a.name), indent=1, ensure_ascii=False) + "\n",
                                        encoding="utf-8")
    if a.summary_out:
        Path(a.summary_out).write_text(render(results, cfg, a.name, "summary", link=a.link), encoding="utf-8")
    n = sum(len(c["anomalies"]) for c in results)
    print(f"{len(results)} cities compared, {sum(1 for c in results if _city_changed(c))} changed, {n} anomalies")
    return 0


if __name__ == "__main__":
    sys.exit(main())
