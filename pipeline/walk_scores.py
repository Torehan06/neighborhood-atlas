"""Errands and discovery scores (0-100) and the type they give, from the 10-minute walk reach of data/walk (docs/walking.md).

errands    can residents do their daily shopping on foot?   100 * (1 - exp(-groceries / 10))
discovery  is there anything to explore?                    100 * mean of n / (n + half) over cafes, bars and other shops
type       both / errands / discovery / neither: a score counts from CUTOFF up

Both say how much is nearby, not how good a place is to live. Every constant below is fixed and a unit's scores depend on its own
counts only, so a new city never changes an existing score. Used by 03_build.py (Ankara) and world/w_build.py (every other city).

  python3 pipeline/walk_scores.py [--dir dist]   prints the city ranking and how it moves with the cutoffs
"""
import argparse, json, math
from pathlib import Path

GROCERY_SCALE = 10                                   # 2 groceries: 18, 7: 50, 20: 86, 23: 90, 96: 100
HALF = {"cafe": 30, "bar": 25, "other": 150}         # the count that earns half of that kind's third
CUTOFF = 50                                          # both scores; 50 is reached at 7 groceries
MIN_POP = 200                                        # fewer residents than this: unclassified
TYPES = ("both", "errands", "discovery", "neither")


def raw(reach):
    """The counts behind the scores. "shops" includes the groceries, so they are taken out; the two figures can come from different
    sources (each is the higher of OpenStreetMap and Overture), hence the floor at 0."""
    return {"grocery": reach["grocery"], "cafe": reach["cafe"], "bar": reach["bar"], "other": max(0, reach["shops"] - reach["grocery"])}


def errands(n): return round(100 * (1 - math.exp(-n["grocery"] / GROCERY_SCALE)))


def discovery(n): return round(100 * sum(n[k] / (n[k] + h) for k, h in HALF.items()) / len(HALF))


def type_of(e, d, cut_e=CUTOFF, cut_d=CUTOFF):
    return TYPES[(0 if d >= cut_d else 1) if e >= cut_e else (2 if d >= cut_d else 3)]


def foot(reach, pop, res):
    """{errands, discovery, type, other} of one unit, or None (unclassified): no reach figure, not residential, or almost nobody lives there."""
    if not reach or not res or (pop or 0) < MIN_POP: return None
    n = raw(reach); e, d = errands(n), discovery(n)
    return {"errands": e, "discovery": d, "type": type_of(e, d), "other": n["other"]}


def shares(pops):
    """Percentages with one decimal that add up to exactly 100 (largest remainder)."""
    t = sum(pops)
    if not t: return [0.0] * len(pops)
    q = [1000 * p / t for p in pops]; out = [math.floor(x) for x in q]
    for i in sorted(range(len(q)), key=lambda i: (out[i] - q[i], i))[:1000 - sum(out)]: out[i] += 1
    return [x / 10 for x in out]


def city_row(slug, units, cut_e=CUTOFF, cut_d=CUTOFF):
    """One line of the ranking. units: [(residents, foot() or None)]. Everything is weighted by residents."""
    ok = [(p, f) for p, f in units if f]; n = sum(p for p, _ in ok); total = sum(p for p, _ in units)
    by = dict.fromkeys(TYPES, 0)
    for p, f in ok: by[type_of(f["errands"], f["discovery"], cut_e, cut_d)] += p
    return {"slug": slug, "residents": total, "classified": n, "units": len(units), "units_classified": len(ok), "pop": by,
            "share": dict(zip(TYPES, shares([by[t] for t in TYPES]))),
            **{k: round(sum(p * f[k] for p, f in ok) / n, 1) if n else None for k in ("errands", "discovery")}}


def order(rows, key=lambda r: r["pop"]["both"] / r["classified"]):
    """Most residents with both first; a city without a classified resident has no place in the ranking."""
    return sorted((r for r in rows if r["classified"]), key=lambda r: (-key(r), r["slug"]))


def read_city(root, slug):
    """[(residents, foot)] of a built city."""
    u = json.loads((Path(root) / slug / "map.json").read_text(encoding="utf-8"))["u"]
    m = json.loads((Path(root) / slug / "metrics.json").read_text(encoding="utf-8"))
    return [(p or 0, m[i].get("foot")) for i, p in zip(u["id"], u["pop"])]


def ranking(root):
    slugs = [c["slug"] for c in json.loads((Path(root) / "cities.json").read_text(encoding="utf-8"))["cities"]]
    return {"cutoff": CUTOFF, "min_pop": MIN_POP, "types": TYPES, "cities": order([city_row(s, read_city(root, s)) for s in slugs])}


def build(root):
    """<root>/foot.json, the ranking the home page shows."""
    out = ranking(root)
    (Path(root) / "foot.json").write_text(json.dumps(out, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    return out


def main(root):
    rows = ranking(root)["cities"]; data = {r["slug"]: read_city(root, r["slug"]) for r in rows}
    print("| # | City | Both | Errands only | Discovery only | Neither | Errands | Discovery | Residents classified |\n|--:|---|--:|--:|--:|--:|--:|--:|--:|")
    for i, r in enumerate(rows, 1):
        print(f"| {i} | {r['slug']} | " + " | ".join(f"{r['share'][t]}%" for t in TYPES) + f" | {r['errands']} | {r['discovery']} | {100 * r['classified'] / r['residents']:.0f}% |")
    base = {r["slug"]: i for i, r in enumerate(rows, 1)}
    print("\n| Cutoffs (errands / discovery) | Places moved: mean | Largest move | Rank correlation | Residents who change type |\n|---|--:|---|--:|--:|")
    for ce, cd in ((.75, .75), (1.25, 1.25), (.75, 1), (1.25, 1), (1, .75), (1, 1.25)):
        ce, cd = ce * CUTOFF, cd * CUTOFF
        new = {r["slug"]: i for i, r in enumerate(order([city_row(s, u, ce, cd) for s, u in data.items()]), 1)}
        mv = {s: new[s] - base[s] for s in base}; big = max(mv, key=lambda s: abs(mv[s])); n = len(base)
        rho = 1 - 6 * sum(v * v for v in mv.values()) / (n * (n * n - 1))
        ok = [(p, f) for u in data.values() for p, f in u if f]
        ch = sum(p for p, f in ok if type_of(f["errands"], f["discovery"], ce, cd) != f["type"]) / sum(p for p, _ in ok)
        print(f"| {ce} / {cd} | {sum(map(abs, mv.values())) / n:.1f} | {big} {base[big]} → {new[big]} | {rho:.3f} | {100 * ch:.0f}% |")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--dir", default="dist"); main(ap.parse_args().dir)
