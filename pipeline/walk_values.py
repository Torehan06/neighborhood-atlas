"""The two walking measures of data/walk/<slug>.json (pipeline/world/w_junctions.py, w_reach.py) as the fields the site shows.

junc_km2  walkable junctions on built-up land per km2 of built-up land; missing where there is next to no built-up land
junc_n    those junctions
built_km2 built-up land, km2
reach     places an average resident reaches within 800 m on foot, by kind; missing where too few homes are mapped"""
import json
from common import ROOT


def walk_values(slug):
    """{unit id: {field: value}}. A city that could not be measured has no file and gets no fields, never a stand-in."""
    f = ROOT / "data" / "walk" / f"{slug}.json"
    if not f.exists(): return {}
    out = {}
    for i, v in json.loads(f.read_text(encoding="utf-8"))["units"].items():
        out[i] = {k: v[s] for k, s in (("junc_km2", "jd"), ("junc_n", "jn"), ("built_km2", "built"), ("reach", "reach")) if v.get(s) is not None}
    return out
