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
        pop, dens = p.get("pop2023") or 0, p.get("density") or 0
        if p.get("osb"):
            out[p["id"]] = "Organised industrial zone: factories and workshops, with no registered residents."
            continue
        if pop < 1000:
            s.append(f"Only {_num(pop)} residents (TÜİK 2023) spread over {p['area_km2']:.1f} km².")
        else:
            d = pct(p, "density")
            tail = (", among the densest tenth of the city" if d >= 90 else
                    ", one of the most thinly settled mahalle" if d < 10 else "")
            s.append(f"{_num(pop)} residents at {_num(dens)} per km²{tail}.")
        # who lives here: voter-roll growth and the share of residents who can vote
        g = p.get("growth_14_24")
        if g is not None and pop >= 1000:
            gp = pct(p, "growth_14_24")
            if gp >= 90 or g >= 60:
                s.append(f"The voter roll has grown {g:.0f}% since 2014, one of the fastest-growing in Ankara.")
            elif g <= -10:
                s.append(f"The voter roll has shrunk {-g:.0f}% since 2014.")
        a = p.get("adult_share")
        if a is not None and pop >= 1000:
            if a > 100:
                s.append("More people are registered to vote here than TÜİK counts as residents, "
                         "as happens where few people live but many are registered at a workplace or old address.")
            elif a < 50:
                s.append(f"Only {a:.0f}% of counted residents are registered voters (typical: {med_adult:.0f}%): "
                         "the population count includes many people who don't vote here, such as children, "
                         "students in dorms or people living in institutions.")
            elif pct(p, "adult_share") < 12:
                s.append(f"Only {a:.0f}% of residents are registered voters (typical: {med_adult:.0f}%), "
                         "pointing to many children or to residents registered elsewhere.")
            elif pct(p, "adult_share") >= 90:
                s.append(f"An adult-heavy population: {a:.0f}% of residents are registered voters (typical: {med_adult:.0f}%).")
        # buildings (ABB records)
        b, pre, new = _get(p, "urban.bldg"), _get(p, "urban.pre2007"), _get(p, "urban.code2018")
        fl = _get(p, "floors.typ") if "osm" in (p.get("est_src") or "") else None
        if b:
            parts = []
            if pop >= 1000 and 50 <= (a or 0) <= 100 and not p.get("institutional"):   # skip prisons, campuses, workplaces
                ppb = lambda q: (q["pop2023"] / q["urban"]["bldg"]) if _get(q, "urban.bldg") else None
                bq = pct(p, "ppb", ppb)
                if bq >= 85: parts.append(f"big apartment blocks, about {pop / b:.0f} residents per building")
                elif bq < 15: parts.append(("low-rise, " if fl and fl <= 3 else "") + f"only about {pop / b:.1f} residents per building")
            if new is not None and new >= 25: parts.append(f"{new}% put up under the 2018 earthquake code, so much of it is brand new")
            elif pre is not None and pre >= 90: parts.append(f"{pre}% of them predate the 2007 earthquake code")
            elif pre is not None and pre <= 40: parts.append(f"only {pre}% of them predate the 2007 earthquake code")
            if fl: parts.append(f"typically {fl:.0f} floors")
            s.append(f"{_num(b)} buildings" + (": " + "; ".join(parts) if parts else "") + ".")
        # street life within 500 m (OSM + Overture)
        fn, sh = food_near(p), shops_near(p)
        if fn is not None and pop >= 1000:
            fp = pct(p, "food_near", food_near)
            if fp >= 90:
                s.append(f"A busy commercial area: {_pl(fn, 'restaurant or café', 'restaurants and cafés')} and {_pl(sh, 'shop', 'shops')} within 500 m.")
            elif fp < 10:
                s.append(f"Few places to eat or shop: {_pl(fn, 'restaurant or café', 'restaurants and cafés')} and {_pl(sh, 'shop', 'shops')} within 500 m.")
            else:
                s.append(f"Within 500 m: {_pl(fn, 'restaurant or café', 'restaurants and cafés')}, {_pl(sh, 'shop', 'shops')}"
                         f" and {_pl(_get(p, 'urban.poi_near.pharmacy') or 0, 'pharmacy', 'pharmacies')}.")
        gpc = _get(p, "urban.green_pc")
        if gpc is not None and pop >= 1000:
            gq = pct(p, "urban.green_pc")
            if gq >= 90: s.append(f"Plenty of public green space: {gpc:.0f} m² per resident.")
            elif gq < 10: s.append(f"Very little public green space ({gpc:.1f} m² per resident).")
        # land and hazards (Copernicus DEM, Landsat, OSM roads, ABB fire-brigade records, MTA faults)
        sl = _get(p, "land.slope")
        if sl is not None and pop >= 1000:
            sq = pct(p, "land.slope")
            if sq >= 90: s.append(f"Built on steep ground: homes sit on an average {sl:.0f}% slope.")
            elif sq < 10: s.append(f"Flat ground (average slope {sl:.1f}%).")
        ht = _get(p, "land.heat")
        if ht is not None and pop >= 1000 and (_get(p, "land.heat_passes") or 0) >= 4:
            if ht >= 2: s.append(f"Runs hot in summer: on clear July–August mornings its ground is {ht:.1f} °C hotter than the city average (Landsat).")
            elif ht <= -2: s.append(f"Stays cool in summer: on clear July–August mornings its ground is {-ht:.1f} °C cooler than the city average (Landsat).")
        rd = _get(p, "hazard.road100")
        if rd is not None and pop >= 1000 and rd >= 40:
            s.append(f"{rd}% of residents live within 100 m of a motorway or main road.")
        fl, fk = _get(p, "hazard.flood_per1k"), _get(p, "hazard.flood_calls")
        if fl is not None and fk and fk >= 20 and pct(p, "hazard.flood_per1k") >= 92:
            s.append(f"Flooding is a recurring problem: the fire brigade answered {fk} flood calls here since 2017 ({fl:.0f} per 1,000 residents).")
        fa = _get(p, "hazard.fault_km")
        if fa is not None and fa < 3:
            s.append(f"A mapped active fault lies about {fa:.1f} km away.")
        # transit
        r800, near, lines = _get(p, "access.rail800"), _get(p, "rail.nearest"), _get(p, "rail.lines") or []
        mins = _get(p, "commute.kizilay") if (p.get("dist_kizilay_km") or 99) >= 1.5 else None
        if r800 is not None and r800 >= 50:
            s.append(f"{r800}% of residents live within 800 m of rail ({near}, {'/'.join(lines)})"
                     + (f"; Kızılay is about {mins} minutes away by public transport." if mins else "."))
        elif mins:
            bus = _get(p, "access.bus300")
            s.append(f"Kızılay is about {mins} minutes away by public transport, with no rail station within 800 m of most homes"
                     + (f", and only {bus}% of residents are within 300 m of a bus stop." if bus is not None and bus < 60 else "."))
        # politics (YSK)
        l = left(p)
        if l is not None and (_get(p, "voters.2023") or 0) >= 300:
            lp = pct(p, "cb2023_left", left)
            lead = ("one of the strongest opposition mahalle in the city" if lp >= 90 else
                    "one of Erdoğan's strongest mahalle in the city" if lp < 10 else
                    "more opposition-leaning than the city" if l > city_left + 5 else
                    "more pro-Erdoğan than the city" if l < city_left - 5 else "close to the city as a whole")
            w = _get(p, "el2024.winner"); ws = _get(p, f"el2024.shares.{w}") if w else None
            s.append(f"In the 2023 runoff it gave Kılıçdaroğlu {l:.0f}% (these nine districts: {city_left:.0f}%), {lead}"
                     + (f"; {w} won the 2024 district mayor race here with {ws:.0f}%." if w and ws else "."))
        k = _get(p, "pol.kurd.2023")
        if k is not None and k >= 10 and (_get(p, "voters.2023") or 0) >= 300:
            s.append(f"The pro-Kurdish YSP took {k:.0f}% in the 2023 parliamentary vote.")
        out[p["id"]] = " ".join(s)
    return out
