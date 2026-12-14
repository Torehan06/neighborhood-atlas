"""Scores built from fields already in the atlas: walkability and 'mahalle like this one'.

Walkability (0-100) is the average of five percentile ranks among mahalle with at least 1,000 residents:
  street intersections per km² · everyday places within 500 m (restaurants and cafés, groceries, pharmacies, schools,
  clinics, banks) · residents with every essential within 800 m · residents within 300 m of a bus stop ·
  flatness (inverse of the slope where people live).
'Similar' compares mahalle on standardised density, building age, renewal, age structure, politics, amenities,
green space, rail access and slope, and lists the five nearest.
"""
import math
import numpy as np

def _g(p, path):
    for k in path.split("."):
        if not isinstance(p, dict) or p.get(k) is None: return None
        p = p[k]
    return p

EVERYDAY = ("food", "grocery", "pharmacy", "school", "health", "bank")

def _everyday(p):
    n = _g(p, "urban.poi_near")
    return sum(n.get(k, 0) for k in EVERYDAY) if n else None

def _rank(vals):
    """percentile rank 0-100 of each non-None value among the non-None values"""
    xs = sorted(v for v in vals if v is not None)
    if not xs: return [None] * len(vals)
    import bisect
    return [None if v is None else 100 * (bisect.bisect_left(xs, v) + bisect.bisect_right(xs, v)) / 2 / len(xs) for v in vals]

WALK_PARTS = [("urban.inter_km2", 1), (_everyday, 1), ("access.ess800", 1), ("access.bus300", 1), ("land.slope", -1)]

def walkability(props):
    res = [p for p in props if (p.get("pop2023") or 0) >= 1000 and not p.get("osb")]
    cols = []
    for key, sign in WALK_PARTS:
        f = key if callable(key) else (lambda p, k=key: _g(p, k))
        r = _rank([f(p) for p in res])
        cols.append([None if x is None else (x if sign > 0 else 100 - x) for x in r])
    out = {}
    for j, p in enumerate(res):
        parts = [c[j] for c in cols]
        if sum(x is not None for x in parts) >= 4:
            out[p["id"]] = {"score": round(sum(x for x in parts if x is not None) / sum(x is not None for x in parts)),
                            "parts": [None if x is None else round(x) for x in parts]}
    return out

SIM = [lambda p: math.log10(max(p.get("density") or 1, 1)), lambda p: _g(p, "urban.pre2007"), lambda p: _g(p, "urban.code2018"),
       lambda p: _g(p, "age.median"), lambda p: _g(p, "age.p65"), lambda p: _g(p, "cb2023_r2.shares.Kemal Kılıçdaroğlu"),
       lambda p: _g(p, "pol.kurd.2023"), lambda p: math.log10(1 + (_g(p, "urban.poi_near.food") or 0) + (_g(p, "urban.poi_near.shops") or 0)),
       lambda p: math.log10(1 + (_g(p, "urban.green_pc") or 0)), lambda p: _g(p, "access.rail800"), lambda p: _g(p, "land.slope"),
       lambda p: p.get("newcomers")]

def similar(props, k=5):
    res = [p for p in props if (p.get("pop2023") or 0) >= 1000 and not p.get("osb")]
    X = np.array([[np.nan if (v := f(p)) is None else v for f in SIM] for p in res], float)
    mu, sd = np.nanmean(X, 0), np.nanstd(X, 0)
    Z = np.nan_to_num((X - mu) / np.where(sd > 0, sd, 1))              # a missing value counts as average
    D = ((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1)
    np.fill_diagonal(D, np.inf)
    return {p["id"]: [res[j]["id"] for j in np.argsort(D[i], kind="stable")[:k]] for i, p in enumerate(res)}
