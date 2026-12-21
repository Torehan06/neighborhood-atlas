"""Estimated age structure per mahalle: median age, share 65+, share 0-14.

No public source gives ages by mahalle for Ankara, so these are model estimates built from three official inputs:

1. TÜİK ADNKS 2023 district totals for 0-14, 15-64 and 65+ (data/age/tuik_ilce_yas_2023.csv). Every district's
   estimates add up to these exactly.
2. The share of each mahalle's TÜİK 2023 residents who are NOT on the YSK 2023 voter roll. That share is mostly
   under-18s, plus non-citizens and people living in dorms or institutions. Within a district it tells how young
   or old a mahalle is relative to its neighbours.
3. A real single-year age pyramid (Kadıköy 2023, TÜİK) as the base shape. Each mahalle's pyramid is that shape
   tilted (one parameter) to match its under-18 share, with the 65+ tail scaled (one parameter per district) so
   the district totals match TÜİK. Median age is read off the fitted pyramid.

Checks (run during development, numbers in the README): on Kadıköy's 21 mahalle, where TÜİK publishes 65+ by
mahalle, this method's 65+ error is 2.8 points against 4.1 for giving every mahalle the district average. With
Turkey's 2023 0-14 and 65+ shares it gives a median age of 33.5 against TÜİK's 34.0. It does NOT predict 0-14
well where many non-voters are adult non-citizens or students (Kadıköy), so the 0-14 figure is not shown.
"""
import csv
import numpy as np
from common import ROOT

A = np.arange(101)

def _base():
    with (ROOT / "data" / "age" / "kadikoy_single_age_2023.csv").open(encoding="utf-8") as source:
        rows = list(csv.reader(l for l in source if not l.startswith("#")))[1:]
    v = np.array([float(r[1]) for r in rows])                       # ages 0..74, then 75+
    mu = 0.0004 + 2.2e-5 * np.exp(0.095 * A); surv = np.exp(-np.cumsum(mu))   # Gompertz tail to spread 75+
    tail = surv[75:] / surv[75:].sum() * v[75]
    b = np.concatenate([v[:75], tail]); return b / b.sum()

BASE = _base()
U18, U15, O65 = A < 18, A < 15, A >= 65

def _pyramid(r, k):
    n = BASE * np.exp(-r * (A - 40)); n[O65] *= k; return n / n.sum()

def _fit_r(u18, k):
    lo, hi = -0.12, 0.15
    for _ in range(40):
        r = (lo + hi) / 2
        if _pyramid(r, k)[U18].sum() < u18: lo = r
        else: hi = r
    return r

def _median(n):
    c = np.cumsum(n); i = int(np.searchsorted(c, 0.5)); prev = c[i - 1] if i else 0.0
    return A[i] + (0.5 - prev) / n[i]

# Plausibility check on the estimate. The model reads a mahalle's age off how many residents are NOT on the voter roll (mostly
# under-18s), so it is only as good as that roll. Where the roll covers nearly everyone (a non-voter share far below what any
# real age structure gives) or far fewer residents than expected, the estimate runs off to ages no district has. The thresholds
# come from the spread across Ankara, Istanbul, Izmir, Bursa and Adana (1,962 estimated mahalle): the 1st and 99th percentile of the
# non-voter share are 12.3% and 45.1%, and the gap to the district median is within 10 years for 97% of mahalle. The estimate itself is
# kept; the unit only gets age_check = "low_confidence" so the site can say so next to the number.
NONVOTER_BAND = (12.0, 45.0)      # % of residents not on the voter roll
MAX_DISTRICT_GAP = 10.0           # years between a mahalle's estimated median age and its district's (population-weighted)
LOW_CONFIDENCE = "low_confidence"


def age_checks(rows):
    """rows: [(id, median, nonvoter %, pop)] for the estimated units of ONE district (units showing the district average are left out).
    Returns the set of ids whose estimate is implausible: non-voter share outside NONVOTER_BAND, or median more than
    MAX_DISTRICT_GAP years from the district's population-weighted median."""
    if not rows: return set()
    w = np.array([max(r[3], 1) for r in rows], float)
    dm = np.average([r[1] for r in rows], weights=w)
    return {i for i, m, nv, _ in rows
            if (nv is not None and not NONVOTER_BAND[0] <= nv <= NONVOTER_BAND[1]) or abs(m - dm) > MAX_DISTRICT_GAP}


def estimate(props):
    """props: atlas property dicts. Returns {id: {"median": .., "p65": .., "conf": ..}}.

    conf: "model" = normal case; "low" = under 65% of residents on the voter roll (students, conscripts,
    non-citizens) or under 1,000 residents; "district" = voter roll unusable (prisons, dorm campuses, workplaces),
    so the mahalle gets its district's average shape."""
    with (ROOT / "data" / "age" / "tuik_ilce_yas_2023.csv").open(encoding="utf-8") as source:
        tuik = {r["district"]: r for r in csv.DictReader(l for l in source if not l.startswith("#"))}
    out = {}
    for d, t in tuik.items():
        Q = [p for p in props if p["district"] == d and (p.get("pop2023") or 0) > 0 and not p.get("osb")]
        pop = np.array([p["pop2023"] for p in Q], float)
        V = np.array([(p.get("voters") or {}).get("2023") or 0 for p in Q], float)
        share = V / pop
        ok = (share >= 0.5) & (share <= 1.0) & (pop >= 200)                 # skip prisons, dorms, workplaces, tiny places
        u = 1 - share
        u_d = np.average(u[ok], weights=pop[ok])
        u = np.where(ok, u, u_d)
        C, S = float(t["age0_14"]), float(t["age65plus"])
        kappa, k = 1.0, 1.0
        for _ in range(25):                                                  # rake to the district totals
            pyr = [_pyramid(_fit_r(min(max(kappa * x, 0.03), 0.55), k), k) for x in u]
            c = np.array([n[U15].sum() for n in pyr]); s = np.array([n[O65].sum() for n in pyr])
            ec, es = C / (c * pop).sum(), S / (s * pop).sum()
            kappa *= ec; k *= es
            if abs(ec - 1) < 1e-4 and abs(es - 1) < 1e-4: break
        for p, n, good in zip(Q, pyr, ok):
            sh = ((p.get("voters") or {}).get("2023") or 0) / p["pop2023"]
            conf = "district" if not good else "low" if sh < 0.65 or p["pop2023"] < 1000 else "model"
            out[p["id"]] = {"median": round(float(_median(n)), 1), "p65": round(100 * float(n[O65].sum()), 1), "conf": conf}
        for i in age_checks([(p["id"], out[p["id"]]["median"], 100 * (1 - sh), p["pop2023"])
                             for p, sh in zip(Q, share) if out[p["id"]]["conf"] != "district"]):
            out[i]["check"] = LOW_CONFIDENCE
        print(f"age model {d}: under-18 scale {kappa:.2f}, 65+ scale {k:.2f}, "
              f"median age range {min(o['median'] for o in (out[p['id']] for p in Q)):.0f}–{max(o['median'] for o in (out[p['id']] for p in Q)):.0f}")
    return out


def estimate_units(units, totals):
    """The same model for any Turkish city (used by the world atlas, e.g. Istanbul).

    units: [{"id", "group" (district), "pop", "voters"}] with population and the voter roll of the same year;
    totals: {group: (share aged 0-14, share aged 65+)} from TÜİK district figures for that year.
    Returns {id: {"median", "p65", "nonvoter", "conf", ["check"]}}; nonvoter = % of residents not on the voter roll."""
    out = {}
    for d, (C, S) in totals.items():
        Q = [u for u in units if u["group"] == d and (u.get("pop") or 0) > 0]
        if not Q: continue
        pop = np.array([u["pop"] for u in Q], float)
        share = np.array([(u.get("voters") or 0) for u in Q], float) / pop
        ok = (share >= 0.5) & (share <= 1.0) & (pop >= 200)
        u = 1 - share
        u_d = np.average(u[ok], weights=pop[ok]) if ok.any() else 0.25
        u = np.where(ok, u, u_d)
        C, S = C * pop.sum(), S * pop.sum()               # district shares -> counts for the units' own total
        kappa, k = 1.0, 1.0
        for _ in range(25):
            pyr = [_pyramid(_fit_r(min(max(kappa * x, 0.03), 0.55), k), k) for x in u]
            c = np.array([n[U15].sum() for n in pyr]); s = np.array([n[O65].sum() for n in pyr])
            ec, es = C / (c * pop).sum(), S / (s * pop).sum()
            kappa *= ec; k *= es
            if abs(ec - 1) < 1e-4 and abs(es - 1) < 1e-4: break
        for q, n, good, sh in zip(Q, pyr, ok, share):
            conf = "district" if not good else "low" if sh < 0.65 or q["pop"] < 1000 else "model"
            out[q["id"]] = {"median": round(float(_median(n)), 1), "p65": round(100 * float(n[O65].sum()), 1),
                            "nonvoter": round(100 * (1 - sh), 1) if good else None, "conf": conf}
        for i in age_checks([(q["id"], out[q["id"]]["median"], out[q["id"]]["nonvoter"], q["pop"]) for q in Q if out[q["id"]]["conf"] != "district"]):
            out[i]["check"] = LOW_CONFIDENCE
    return out
