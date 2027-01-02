"""Extract names and public roles only from downloaded directories (beautifulsoup4)."""
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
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
TBMM_SWITCH_ALIASES = {
    'mehmetselimensarioglu': ['mehmetsalimensarioglu', 'salimensarioglu'],
    'ahmettuncayozkan': ['tuncayozkan'],
    'mehmetsalihuzun': ['salihuzun'],
    'evrimrizvanogluemir': ['evrimrizvanoglu'],
    'mehmetonderaksakal': ['onderaksakal'],
}
PARTY_MAP = {
    'akparti': 'AK Parti', 'akp': 'AK Parti', 'adaletvekalkinmapartisi': 'AK Parti',
    'chp': 'CHP', 'cumhuriyethalkpartisi': 'CHP',
    'mhp': 'MHP', 'milliyetcihareketpartisi': 'MHP',
    'iyiparti': 'İYİ Parti', 'iyip': 'İYİ Parti',
    'yeniparti': 'Yeni Parti', 'yenip': 'Yeni Parti',
    'yeniyol': 'Yeni Yol',
    'bagimsiz': 'Bağımsız', 'bagimsizmeclisuyeleri': 'Bağımsız', 'buyukbirlikpartisi': 'BBP', 'bagz': 'Bağımsız',
    'demparti': 'DEM Parti', 'halklarinesitlikvedemokrasipartisi': 'DEM Parti', 'yesillervesolgelecekpartisi': 'DEM Parti',
    'devapartisi': 'DEVA Partisi', 'demokrasiveatilimpartisi': 'DEVA Partisi',
    'gelecekpartisi': 'Gelecek Partisi',
    'saadetpartisi': 'Saadet Partisi', 'saadet': 'Saadet Partisi',
    'dp': 'DP', 'demokratparti': 'DP',
    'yenidenrefah': 'Yeniden Refah', 'yenidenrefahpartisi': 'Yeniden Refah', 'yrp': 'Yeniden Refah',
    'tip': 'TİP', 'turkiyeiscipartisi': 'TİP',
    'dsp': 'DSP', 'demokratiksolparti': 'DSP',
    'hudapar': 'HÜDA PAR', 'hurdavapartisi': 'HÜDA PAR',
    'dbp': 'DBP', 'demokratikbolgelerpartisi': 'DBP',
    'emep': 'EMEP', 'emekpartisi': 'EMEP',
}
KAYYUM_DISTRICTS = {
    ('istanbul', 'Esenyurt'): {
        'name': 'Ulaş Akhan',
        'url': 'https://www.esenyurt.bel.tr/',
        'kayyum': {
            'previous_role': 'Secretary-General of Van Metropolitan Municipality (Van Büyükşehir Belediyesi Genel Sekreteri)',
            'elected_mayor': 'Ahmet Özer',
            'elected_party': 'CHP',
            'elected_current_party': 'Yeni Parti',
            'elected_party_switch': 'CHP → Yeni Parti',
            'elected_wiki': 'tr:Ahmet Özer',
        },
    },
    ('istanbul', 'Şişli'): {
        'name': 'Ali İkram Tuna',
        'url': 'https://www.sisli.bel.tr/',
        'kayyum': {
            'previous_role': 'District Governor of Büyükçekmece (Büyükçekmece Kaymakamı)',
            'elected_mayor': 'Resul Emrah Şahan',
            'elected_party': 'CHP',
            'elected_current_party': 'Yeni Parti',
            'elected_party_switch': 'CHP → Yeni Parti',
            'elected_wiki': 'tr:Resul Emrah Şahan',
        },
    },
}
# Council-elected acting mayors replacing suspended elected mayors (non-kayyum)
COUNCIL_ACTING_DISTRICTS = {
    ('istanbul', 'Adalar'): {
        'acting': {'name': 'Kemal Türkyılmaz', 'party': 'AK Parti', 'url': 'https://www.adalar.bel.tr/'},
        'elected': {'name': 'Ali Ercan Akpolat', 'party': 'Yeni Parti', 'party_switch': 'CHP → Yeni Parti', 'url': 'https://www.adalar.bel.tr/'},
    },
    ('istanbul', 'Ataşehir'): {
        'acting': {'name': 'Serdar Orhan', 'party': 'AK Parti', 'url': 'https://www.atasehir.bel.tr/'},
        'elected': {'name': 'Onursal Adıgüzel', 'party': 'Yeni Parti', 'party_switch': 'CHP → Yeni Parti', 'url': 'https://www.atasehir.bel.tr/', 'wiki': 'tr:Onursal Adıgüzel'},
    },
    ('istanbul', 'Beykoz'): {
        'acting': {'name': 'Özlem Vural Gürzel', 'party': 'AK Parti', 'party_switch': 'CHP → AK Parti', 'url': 'https://www.beykoz.bel.tr/'},
        'elected': {'name': 'Alaattin Köseler', 'party': 'Yeni Parti', 'party_switch': 'CHP → Yeni Parti', 'url': 'https://www.beykoz.bel.tr/', 'wiki': 'tr:Alaattin Köseler'},
    },
    ('istanbul', 'Üsküdar'): {
        'acting': {'name': 'Muhammed Emin Sarıoğlu', 'party': 'AK Parti', 'url': 'https://www.uskudar.bel.tr/'},
        'elected': {'name': 'Sinem Dedetaş', 'party': 'CHP', 'url': 'https://www.uskudar.bel.tr/', 'wiki': 'tr:Sinem Dedetaş'},
    },
    ('ankara', 'Çankaya'): {
        'acting': {'name': 'Haldun Güler', 'party': 'Yeni Parti', 'party_switch': 'CHP → Yeni Parti', 'url': 'https://www.cankaya.bel.tr/'},
        'elected': {'name': 'Hüseyin Can Güner', 'party': 'Yeni Parti', 'party_switch': 'CHP → Yeni Parti', 'url': 'https://www.cankaya.bel.tr/'},
    },
    ('ankara', 'Etimesgut'): {
        'acting': {'name': 'Seda Dilber', 'party': 'CHP', 'url': 'https://www.etimesgut.bel.tr/'},
        'elected': {'name': 'Erdal Beşikçioğlu', 'party': 'CHP', 'url': 'https://www.etimesgut.bel.tr/'},
    },
    ('istanbul', 'Avcılar'): {
        'acting': {'name': 'Yüksel Can', 'party': 'CHP', 'url': 'https://www.avcilar.bel.tr/'},
        'elected': {'name': 'Utku Caner Çaykara', 'party': 'CHP', 'url': 'https://www.avcilar.bel.tr/'},
    },
    ('istanbul', 'Bayrampaşa'): {
        'acting': {'name': 'İbrahim Akın', 'party': 'AK Parti', 'url': 'https://www.bayrampasa.bel.tr/'},
        'elected': {'name': 'Hasan Mutlu', 'party': 'Yeni Parti', 'party_switch': 'CHP → Yeni Parti', 'url': 'https://www.bayrampasa.bel.tr/'},
    },
    ('istanbul', 'Beşiktaş'): {
        'acting': {'name': 'Ömer Rasim Şişman', 'party': 'CHP', 'url': 'https://www.besiktas.bel.tr/'},
        'elected': {'name': 'Rıza Akpolat', 'party': 'Yeni Parti', 'party_switch': 'CHP → Yeni Parti', 'url': 'https://www.besiktas.bel.tr/'},
    },
    ('istanbul', 'Beylikdüzü'): {
        'acting': {'name': 'Önder Serkan Çebi', 'party': 'CHP', 'url': 'https://www.beylikduzu.istanbul/'},
        'elected': {'name': 'Mehmet Murat Çalık', 'party': 'CHP', 'url': 'https://www.beylikduzu.istanbul/'},
    },
    ('istanbul', 'Beyoğlu'): {
        'acting': {'name': 'Sefer Karaahmetoğlu', 'party': 'AK Parti', 'party_switch': 'CHP → AK Parti', 'url': 'https://beyoglu.bel.tr/'},
        'elected': {'name': 'İnan Güney', 'party': 'CHP', 'url': 'https://beyoglu.bel.tr/'},
    },
    ('istanbul', 'Büyükçekmece'): {
        'acting': {'name': 'Hakan Çebi', 'party': 'Yeni Parti', 'party_switch': 'CHP → Yeni Parti', 'url': 'https://www.bcekmece.bel.tr/'},
        'elected': {'name': 'Hasan Akgün', 'party': 'Yeni Parti', 'party_switch': 'CHP → Yeni Parti', 'url': 'https://www.bcekmece.bel.tr/'},
    },
    ('istanbul', 'Eyüpsultan'): {
        'acting': {'name': 'Muhammet Çakır', 'party': 'AK Parti', 'url': 'https://www.eyupsultan.bel.tr/'},
        'elected': {'name': 'Mithat Bülent Özmen', 'party': 'CHP', 'url': 'https://www.eyupsultan.bel.tr/'},
    },
    ('istanbul', 'Gaziosmanpaşa'): {
        'acting': {'name': 'Eray Karadeniz', 'party': 'AK Parti', 'url': 'https://www.gaziosmanpasa.bel.tr/'},
        'elected': {'name': 'Hakan Bahçetepe', 'party': 'CHP', 'url': 'https://www.gaziosmanpasa.bel.tr/'},
    },
    ('izmir', 'Buca'): {
        'acting': {'name': 'Hüseyin Benzer', 'party': 'CHP', 'url': 'https://www.buca.bel.tr/'},
        'elected': {'name': 'Görkem Duman', 'party': 'CHP', 'url': 'https://www.buca.bel.tr/'},
    },
    ('izmir', 'Güzelbahçe'): {
        'acting': {'name': 'Ayşe Akın', 'party': 'Yeni Parti', 'party_switch': 'CHP → Yeni Parti', 'url': 'https://www.guzelbahce.bel.tr/'},
        'elected': {'name': 'Mustafa Günay', 'party': 'Yeni Parti', 'party_switch': 'CHP → Yeni Parti', 'url': 'https://www.guzelbahce.bel.tr/'},
    },
    ('adana', 'Çukurova'): {
        'acting': {'name': 'Sıtkı Keskin', 'party': 'CHP', 'url': 'https://www.cukurova.bel.tr/'},
        'elected': {'name': 'Emrah Kozay', 'party': 'Yeni Parti', 'party_switch': 'CHP → Yeni Parti', 'url': 'https://www.cukurova.bel.tr/'},
    },
    ('adana', 'Seyhan'): {
        'acting': {'name': 'Hasibe Akkan', 'party': 'CHP', 'url': 'https://www.seyhan.bel.tr/'},
        'elected': {'name': 'Oya Tekin', 'party': 'CHP', 'url': 'https://www.seyhan.bel.tr/'},
    },
    ('adana', 'Yüreğir'): {
        'acting': {'name': 'Tarık Özünal', 'party': 'AK Parti', 'url': 'https://www.yuregir.bel.tr/'},
        'elected': {'name': 'Ali Demirçalı', 'party': 'CHP', 'url': 'https://www.yuregir.bel.tr/'},
    },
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
        ('İbrahim Karaca', 'Yeni Parti', 'https://yeni-parti.org.tr/yonetim/il-ilce/ankara'),
        ('Fırat Çoban', 'TİP', 'https://tip.org.tr/'),
        ('Ahmet Yazıcı', 'Saadet Partisi', 'https://saadet.org.tr/'),
        ('Hamza Kurt', 'BBP', 'https://www.bbp.org.tr/'),
        ('Fatma Elçin Gülören', 'DEVA Partisi', 'https://devapartisi.org/'),
        ('Hakan Tokaç', 'Gelecek Partisi', 'https://gelecekpartisi.org.tr/'),
    ],
    'istanbul': [
        ('Arife Çınar', 'DEM Parti', 'https://www.demparti.org.tr/'),
        ('Vedat Çınar Altan', 'DEM Parti', 'https://www.demparti.org.tr/'),
        ('Özgür Çelik', 'Yeni Parti', 'https://yeni-parti.org.tr/yonetim/il-ilce/istanbul'),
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
        ('Çağatay Güç', 'Yeni Parti', 'https://yeni-parti.org.tr/yonetim/il-ilce/izmir'),
        ('Zekeriya Hazırbulan', 'Saadet Partisi', 'https://saadet.org.tr/'),
    ],
    'bursa': [
        ('Davut Gürkan', 'AK Parti', 'https://www.akparti.org.tr/'),
        ('Mehmet Emin Özcanbaz', 'MHP', 'https://www.mhp.org.tr/'),
        ('Mehmet Deniz Büyük', 'DEM Parti', 'https://www.demparti.org.tr/'),
        ('Rabia Toktaş', 'DEM Parti', 'https://www.demparti.org.tr/'),
        ('Hamza Gürsel', 'Saadet Partisi', 'https://saadet.org.tr/'),
        ('Nihat Yeşiltaş', 'Yeni Parti', 'https://yeni-parti.org.tr/yonetim/il-ilce/bursa'),
    ],
    'adana': [
        ('Mustafa Özkan', 'AK Parti', 'https://www.akparti.org.tr/'),
        ('Hasan Batur Eroğlu', 'İYİ Parti', 'https://www.iyiparti.org.tr/'),
        ('Helin Kaya', 'DEM Parti', 'https://www.demparti.org.tr/'),
        ('Yakup Ataş', 'DEM Parti', 'https://www.demparti.org.tr/'),
        ('Gürbüz Çiğdemoğlu', 'Zafer Partisi', 'https://zaferpartisi.org.tr/'),
        ('Muhammet Çelebi Keyhıdır', 'Saadet Partisi', 'https://saadet.org.tr/'),
        ('Anıl Tanburoğlu', 'Yeni Parti', 'https://yeni-parti.org.tr/yonetim/il-ilce/adana'),
    ],
}
# [city, district, name, party, source] rows, checked against official party rosters and local news, January 2027
EXTRA_DISTRICT_CHAIRS = json.loads(Path(__file__).with_name('turkish_party_chairs.json').read_text(encoding='utf-8'))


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
                    data[slug]['city'].append(entry('Provincial party chair', tr_title(name), 'MHP',
                                                     'https://www.mhp.org.tr/htmldocs/kadrolar/il/mhp/Il_Baskanliklari.html'))
                break

    # Yeniden Refah provincial chairs (from yrp-il.html)
    for tr in yrp_il.select('tr'):
        tds = [x.get_text(' ', strip=True) for x in tr.select('td,th')]
        if len(tds) >= 2 and norm(tds[0]) in data and tds[1]:
            data[norm(tds[0])]['city'].append(entry('Provincial party chair', tr_title(tds[1]), 'Yeniden Refah',
                                                     'https://yenidenrefahpartisi.org.tr/page/il-baskanlari/26'))

    # Anahtar Parti provincial and district chairs (from anahtar.html)
    for slug, label in PROVINCE_LABELS.items():
        m = re.search(rf'>{label}<', anahtar_txt)
        if not m:
            continue
        block = BeautifulSoup(anahtar_txt[m.start():m.start() + 8000], 'html.parser')
        texts = [el.get_text(' ', strip=True) for el in block.select('.elementor-widget-text-editor') if el.get_text(strip=True)]
        if texts and len(texts[0].split()) <= 4:
            data[slug]['city'].append(entry('Provincial party chair', texts[0], 'Anahtar Parti',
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
                            district + ' · District party chair', name, 'Anahtar Parti',
                            'https://www.anahtarparti.org/anahtar-parti-il-ve-ilce-baskanliklari/'))

    # Istanbul MHP, IYI Parti, Zafer provincial & district chairs
    iyi_ist_h4 = next((el for el in soup('iyi-ist-il').select('h4') if 'İl Başkanımız' in el.get_text()), None)
    if iyi_ist_h4 and iyi_ist_h4.strong:
        data['istanbul']['city'].append(entry('Provincial party chair', iyi_ist_h4.strong.get_text(strip=True), 'İYİ Parti',
                                              'https://iyipartiistanbul.org.tr/il-baskanimiz/'))
    for span in soup('mhp-ist').select('span[dew-baskan]'):
        d = districts_by_city['istanbul'].get(norm(span.get('dew-name', '')))
        name = span.get('dew-baskan', '').strip()
        if d and name:
            data['istanbul']['groups'][d].append(entry(d + ' · District party chair', name, 'MHP', 'https://www.mhpistanbul.org.tr/ilce-baskanliklari'))
    for tr in soup('iyi-ist').select('tr'):
        cells = [x.get_text(' ', strip=True) for x in tr.select('td,th')]
        if len(cells) >= 2:
            m = re.match(r'^\d+\.\s*(.+)$', cells[0])
            d = districts_by_city['istanbul'].get(norm(m[1])) if m else None
            if d and cells[1]:
                data['istanbul']['groups'][d].append(entry(d + ' · District party chair', tr_title(cells[1]), 'İYİ Parti',
                                                           'https://iyipartiistanbul.org.tr/ilce-baskanlarimiz/'))
    data['istanbul']['city'].append(entry('Provincial party chair', 'Mustafa Hakan Akşit', 'Zafer Partisi',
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
                district + ' · District party chair', tr_title(m[1].strip()), 'İYİ Parti',
                f'https://iyipartiankara.org.tr/ilceler/{d_slug}/index.php'))

    # Supplemental verified provincial & district chairs
    for slug, items in EXTRA_PROVINCIAL_CHAIRS.items():
        for name, party, url in items:
            data[slug]['city'].append(entry('Provincial party chair', name, party, url))
    for slug, district, name, party, url in EXTRA_DISTRICT_CHAIRS:
        data[slug]['groups'][district].append(entry(district + ' · District party chair', name, party, url))


def norm(s):
    return re.sub('[^a-z0-9]', '', unicodedata.normalize('NFD', s.lower().replace('ı', 'i')))


def wiki_for(mayor_wiki, name):
    """Look up a mayor's Wikipedia tag ignoring Turkish case (roster pages print surnames as KÖSEDAĞI)."""
    return next((v for k, v in mayor_wiki.items() if norm(k) == norm(name)), None)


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


def entry(role, name, party, url, wiki=None, party_switch=None, kayyum=None):
    out = dict(role=role, name=name.strip(), party=normalize_tr_party(party), url=url)
    if wiki:
        out['wiki'] = wiki
    if party_switch:
        out['party_switch'] = party_switch
    if kayyum:
        out['kayyum'] = kayyum
    return out


def normalize_tr_party(raw_party):
    """Normalize a single Turkish party name or abbreviation."""
    if not raw_party:
        return None
    p = re.sub(r'\[.*?\]|Meclis \d\. Başkan Vekili', '', raw_party).strip(' *-')
    p = re.sub(r'\s+', ' ', p)
    return PARTY_MAP.get(norm(p), p or None)


def parse_tr_party_chain(raw_party):
    """Parse Wikipedia '>' party switch notation into (current_party, 'A → B' or None)."""
    p = re.sub(r'\[.*?\]|\(.*?\)', '', raw_party).strip()
    parts = [normalize_tr_party(seg) for seg in p.split('>') if seg.strip()]
    chain = []
    for part in parts:
        if part and (not chain or chain[-1] != part):
            chain.append(part)
    if not chain:
        return None, None
    return chain[-1], (' → '.join(chain) if len(chain) >= 2 else None)


def resolve_wikitable(tbl):
    """Expand rowspan/colspan in a Wikipedia wikitable into a 2D grid of (text, tr_wiki) cells."""
    grid, spans = [], {}
    for r, tr in enumerate(tbl.select('tr')):
        row_vals, c = [], 0
        for cell in tr.select('th,td'):
            while (r, c) in spans:
                row_vals.append(spans.pop((r, c)))
                c += 1
            rs, cs = int(cell.get('rowspan', 1)), int(cell.get('colspan', 1))
            txt = ' '.join(cell.get_text(' ', strip=True).split())
            a = cell.select_one('a[href^="/wiki/"]')
            wiki = ('tr:' + unquote(a['href'].removeprefix('/wiki/')).replace('_', ' ')) if a and 'redlink' not in a['href'] else None
            for dr in range(rs):
                for dc in range(cs):
                    val = (txt, wiki) if dr == 0 and dc == 0 else (txt, None)
                    if dr == 0:
                        row_vals.append(val)
                    else:
                        spans[(r + dr, c + dc)] = val
            c += cs
        while (r, c) in spans:
            row_vals.append(spans.pop((r, c)))
            c += 1
        grid.append(row_vals)
    return grid


def tbmm28_index():
    """Return (mp_index, switch_data) from cached TBMM 28th term Wikipedia page."""
    s = wiki_soup('tr-tbmm28.json')
    tables = s.select('table.wikitable')
    out = defaultdict(dict)
    roman = {'I': 1, 'II': 2, 'III': 3}
    for row in resolve_wikitable(tables[5])[1:]:
        if len(row) < 4:
            continue
        prov_match = re.match(r'^([A-ZÇĞİÖŞÜa-zçğıöşü]+)(?:\s*\(([I]+)\))?$', row[0][0])
        if not prov_match:
            continue
        prov = norm(prov_match[1])
        if prov not in PROVINCE_LABELS:
            continue
        reg_num = roman.get(prov_match[2], 1) if prov_match[2] else 1
        name, wiki = row[1]
        name = re.sub(r'\[.*?\]', '', name).strip()
        if not name:
            continue
        elected = normalize_tr_party(row[3][0])
        has_change = len(row) > 5 and bool(row[5][0].strip())
        out[prov][norm(name)] = (reg_num, wiki, elected, has_change)

    alliance_home = {}
    for row in resolve_wikitable(tables[2])[1:]:
        if len(row) >= 5:
            mp = norm(re.sub(r'\[.*?\]', '', row[0][0]))
            after = normalize_tr_party(row[4][0])
            if mp and after:
                alliance_home[mp] = after

    yeni_yol = {norm(re.sub(r'\[.*?\]', '', row[0][0])) for row in resolve_wikitable(tables[4])[1:] if row}

    parti_deg = {}
    bagimsiz_hist = {}
    yeni_parti_set = set()
    cur_h = ''
    for el in s.find_all(['h2', 'h3', 'h4', 'ul']):
        txt = ' '.join(el.get_text(' ', strip=True).split())
        if el.name in ('h2', 'h3', 'h4'):
            cur_h = txt
            continue
        if cur_h == 'Parti değiştirmeler':
            for li in el.select('li'):
                lt = ' '.join(li.get_text(' ', strip=True).split())
                m = re.match(r'^(.+?)\s*\(([^)]*→[^)]*)\)$', lt)
                if m:
                    steps = [normalize_tr_party(x) for x in m[2].split('→')]
                    parti_deg[norm(m[1])] = [x for x in steps if x]
        elif cur_h == 'Yeni Partinin kurulması':
            for li in el.select('li'):
                yeni_parti_set.add(norm(li.get_text(' ', strip=True)))
        elif cur_h == 'Partilerinden ayrılarak bağımsız olanlar':
            for li in el.select('li'):
                lt = ' '.join(li.get_text(' ', strip=True).split())
                m = re.match(r'^(.+?)\s*\(([^)]+)\)$', lt)
                if m:
                    steps = [normalize_tr_party(x) for x in m[2].split('→')]
                    bagimsiz_hist[norm(m[1])] = [x for x in steps if x]

    return out, (alliance_home, yeni_yol, parti_deg, yeni_parti_set, bagimsiz_hist)


def resolve_mp_switch(n_key, alias_key, cur_party, elected_party, has_t5_change, switch_data):
    """Build chronological party-switch trail 'A → B [→ C]' for an MP if they switched parties."""
    alliance_home, yeni_yol, parti_deg, yeni_parti_set, bagimsiz_hist = switch_data
    keys = [n_key, alias_key] + TBMM_SWITCH_ALIASES.get(n_key, [])
    origin = next((alliance_home[k] for k in keys if k in alliance_home), elected_party)
    if not origin:
        return None
    if not has_t5_change and origin == cur_party:
        return None
    chain = [origin]
    if any(k in yeni_yol for k in keys) and chain[-1] != 'Yeni Yol':
        chain.append('Yeni Yol')
    for k in keys:
        if k in parti_deg:
            for st in parti_deg[k]:
                if st and st != chain[-1]:
                    chain.append(st)
            break
    for k in keys:
        if k in bagimsiz_hist:
            steps = bagimsiz_hist[k]
            if steps and (steps[0] == chain[-1] or steps[0] == origin):
                for st in steps:
                    if st and st != chain[-1]:
                        chain.append(st)
            break
    if any(k in yeni_parti_set for k in keys) and chain[-1] != 'Yeni Parti':
        chain.append('Yeni Parti')
    if cur_party and chain[-1] != cur_party:
        chain.append(cur_party)
    return ' → '.join(chain) if len(chain) >= 2 else None


def clean_tr_party(raw_party):
    return parse_tr_party_chain(raw_party)[0]


def ankara_mayor_switches(districts):
    """Return {district: 'A → B'} for Ankara district mayors that switched parties."""
    s = wiki_soup('tr-ilce-ankara.json')
    tbl = next(t for t in s.select('table.wikitable') if 'Belediye Başkanı' in t.select('tr')[0].get_text(' ', strip=True))
    out = {}
    for tr in tbl.select('tr')[2:]:
        tds = tr.select('th,td')
        if len(tds) < 3:
            continue
        district = districts.get(norm(re.sub(r'\[.*?\]', '', tds[0].get_text(' ', strip=True))))
        if not district:
            continue
        _, party_switch = parse_tr_party_chain(tds[2].get_text(' ', strip=True))
        if party_switch:
            out[district] = party_switch
    return out


def acting_mayors(slug, district, groups, mayor_wiki):
    """Add the council-elected acting mayor and the suspended elected mayor of a district."""
    pair = COUNCIL_ACTING_DISTRICTS[(slug, district)]
    for key, role in (('acting', 'District mayor (acting)'), ('elected', 'Elected district mayor (suspended)')):
        rec = pair[key]
        wiki = rec.get('wiki') or (wiki_for(mayor_wiki, rec['name']) if key == 'elected' else None)
        groups[district].append(entry(f'{district} · {role}', rec['name'], rec['party'], rec['url'],
                                      wiki=wiki, party_switch=rec.get('party_switch')))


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
        if (slug, district) in KAYYUM_DISTRICTS:
            k = KAYYUM_DISTRICTS[(slug, district)]
            groups[district].append(entry(
                district + ' · District mayor (Kayyum)', k['name'], 'Kayyum', k['url'], kayyum=k['kayyum']))
            continue
        if (slug, district) in COUNCIL_ACTING_DISTRICTS:
            acting_mayors(slug, district, groups, mayor_wiki)
            continue
        name = ' '.join(re.sub(r'\[.*?\]|\(.*?\)', '', tds[1].get_text(' ', strip=True)).split())
        party, party_switch = parse_tr_party_chain(tds[2].get_text(' ', strip=True))
        n_key = norm(district)
        url = MUN_OVERRIDES.get(n_key, f'https://www.{n_key}.bel.tr/')
        groups[district].append(entry(
            district + ' · District mayor', name, party, url, wiki=wiki_for(mayor_wiki, name), party_switch=party_switch))


def supplement_istanbul(data):
    """Use the federation snapshot only where municipal directories lack a name."""
    roster = data['istanbul']['units']
    source = 'https://www.tumistanbulmuhtarfed.com/sayfa/istanbul-muhtarlik-bilgileri/'
    names = json.loads((SITE.parent / 'pipeline/world/istanbul_muhtars.json').read_text())
    for uid, name in names.items():
        roster.setdefault(uid, [entry('Muhtar', name, None, source)])


def metropolitan_muhtars(data):
    """Only export name and source. Prefer the district roster when both publish a record."""
    for slug in ('ankara', 'bursa', 'izmir', 'adana'):
        index = {(norm(u.get('district') or u.get('group')), norm(u['name'])): u['id'] for u in units(slug)}
        matches = defaultdict(set)
        source = {}
        def record(town, area, name, url):
            # District-specific spellings in the atlas boundary layer.
            location = (norm(town), norm(area))
            aliases = {('cukurova', '100yil'): 'yuzuncuyil', ('seyhan', 'ikibinevler'): '2000evler',
                       ('yuregir', 'pttevleri'): 'ptt', ('yuregir', 'kislamerkez'): 'kisla',
                       ('yuregir', 'cumhuriyetmerkez'): 'cumhuriyet', ('yenimahalle', 'ayahyalar'): 'asagiyahyalar',
                       ('gursu', 'canbazlarkoyu'): 'canbazlar', ('nilufer', 'yaylacik'): 'yayalacik',
                       ('osmangazi', 'ahmetpasa'): 'ahmatpasa', ('osmangazi', 'alacamescit'): 'alacamascit',
                       ('seyhan', 'kdortagac'): 'dortagac'}
            uid = index.get((location[0], aliases.get(location, location[1])))
            name = ' '.join(name.split())
            if uid and len(name.split()) >= 2 and not re.search(r'[0-9@]', name):
                matches[uid].add(name)
                source[uid] = url

        if slug == 'ankara':
            for page in sorted(RAW.glob('abb-m-*.html')):
                path = re.sub(r'-(\d+)$', r'?page=\1', page.stem.removeprefix('abb-m-'))
                for card in soup(page.stem).select('.reeve'):
                    record(card.select_one('.town').text, card.select_one('.district').text.strip().removesuffix(' Mahallesi').strip().removesuffix(' Mah.'),
                           card.strong.text, 'https://www.ankara.bel.tr/muhtarlar/' + path)
        elif slug == 'adana':
            for card in soup('adana-m').select('.MuhtarlarList'):
                town, area = card.select_one('.icon-card-list-item-sub-title').text.split('/', 1)
                name = card.select_one('.icon-card-list-item-title').text
                record(town, area, tr_title(name), 'https://www.adana.bel.tr/tr/muhtarlar')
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
    tbmm28, tbmm_switches = tbmm28_index()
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
            info['city'].append(entry('Provincial party chair', first.h4.text, 'CHP', base + 'il-yonetimi'))
        for card in soup(slug + '-chp').select('.sub-management-card-content-top'):
            district = districts.get(norm(card.h6.get_text(strip=True).split(' ', 1)[-1]))
            if district:
                groups[district].append(entry(district + ' · District party chair', card.h4.text, 'CHP', base + 'ilce-baskanlari'))
        if slug == 'istanbul':
            info['city'].append(entry('Provincial party chair', 'Abdullah Özdemir', 'AK Parti', 'https://akpartiistanbul.com/'))
            for card in soup('ist-ak').select('.info'):
                title = card.select_one('.title')
                if title and title.text.endswith(' İlçe Başkanı'):
                    district = districts.get(norm(title.text.removeprefix('AK Parti ').removesuffix(' İlçe Başkanı')))
                    if district:
                        groups[district].append(entry(district + ' · District party chair', card.select_one('.name').text,
                            'AK Parti', 'https://akpartiistanbul.com/ak-siteler/ilce-baskanliklari'))
            for i, x in enumerate(soup('kad-council').select('[data-id=tab1] h4')):
                w = wiki_for(mayor_wiki, x.text) if i == 0 else None
                raw_p = x.parent.span.get_text(strip=True)
                p = normalize_tr_party(raw_p) if i == 0 else raw_p
                ps = 'CHP → Yeni Parti' if i == 0 else None
                groups['Kadıköy'].append(entry('Kadıköy · ' + ('District council' if i else 'District mayor'),
                    x.text, p, 'https://www.kadikoy.bel.tr/belediye-meclisi', wiki=w, party_switch=ps))

        province = next(x for x in soup('mps').select('ul.tbmm-list-ul') if norm(x.li.text) == slug)
        reg_map = tbmm28[slug]
        for m in province.select('li')[1:]:
            name = m.a.get_text(strip=True)
            party = normalize_tr_party(m.select_one('.text-right').get_text(strip=True))
            url = TBMM + m.a['href']
            n_key = norm(name)
            alias_key = TBMM_ALIASES.get(n_key, n_key)
            region, wiki, elected, has_t5_change = reg_map[alias_key]
            party_switch = resolve_mp_switch(n_key, alias_key, party, elected, has_t5_change, tbmm_switches)
            if slug == 'adana':
                info['city'].append(entry('TBMM · Adana', name, party, url, wiki=wiki, party_switch=party_switch))
            else:
                role = f'TBMM · {PROVINCE_LABELS[slug]} {region}. Bölge'
                for district in REGIONS[slug][region]:
                    groups[district].append(entry(role, name, party, url, wiki=wiki, party_switch=party_switch))

    info = data['ankara']
    groups = info['groups']
    ank_switches = ankara_mayor_switches(districts_by_city['ankara'])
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
            is_mayor = title.endswith('Belediye Başkanı') or title.endswith('Belediye Başkan V.')
            if is_mayor and ('ankara', district) in COUNCIL_ACTING_DISTRICTS:
                continue  # The council list still shows suspended mayors as in office.
            w = wiki_for(mayor_wiki, mname) if title.endswith('Belediye Başkanı') else None
            raw_party = card.select_one('.party').text.strip()
            party = normalize_tr_party(raw_party)
            ps = ank_switches.get(district) if is_mayor else None
            groups[district].append(entry(district + ' · ' + title, mname, party, ABB, wiki=w, party_switch=ps))
    for slug, district in COUNCIL_ACTING_DISTRICTS:
        if slug == 'ankara':
            acting_mayors(slug, district, groups, mayor_wiki)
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
    istanbul_units = data['istanbul'].setdefault('units', {})
    for tr_row in soup('atasehir-m').select('tr')[1:]:
        tds = [x.get_text(' ', strip=True) for x in tr_row.select('td,th')]
        if len(tds) >= 2:
            mah = norm(tds[0].replace('MAHALLE MUHTARLIĞI', '').replace('MAHALLESİ MUHTARLIĞI', ''))
            uid = ata_ids.get('kucukbakkalkoy' if mah == 'kbakkalkoy' else mah)
            if uid and tds[1]:
                istanbul_units[uid] = [entry('Muhtar', tr_title(tds[1]), None, 'https://www.atasehir.bel.tr/atasehir/muhtarliklar')]

    uskudar = {norm(u['name']): u['id'] for u in units('istanbul') if u['group'] == 'Üsküdar'}
    for link in soup('uskudar').select('a[href^="https://www.uskudar.bel.tr/tr/main/mahalleler/"]'):
        key = link['href'].split('/')[-1]
        uid = uskudar.get(norm(link.get_text(strip=True)))
        if uid and key.isdigit():
            label = soup('uskudar-' + key).find('td', string='Muhtar')
            if label:
                name = label.find_next_sibling('td').get_text(strip=True).split(' -')[0]
                if len(name.split()) >= 2 and not re.search(r'[0-9@]', name):
                    istanbul_units[uid] = [entry('Muhtar', tr_title(name), None, link['href'])]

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
    # The IBB roster also lists district mayors. Keep the separate mayor records
    # authoritative for suspensions and acting appointments.
    for url, name, title, party, district in json.loads((RAW / 'istanbul-council.json').read_text()):
        town = districts_by_city['istanbul'].get(norm(district))
        if town and title == 'MECLİS ÜYESİ':
            data['istanbul']['groups'][town].append(entry(
                town + ' · Metropolitan council', name, normalize_tr_party(party), url))
    # Adana lists the ordinary councillors without district or party information.
    for card in soup('adana-council').select('.flex-card-list-card'):
        if card.select_one('.flex-card-list-date').get_text(strip=True) == 'Büyükşehir Belediye Meclis Üyesi':
            name = card.select_one('.flex-card-list-title').get_text(strip=True)
            data['adana']['city'].append(entry('Metropolitan council · citywide roster', name, None,
                                                'https://www.adana.bel.tr/tr/meclis-ve-encumen/5'))
    metropolitan_muhtars(data)
    supplement_istanbul(data)
    (SITE / 'officials.json').write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':'), sort_keys=True))


if __name__ == '__main__':
    build()
