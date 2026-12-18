"""Change view data: what flipped, grew and densified, from the historical data that exists. Nothing is interpolated.

  python3 pipeline/world/change.py [--dir dist]  ->  <dir>/<slug>/change.json for every city that has any of it

Three sources, each used only for the years it really has:
  vote    election results of the same kind (same office) in the city's elections.json (Ankara: the site-root elections.json).
          A neighbourhood "flipped" between two consecutive elections of a kind when the top-scoring choice (not "Other") changed.
          A pair is only offered when the winning choices of the earlier election also exist in the later one (otherwise a renamed
          party would look like a flip). Referendums and presidential rounds are left out: their choices are not comparable. An election
          is marked `coarse` when its results are reported for larger areas than the neighbourhood (many neighbourhoods share the same
          numbers), because a flip then says something about the larger area.
  built   GHS-BUILT-S built-up surface per neighbourhood for 1975-2020 in 5-year steps (EU JRC, GHSL R2023A), summed by
          pipeline/world/w_builtup.py (workflow builtup-epochs.yml) into data/change/builtup/<slug>.json. The 2025 and 2030 epochs are projections and are not used.
  voters  Ankara only: registered voters per mahalle in 2014, 2019, 2023 and 2024 (YSK registers), a proxy for where people settled.
No source with a second vintage exists for the population of the other cities, so "grew" there is built-up surface only.
"""
import argparse, json, re
from pathlib import Path
from collections import defaultdict

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OTHER = {"other", "others", "diğer", "diger", "otros", "overig", "overige", "sonstige", "övriga", "andere", "autres", "altri", "その他", "autre"}
SKIP_KINDS = {"ref", "referendum", "pres", "president", "presidential"}
NOT_COMPARABLE = re.compile(r"referend|propos|initiative|ballot (measure|question)|\bmeasure\b|plebisc", re.I)
COARSE_SHARE = 0.5            # an election is coarse when under this share of its units have their own result vector
BUILT_SOURCE = "GHS-BUILT-S R2023A (EU JRC, Global Human Settlement Layer), built-up surface in 3 arc-second cells, epochs 1975 to 2020"


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def winner(shares):
    """Top-scoring named choice; unknown when it ties or when "Other" is larger (the real winner could be inside it)."""
    best, bv, tie, oth = None, -1.0, False, 0.0
    for k, v in shares.items():
        if v is None: continue
        if k.strip().lower() in OTHER: oth += v; continue
        if v > bv: best, bv, tie = k, v, False
        elif v == bv: tie = True
    return None if tie or bv <= 0 or oth > bv else best


def vote_series(root, slug, ank):
    p = Path(root) / ("elections.json" if ank else f"{slug}/elections.json")
    if not p.exists(): return None
    e = load(p); m = e.get("m") or {}
    els = e.get("elections") or []
    by = defaultdict(list)
    for x in els:
        if x.get("kind") in SKIP_KINDS or re.match(r"pr(_|$)", x.get("kind") or "") or NOT_COMPARABLE.search(x.get("label") or ""): continue
        by[x["kind"]].append(x)
    out = []
    for kind, xs in sorted(by.items()):
        xs.sort(key=lambda x: (x.get("date") if x.get("date") is not None else 0, x["id"]))
        if len(xs) < 2: continue
        wins, coarse, keys = {}, {}, {}
        for x in xs:
            w = {}; vecs = set(); ks = set()
            for uid, r in m.items():
                v = r.get(x["id"])
                if not v or not v[2]: continue
                vecs.add(json.dumps(v[2], sort_keys=True)); ks |= set(v[2])
                w[uid] = winner(v[2])
            wins[x["id"]] = w; keys[x["id"]] = ks
            coarse[x["id"]] = bool(w) and len(vecs) < COARSE_SHARE * len(w)
        # keep elections that have a result for at least 10% of the units, and consecutive pairs whose choices are comparable
        els_ok = [x for x in xs if len(wins[x["id"]]) >= 1]
        if len(els_ok) < 2: continue
        pairs = []
        for a, b in zip(els_ok, els_ok[1:]):
            wa = [w for w in wins[a["id"]].values() if w]
            if not wa or sum(1 for w in wa if w in keys[b["id"]]) < 0.8 * len(wa): continue
            both = sum(1 for u, w in wins[a["id"]].items() if w and wins[b["id"]].get(u))
            if both < max(5, 0.4 * max(len(wa), len([w for w in wins[b["id"]].values() if w]))): continue   # too few neighbourhoods have both results
            pairs.append((a["id"], b["id"]))
        if not pairs: continue
        ids = []
        for a, b in pairs:
            for i in (a, b):
                if i not in ids: ids.append(i)
        parties = sorted({w for i in ids for w in wins[i].values() if w})
        out.append({"kind": kind, "ids": ids, "pairs": [[ids.index(a), ids.index(b)] for a, b in pairs],
                    "labels": [next(x["label"] for x in xs if x["id"] == i) for i in ids],
                    "dates": [next(x.get("date") for x in xs if x["id"] == i) for i in ids],
                    "coarse": [bool(coarse[i]) for i in ids], "parties": parties,
                    "w": {uid: [parties.index(wins[i][uid]) if wins[i].get(uid) else None for i in ids] for uid in sorted(m) if any(wins[i].get(uid) for i in ids)},
                    "colors": {k: v for k, v in (e.get("colors") or {}).items() if k in parties}})
    return out or None


def build_city(root, slug):
    root = Path(root); ank = slug == "ankara"
    mp = load(root / slug / "map.json"); ids = set(mp["u"]["id"])
    doc = {"schema": 1}
    v = vote_series(root, slug, ank)
    if v:
        src = (load(root / ("elections.json" if ank else f"{slug}/elections.json")).get("source") or "official results") if not ank else "YSK ballot-box results by mahalle"
        doc["vote"] = {"source": str(src)[:200], "series": v}
    bp = ROOT / "data" / "change" / "builtup" / f"{slug}.json"
    if bp.exists():
        b = load(bp)
        u = {k: [x["a"]] + x["b"] for k, x in b["units"].items() if k in ids}
        if len(u) >= 0.5 * len(ids): doc["built"] = {"source": BUILT_SOURCE, "epochs": b["epochs"], "u": {k: u[k] for k in sorted(u)}}
    if ank:
        mt = load(root / slug / "metrics.json"); yrs = ["2014", "2019", "2023", "2024"]
        u = {k: [x["voters"].get(y) for y in yrs] for k, x in mt.items() if x.get("voters") and any(x["voters"].get(y) for y in yrs)}
        if u: doc["voters"] = {"source": "YSK registered voters per mahalle (registers of the elections of those years)", "years": [int(y) for y in yrs], "u": {k: u[k] for k in sorted(u)}}
    return doc if len(doc) > 1 else None


def build(root):
    root = Path(root); out = {}
    for c in load(root / "cities.json")["cities"]:
        s = c["slug"]
        if not (root / s / "map.json").exists(): continue
        d = build_city(root, s)
        f = root / s / "change.json"
        if d:
            f.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8"); out[s] = d
        elif f.exists(): f.unlink()
    n = {k: sum(1 for d in out.values() if k in d) for k in ("vote", "built", "voters")}
    print(f"change view data: {len(out)} cities; vote {n['vote']}, built {n['built']}, voters {n['voters']}")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--dir", default=str(ROOT / "dist")); a = ap.parse_args()
    out = build(a.dir)
    for s, d in sorted(out.items()):
        for sr in (d.get("vote") or {}).get("series", []):
            flips = []
            for a_, b_ in sr["pairs"]:
                n = f = 0
                for w in sr["w"].values():
                    if w[a_] is not None and w[b_] is not None: n += 1; f += w[a_] != w[b_]
                flips.append(f"{f}/{n}")
            print(f"  {s:12s} {sr['kind']:10s} {len(sr['ids'])} elections, flips {' '.join(flips)} coarse {sum(sr['coarse'])}")
