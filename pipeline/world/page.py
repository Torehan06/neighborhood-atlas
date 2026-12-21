"""Render a city page from the one template (pipeline/world/city.html).

Every city, Ankara included, is rendered from the same template and runs the same program (site/ui/city-core.js). What a
city has beyond the generic layers comes from capability modules (site/ui/mod-*.js) that the page loads when the city's
manifest lists the feature, so the template carries no per-city sections. It still supports build-time conditionals,
`<!--@if flag--> ... <!--@else--> ... <!--@endif-->`, for flags passed to render(). CITY_SLUG and CITY_NAME are replaced.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def layout_flags(manifest):
    return {}


def render(template, slug, flags, name=None):
    out, stack = [], []          # stack of [parent_active, cond_value, in_else]
    active = True
    for line in template.split("\n"):
        s = line.strip()
        if s.startswith("<!--@if ") and s.endswith("-->"):
            name_ = s[8:-3].strip()
            stack.append([active, bool(flags.get(name_)), False])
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
    return "\n".join(out).replace("CITY_SLUG", slug).replace("CITY_NAME", (name or slug).replace("&", "&amp;").replace('"', "&quot;"))


def render_for(slug, manifest_path, template=None, name=None):
    tpl = template if template is not None else (HERE / "city.html").read_text(encoding="utf-8")
    m = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    return render(tpl, slug, layout_flags(m), name)
