"""A short description of each mahalle, written only from measured data in the atlas.

Every clause comes from an official or mapped source (TÜİK population, YSK voter rolls and results, ABB building
records, EGO stops, OSM/Overture places, the rail network). Nothing from the hand-written estimates is used, and a
clause only appears when the mahalle stands out on that measure, so the text says what is distinctive about it.
"""
import bisect

def _get(p, path):
    for k in path.split("."):
        if not isinstance(p, dict) or p.get(k) is None: return None
        p = p[k]
    return p

def _num(n): return f"{round(n):,}"
def _pl(n, one, many): return f"{_num(n)} {one if round(n) == 1 else many}"

LEFT = "Kemal Kılıçdaroğlu"

def describe_all(props):
    """props: list of atlas property dicts. Returns {id: description}."""
    res = [p for p in props if not p.get("osb") and (p.get("pop2023") or 0) >= 1000]
    sorted_vals = {}
    def pct(p, key, fn=None):
        if key not in sorted_vals:
            sorted_vals[key] = sorted(v for v in ((fn or (lambda q: _get(q, key)))(q) for q in res) if v is not None)
        v = (fn or (lambda q: _get(q, key)))(p)
        s = sorted_vals[key]
        if v is None or not s: return None
        return 100 * bisect.bisect_left(s, v) / len(s)
    def median(key, fn=None):
        pct(res[0], key, fn); s = sorted_vals[key]; return s[len(s) // 2]

    left = lambda q: _get(q, "cb2023_r2.shares." + LEFT)
    food_near = lambda q: _get(q, "urban.poi_near.food")
    shops_near = lambda q: _get(q, "urban.poi_near.shops")
    tot_v = sum(_get(q, "voters.2023") or 0 for q in res)
    city_left = sum((left(q) or 0) * (_get(q, "voters.2023") or 0) for q in res) / tot_v
    med_adult = median("adult_share")

    out = {}
    for p in props:
        s = []
        # Record the same selections as the prose, before formatting units or names.
        story = p["story"] = []
        def add(key, **values):
            story.append([key, values] if values else [key])
        pop, dens = p.get("pop2023") or 0, p.get("density") or 0
        if p.get("osb"):
            add("zone")
            out[p["id"]] = "Organised industrial zone: factories and workshops, with no registered residents."
            continue
        if pop < 1000:
            add("small", pop=pop, area=round(p["area_km2"], 1))
            s.append(f"Only {_num(pop)} residents (TÜİK 2023) spread over {p['area_km2']:.1f} km².")
        else:
            d = pct(p, "density")
            add("people", pop=pop, density=round(dens))
            if d >= 90: add("dense")
            elif d < 10: add("thin")
            tail = (", among the densest tenth of the city" if d >= 90 else
                    ", one of the most thinly settled mahalle" if d < 10 else "")
            s.append(f"{_num(pop)} residents at {_num(dens)} per km²{tail}.")
        # who lives here: voter-roll growth and the share of residents who can vote
        g = p.get("growth_14_24")
        if g is not None and pop >= 1000:
            gp = pct(p, "growth_14_24")
            if gp >= 90 or g >= 60:
                add("grow", share=round(g))
                s.append(f"The voter roll has grown {g:.0f}% since 2014, one of the fastest-growing in Ankara.")
            elif g <= -10:
                add("shrink", share=round(-g))
                s.append(f"The voter roll has shrunk {-g:.0f}% since 2014.")
        a = p.get("adult_share")
        if a is not None and pop >= 1000:
            if a > 100:
                add("over")
                s.append("More people are registered to vote here than TÜİK counts as residents, "
                         "as happens where few people live but many are registered at a workplace or old address.")
            elif a < 50:
                add("few", share=round(a), median=round(med_adult))
                s.append(f"Only {a:.0f}% of counted residents are registered voters (typical: {med_adult:.0f}%): "
                         "the population count includes many people who don't vote here, such as children, "
                         "students in dorms or people living in institutions.")
            elif pct(p, "adult_share") < 12:
                add("low", share=round(a), median=round(med_adult))
                s.append(f"Only {a:.0f}% of residents are registered voters (typical: {med_adult:.0f}%), "
                         "pointing to many children or to residents registered elsewhere.")
            elif pct(p, "adult_share") >= 90:
                add("adult", share=round(a), median=round(med_adult))
                s.append(f"An adult-heavy population: {a:.0f}% of residents are registered voters (typical: {med_adult:.0f}%).")
        # buildings (ABB records)
        b, pre, new = _get(p, "urban.bldg"), _get(p, "urban.pre2007"), _get(p, "urban.code2018")
        fl = _get(p, "floors.typ") if "osm" in (p.get("est_src") or "") else None
        if b:
            add("buildings", count=b)
            parts = []
            if pop >= 1000 and 50 <= (a or 0) <= 100 and not p.get("institutional"):   # skip prisons, campuses, workplaces
                ppb = lambda q: (q["pop2023"] / q["urban"]["bldg"]) if _get(q, "urban.bldg") else None
                bq = pct(p, "ppb", ppb)
                if bq >= 85:
                    add("blocks", count=round(pop / b))
                    parts.append(f"big apartment blocks, about {pop / b:.0f} residents per building")
                elif bq < 15:
                    if fl and fl <= 3: add("short")
                    add("light", count=round(pop / b, 1))
                    parts.append(("low-rise, " if fl and fl <= 3 else "") + f"only about {pop / b:.1f} residents per building")
            if new is not None and new >= 25:
                add("new", share=new)
                parts.append(f"{new}% put up under the 2018 earthquake code, so much of it is brand new")
            elif pre is not None and pre >= 90:
                add("old", share=pre)
                parts.append(f"{pre}% of them predate the 2007 earthquake code")
            elif pre is not None and pre <= 40:
                add("old", share=pre)
                parts.append(f"only {pre}% of them predate the 2007 earthquake code")
            if fl:
                add("typical", count=round(fl))
                parts.append(f"typically {fl:.0f} floors")
            s.append(f"{_num(b)} buildings" + (": " + "; ".join(parts) if parts else "") + ".")
        # street life within 500 m (OSM + Overture)
        fn, sh = food_near(p), shops_near(p)
        if fn is not None and pop >= 1000:
            fp = pct(p, "food_near", food_near)
            if fp >= 90:
                add("busy", food=fn, shops=sh)
                s.append(f"A busy commercial area: {_pl(fn, 'restaurant or café', 'restaurants and cafés')} and {_pl(sh, 'shop', 'shops')} within 500 m.")
            elif fp < 10:
                add("quiet", food=fn, shops=sh)
                s.append(f"Few places to eat or shop: {_pl(fn, 'restaurant or café', 'restaurants and cafés')} and {_pl(sh, 'shop', 'shops')} within 500 m.")
            else:
                add("near", food=fn, shops=sh, pharmacy=_get(p, "urban.poi_near.pharmacy") or 0)
                s.append(f"Within 500 m: {_pl(fn, 'restaurant or café', 'restaurants and cafés')}, {_pl(sh, 'shop', 'shops')}"
                         f" and {_pl(_get(p, 'urban.poi_near.pharmacy') or 0, 'pharmacy', 'pharmacies')}.")
        gpc = _get(p, "urban.green_pc")
        if gpc is not None and pop >= 1000:
            gq = pct(p, "urban.green_pc")
            if gq >= 90:
                add("green", area=round(gpc))
                s.append(f"Plenty of public green space: {gpc:.0f} m² per resident.")
            elif gq < 10:
                add("bare", area=round(gpc, 1))
                s.append(f"Very little public green space ({gpc:.1f} m² per resident).")
        # land and hazards (Copernicus DEM, Landsat, OSM roads, ABB fire-brigade records, MTA faults)
        sl = _get(p, "land.slope")
        if sl is not None and pop >= 1000:
            sq = pct(p, "land.slope")
            if sq >= 90:
                add("steep", share=round(sl))
                s.append(f"Built on steep ground: homes sit on an average {sl:.0f}% slope.")
            elif sq < 10:
                add("flat", share=round(sl, 1))
                s.append(f"Flat ground (average slope {sl:.1f}%).")
        ht = _get(p, "land.heat")
        if ht is not None and pop >= 1000 and (_get(p, "land.heat_passes") or 0) >= 4:
            if ht >= 2:
                add("hot", temp=round(ht, 1))
                s.append(f"Runs hot in summer: on clear July–August mornings its ground is {ht:.1f} °C hotter than the city average (Landsat).")
            elif ht <= -2:
                add("cool", temp=round(-ht, 1))
                s.append(f"Stays cool in summer: on clear July–August mornings its ground is {-ht:.1f} °C cooler than the city average (Landsat).")
        rd = _get(p, "hazard.road100")
        if rd is not None and pop >= 1000 and rd >= 40:
            add("road", share=rd)
            s.append(f"{rd}% of residents live within 100 m of a motorway or main road.")
        fl, fk = _get(p, "hazard.flood_per1k"), _get(p, "hazard.flood_calls")
        if fl is not None and fk and fk >= 20 and pct(p, "hazard.flood_per1k") >= 92:
            add("flood", count=fk, rate=round(fl))
            s.append(f"Flooding is a recurring problem: the fire brigade answered {fk} flood calls here since 2017 ({fl:.0f} per 1,000 residents).")
        fa = _get(p, "hazard.fault_km")
        if fa is not None and fa < 3:
            add("fault", km=round(fa, 1))
            s.append(f"A mapped active fault lies about {fa:.1f} km away.")
        # transit
        r800, near, lines = _get(p, "access.rail800"), _get(p, "rail.nearest"), _get(p, "rail.lines") or []
        mins = _get(p, "commute.kizilay") if (p.get("dist_kizilay_km") or 99) >= 1.5 else None
        if r800 is not None and r800 >= 50:
            add("station", share=r800, station=near, lines="/".join(lines))
            if mins: add("travel", time=mins)
            s.append(f"{r800}% of residents live within 800 m of rail ({near}, {'/'.join(lines)})"
                     + (f"; Kızılay is about {mins} minutes away by public transport." if mins else "."))
        elif mins:
            add("travel", time=mins)
            add("remote")
            bus = _get(p, "access.bus300")
            if bus is not None and bus < 60: add("bus", share=bus)
            s.append(f"Kızılay is about {mins} minutes away by public transport, with no rail station within 800 m of most homes"
                     + (f", and only {bus}% of residents are within 300 m of a bus stop." if bus is not None and bus < 60 else "."))
        # politics (YSK)
        l = left(p)
        if l is not None and (_get(p, "voters.2023") or 0) >= 300:
            lp = pct(p, "cb2023_left", left)
            add("vote", share=round(l), average=round(city_left))
            add("left" if lp >= 90 else "right" if lp < 10 else "more" if l > city_left + 5 else "less" if l < city_left - 5 else "same")
            lead = ("one of the strongest opposition mahalle in the city" if lp >= 90 else
                    "one of Erdoğan's strongest mahalle in the city" if lp < 10 else
                    "more opposition-leaning than the city" if l > city_left + 5 else
                    "more pro-Erdoğan than the city" if l < city_left - 5 else "close to the city as a whole")
            w = _get(p, "el2024.winner"); ws = _get(p, f"el2024.shares.{w}") if w else None
            if w and ws: add("mayor", party=w, share=round(ws))
            s.append(f"In the 2023 runoff it gave Kılıçdaroğlu {l:.0f}% (these nine districts: {city_left:.0f}%), {lead}"
                     + (f"; {w} won the 2024 district mayor race here with {ws:.0f}%." if w and ws else "."))
        k = _get(p, "pol.kurd.2023")
        if k is not None and k >= 10 and (_get(p, "voters.2023") or 0) >= 300:
            add("party", share=round(k))
            s.append(f"HDP/YSP/DEM took {k:.0f}% in the 2023 parliamentary vote.")
        out[p["id"]] = " ".join(s)
    return out
