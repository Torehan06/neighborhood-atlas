"""Render a city page from the one template (pipeline/world/city.html).

The template carries build-time conditionals:
    <!--@if rich--> ... <!--@else--> ... <!--@endif-->
`rich` is true for cities whose manifest has the full set of Ankara-grade features (see layout_flags), so the page
only contains the panels and script for data the city really has. CITY_SLUG is replaced by the city's slug.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RICH_NEEDS = ("archetypes", "commute", "priorities_match")


def layout_flags(manifest):
    feats = (manifest or {}).get("features", {})
    return {"rich": all(feats.get(k, {}).get("available") for k in RICH_NEEDS)}


def render(template, slug, flags):
    out, stack = [], []          # stack of [parent_active, cond_value, in_else]
    active = True
    for line in template.split("\n"):
        s = line.strip()
        if s.startswith("<!--@if ") and s.endswith("-->"):
            name = s[8:-3].strip()
            stack.append([active, bool(flags.get(name)), False])
            active = active and stack[-1][1]
        elif s == "<!--@else-->":
            top = stack[-1]
            top[2] = True
            active = top[0] and not top[1]
        elif s == "<!--@endif-->":
            active = stack.pop()[0]
        elif active:
            out.append(line)
    assert not stack, "unbalanced @if in city.html"
    return "\n".join(out).replace("CITY_SLUG", slug)


def render_for(slug, manifest_path, template=None):
    tpl = template if template is not None else (HERE / "city.html").read_text(encoding="utf-8")
    m = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    return render(tpl, slug, layout_flags(m))
