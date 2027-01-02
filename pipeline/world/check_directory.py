"""Offline validation for all committed profile directories and election joins."""
from collections import Counter
import json
import sys
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_env_site = os.environ.get('ATLAS_SITE_DIR')
SITE = (Path(_env_site) if Path(_env_site).is_absolute() else ROOT / _env_site) if _env_site else (ROOT / 'dist' if (ROOT / 'dist' / 'cities.json').exists() else ROOT / 'site')


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def check():
    officials = read(SITE/'officials.json')
    cities = set(read(ROOT/'pipeline/world/cities.json')) | {'ankara'}
    assert set(officials) == cities
    place_counts = read(SITE/'places/counts.json')
    assert set(place_counts) == cities
    names = read(SITE/'cities.json').get('names', {})
    total = named = places = wiki = wikidata = seats = results = 0
    for slug in sorted(cities):
        folder = SITE/slug
        base = SITE if slug == 'ankara' else folder
        html = (folder/'index.html').read_text()
        assert f'../places/?city={slug}"' in html, slug
        sys.path.insert(0, str(ROOT/'pipeline/world'))
        import page
        assert html == page.render_for(slug, folder/'manifest.json', name=names.get(slug, slug)), slug
        features = read(base/'atlas.json')['mahalle' if slug == 'ankara' else 'units']['features']
        rows = {f['properties']['id']: f['properties'] for f in features}
        groups = {p.get('district') or p.get('group') for p in rows.values()}
        data = officials[slug]
        assert data.get('units', {}).keys() <= rows.keys(), slug
        assert data.get('groups', {}).keys() <= groups, slug
        if data.get('seats'):
            directory = read(folder/'seats.json')
            assert directory['units'].keys() == rows.keys(), slug
            assert all(directory['seats'].values()), (slug, [k for k,v in directory['seats'].items() if not v])
            for rec in list(directory.get('city', [])) + list(directory['seats'].values()):
                if rec.get('wiki'):
                    assert re.fullmatch(r'[a-z-]+:.+', rec['wiki']), (slug, rec)
            if slug == 'london':
                assert sum(1 for v in directory['seats'].values() if v.get('wiki')) >= 85
            if slug == 'paris':
                assert sum(1 for v in directory['seats'].values() if v.get('wiki')) >= 65
            for matches in directory['units'].values():
                assert matches and len({k for k,_ in matches}) == len(matches)
                assert all(k in directory['seats'] and 0 <= share <= 100 for k,share in matches)
            seats += len(directory['units'])
        for ppl in [data.get('city', [])] + list(data.get('groups', {}).values()) + list(data.get('units', {}).values()):
            for rec in ppl:
                if rec.get('wiki'):
                    assert re.fullmatch(r'[a-z-]+:.+', rec['wiki']), (slug, rec)
        for uid,p in rows.items():
            assert data['city'] or data.get('seats') or data.get('groups',{}).get(p.get('group')), (slug,uid)
        if (base/'elections.json').exists():
            elections = read(base/'elections.json')
            assert elections['m'].keys() <= rows.keys(), slug
            contests = {e['id'] for e in elections['elections']}
            for votes in elections['m'].values():
                assert votes.keys() <= contests
                for contest, (_,_,shares) in votes.items():
                    assert shares and all(0 <= v <= 100 for v in shares.values()), (slug,contest)
                    if 'pr_' in contest and slug in ('losangeles','sanfrancisco'):
                        assert set(shares) == {'Yes','No'} and abs(sum(shares.values())-100) < 0.11
            if slug in ('losangeles','sanfrancisco'):
                assert {'2002gov','2002pr_46','2024pr_32','2022ass','2022local_state_superintendent_of_public_instruction',
                        '2024local_district_attorney'} <= contests
                if slug == 'losangeles':
                    mayors = [v['2022local_mayor'][2] for v in elections['m'].values() if '2022local_mayor' in v]
                    assert mayors and all(set(v) == {'KAREN RUTH BASS','RICK J. CARUSO'} for v in mayors)
                    citywide = read(folder/'city_elections.json')
                    assert len(citywide) >= 13 and citywide[0]['year'] == 1993 and citywide[-1]['year'] == 2022
                    assert all(0 < sum(r['votes'].values()) == r['listed'] and r['url'].startswith('https://') for r in citywide)
                if slug == 'sanfrancisco':
                    citywide = read(folder/'city_elections.json')
                    assert len(citywide) >= 18 and citywide[0]['year'] == 1991 and citywide[-1]['year'] == 2019
                    assert all(0 < sum(r['votes'].values()) == r['listed'] and r['url'].startswith('https://') for r in citywide)
                assert (base/'elections.json').read_bytes() == (ROOT/'data/world'/slug/'elections.json').read_bytes()
            if slug in ('sydney','melbourne'):
                assert {'2007fp','2010fp','2013fp','2016fp','2019fp','2022fp','2023ref','2025fp'} <= contests
                citywide = read(folder/'city_elections.json')
                assert len(citywide) == 6 and citywide[0]['year'] == 1990 and citywide[-1]['year'] == 2004
                assert all(0 < sum(r['votes'].values()) == r['listed'] and r['url'].startswith('https://') for r in citywide)
                assert (base/'elections.json').read_bytes() == (ROOT/'data/world'/slug/'elections.json').read_bytes()
            if slug == 'toronto':
                assert {'tor10','tor14','fed15','tor18','fed19','fed21','tor22','tor23','fed25','tor26'} <= contests
                citywide = read(folder/'city_elections.json')
                assert len(citywide) == 6 and citywide[0]['year'] == 1991 and citywide[-1]['year'] == 2006
                assert all(0 < sum(r['votes'].values()) == r['listed'] and r['url'].startswith('https://') for r in citywide)
                assert (base/'elections.json').read_bytes() == (ROOT/'data/world'/slug/'elections.json').read_bytes()
            if slug == 'stockholm':
                assert {'rd10','rf10','kf10','ep14','rd14','rd18','ep19','rd22','rf22','kf22','ep24','rd26','rf26','kf26'} <= contests
                assert (base/'elections.json').read_bytes() == (ROOT/'data/world'/slug/'elections.json').read_bytes()
            if slug == 'amsterdam':
                assert {'gr06','tk06','ps07','ep09','tk10','tk12','gr14','ep14','ref16','tk17','ep19','tk21','tk23','ep24','ref24','tk25','gr26'} <= contests
                citywide = read(folder/'city_elections.json')
                assert len(citywide) >= 16 and citywide[0]['year'] == 1990 and citywide[-1]['year'] == 2005
                assert all(0 < sum(r['votes'].values()) == r['listed'] and r['url'].startswith('https://') for r in citywide)
                assert (base/'elections.json').read_bytes() == (ROOT/'data/world'/slug/'elections.json').read_bytes()
            if slug == 'berlin':
                assert {'agh16','bvv16','bt17','ve17','bt21','agh23','ve23','eu24','bt25','agh26','bvv26'} <= contests
                citywide = read(folder/'city_elections.json')
                assert len(citywide) >= 11 and citywide[0]['year'] == 1990 and citywide[-1]['year'] == 2014
                assert all(0 < sum(r['votes'].values()) == r['listed'] and r['url'].startswith('https://') for r in citywide)
                assert (base/'elections.json').read_bytes() == (ROOT/'data/world'/slug/'elections.json').read_bytes()
            if slug == 'london':
                assert {'mayor00','mayor04','lw04','eu04','mayor08','lw08','mayor12','lw12','mayor16','lw16','eu_ref16','mayor21','lw21','mayor24','lw24','ge24'} <= contests
                citywide = read(folder/'city_elections.json')
                assert len(citywide) >= 18 and citywide[0]['year'] == 1990 and citywide[-1]['year'] == 2024
                assert all(0 < sum(r['votes'].values()) == r['listed'] and r['url'].startswith('https://') for r in citywide)
                assert (base/'elections.json').read_bytes() == (ROOT/'data/world'/slug/'elections.json').read_bytes()
            if slug == 'paris':
                assert {'pres02t1','pres02t2','ref05','pres07t1','pres07t2','pres12t1','pres12t2','euro14','pres17t1','pres17t2','euro19','muni20t1','pres22t1','pres22t2','euro24','leg24t1','muni26t1'} <= contests
                citywide = read(folder/'city_elections.json')
                assert len(citywide) == 5 and citywide[0]['year'] == 1992 and citywide[-1]['year'] == 2001
                assert all(0 < sum(r['votes'].values()) == r['listed'] and r['url'].startswith('https://') for r in citywide)
                assert (base/'elections.json').read_bytes() == (ROOT/'data/world'/slug/'elections.json').read_bytes()
            if slug == 'milan':
                assert {'eu99','ref01','eu04','pol06','pol08','eu09','com11','ref11','pol13','eu14','com16','ref16','pol18','reg18','eu19','ref20','com21','pol22','reg23','eu24','ref25'} <= contests
                citywide = read(folder/'city_elections.json')
                assert len(citywide) == 4 and citywide[0]['year'] == 1993 and citywide[-1]['year'] == 1997
                assert all(0 < sum(r['votes'].values()) == r['listed'] and r['url'].startswith('https://') for r in citywide)
                assert (base/'elections.json').read_bytes() == (ROOT/'data/world'/slug/'elections.json').read_bytes()
            if slug == 'chicago':
                citywide = read(folder/'city_elections.json')
                assert len(citywide) >= 12 and citywide[0]['year'] == 1991 and citywide[-1]['year'] == 2023
                assert all(0 < sum(r['votes'].values()) == r['listed'] and r['url'].startswith('https://') for r in citywide)
            if slug == 'washington':
                assert {'2016pre','2016hou','2018may','2018hou','2020pre','2020hou','2022may','2022hou','2024pre','2024hou'} <= contests
                citywide = read(folder/'city_elections.json')
                assert len(citywide) >= 13 and citywide[0]['year'] == 1990 and citywide[-1]['year'] == 2014
                assert all(0 < sum(r['votes'].values()) == r['listed'] and r['url'].startswith('https://') for r in citywide)
                assert (base/'elections.json').read_bytes() == (ROOT/'data/world'/slug/'elections.json').read_bytes()
            if slug == 'philadelphia':
                assert {'2014gov','2014hou','2015may','2016pre','2016uss','2018gov','2018uss','2018hou','2019may','2020pre','2020hou','2022gov','2022uss','2023may','2024pre','2024uss'} <= contests
                citywide = read(folder/'city_elections.json')
                assert len(citywide) >= 12 and citywide[0]['year'] == 1991 and citywide[-1]['year'] == 2012
                assert all(0 < sum(r['votes'].values()) == r['listed'] and r['url'].startswith('https://') for r in citywide)
                assert (base/'elections.json').read_bytes() == (ROOT/'data/world'/slug/'elections.json').read_bytes()
            if slug == 'boston':
                citywide = read(folder/'city_elections.json')
                assert len(citywide) == 67 and citywide[0]['year'] == 1990 and citywide[-1]['year'] == 2024
                assert all(0 < sum(r['votes'].values()) == r['valid'] <= r['cast'] for r in citywide)
                assert {'2002sos','2022atg','2022aud'} <= contests
                assert {'2002gov','2004pre','2006gov','2008pre','2010gov','2012pre','2014gov','2016pre','2018gov','2020pre','2022gov','2024pre'} <= contests
                assert (base/'elections.json').read_bytes() == (ROOT/'data/world'/slug/'elections.json').read_bytes()
            if slug == 'newyork':
                assert {'2014gov','2016pre','2017may','2018gov','2020pre','2021may','2022gov','2024pre','2025may'} <= contests
                citywide = read(folder/'city_elections.json')
                assert len(citywide) >= 12 and citywide[0]['year'] == 1992 and citywide[-1]['year'] == 2013
                assert all(0 < sum(r['votes'].values()) == r['listed'] and r['url'].startswith('https://') for r in citywide)
                assert (base/'elections.json').read_bytes() == (ROOT/'data/world'/slug/'elections.json').read_bytes()
            if slug == 'mexicocity':
                assert {'pres18','dip18','sen18','pres24','dip24','sen24'} <= contests
                citywide = read(folder/'city_elections.json')
                assert len(citywide) == 4 and citywide[0]['year'] == 1997 and citywide[-1]['year'] == 2012
                assert all(0 < sum(r['votes'].values()) == r['listed'] and r['url'].startswith('https://') for r in citywide)
                assert (base/'elections.json').read_bytes() == (ROOT/'data/world'/slug/'elections.json').read_bytes()
            if slug in ('ankara','istanbul','adana','izmir','bursa'):
                assert elections['counts'].keys() == elections['m'].keys()
                for uid, races in elections['m'].items():
                    assert races.keys() == elections['counts'][uid].keys()
                    for eid, (_, _, shares) in races.items():
                        counts = elections['counts'][uid][eid]
                        assert set(counts['votes']) == set(shares)
                        assert all(round(100*n/counts['valid'],1) == shares[k] for k,n in counts['votes'].items())
            results += len(elections['m'])
        if slug in ('astana','almaty','shymkent'):
            citywide = read(folder/'city_elections.json')
            assert len(citywide) == {'astana':7,'almaty':8,'shymkent':5}[slug]
            assert all(sum(e['votes'].values()) == e['listed'] > 0 and e['url'].startswith('https://www.')
                       for e in citywide)
            assert {2019,2021,2022,2023} <= {e['year'] for e in citywide}
        chambers = {'amsterdam': [('Tweede Kamer',150), ('Eerste Kamer',75)],
                    'berlin': [('Abgeordnetenhaus',153)], 'barcelona': [('Parlament de Catalunya',85)]}
        for role, expected in chambers.get(slug, []):
            members = [p for p in data['city'] if p['role'].startswith(role)]
            assert len(members) == len({p['url'] for p in members}) == expected
            assert all(p['party'] and p['name'] for p in members)
        if slug == 'madrid':
            assert len([p for p in data['city'] if p['role'].startswith('Congreso de los Diputados')]) >= 35
            assert len([p for p in data['city'] if p['role'] == 'Asamblea de Madrid']) == 135
        if slug == 'toronto':
            assert len([p for p in data['city'] if p['role'].startswith('Legislative Assembly of Ontario')]) == 25
        if slug == 'sydney':
            assert len([p for p in data['city'] if p['role'].startswith('NSW Legislative Assembly')]) == 93
        if slug == 'melbourne':
            assert len([p for p in data['city'] if p['role'].startswith('Victorian Legislative Assembly')]) == 88
        if slug == 'barcelona':
            assert len([p for p in data['city'] if p['role'].startswith('Congreso de los Diputados')]) >= 30
        if slug == 'milan':
            assert len([p for p in data['city'] if p['role'].startswith('Consiglio Comunale')]) == 48
        if slug == 'berlin':
            assert len([p for p in data['city'] if p['role'].startswith('Bundestag')]) >= 20
            assert all(any(p['role'].startswith('Bundestag') for p in ppl) for ppl in data['groups'].values())
        if slug == 'paris':
            assert all(any(p['role'].startswith('Sénat') for p in ppl) for ppl in data['groups'].values())
        if slug == 'stockholm':
            assert not data['city']
            for town, size in [('Stockholm',34),('Solna',43),('Sundbyberg',43)]:
                records = data['groups'][town]
                assert sum(p['role'].startswith('Riksdag') for p in records) == size
                assert any(p['role']=='Finansborgarråd' for p in records) == (town=='Stockholm')
        if slug == 'london':
            assert len([p for p in data['city'] if p['role']=='London Assembly · Londonwide']) == 11
            assert set(data['groups']) == groups
            assert len({row[0]['url'] for row in data['groups'].values()}) == 14
            assert all(any(k in p['role'] for p in ppl for k in ('Council leader', 'Executive mayor', 'Mayor', 'Lady Mayor'))
                       for ppl in data['groups'].values())
        if slug in ('madrid','barcelona'):
            catalog = read(ROOT/'pipeline/world/section_sources.json')[slug]
            for district in {uid[5:7] for uid in rows}:
                archive = read(folder/'archive'/f'{district}.json')
                assert list(archive) == [event['label'] for event in catalog]
                assert any(k.startswith('1991') for k in archive)
                for event in archive.values():
                    assert event['sections'] and event['url'].startswith('https://')
                    for section,(registered,cast,valid,counts) in event['sections'].items():
                        assert section.isdigit() and registered >= 0
                        assert all(v>0 for v in counts.values()) and sum(counts.values()) <= valid <= cast
        if slug in ('ankara','istanbul','izmir','bursa','adana','tokyo','osaka','stockholm'):
            arch = read(folder/'district_elections.json')
            assert set(arch['districts']) == groups, (slug, set(arch['districts']) ^ groups)
            assert arch['source_url'].startswith('https://')
            events = arch['elections']
            assert len(events) >= ({'tokyo': 13, 'osaka': 20, 'stockholm': 19}.get(slug, 9)), (slug, len(events))
            assert all(e['url'].startswith('https://') for e in events)
            eids = {e['id'] for e in events}
            for dist, returns in arch['districts'].items():
                assert returns.keys() <= eids
                for eid, (turnout, reg, shares) in returns.items():
                    assert shares and all(0 <= v <= 100 for v in shares.values()), (slug, dist, eid)
                    assert 95 <= sum(shares.values()) <= 102, (slug, dist, eid, sum(shares.values()))
                    assert turnout is None or 0 <= turnout <= 100, (slug, dist, eid, turnout)
        if slug in ('tokyo','osaka'):
            citywide = read(folder/'city_elections.json')
            assert len(citywide) == {'tokyo':3,'osaka':9}[slug]
            assert citywide[0]['year'] == 1991
            assert all(0 < sum(r['votes'].values()) == r['listed'] and r['url'].startswith('https://') for r in citywide)
        listings = read(folder/'places.json')
        areas = read(folder/'place-areas.json')['areas']
        assert areas.keys() == rows.keys(), slug
        for uid, (group, name) in areas.items():
            p = rows[uid]
            assert group == (p.get('district') or p.get('group')) and p['name'] in name, (slug, uid)
        assert place_counts[slug] == Counter(r[1] for items in listings.values() for r in items), slug
        # Guard every city against filtered OSM extracts silently dropping core categories.
        for kind in (
            "nightclub", "place_of_worship", "fitness_centre", "convenience", "post_office",
            "cafe", "restaurant", "bar", "pub", "bakery", "supermarket", "pharmacy",
            "school", "park", "hotel", "museum", "library", "hospital", "clinic",
            "theatre", "books", "sports_centre", "stadium", "townhall", "university",
            "kindergarten", "fast_food", "marketplace", "mall", "department_store",
            "community_centre", "artwork", "attraction",
        ):
            assert place_counts[slug].get(kind, 0) > 0, (slug, kind, "check OSM extract filters")
        assert listings and listings.keys() <= rows.keys(), slug
        for items in listings.values():
            for name,category,lat,lon,*article in items:
                assert name.strip() and category and -90 <= lat <= 90 and -180 <= lon <= 180
                if article and article[0]:
                    assert re.fullmatch(r'[a-z-]+:.+', article[0]), (slug, name, article[0])
                    wiki += 1
                if len(article) > 1:
                    assert len(article) == 2 and re.fullmatch(r'Q[1-9]\d*', article[1])
                    wikidata += 1
            places += len(items)
        named += len(listings)
        total += len(rows)
    for slug, minimum in [('ankara',476), ('adana',163), ('istanbul',771), ('bursa',230), ('izmir',386)]:
        muhtars = officials[slug]['units']
        assert len(muhtars) >= minimum, (slug, len(muhtars))
        for records in muhtars.values():
            assert len(records)==1 and records[0]['role'] in ('Muhtar', 'Muhtar · 2025 municipal report')
            assert records[0]['url'].startswith('https://') and not any(c.isdigit() for c in records[0]['name'])
    for city, count in [('tokyo',23), ('osaka',24)]:
        groups = officials[city]['groups']
        assert len(groups) == count
        assert all(any('ward ' in r['role'].lower() and r['name'] and r['url'].startswith('https://')
                       for r in members) for members in groups.values())
    for town, members in officials['istanbul']['groups'].items():
        council = [r for r in members if r['role'] == town + ' · Metropolitan council']
        assert council and all(r['party'] and r['url'].startswith('https://ibb.istanbul/') for r in council)
        assert len({r['url'] for r in council}) == len(council)
    assert len([k for k in officials['istanbul']['units'] if k.startswith('atasehir-')]) == 17
    assert any('Metropolitan council' in p['role'] for p in officials['izmir']['city'])
    assert any('Metropolitan council' in p['role'] for p in officials['bursa']['groups']['Nilüfer'])
    assert any('District council' in p['role'] for p in officials['adana']['groups']['Seyhan'])
    assert len([p for p in officials['istanbul']['city'] if p['role']=='Provincial party chair']) >= 10
    assert len([p for p in officials['ankara']['city'] if p['role']=='Provincial party chair']) >= 10
    assert len([p for p in officials['istanbul']['groups']['Kadıköy'] if p['role']=='Kadıköy · District party chair']) >= 6
    assert len([p for p in officials['ankara']['groups']['Çankaya'] if p['role']=='Çankaya · District party chair']) >= 6
    assert len([p for p in officials['ankara']['groups']['Çankaya'] if p['role']=='TBMM · Ankara 1. Bölge']) == 13
    assert len([p for p in officials['istanbul']['groups']['Kadıköy'] if p['role']=='TBMM · İstanbul 1. Bölge']) >= 30
    assert len([p for p in officials['izmir']['groups']['Konak'] if p['role']=='TBMM · İzmir 1. Bölge']) >= 12
    assert len([p for p in officials['bursa']['groups']['Nilüfer'] if p['role']=='TBMM · Bursa 1. Bölge']) >= 8
    assert all(any('mayor' in p['role'].lower() or 'Belediye Başkanı' in p['role'] for p in ppl)
               for slug in ('ankara','istanbul','izmir','bursa','adana') for ppl in officials[slug]['groups'].values())
    assert next(p for p in officials['ankara']['city'] if p['name']=='Mansur Yavaş')['party_switch'] == 'CHP → Bağımsız'
    assert next(p for p in officials['izmir']['city'] if p['name']=='Cemil Tugay')['party_switch'] == 'CHP → AK Parti'
    assert next(p for p in officials['bursa']['city'] if p['name']=='Mustafa Bozbey')['party_switch'] == 'CHP → Bağımsız'
    esenyurt_k = next(p for p in officials['istanbul']['groups']['Esenyurt'] if p.get('kayyum'))
    assert esenyurt_k['name'] == 'Ulaş Akhan' and esenyurt_k['kayyum']['elected_mayor'] == 'Ahmet Özer'
    assert esenyurt_k['kayyum']['elected_party'] == 'CHP' and esenyurt_k['kayyum']['previous_role']
    sisli_k = next(p for p in officials['istanbul']['groups']['Şişli'] if p.get('kayyum'))
    assert sisli_k['name'] == 'Ali İkram Tuna' and sisli_k['kayyum']['elected_mayor'] == 'Resul Emrah Şahan'
    assert sisli_k['kayyum']['elected_party'] == 'CHP' and sisli_k['kayyum']['previous_role']
    for dist, name, party, sw in [
        ('Adalar', 'Ali Ercan Akpolat', 'Yeni Parti', 'CHP → Yeni Parti'),
        ('Ataşehir', 'Onursal Adıgüzel', 'Yeni Parti', 'CHP → Yeni Parti'),
        ('Beykoz', 'Alaattin Köseler', 'Yeni Parti', 'CHP → Yeni Parti'),
        ('Beykoz', 'Özlem Vural Gürzel', 'AK Parti', 'CHP → AK Parti'),
        ('Üsküdar', 'Sinem Dedetaş', 'CHP', None),
    ]:
        rec = next(p for p in officials['istanbul']['groups'][dist] if p['name'] == name)
        assert rec['party'] == party and rec.get('party_switch') == sw, (dist, rec)
    main_parties = {'AK Parti', 'CHP', 'MHP', 'Yeni Parti'}
    for slug in ('ankara', 'istanbul', 'izmir', 'bursa', 'adana'):
        assert main_parties <= {p['party'] for p in officials[slug]['city'] if p['role'] == 'Provincial party chair'}, slug
        for town, ppl in officials[slug]['groups'].items():
            chairs = [p['party'] for p in ppl if p['role'] == town + ' · District party chair']
            assert main_parties <= set(chairs) and len(chairs) == len(set(chairs)), (slug, town, chairs)
    for slug in ('ankara', 'istanbul', 'izmir', 'bursa', 'adana'):
        for ppl in [officials[slug]['city']] + list(officials[slug]['groups'].values()):
            for p in ppl:
                if 'party_switch' in p:
                    assert ' → ' in p['party_switch'] and p['party_switch'].split(' → ')[-1] == p['party'], (slug, p)
    ist_mps = {p['name']: p for ppl in officials['istanbul']['groups'].values() for p in ppl if p['role'].startswith('TBMM')}
    ank_mps = {p['name']: p for ppl in officials['ankara']['groups'].values() for p in ppl if p['role'].startswith('TBMM')}
    assert ist_mps['Nimet ÖZDEMİR']['party_switch'] == 'İYİ Parti → CHP → AK Parti'
    assert ank_mps['Adnan BEKER']['party_switch'] == 'İYİ Parti → CHP → Bağımsız'
    assert ank_mps['Kürşad ZORLU']['party_switch'] == 'İYİ Parti → AK Parti'
    assert ank_mps['Murat EMİR']['party_switch'] == 'CHP → Yeni Parti'
    assert 'party_switch' not in ist_mps['Zekeriya YAPICIOĞLU']
    assert 'party_switch' not in ist_mps['Mehmet Önder AKSAKAL']
    assert len([k for k in officials['istanbul']['units'] if k.startswith('kadikoy-')]) == 21
    for slug, role, seats in [
            ('madrid', 'Ayuntamiento de Madrid · Concejal', {'PP': 29, 'Más Madrid': 12, 'PSOE': 11, 'Vox': 3, 'No adscrito': 2}),
            ('barcelona', 'Ajuntament de Barcelona · Regidor/a',
             {'Junts per Barcelona': 11, 'PSC': 10, 'Barcelona en Comú': 9, 'ERC': 5, 'PP': 4, 'Vox': 2})]:
        # The Pleno is one city-wide constituency: every district lists all of it, like TBMM bölge members.
        council = None
        for district, ppl in officials[slug]['groups'].items():
            members = [p for p in ppl if p['role'] == role]
            assert len(members) == len({p['url'] for p in members}) == sum(seats.values()), (slug, district)
            assert all(p['name'] and p['party'] and p['url'].startswith('https://') for p in members)
            assert dict(Counter(p['party'] for p in members)) == seats, (slug, district)
            assert council in (None, members), (slug, district)
            council = members
            assert any(p['role'] in ('Concejal Presidente', f'Regidor del districte · {district}') for p in ppl), (slug, district)
    assert len(officials['berlin']['groups']) == 12
    assert len(officials['mexicocity']['groups']) == 13
    assert len(officials['newyork']['groups']) == 5
    assert len(officials['paris']['groups']) == 141
    for kz_city, kz_count in [('almaty', 8), ('astana', 6), ('shymkent', 5)]:
        assert len(officials[kz_city]['groups']) == kz_count
        assert all(any('Akim' in p['role'] for p in ppl) for ppl in officials[kz_city]['groups'].values())
    for party_city in ('berlin', 'london', 'amsterdam', 'madrid', 'barcelona', 'milan',
                       'toronto', 'sydney', 'melbourne', 'tokyo', 'osaka', 'mexicocity', 'shymkent'):
        assert any('Party ' in p['role'] for p in officials[party_city]['city']), party_city
    assert all(any('Party ' in p['role'] for p in officials['stockholm']['groups'][t])
               for t in ('Stockholm', 'Solna', 'Sundbyberg'))
    assert any('Party ' in p['role'] for p in officials['paris']['groups']['Paris 1er'])
    assert 'vertexaisearch' not in (SITE/'officials.json').read_text(encoding='utf8')
    assert wiki >= 23500, wiki
    print(f'{len(cities)} cities, {total} units, {named} with {places} named places ({wiki} Wikipedia tags, {wikidata} Wikidata links), '
          f'{seats} with seat overlays, {results} with election returns')


if __name__ == '__main__':
    check()
