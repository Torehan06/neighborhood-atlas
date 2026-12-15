"""Refresh European parliamentary rosters from official directories.

Writes the selected fields to data/leadership.json. Run turkish_rosters.py
afterwards to rebuild the shared site snapshot. Parliament-wide rosters are
explicitly distinguished from local or constituency mandates.
"""
import json
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from wcommon import get, ROOT

RAW = ROOT / 'data/raw/directory'
URLS = {
    'nl': 'https://www.tweedekamer.nl/kamerleden_en_commissies/alle_kamerleden',
    'nl1': 'https://www.eerstekamer.nl/alle_leden',
    'de2': 'https://www.parlament-berlin.de/das-parlament/abgeordnete/alphabetische-suche',
    'cat': 'https://www.parlament.cat/web/composicio/ple-parlament/circumscripcio-electoral/index.html',
    'se': 'https://data.riksdagen.se/personlista/?valkrets=Stockholms%20kommun&utformat=json',
    'secounty': 'https://data.riksdagen.se/personlista/?valkrets=Stockholms%20l%C3%A4n&utformat=json',
}


def source(key):
    return get(URLS[key], RAW / ('parliament-' + key)).read_text(encoding='utf-8-sig')


def html(key):
    return BeautifulSoup(source(key), 'html.parser')


def member(role, name, party, url):
    if not name or not party or not url.startswith('https://'):
        raise ValueError((role, name, party, url))
    return dict(role=role, name=name, party=party, url=url)


def add(rows, records, expected):
    if len({p['url'] for p in records}) != expected or len(records) != expected:
        raise ValueError(f'Expected {expected} distinct entries, found {len(records)}')
    roles = {p['role'] for p in records}
    old = {p['url']:p for p in rows if p['role'] in roles}
    for record in records:
        prior = old.get(record['url'], {})
        if prior.get('name') == record['name'] and prior.get('wiki'):
            record['wiki'] = prior['wiki']
    rows[:] = [r for r in rows if r['role'] not in roles] + records


def build():
    path = ROOT / 'data/leadership.json'
    data = json.loads(path.read_text())
    dutch = data['amsterdam']['city']
    add(dutch, [member('Tweede Kamer · national', a.get_text(strip=True),
                       a.parent.parent.span.get_text(strip=True), urljoin(URLS['nl'], a['href']))
                for a in html('nl').select('main h3 a[href*="/alle_kamerleden/"]')], 150)
    senators = []
    for a in html('nl1').select('a[href^="/persoon/"]'):
        name, party, *_ = a.select_one('.persoon_bijschrift').stripped_strings
        senators.append(member('Eerste Kamer · national', name, party, urljoin(URLS['nl1'], a['href'])))
    add(dutch, senators, 75)

    berlin = []
    for a in html('de2').select('main a[href^="/Abgeordnete/"]'):
        surname, given, group = a.get_text(strip=True).split(', ')
        berlin.append(member('Abgeordnetenhaus · Berlin', given+' '+surname, group, urljoin(URLS['de2'], a['href'])))
    add(data['berlin']['city'], berlin, 153)

    chamber = html('cat')
    barcelona = []
    head = next(h for h in chamber.select('h2') if h.get_text(strip=True).endswith('de Barcelona'))
    for party in head.find_next_sibling('dl').select('dt'):
        for a in party.find_next_sibling('dd').select('a[href*="diputats-fitxa"]'):
            name = re.sub(r'^.*?Sr(?:a)?\.\s+', '', a.get_text(strip=True))
            barcelona.append(member('Parlament de Catalunya · Barcelona', name, party.get_text(strip=True),
                                    urljoin(URLS['cat'], a['href'])))
    add(data['barcelona']['city'], barcelona, 85)

    stockholm = data['stockholm']
    groups = stockholm.setdefault('groups', {})
    for key, district, towns in [('se', 'Stockholms kommun', ['Stockholm']),
                                 ('secounty', 'Stockholms län', ['Solna', 'Sundbyberg'])]:
        roster = json.loads(source(key))['personlista']
        serving = []
        for person in roster['person']:
            if person['valkrets'] != district or 'tjänstgörande' not in person['status'].lower():
                raise ValueError(person['status'])
            record = member('Riksdag · '+district, person['tilltalsnamn']+' '+person['efternamn'],
                            person['parti'], 'https://www.riksdagen.se/sv/ledamoter-och-partier/ledamot/_'+
                            person['intressent_id']+'/')
            record['position'] = person['status']
            serving.append(record)
        for town in towns:
            add(groups.setdefault(town, []), serving, int(roster['@hits']))
    for row in stockholm['city'][:]:
        if row['role'] == 'Finansborgarråd':
            groups['Stockholm'].insert(0, row)
            stockholm['city'].remove(row)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1)+'\n')


if __name__ == '__main__':
    build()
