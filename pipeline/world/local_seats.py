"""Public city-council rosters and Australian federal seats."""
import json
import re
from urllib.parse import unquote

from bs4 import BeautifulSoup
from shapely.geometry import shape
from shapely import make_valid

from adapters import read_shp
from directory import RAW

WIKI_API = 'https://en.wikipedia.org/w/api.php?action=parse&prop=text&format=json&page='
URLS = {
    'chi.geojson': 'https://data.cityofchicago.org/resource/p293-wvbd.geojson',
    'chi.json': 'https://data.cityofchicago.org/resource/7ia9-ayc2.json',
    'ny.geojson': 'https://data.cityofnewyork.us/resource/872g-cjhh.geojson',
    'ny-council.html': 'https://council.nyc.gov/districts/',
    'la.geojson': ('https://maps.lacity.org/lahub/rest/services/Boundaries/MapServer/13/query'
                   '?where=1%3D1&outFields=*&outSR=4326&geometryPrecision=5&f=geojson'),
    'la-dir.html': 'https://lacity.gov/directory',
    'tor.json': ('https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/datastore_search'
                 '?resource_id=7672dac5-b383-4d7c-90ec-291dc69d37bf&limit=100'),
    'councillors.html': 'https://www.toronto.ca/city-government/council/members-of-council/',
    'bos.geojson': ('https://services.arcgis.com/sFnw0xNflSi8J0uh/arcgis/rest/services/'
                    'CityCouncilDistricts_2023_5_25/FeatureServer/0/query'
                    '?where=1%3D1&outFields=DISTRICT,LONGNAME&outSR=4326&geometryPrecision=5&f=geojson'),
    'bos.html': 'https://www.boston.gov/departments/city-council',
    'dc-wards.geojson': ('https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/'
                         'Administrative_Other_Boundaries_WebMercator/MapServer/53/query'
                         '?where=1%3D1&outFields=WARD,NAME,REP_NAME&outSR=4326&geometryPrecision=5&f=geojson'),
    'dc.html': 'https://dccouncil.gov/councilmembers/',
    'phl-council.geojson': ('https://services7.arcgis.com/ZodPOMBKsdAsTqF4/arcgis/rest/services/'
                            'Philadelphia_City_Council_Districts/FeatureServer/0/query'
                            '?where=1%3D1&outFields=Number,District,Rep,Website&outSR=4326&geometryPrecision=5&f=geojson'),
    'phl.html': 'https://phlcouncil.com/council-members/',
    'au.zip': 'https://www.aec.gov.au/Electorates/files/2025/AUS-March-2025-esri.zip',
    'wiki-sf-bos.json': WIKI_API + 'San_Francisco_Board_of_Supervisors',
    'wiki-dc-council.json': WIKI_API + 'Council_of_the_District_of_Columbia',
    'wiki-phl-council.json': WIKI_API + 'Philadelphia_City_Council',
    'wiki-bos-council.json': WIKI_API + 'Boston_City_Council',
    'wiki-nyc-council.json': WIKI_API + 'New_York_City_Council',
    'wiki-chi-council.json': WIKI_API + 'Chicago_City_Council',
    'wiki-la-council.json': WIKI_API + 'Los_Angeles_City_Council',
    'wiki-tor-council.json': WIKI_API + 'Toronto_City_Council',
    'wiki-ny-senate.json': WIKI_API + 'New_York_State_Senate',
    'wiki-au-house.json': WIKI_API + 'Members_of_the_Australian_House_of_Representatives,_2025%E2%80%932028',
}
COUNCILS = {
    'losangeles': ('la.geojson', 'District', 15),
    'chicago': ('chi.geojson', 'ward', 50),
    'newyork': ('ny.geojson', 'coundist', 51),
    'toronto': ('tor.json', 'AREA_SHORT_CODE', 25),
    'sanfrancisco': ('sf.geojson', 'sup_dist', 11),
    'washington': ('dc-wards.geojson', 'WARD', 8),
    'philadelphia': ('phl-council.geojson', 'Number', 10),
    'boston': ('bos.geojson', 'DISTRICT', 9),
}


def read(filename):
    return json.loads((RAW / filename).read_text())


def table(filename):
    return BeautifulSoup((RAW / filename).read_text(), 'html.parser').select('tr')


def wiki_soup(filename):
    return BeautifulSoup(read(filename)['parse']['text']['*'], 'html.parser')


def clean(text):
    return re.sub(r'\[.*?\]', '', text).strip()


def cell_wiki(cell, name=None):
    parts = [p.lower().strip('.,') for p in (name or '').split() if len(p) > 2]
    for a in cell.select('a[href^="/wiki/"]'):
        href = a['href']
        if ':' in href or 'redlink' in href:
            continue
        t = a.get_text(' ', strip=True).lower()
        if not parts or parts[-1] in t or t in (name or '').lower():
            return 'en:' + unquote(href.removeprefix('/wiki/')).replace('_', ' ')
    return None


def wiki_district_table(filename, table_idx=0, district_col=0, name_col=1, party_col=None):
    out = {}
    for tr in wiki_soup(filename).select('table.wikitable')[table_idx].select('tr')[1:]:
        tds = tr.select('th,td')
        if len(tds) <= max(district_col, name_col, party_col or 0):
            continue
        m = re.search(r'\d+', tds[district_col].get_text(' ', strip=True))
        if not m:
            continue
        name = re.sub(r'\s*,.*|\s*\(.*?\)|Leader of.*', '', clean(tds[name_col].get_text(' ', strip=True))).strip()
        party = clean(tds[party_col].get_text(' ', strip=True)) if party_col is not None else None
        party = {'Dem': 'Democratic', 'Rep': 'Republican', 'WFP': 'Working Families'}.get(party, party)
        out[int(m[0])] = {'name': name, 'party': party or None, 'wiki': cell_wiki(tds[name_col], name)}
    return out


def dc_wiki_roster():
    """Return ({ward: meta}, [at-large/chair meta]) from the DC Council Wikipedia table."""
    wards, at_large, last_party = {}, [], None
    for tr in wiki_soup('wiki-dc-council.json').select('table.wikitable')[0].select('tr')[1:]:
        tds = tr.select('td')
        if not tds:
            continue
        seat = None
        if re.fullmatch(r'Chair|At-large|Ward \d+', tds[0].get_text(' ', strip=True)):
            seat, name_td = tds[0].get_text(' ', strip=True), tds[1]
        else:
            seat, name_td = 'At-large', tds[0]
        last_txt = clean(tds[-1].get_text(' ', strip=True))
        if last_txt in ('Democratic', 'Republican', 'Independent', 'Statehood Green'):
            last_party = last_txt
        name = clean(name_td.get_text(' ', strip=True))
        info = {'seat': seat, 'name': name, 'party': last_party, 'wiki': cell_wiki(name_td, name)}
        if seat.startswith('Ward '):
            wards[int(seat.split()[1])] = info
        else:
            at_large.append(info)
    return wards, at_large


def phl_at_large_urls():
    urls = {}
    soup = BeautifulSoup((RAW / 'phl.html').read_text(), 'html.parser')
    for a in soup.select('a[href*="phlcouncil.com/"]'):
        t = ' '.join(a.get_text(' ', strip=True).split())
        if 'At-Large' in t:
            name = t.split('At-Large', 1)[1].strip()
            urls.setdefault(re.sub(r'[^a-z]', '', name.lower()), a['href'])
    return urls


def boston_roster():
    """Return (district_members, at_large_members) from boston.gov + Wikipedia links."""
    wiki_dist = wiki_district_table('wiki-bos-council.json', 0, 0, 2)
    wiki_all = {re.sub(r'[^a-z]', '', clean(a.get_text()).lower()): 'en:' + unquote(a['href'].removeprefix('/wiki/')).replace('_', ' ')
                for a in wiki_soup('wiki-bos-council.json').select('a[href^="/wiki/"]')
                if ':' not in a['href'] and 'redlink' not in a['href']}
    soup = BeautifulSoup((RAW / 'bos.html').read_text(), 'html.parser')
    districts, at_large = {}, []
    for a in soup.select('a[href*="/departments/city-council/"]'):
        t = ' '.join(a.get_text(' ', strip=True).split())
        href = a['href']
        url = 'https://www.boston.gov' + href if href.startswith('/') else href
        m = re.match(r'^(.+?)\s+(?:City Council President;\s*)?City Councilor,\s*(District (\d+)|At-Large)$', t)
        if not m:
            continue
        name = m[1].strip()
        w = wiki_dist[int(m[3])]['wiki'] if m[3] and int(m[3]) in wiki_dist else wiki_all.get(re.sub(r'[^a-z]', '', name.lower()))
        entry = {'name': name, 'url': url, 'wiki': w}
        if m[3]:
            districts[int(m[3])] = entry
        else:
            at_large.append(entry)
    return districts, at_large


def council(slug, citywide=None):
    geofile, field, size = COUNCILS[slug]
    members = {}
    if slug == 'chicago':
        w = wiki_district_table('wiki-chi-council.json', 0, 0, 1, 4)
        for m in read('chi.json'):
            *last, first = m['alderman'].split(', ')
            n = int(m['ward'])
            members[n] = dict(name=first + ' ' + ', '.join(last), party=w[n]['party'],
                              url=m.get('website', {}).get('url'), wiki=w[n]['wiki'])
    elif slug == 'newyork':
        w = wiki_district_table('wiki-nyc-council.json', 0, 0, 1, 2)
        for row in table('ny-council.html'):
            cells = [x.get_text(' ', strip=True) for x in row.select('td')]
            n = int(cells[0])
            members[n] = dict(name=cells[1], party=cells[4], url=row.a['href'], wiki=w.get(n, {}).get('wiki'))
    elif slug == 'losangeles':
        w = {}
        for tbl in wiki_soup('wiki-la-council.json').select('table.wikitable'):
            hdr = tbl.select('tr')[0].get_text(' ', strip=True)
            if 'District' in hdr and 'Start' in hdr and 'Title' not in hdr:
                for tr in tbl.select('tr')[1:]:
                    tds = tr.select('th,td')
                    if len(tds) >= 4 and tds[0].get_text(strip=True).isdigit():
                        n = int(tds[0].get_text(strip=True))
                        name = clean(tds[2].get_text(' ', strip=True))
                        w[n] = dict(party=clean(tds[3].get_text(' ', strip=True)) or None, wiki=cell_wiki(tds[2], name))
                break
        for row in table('la-dir.html'):
            if row.a:
                m = re.fullmatch(r'Councilmember District (\d+) -\s*(.+)', row.a.get_text(strip=True))
                if m:
                    n = int(m[1])
                    members[n] = dict(name=m[2], party=w.get(n, {}).get('party'), url=row.a['href'], wiki=w.get(n, {}).get('wiki'))
    elif slug == 'toronto':
        w = wiki_district_table('wiki-tor-council.json', 3, 1, 0)
        for row in table('councillors.html'):
            if row.td:
                n = int(row.td.text)
                members[n] = dict(name=row.a.text.strip().removeprefix('Councillor '), url=row.a['href'],
                                  wiki=w.get(n, {}).get('wiki'))
    elif slug == 'sanfrancisco':
        w = wiki_district_table('wiki-sf-bos.json', 0, 0, 2, 4)
        for n, info in w.items():
            members[n] = dict(name=info['name'], party=info['party'],
                              url='https://sfbos.org/', wiki=info['wiki'])
    elif slug == 'washington':
        w_wards, w_at_large = dc_wiki_roster()
        soup = BeautifulSoup((RAW / 'dc.html').read_text(), 'html.parser')
        urls = {}
        for a in soup.select('a[href*="dccouncil.gov/council/"]'):
            t = ' '.join(a.get_text(' ', strip=True).split())
            if t:
                urls[re.sub(r'[^a-z]', '', t.lower().split()[-1])] = a['href']
        for n, info in w_wards.items():
            lname = re.sub(r'[^a-z]', '', info['name'].lower().split()[-1])
            members[n] = dict(name=info['name'], party=info['party'],
                              url=urls.get(lname, 'https://dccouncil.gov/councilmembers/'), wiki=info['wiki'])
        if citywide is not None:
            for info in w_at_large:
                lname = re.sub(r'[^a-z]', '', info['name'].lower().split()[-1])
                role = 'City council · Chair' if info['seat'] == 'Chair' else 'City council · At-Large'
                citywide.append(dict(role=role, name=info['name'], party=info['party'],
                                     url=urls.get(lname, 'https://dccouncil.gov/councilmembers/'), wiki=info['wiki']))
    elif slug == 'philadelphia':
        w = {}
        al_urls = phl_at_large_urls()
        for tr in wiki_soup('wiki-phl-council.json').select('table.wikitable')[0].select('tr')[1:]:
            tds = tr.select('td')
            if len(tds) < 4:
                continue
            d = tds[0].get_text(' ', strip=True)
            name = re.sub(r'\s*,.*|Leader of.*|\[.*?\]', '', tds[1].get_text(' ', strip=True)).strip()
            party = {'Dem': 'Democratic', 'Rep': 'Republican', 'WFP': 'Working Families'}.get(
                tds[3].get_text(strip=True), tds[3].get_text(strip=True))
            wiki = cell_wiki(tds[1], name)
            if d.isdigit():
                w[int(d)] = dict(name=name, party=party, wiki=wiki)
            elif citywide is not None:
                key_name = re.sub(r'[^a-z]', '', name.lower())
                citywide.append(dict(role='City council · At-Large', name=name, party=party,
                                     url=al_urls.get(key_name, 'https://phlcouncil.com/council-members/'), wiki=wiki))
        for f in read(geofile)['features']:
            p = f['properties']
            n = int(p[field])
            members[n] = dict(name=w[n]['name'], party=w[n]['party'], url=p['Website'], wiki=w[n]['wiki'])
    elif slug == 'boston':
        districts, at_large = boston_roster()
        members = districts
        if citywide is not None:
            for item in at_large:
                citywide.append(dict(role='City council · At-Large', **item))

    if slug == 'toronto':
        areas = [(r, json.loads(r['geometry'])) for r in read(geofile)['result']['records']]
    else:
        areas = [(f['properties'], f['geometry']) for f in read(geofile)['features']]
    assert set(members) == {int(p[field]) for p, g in areas} == set(range(1, size + 1)), (slug, sorted(members))
    if slug in ('chicago', 'toronto', 'washington'):
        unit = 'Ward'
    elif slug == 'sanfrancisco':
        unit = 'Supervisorial District'
    else:
        unit = 'District'
    body = 'Board of Supervisors' if slug == 'sanfrancisco' else 'Council' if slug == 'washington' else 'City council'
    for props, geometry in areas:
        n = int(props[field])
        yield f'{body} · {unit} {n}', members[n], make_valid(shape(geometry))


def australia(slug, citywide):
    roster = read('au-roster.json')
    wiki_house = {}
    for tr in wiki_soup('wiki-au-house.json').select('table.wikitable')[3].select('tr')[1:]:
        tds = tr.select('th,td')
        if len(tds) >= 2:
            name = re.sub(r'\(.*?\)|\[.*?\]', '', tds[1].get_text(' ', strip=True)).strip()
            w = cell_wiki(tds[1], name)
            if w:
                wiki_house[re.sub(r'[^a-z]', '', name.lower())] = w
    state = 'NSW' if slug == 'sydney' else 'Victoria'
    base = 'https://www.openaustralia.org.au/'
    for region, name, party in roster['senators']:
        if region == state:
            citywide.append(dict(role='Australian Senate · ' + state, name=name, party=party, url=base + 'senators/'))
    assert len(citywide) == 12
    people = {
        seat.lower(): (seat, dict(name=name, party=party, url=base + 'mps/',
                                  wiki=wiki_house.get(re.sub(r'[^a-z]', '', name.lower()))))
        for seat, name, party in roster['mps']
    }
    assert len(people) == 150
    matched = set()
    for props, g in read_shp(RAW / 'au.zip', enc='latin1', keep=lambda p: p['Elect_div'].lower() in people):
        seat, member = people[props['Elect_div'].lower()]
        matched.add(seat)
        yield 'House of Representatives · ' + seat, member, g
    assert len(matched) == 150
