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

EXTRA_PROVINCIAL_CHAIRS = {
    'ankara': [
        ('Hakan Han Özcan', 'AK Parti', 'https://www.akparti.org.tr/'),
        ('Yener Yıldırım', 'İYİ Parti', 'https://iyipartiankara.org.tr/il-baskani/index.php'),
        ('Yılmaz Yıldırımcı', 'DEM Parti', 'https://www.demparti.org.tr/'),
        ('Gülbahar Gündüz', 'DEM Parti', 'https://www.demparti.org.tr/'),
        ('Alperen Akbaş', 'Zafer Partisi', 'https://zaferpartisi.org.tr/'),
        ('İbrahim Karaca', 'Yeni Parti', 'https://ankahaber.net/'),
        ('Fırat Çoban', 'TİP', 'https://tip.org.tr/'),
        ('Ahmet Yazıcı', 'Saadet Partisi', 'https://saadet.org.tr/'),
        ('Hamza Kurt', 'BBP', 'https://www.bbp.org.tr/'),
        ('Fatma Elçin Gülören', 'DEVA Partisi', 'https://devapartisi.org/'),
        ('Hakan Tokaç', 'Gelecek Partisi', 'https://gelecekpartisi.org.tr/'),
    ],
    'istanbul': [
        ('Arife Çınar', 'DEM Parti', 'https://www.demparti.org.tr/'),
        ('Vedat Çınar Altan', 'DEM Parti', 'https://www.demparti.org.tr/'),
        ('Özgür Çelik', 'Yeni Parti', 'https://t24.com.tr/'),
        ('Tuğrul Yalçınkaya', 'Saadet Partisi', 'https://saadet.org.tr/'),
        ('Sultan Selim Şimşek', 'BBP', 'https://www.bbpistanbul.org.tr/'),
        ('Ali Hakan Ağaoğlu', 'DEVA Partisi', 'https://devapartisi.org/'),
        ('Mehmet Bekhan', 'Gelecek Partisi', 'https://gelecekpartisi.org.tr/'),
    ],
    'izmir': [
        ('Bilal Saygılı', 'AK Parti', 'https://www.akparti.org.tr/'),
        ('Ülkü Doğan', 'İYİ Parti', 'https://www.iyiparti.org.tr/'),
        ('Fulya Erdoğan', 'DEM Parti', 'https://www.demparti.org.tr/'),
        ('M. Sinan Bezircilioğlu', 'Zafer Partisi', 'https://zaferpartisi.org.tr/'),
        ('Orhan Kiper', 'TİP', 'https://tip.org.tr/'),
        ('Çağatay Güç', 'Yeni Parti', 'https://www.sesgazete.net/'),
        ('Zekeriya Hazırbulan', 'Saadet Partisi', 'https://saadet.org.tr/'),
    ],
    'bursa': [
        ('Davut Gürkan', 'AK Parti', 'https://www.akparti.org.tr/'),
        ('Mehmet Emin Özcanbaz', 'MHP', 'https://www.mhp.org.tr/'),
        ('Mehmet Deniz Büyük', 'DEM Parti', 'https://www.demparti.org.tr/'),
        ('Rabia Toktaş', 'DEM Parti', 'https://www.demparti.org.tr/'),
        ('Hamza Gürsel', 'Saadet Partisi', 'https://saadet.org.tr/'),
        ('Nihat Yeşiltaş', 'Yeni Parti', 'https://www.bursamuhalif.com/'),
    ],
    'adana': [
        ('Mustafa Özkan', 'AK Parti', 'https://www.akparti.org.tr/'),
        ('Hasan Batur Eroğlu', 'İYİ Parti', 'https://www.iyiparti.org.tr/'),
        ('Helin Kaya', 'DEM Parti', 'https://www.demparti.org.tr/'),
        ('Yakup Ataş', 'DEM Parti', 'https://www.demparti.org.tr/'),
        ('Gürbüz Çiğdemoğlu', 'Zafer Partisi', 'https://zaferpartisi.org.tr/'),
        ('Muhammet Çelebi Keyhıdır', 'Saadet Partisi', 'https://saadet.org.tr/'),
    ],
}
EXTRA_DISTRICT_CHAIRS = {
    ('istanbul', 'Kadıköy'): [
        ('Asuman Taş', 'Zafer Partisi', 'https://istanbulzaferpartisi.com/ilce-baskanliklarimiz/'),
        ('Caner Sarıtaş', 'Yeni Parti', 'https://www.kadikoylife.com/'),
    ],
    ('ankara', 'Çankaya'): [
        ('Muhammed Baran Karaduman', 'AK Parti', 'https://www.akparticankaya.org.tr/'),
        ('Ozan Özdemir', 'MHP', 'https://www.mhpankara.org.tr/'),
        ('Bekir Kaplan', 'Yeniden Refah', 'https://yenidenrefahpartisi.org.tr/'),
        ('Ercan Başal', 'Yeni Parti', 'https://ankahaber.net/'),
    ],
}


def turkish_party_chairs(data, districts_by_city):
    """Add provincial and district party chairs from cached official party pages and verified directories."""
    anahtar_txt = (RAW / 'anahtar.html').read_text()
    mhp_il = soup('mhp-il')
    yrp_il = soup('yrp-il')

    # MHP provincial chairs (from mhp-il.html)
    for div in mhp_il.select('div.hidden_div'):
        title = div.select_one('.icerik_baslik_1')
        if not title:
            continue
        prov_name = title.get_text(strip=True).removesuffix(' İl Başkanlığı').strip()
        slug = norm(prov_name)
        if slug not in data:
            continue
        for span in div.select('span.block_elem'):
            t = span.get_text(' ', strip=True)
            if t.startswith('İl Başkanı :'):
                name = t.split(':', 1)[1].replace('Detay İçin Tıklayınız.', '').strip()
                if name:
                    data[slug]['city'].append(entry('Provincial chair', tr_title(name), 'MHP',
                                                     'https://www.mhp.org.tr/htmldocs/kadrolar/il/mhp/Il_Baskanliklari.html'))
                break

    # Yeniden Refah provincial chairs (from yrp-il.html)
    for tr in yrp_il.select('tr'):
        tds = [x.get_text(' ', strip=True) for x in tr.select('td,th')]
        if len(tds) >= 2 and norm(tds[0]) in data and tds[1]:
            data[norm(tds[0])]['city'].append(entry('Provincial chair', tr_title(tds[1]), 'Yeniden Refah',
                                                     'https://yenidenrefahpartisi.org.tr/page/il-baskanlari/26'))

    # Anahtar Parti provincial and district chairs (from anahtar.html)
    for slug, label in PROVINCE_LABELS.items():
        m = re.search(rf'>{label}<', anahtar_txt)
        if not m:
            continue
        block = BeautifulSoup(anahtar_txt[m.start():m.start() + 8000], 'html.parser')
        texts = [el.get_text(' ', strip=True) for el in block.select('.elementor-widget-text-editor') if el.get_text(strip=True)]
        if texts and len(texts[0].split()) <= 4:
            data[slug]['city'].append(entry('Provincial chair', texts[0], 'Anahtar Parti',
                                             'https://www.anahtarparti.org/anahtar-parti-il-ve-ilce-baskanliklari/'))
        ul = block.select_one('.elementor-widget-icon-list')
        if ul:
            for li in ul.select('li.elementor-icon-list-item'):
                t = li.get_text(' ', strip=True)
                if '—' in t:
                    d_raw, name = [x.strip() for x in t.split('—', 1)]
                    district = districts_by_city[slug].get(norm(d_raw))
                    if district and name:
                        data[slug]['groups'][district].append(entry(
                            district + ' · District chair', name, 'Anahtar Parti',
                            'https://www.anahtarparti.org/anahtar-parti-il-ve-ilce-baskanliklari/'))

    # Istanbul MHP, IYI Parti, Zafer provincial & district chairs
    iyi_ist_h4 = next((el for el in soup('iyi-ist-il').select('h4') if 'İl Başkanımız' in el.get_text()), None)
    if iyi_ist_h4 and iyi_ist_h4.strong:
        data['istanbul']['city'].append(entry('Provincial chair', iyi_ist_h4.strong.get_text(strip=True), 'İYİ Parti',
                                              'https://iyipartiistanbul.org.tr/il-baskanimiz/'))
    for span in soup('mhp-ist').select('span[dew-baskan]'):
        d = districts_by_city['istanbul'].get(norm(span.get('dew-name', '')))
        name = span.get('dew-baskan', '').strip()
        if d and name:
            data['istanbul']['groups'][d].append(entry(d + ' · District chair', name, 'MHP', 'https://www.mhpistanbul.org.tr/ilce-baskanliklari'))
    for tr in soup('iyi-ist').select('tr'):
        cells = [x.get_text(' ', strip=True) for x in tr.select('td,th')]
        if len(cells) >= 2:
            m = re.match(r'^\d+\.\s*(.+)$', cells[0])
            d = districts_by_city['istanbul'].get(norm(m[1])) if m else None
            if d and cells[1]:
                data['istanbul']['groups'][d].append(entry(d + ' · District chair', tr_title(cells[1]), 'İYİ Parti',
                                                           'https://iyipartiistanbul.org.tr/ilce-baskanlarimiz/'))
    data['istanbul']['city'].append(entry('Provincial chair', 'Mustafa Hakan Akşit', 'Zafer Partisi',
                                          'https://istanbulzaferpartisi.com/istanbul-il-divani/'))

    # Ankara IYI Parti 9 districts
    for d_slug in ('altindag', 'cankaya', 'etimesgut', 'golbasi', 'kecioren', 'mamak', 'pursaklar', 'sincan', 'yenimahalle'):
        p = RAW / f'iyi-ank-{d_slug}.html'
        if not p.exists():
            continue
        s = BeautifulSoup(p.read_text(), 'html.parser')
        for t in s(['script', 'style']):
            t.decompose()
        txt = ' '.join(s.get_text(' ', strip=True).split())
        m = re.search(r'İlçe Başkanlığı\s+(.+?)\s+(?:\S+\s+İLÇE BAŞKANI|İlçe Başkanı)', txt)
        district = districts_by_city['ankara'].get(d_slug)
        if m and district:
            data['ankara']['groups'][district].append(entry(
                district + ' · District chair', tr_title(m[1].strip()), 'İYİ Parti',
                f'https://iyipartiankara.org.tr/ilceler/{d_slug}/index.php'))

    # Supplemental verified provincial & district chairs
    for slug, items in EXTRA_PROVINCIAL_CHAIRS.items():
        for name, party, url in items:
            data[slug]['city'].append(entry('Provincial chair', name, party, url))
    for (slug, district), items in EXTRA_DISTRICT_CHAIRS.items():
        for name, party, url in items:
            data[slug]['groups'][district].append(entry(district + ' · District chair', name, party, url))


def norm(s):
    return re.sub('[^a-z0-9]', '', unicodedata.normalize('NFD', s.lower().replace('ı', 'i')))


def tr_title(s):
    words = []
    for w in s.split():
        lw = w.replace('I', 'ı').replace('İ', 'i').lower()
        words.append(('İ' if lw.startswith('i') else 'I' if lw.startswith('ı') else lw[0].upper()) + lw[1:])
    return ' '.join(words)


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
    districts_by_city = {}
    for slug in ['ankara', 'istanbul', 'izmir', 'adana', 'bursa']:
        info = data[slug]
        groups = info['groups'] = defaultdict(list)
        rows = units(slug)
        districts = districts_by_city[slug] = {norm(u.get('district', u.get('group'))): u.get('district', u.get('group')) for u in rows}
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
        district_mayors(slug, districts_by_city[slug], data[slug]['groups'], mayor_wiki)
    turkish_party_chairs(data, districts_by_city)

    # Bursa & İzmir metropolitan councils
    for tr_row in soup('bursa-bb').select('tr')[1:]:
        tds = [x.get_text(' ', strip=True) for x in tr_row.select('td,th')]
        if len(tds) >= 5:
            district = districts_by_city['bursa'].get(norm(tds[4]))
            if district:
                party = {'ADALET VE KALKINMA PARTİSİ': 'AK Parti', 'CUMHURİYET HALK PARTİSİ': 'CHP',
                         'MİLLİYETÇİ HAREKET PARTİSİ': 'MHP'}.get(tds[2].upper(), tr_title(tds[2]))
                data['bursa']['groups'][district].append(entry(
                    district + ' · Metropolitan council', tr_title(tds[1]), party, 'https://www.bursa.bel.tr/meclis-uyeleri'))
    for page in ['izmir-bb'] + [f'izmir-bb-{p}' for p in range(2, 20)]:
        if not (RAW / f'{page}.html').exists():
            continue
        for tr_row in soup(page).select('tr')[1:]:
            tds = [x.get_text(' ', strip=True) for x in tr_row.select('td,th')]
            if len(tds) >= 4:
                name = tr_title(f'{tds[0]} {tds[1]}')
                party = {'AK PARTİ': 'AK Parti', 'BAĞIMSIZ': 'Bağımsız', 'YENİ PARTİ': 'Yeni Parti'}.get(tds[3], tds[3])
                data['izmir']['city'].append(entry('Metropolitan council', name, party, 'https://www.izmir.bel.tr/tr/MeclisUyeleri/29'))

    # Mamak & Pursaklar district councils
    for span in soup('mamak-c').select('span.meclis-uyesi-baslik'):
        p_span = span.parent.find_next_sibling('span')
        council('Mamak', span.get_text(strip=True), p_span.get_text(strip=True) if p_span else None,
                'https://www.mamak.bel.tr/meclis_uyesi/')
    seen_pursaklar = set()
    for cap in soup('pursaklar-c').select('div.caption'):
        parts = [x.get_text(' ', strip=True) for x in cap.select('h3,h4,h5,p,span')]
        parts = [x for x in parts if x]
        if len(parts) >= 2 and parts[0] not in seen_pursaklar:
            seen_pursaklar.add(parts[0])
            council('Pursaklar', tr_title(parts[0]), parts[1], 'https://meclis.pursaklar.bel.tr/')

    # Ataşehir & Seyhan district councils
    for item in soup('atasehir-c').select('.item'):
        t = item.select_one('.title')
        st = item.select_one('.subTitle')
        if t:
            party = st.get_text(strip=True) if st else None
            if party and 'BAŞKAN' in party.upper():
                continue
            party = {'ADALET ve KALKINMA PARTİSİ': 'AK Parti', 'CUMHURİYET HALK PARTİSİ': 'CHP',
                     'HALKLARIN EŞİTLİK VE DEMOKRASİ PARTİSİ': 'DEM Parti', 'YENİ PARTİ': 'Yeni Parti'}.get(party, party)
            data['istanbul']['groups']['Ataşehir'].append(entry(
                'Ataşehir · District council', tr_title(t.get_text(strip=True)), party,
                'https://www.atasehir.bel.tr/kurumsal/yonetim/meclis-uyeleri'))
    for h3 in soup('seyhan-c').select('h3'):
        htxt = h3.get_text(' ', strip=True)
        if 'Meclis Üyeleri' in htxt:
            party = htxt.removesuffix('Meclis Üyeleri').strip()
            row_div = h3.parent.parent.find_next_sibling('div')
            if row_div:
                for ci in row_div.select('.client_info'):
                    h5 = ci.select_one('h5')
                    if h5:
                        data['adana']['groups']['Seyhan'].append(entry(
                            'Seyhan · District council', tr_title(h5.get_text(strip=True)), party,
                            'https://www.seyhan.bel.tr/meclis-uyeleri.php'))

    # Ataşehir muhtars (17/17)
    ata_ids = {norm(u['name']): u['id'] for u in units('istanbul') if u.get('group') == 'Ataşehir'}
    ata_units = data['istanbul'].setdefault('units', {})
    for tr_row in soup('atasehir-m').select('tr')[1:]:
        tds = [x.get_text(' ', strip=True) for x in tr_row.select('td,th')]
        if len(tds) >= 2:
            mah = norm(tds[0].replace('MAHALLE MUHTARLIĞI', '').replace('MAHALLESİ MUHTARLIĞI', ''))
            uid = ata_ids.get('kucukbakkalkoy' if mah == 'kbakkalkoy' else mah)
            if uid and tds[1]:
                ata_units[uid] = [entry('Muhtar', tr_title(tds[1]), None, 'https://www.atasehir.bel.tr/atasehir/muhtarliklar')]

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
    gol_alias = {'gokcehoyuk': 'gokcehuyuk', 'hallacli': 'halacli', 'yavrucak': 'yavrucak'}
    for tr_row in soup('golbasi-m').select('tr')[1:]:
        tds = [x.get_text(' ', strip=True) for x in tr_row.select('td,th')]
        if len(tds) >= 2:
            mah = norm(tds[0])
            muhtar('Gölbaşı', gol_alias.get(mah, mah), tr_title(tds[1]), 'https://www.ankaragolbasi.bel.tr/muhtarliklar')
    metropolitan_muhtars(data)
    (SITE / 'officials.json').write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':'), sort_keys=True))


if __name__ == '__main__':
    build()
