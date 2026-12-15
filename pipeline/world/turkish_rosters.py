"""Extract names and public roles only from downloaded directories (beautifulsoup4)."""
import json
import re
import unicodedata
from collections import defaultdict
from urllib.parse import unquote

from bs4 import BeautifulSoup
from directory import RAW, SITE, units

ABB = 'https://www.ankara.bel.tr/meclis/uyeler'
TBMM = 'https://www.tbmm.gov.tr'
REGIONS = {
    'ankara': {
        1: ('Çankaya', 'Gölbaşı', 'Mamak'),
        2: ('Altındağ', 'Keçiören', 'Pursaklar'),
        3: ('Etimesgut', 'Sincan', 'Yenimahalle'),
    },
    'istanbul': {
        1: ('Adalar', 'Ataşehir', 'Beykoz', 'Çekmeköy', 'Kadıköy', 'Kartal', 'Maltepe', 'Pendik', 'Sancaktepe', 'Sultanbeyli', 'Tuzla', 'Ümraniye', 'Üsküdar'),
        2: ('Bayrampaşa', 'Beşiktaş', 'Beyoğlu', 'Esenler', 'Eyüpsultan', 'Fatih', 'Gaziosmanpaşa', 'Kâğıthane', 'Sarıyer', 'Sultangazi', 'Şişli', 'Zeytinburnu'),
        3: ('Arnavutköy', 'Avcılar', 'Bağcılar', 'Bahçelievler', 'Bakırköy', 'Başakşehir', 'Beylikdüzü', 'Büyükçekmece', 'Esenyurt', 'Güngören', 'Küçükçekmece'),
    },
    'izmir': {
        1: ('Balçova', 'Buca', 'Gaziemir', 'Güzelbahçe', 'Karabağlar', 'Konak', 'Narlıdere'),
        2: ('Bayraklı', 'Bornova', 'Çiğli', 'Karşıyaka'),
    },
    'bursa': {
        1: ('Nilüfer', 'Osmangazi'),
        2: ('Gürsu', 'Kestel', 'Yıldırım'),
    },
}
TBMM_ALIASES = {
    'evrimrizvanogluemir': 'evrimrizvanoglu',
    'mehmetonderaksakal': 'onderaksakal',
    'mehmetselimensarioglu': 'mehmetsalimensarioglu',
    'rumeysakadakkumas': 'rumeysakadak',
    'sedagoren': 'sedagorenboluk',
    'senanurcelikkanat': 'senanurcelik',
    'dursunmusavatdervisoglu': 'musavatdervisoglu',
    'mehmetmuharremkasapoglu': 'mehmetkasapoglu',
    'mehmetsalihuzun': 'salihuzun',
    'sebnembursaliaksoy': 'sebnembursali',
}
PROVINCE_LABELS = {'ankara': 'Ankara', 'istanbul': 'İstanbul', 'izmir': 'İzmir', 'bursa': 'Bursa', 'adana': 'Adana'}
MUN_OVERRIDES = {'kagithane': 'https://www.kagithane.istanbul/'}


def norm(s):
    return re.sub('[^a-z0-9]', '', unicodedata.normalize('NFD', s.lower().replace('ı', 'i')))


def soup(name):
    return BeautifulSoup((RAW / (name + '.html')).read_text(), 'html.parser')


def wiki_soup(name):
    return BeautifulSoup(json.loads((RAW / name).read_text())['parse']['text']['*'], 'html.parser')


def entry(role, name, party, url, wiki=None):
    out = dict(role=role, name=name.strip(), party=party, url=url)
    if wiki:
        out['wiki'] = wiki
    return out


def tbmm28_index():
    """Return {province_norm: {mp_norm: (region_num, tr_wiki)}} from cached TBMM 28 list."""
    out = defaultdict(dict)
    t5 = wiki_soup('tr-tbmm28.json').select('table.wikitable')[5]
    cur_reg = None
    roman = {'I': 1, 'II': 2, 'III': 3}
    for tr in t5.select('tr')[1:]:
        cells = tr.select('th,td')
        if not cells:
            continue
        first = cells[0].get_text(' ', strip=True)
        if cells[0].has_attr('rowspan') or (len(cells) >= 3 and ('(' in first or len(first.split()) == 1)):
            cur_reg = first
            cells = cells[1:]
        if not cur_reg:
            continue
        prov_match = re.match(r'^([A-ZÇĞİÖŞÜa-zçğıöşü]+)(?:\s*\(([I]+)\))?$', cur_reg)
        if not prov_match:
            continue
        prov = norm(prov_match[1])
        if prov not in PROVINCE_LABELS or not cells:
            continue
        reg_num = roman.get(prov_match[2], 1) if prov_match[2] else 1
        name = re.sub(r'\[.*?\]', '', cells[0].get_text(' ', strip=True)).strip()
        if not name:
            continue
        a = cells[0].select_one('a[href^="/wiki/"]')
        wiki = ('tr:' + unquote(a['href'].removeprefix('/wiki/')).replace('_', ' ')) if a and 'redlink' not in a['href'] else None
        out[prov][norm(name)] = (reg_num, wiki)
    return out


def clean_tr_party(raw_party):
    p = re.sub(r'\(.*?\)', '', raw_party).strip()
    if '>' in p:
        p = p.split('>')[-1].strip()
    p = re.sub(r'\s+', ' ', p).strip(' *-')
    return {
        'AK PARTİ': 'AK Parti', 'AK P.': 'AK Parti', 'AK Parti': 'AK Parti',
        'Yeni P.': 'Yeni Parti', 'Yeni Parti': 'Yeni Parti',
        'Bağz.': 'Bağımsız', 'Bağımsız': 'Bağımsız',
    }.get(p, p or None)


def district_mayors(slug, districts, groups, mayor_wiki):
    """Add verified district mayors for Istanbul, İzmir, Bursa, and Adana from cached Wikipedia tables."""
    s = wiki_soup(f'tr-ilce-{slug}.json')
    tbl = next(t for t in s.select('table.wikitable')
               if 'Belediye Başkanı' in t.select('tr')[0].get_text(' ', strip=True)
               or 'Belediye Başkanları' in t.select('tr')[0].get_text(' ', strip=True))
    existing = {d for d, ppl in groups.items() if any('mayor' in p['role'].lower() or 'Başkanı' in p['role'] for p in ppl)}
    for tr in tbl.select('tr')[2:]:
        tds = tr.select('th,td')
        if len(tds) < 3:
            continue
        d_raw = re.sub(r'\[.*?\]', '', tds[0].get_text(' ', strip=True)).strip()
        district = districts.get(norm(d_raw))
        if not district or district in existing:
            continue
        name = ' '.join(re.sub(r'\[.*?\]|\(.*?\)', '', tds[1].get_text(' ', strip=True)).split())
        party = clean_tr_party(re.sub(r'\[.*?\]', '', tds[2].get_text(' ', strip=True)))
        n_key = norm(district)
        url = MUN_OVERRIDES.get(n_key, f'https://www.{n_key}.bel.tr/')
        groups[district].append(entry(district + ' · District mayor', name, party, url, wiki=mayor_wiki.get(name)))


def metropolitan_muhtars(data):
    """Only export name and source. Prefer the district roster when both publish a record."""
    for slug in ('ankara', 'bursa', 'izmir'):
        index = {(norm(u.get('district') or u.get('group')), norm(u['name'])): u['id'] for u in units(slug)}
        matches = defaultdict(set)
        source = {}
        def record(town, area, name, url):
            # District-specific spellings in the atlas boundary layer.
            location = (norm(town), norm(area))
            aliases = {('gursu', 'canbazlarkoyu'): 'canbazlar', ('nilufer', 'yaylacik'): 'yayalacik',
                       ('osmangazi', 'ahmetpasa'): 'ahmatpasa', ('osmangazi', 'alacamescit'): 'alacamascit'}
            uid = index.get((location[0], aliases.get(location, location[1])))
            name = ' '.join(name.split())
            if uid and len(name.split()) >= 2 and not re.search(r'[0-9@]', name):
                matches[uid].add(name)
                source[uid] = url

        if slug == 'ankara':
            for page in sorted(RAW.glob('abb-m-*.html')):
                path = re.sub(r'-(\d+)$', r'?page=\1', page.stem.removeprefix('abb-m-'))
                for card in soup(page.stem).select('.reeve'):
                    record(card.select_one('.town').text, card.select_one('.district').text.strip().removesuffix(' Mahallesi'),
                           card.strong.text, 'https://www.ankara.bel.tr/muhtarlar/' + path)
        elif slug == 'bursa':
            town = None
            for row in soup('bur-m').select('tr'):
                if row.th:
                    town = row.select('th')[1].get_text(strip=True).split(' İlçesi')[0]
                elif town and row.td:
                    cells = row.select('td')
                    record(town, cells[1].get_text(strip=True), cells[2].get_text(strip=True), 'https://www.bursa.bel.tr/muhtarlar')
        else:
            for r in json.loads((RAW / 'izm-m.json').read_text())['data']:
                record(r['Ilce'], r['Mahalle'], r['AdSoyad'] or '', 'https://www.izmir.bel.tr/tr/Muhtarliklar/63')
        roster = data[slug].setdefault('units', {})
        for uid, names in matches.items():
            if len(names) == 1:
                roster.setdefault(uid, [entry('Muhtar', next(iter(names)), None, source[uid])])
        print(f'{slug}: {len(roster)} muhtars in {len(index)} areas')


def build():
    data = json.loads((SITE.parent / 'data/leadership.json').read_text())
    tbmm28 = tbmm28_index()
    mayor_wiki = json.loads((RAW / 'tr-mayor-wiki.json').read_text()) if (RAW / 'tr-mayor-wiki.json').exists() else {}
    for slug in ['ankara', 'istanbul', 'izmir', 'adana', 'bursa']:
        info = data[slug]
        groups = info['groups'] = defaultdict(list)
        rows = units(slug)
        districts = {norm(u.get('district', u.get('group'))): u.get('district', u.get('group')) for u in rows}
        base = f'https://{slug}.chp.org.tr/'
        first = soup(slug + '-il').select_one('.sub-management-card-content-top')
        if first and 'İl Başkanı' in first.parent.get_text(' ', strip=True):
            info['city'].append(entry('Provincial chair', first.h4.text, 'CHP', base + 'il-yonetimi'))
        for card in soup(slug + '-chp').select('.sub-management-card-content-top'):
            district = districts.get(norm(card.h6.get_text(strip=True).split(' ', 1)[-1]))
            if district:
                groups[district].append(entry(district + ' · District chair', card.h4.text, 'CHP', base + 'ilce-baskanlari'))
        if slug == 'istanbul':
            info['city'].append(entry('Provincial chair', 'Abdullah Özdemir', 'AK Parti', 'https://akpartiistanbul.com/'))
            for card in soup('ist-ak').select('.info'):
                title = card.select_one('.title')
                if title and title.text.endswith(' İlçe Başkanı'):
                    district = districts.get(norm(title.text.removeprefix('AK Parti ').removesuffix(' İlçe Başkanı')))
                    if district:
                        groups[district].append(entry(district + ' · District chair', card.select_one('.name').text,
                            'AK Parti', 'https://akpartiistanbul.com/ak-siteler/ilce-baskanliklari'))
            for i, x in enumerate(soup('kad-council').select('[data-id=tab1] h4')):
                w = mayor_wiki.get(x.text.strip()) if i == 0 else None
                groups['Kadıköy'].append(entry('Kadıköy · ' + ('District council' if i else 'District mayor'),
                    x.text, x.parent.span.get_text(strip=True), 'https://www.kadikoy.bel.tr/belediye-meclisi', wiki=w))

        province = next(x for x in soup('mps').select('ul.tbmm-list-ul') if norm(x.li.text) == slug)
        reg_map = tbmm28[slug]
        for m in province.select('li')[1:]:
            name = m.a.get_text(strip=True)
            party = m.select_one('.text-right').get_text(strip=True)
            url = TBMM + m.a['href']
            n_key = norm(name)
            region, wiki = reg_map[TBMM_ALIASES.get(n_key, n_key)]
            if slug == 'adana':
                info['city'].append(entry('TBMM · Adana', name, party, url, wiki=wiki))
            else:
                role = f'TBMM · {PROVINCE_LABELS[slug]} {region}. Bölge'
                for district in REGIONS[slug][region]:
                    groups[district].append(entry(role, name, party, url, wiki=wiki))

    info = data['ankara']
    groups = info['groups']
    for page in ['abb2'] + [f'abb-page{i}' for i in range(2, 9)]:
        for card in soup(page).select('.council-member'):
            district = card.select('span')[-1].text.strip()
            if district not in groups or not card.select_one('.party'):
                continue
            role = card.select_one('.type')
            title = 'Metropolitan council'
            if role and role.get_text(strip=True):
                title += ' · ' + role.get_text(strip=True)
            mname = card.strong.text.strip()
            w = next((v for k, v in mayor_wiki.items() if norm(k) == norm(mname)), None) if title.endswith('Belediye Başkanı') else None
            groups[district].append(entry(district + ' · ' + title, mname, card.select_one('.party').text.strip(), ABB, wiki=w))
    def council(district, name, party, url):
        groups[district].append(entry(district + ' · District council', name, party, url))
    for card in soup('council').select('a.member-card'):
        council('Çankaya', card.h3.text, card.span.text.strip(), card['href'])
    for card in soup('kecioren-c').select('.team-txt'):
        if card.h6 and card.strong:
            council('Keçiören', card.h6.text, card.strong.text, 'https://www.kecioren.bel.tr/meclis-uyeleri.html')
    for card in soup('altindag-c').select('.personnel-footer h3'):
        council('Altındağ', card.text, None, 'https://www.altindag.bel.tr/tr/meclis-uyeleri')
    for card in soup('etimesgut-c').select('h2'):
        if 'card-title' in card.get('class', []):
            council('Etimesgut', card.text, party, 'https://www.etimesgut.bel.tr/meclis-uyeleri')
        else:
            party = card.get_text(strip=True)

    for slug in ['istanbul', 'izmir', 'bursa', 'adana']:
        rows = units(slug)
        districts = {norm(u.get('district', u.get('group'))): u.get('district', u.get('group')) for u in rows}
        district_mayors(slug, districts, data[slug]['groups'], mayor_wiki)

    ids = {(u['district'], norm(u['name'])): u['id'] for u in units('ankara')}
    info['units'] = {}
    def muhtar(district, area, name, url):
        uid = ids.get((district, norm(area)))
        if uid and name.strip():
            assert uid not in info['units'] and not re.search(r'\d', name)
            info['units'][uid] = [entry('Muhtar', name, None, url)]
    for tr in soup('muhtar').select('tr')[1:]:
        cells = [x.get_text(strip=True) for x in tr.select('td')]
        if len(cells) >= 2:
            muhtar('Çankaya', *cells[:2], 'https://www.cankaya.bel.tr/rehber/muhtarlarimiz/muhtarlarimiz')
    for x in soup('mamak-m').select('button.accordion'):
        pair = x.text.split(' - ', 1)
        if len(pair) == 2:
            muhtar('Mamak', *pair, 'https://www.mamak.bel.tr/mamak/muhtarlarimiz/')
    for x in soup('kecioren-m').select('.event-list-box h6'):
        pair = x.text.split(' Mahallesi Muhtarı ', 1)
        if len(pair) == 2:
            muhtar('Keçiören', *pair, 'https://www.kecioren.bel.tr/kecioren_muhtarliklari.html')
    for tr in soup('pursaklar-m').select('tr')[2:]:
        cells = [x.get_text(strip=True) for x in tr.select('td')]
        muhtar('Pursaklar', cells[1].split(' Mah.')[0], cells[2], 'https://www.pursaklar.bel.tr/pursaklar/muhtarlar')
    for i in ('', '2', '3'):
        for card in soup('altindag-m' + i).select('.heading:has(h5.tag)'):
            muhtar('Altındağ', card.h5.text.split(' Mah.')[0], card.h3.text,
                   'https://www.altindag.bel.tr/tr/muhtarliklar' + ('?page=' + i if i else ''))
    metropolitan_muhtars(data)
    (SITE / 'officials.json').write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True))


if __name__ == '__main__':
    build()
