"""Germany (Berlin): official results by Wahlbezirk, spread over LOR planning areas by area.

Sources (Landeswahlleiterin Berlin / Amt für Statistik Berlin-Brandenburg open data, wahlen-berlin.de):
  BU2025   Bundestag 2025, Zweitstimmen, by Wahlbezirk (2025 districts)
  BT2021   Bundestag 2021 Zweitstimmen (with the 11 Feb 2024 partial repeat), official conversion onto the 2025 districts
  EU2024   European election 2024 by Wahlbezirk
  AGH2023  Abgeordnetenhaus 2023 repeat election Zweitstimmen, official conversion onto the 2026 districts
  AGH2026  Abgeordnetenhaus 2026 Zweitstimmen by Wahlbezirk (2026 districts)
Geometries: Urnenwahlbezirke and Briefwahlbezirke of the 2026 Abgeordnetenhaus election (Geoportal Berlin WFS
wahlgebiete_agh2026), the only district outlines on the Geoportal WFS. Older districts are matched to them by number.

Postal votes: each Briefwahlbezirk is listed in the data as the postal district of a group of Urnenwahlbezirke. Its votes
are shared among that group's Urnenwahlbezirke in proportion to the voters with a Wahlschein (A2) in each, then spread over
planning areas with the district. Turnout = (votes cast in person + postal votes shared this way) / registered voters.
"""
import re
from collections import defaultdict
import numpy as np, shapely
from pyproj import Transformer
from shapely.geometry import shape
from wcommon import ROOT, get
from xlsx import read_xlsx

RAW = ROOT / "data" / "raw" / "world" / "de_votes"
RAW.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "neighborhood-atlas data pipeline"}
S = "https://download.statistik-berlin-brandenburg.de/"
WFS = ("https://gdi.berlin.de/services/wfs/wahlgebiete_agh2026?service=WFS&version=2.0.0&request=GetFeature"
       "&typeNames=wahlgebiete_agh2026:agh2026_{}&outputFormat=application/json&srsName=EPSG:4326")
# id, label, kind, date, file, url, sheet, base file for the Wahlschein weights
DE_E = [
    ("bt21", "2021 Bundestag (Zweitstimmen, incl. 2024 partial repeat)", "bt", 2021.74, "DL_BE_BT2025_BT2021", S + "130b728534514706/795297deeea2/DL_BE_BT2025_BT2021.xlsx", 3, "bt25"),
    ("agh23", "2023 Abgeordnetenhaus (Zweitstimmen, repeat election)", "agh", 2023.12, "DL_BE_AGH2026_AGH2023", S + "eddea71cdf4e6f2b/291e0923b0a7/DL_BE_AGH2026_AGH2023.xlsx", 3, "agh26"),
    ("eu24", "2024 European Parliament", "eu", 2024.44, "DL_BE_EU2024", "https://www.wahlen-berlin.de/wahlen/EU2024/AFSPRAES/DL/DL_BE_EU2024.xlsx", 3, None),
    ("bt25", "2025 Bundestag (Zweitstimmen)", "bt", 2025.15, "DL_BE_BU2025", "https://www.wahlen-berlin.de/wahlen/BU2025/afspraes/DL/DL_BE_BU2025.xlsx", 4, None),
    ("agh26", "2026 Abgeordnetenhaus (Zweitstimmen)", "agh", 2026.72, "DL_BE_AGHBVV2026", "https://www.wahlen-berlin.de/wahlen/BE2026/Afspraes/AGH/DL/DL_BE_AGHBVV2026.xlsx", 4, None),
]
PARTY = {"CDU": "CDU", "SPD": "SPD", "GRÜNE": "Grüne", "DIE LINKE": "Linke", "AFD": "AfD", "FDP": "FDP", "BSW": "BSW"}
COL = {"CDU": "#555555", "SPD": "#e3000f", "Grüne": "#46962b", "Linke": "#be3075", "AfD": "#009ee0", "FDP": "#ffcc00",
       "BSW": "#7d254f", "Other": "#999999"}


def grp_key(bez, code):
    """Briefwahlbezirk code with the district number stripped: '011A' and '1A' both give ('01', '1A')."""
    code = (code or "").strip()
    if len(code) >= 4 and code.startswith(bez): code = code[2:]
    return bez, code


def read_rows(fn, url, sheet):
    """Rows of one results table: dicts with type, adr, bez, grp, reg, voters, valid, a2 and votes {Berlin party group: n}."""
    path = get(url, RAW / f"{fn}.xlsx", headers=UA)
    t = read_xlsx(path, sheet); h = [re.sub(r"\s+", " ", (x or "").replace("\n", " ")).strip() for x in t[0]]
    ix = lambda *ns: next((h.index(n) for n in ns if n in h), None)
    iT, iA, iB, iG = ix("Wahlbezirksart", "WBezArt"), ix("Adresse"), ix("Bezirksnummer", "Bezirk"), ix("Briefwahlbezirk", "Briefwahlbezirksnummer")
    iR, iV, iL, iA2 = ix("Wahlberechtigte insgesamt", "Wahlberechtigte"), ix("Wählende"), ix("Gültige Stimmen", "gültig"), ix("Wahlberechtigte A2")
    pc = {j: PARTY[n.upper()] for j, n in enumerate(h) if n.upper() in PARTY}
    num = lambda r, i: float(r[i] or 0) if i is not None and i < len(r) else 0.0
    out = []
    for r in t[1:]:
        if len(r) <= iL or not r[iA]: continue
        votes = {p: num(r, j) for j, p in pc.items()}
        valid = num(r, iL); votes["Other"] = max(valid - sum(votes.values()), 0)
        out.append({"type": r[iT], "adr": r[iA], "bez": r[iB].zfill(2), "grp": grp_key(r[iB].zfill(2), r[iG]), "reg": num(r, iR),
                    "voters": num(r, iV), "valid": valid, "a2": num(r, iA2) if iA2 is not None else None, "votes": votes})
    return out


def germany(c, U):
    ids = [u["id"] for u in U]
    tr = Transformer.from_crs(4326, 25833, always_xy=True)
    proj = lambda g: shapely.transform(g, lambda a: np.column_stack(tr.transform(a[:, 0], a[:, 1])))
    ug = [proj(u["geometry"]) for u in U]; tree = shapely.STRtree(ug)
    # district outlines (2026 Abgeordnetenhaus election)
    uwb, bwb = {}, defaultdict(list)
    for kind in ("uwb", "bwb"):
        f = get(WFS.format(kind), RAW / f"agh2026_{kind}.geojson", headers=UA)
        for ft in __import__("json").load(open(f))["features"]:
            g = shapely.make_valid(proj(shape(ft["geometry"]))); p = ft["properties"]
            if kind == "uwb": uwb[p["uwb"]] = g
            else: bwb[grp_key(p["bez"], p["bwb"])].append(g)
    bwb = {k: shapely.union_all(v) for k, v in bwb.items()}
    cache = {}
    def spread(key, g):
        """[(unit id, share of the district's area inside that unit)], cached."""
        if key not in cache:
            a = g.area
            cache[key] = [(ids[j], g.intersection(ug[j]).area / a) for j in tree.query(g, predicate="intersects")] if a > 0 else []
        return cache[key]

    tables = {eid: read_rows(fn, url, sh) for eid, _, _, _, fn, url, sh, _ in DE_E}
    a2base = {eid: {r["adr"]: r["a2"] for r in tables[eid] if r["type"] == "W"} for eid in tables}
    E, M, stats = [], defaultdict(dict), {}
    for eid, label, kind, date, fn, url, sh, base in DE_E:
        rows = tables[eid]; wts = a2base[base] if base else a2base[eid]
        W = defaultdict(list); B = {}
        for r in rows:
            if r["type"] == "W": W[r["grp"]].append(r)
            else:
                b = B.setdefault(r["grp"], {"voters": 0.0, "valid": 0.0, "votes": defaultdict(float)})
                b["voters"] += r["voters"]; b["valid"] += r["valid"]
                for p, v in r["votes"].items(): b["votes"][p] += v
        acc = defaultdict(lambda: {"votes": defaultdict(float), "voters": 0.0, "reg": 0.0})
        n_exact = n_group = n_lost = 0
        def put(spreading, votes, voters, reg):
            for uid, f in spreading:
                a = acc[uid]; a["voters"] += f * voters; a["reg"] += f * reg
                for p, v in votes.items(): a["votes"][p] += f * v
        for gk in set(W) | set(B):
            ws = W.get(gk, []); b = B.get(gk)
            wt = [wts.get(r["adr"]) or 0.0 for r in ws]
            if sum(wt) <= 0: wt = [r["reg"] for r in ws]
            tot = sum(wt)
            for r, w in zip(ws, wt):
                votes = dict(r["votes"]); voters = r["voters"]
                if b and tot > 0:
                    for p, v in b["votes"].items(): votes[p] = votes.get(p, 0.0) + v * w / tot
                    voters += b["voters"] * w / tot
                g = uwb.get(r["adr"][:2] + r["adr"][3:].zfill(3))
                if g is not None: n_exact += 1; put(spread(("u", r["adr"]), g), votes, voters, r["reg"])
                elif gk in bwb: n_group += 1; put(spread(("b", gk), bwb[gk]), votes, voters, r["reg"])
                else:                               # no outline for its postal group in 2026: the matched districts of the same
                    key = r["adr"][:2] + r["adr"][3:4]       # Bezirk and hundred-block (Berlin numbers districts in area blocks)
                    sib = [g2 for k2, g2 in uwb.items() if k2[:2] + k2[2:3] == key]
                    if sib: n_group += 1; put(spread(("s", key), shapely.union_all(sib)), votes, voters, r["reg"])
                    else: n_lost += 1
            if b and not ws:                        # postal district without polling-station districts: its own outline
                if gk in bwb: put(spread(("b", gk), bwb[gk]), b["votes"], b["voters"], 0.0)
                else: n_lost += 1
        stats[eid] = (n_exact, n_group, n_lost)
        E.append({"id": eid, "label": label, "kind": kind, "date": date})
        for uid, a in acc.items():
            t = sum(a["votes"].values())
            if t >= 100 and a["reg"] > 0:
                M[uid][eid] = [round(100 * a["voters"] / a["reg"], 1), round(a["reg"]),
                               {p: round(100 * v / t, 1) for p, v in sorted(a["votes"].items(), key=lambda kv: (kv[0] == "Other", -kv[1]))}]
    print("  districts placed by own outline / by postal-group outline / dropped:", stats)
    sh = lambda m, e, p: m[e][2].get(p, 0.0) if e in m else None
    D = {}
    for uid, m in M.items():
        a, b = sh(m, "bt25", "AfD"), None
        l25, l21 = sh(m, "bt25", "Linke"), sh(m, "bt21", "Linke")
        D[uid] = {"afd25": a, "linke_shift": round(l25 - l21, 1) if l25 is not None and l21 is not None else None}
    allids = [e["id"] for e in E]; late = [e for e in allids if e in ("eu24", "bt25", "agh26")]
    return {"elections": E, "colors": COL,
            "series": [{"n": n, "c": COL[n], "ids": late if n == "BSW" else allids, "parties": [n]}
                       for n in ("CDU", "SPD", "Grüne", "Linke", "AfD", "FDP", "BSW")],
            "series_note": "share of valid list votes (Zweitstimmen; party vote at the European election)",
            "derived": [{"id": "afd25", "label": "AfD Zweitstimmen 2025", "fmt": "pct"},
                        {"id": "linke_shift", "label": "Change in Linke vote 2021→25", "fmt": "pp", "div": 10}],
            "m": dict(M), "d": D,
            "source": "Landeswahlleiterin Berlin / Amt für Statistik Berlin-Brandenburg: official results by Wahlbezirk for the 2025 Bundestag, "
                      "2024 European and 2026 Abgeordnetenhaus elections, and the Amt's own conversions of the 2021 Bundestag (incl. the 2024 "
                      "partial repeat) and 2023 Abgeordnetenhaus results onto the 2025 and 2026 districts. Postal votes are counted in separate "
                      "Briefwahlbezirke; each one is shared among the polling-station districts it is grouped with in the data, in proportion to "
                      "their voters with a Wahlschein, and districts are spread over planning areas by area. Turnout is votes cast, postal "
                      "included, over registered voters. Outlines are the 2026 district outlines (Geoportal Berlin); districts that changed "
                      "number since are placed by their postal district's outline. Shares are of valid list votes."}
