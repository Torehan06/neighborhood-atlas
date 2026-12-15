"""Extract names and public roles only from downloaded directories (beautifulsoup4)."""
import json
import re
import unicodedata
from collections import defaultdict

from bs4 import BeautifulSoup
from directory import RAW, SITE, units

ABB = 'https://www.ankara.bel.tr/meclis/uyeler'
TBMM = 'https://www.tbmm.gov.tr'
REGIONS = {1: ('Çankaya', 'Gölbaşı', 'Mamak'), 2: ('Altındağ', 'Keçiören', 'Pursaklar'),
           3: ('Etimesgut', 'Sincan', 'Yenimahalle')}
# Constituency at the 2023 election. Affiliation comes from the current TBMM list.
SURNAMES = {1: 'Taşcıer Demir Konuralp Ergin Yamalı Ersever Türkeş Sarıeroğlu Alparslan Aydemir Aydın Fakıbaba Karakaya',
            2: 'Bilgin Çam Yegin Yıldız Gökçek Çelebi Emir Dinçer Şahin Durmaz Beker',
            3: 'Oktay Usta İleri Erdoğan Baykoç Bingöl Akdoğan Doğan Yaman Arslan Zorlu Yıldırım'}


def norm(s):
    return re.sub('[^a-z0-9]', '', unicodedata.normalize('NFD', s.lower().replace('ı','i')))


def soup(name):
    return BeautifulSoup((RAW / (name+'.html')).read_text(), 'html.parser')


def entry(role, name, party, url):
    return dict(role=role, name=name.strip(), party=party, url=url)


def build():
    data = json.loads((SITE.parent/'data/leadership.json').read_text())
    for slug in ['ankara','istanbul','izmir','adana','bursa']:
        info = data[slug]
        groups = info['groups'] = defaultdict(list)
        rows = units(slug)
        districts = {norm(u.get('district',u.get('group'))): u.get('district',u.get('group')) for u in rows}
        base = f'https://{slug}.chp.org.tr/'
        first = soup(slug+'-il').select_one('.sub-management-card-content-top')
        if first and 'İl Başkanı' in first.parent.get_text(' ',strip=True):
            info['city'].append(entry('Provincial chair',first.h4.text,'CHP',base+'il-yonetimi'))
        for card in soup(slug+'-chp').select('.sub-management-card-content-top'):
            district = districts.get(norm(card.h6.get_text(strip=True).split(' ',1)[-1]))
            if district:
                groups[district].append(entry(district+' · District chair',card.h4.text,'CHP',base+'ilce-baskanlari'))
        if slug=='istanbul':
            info['city'].append(entry('Provincial chair','Abdullah Özdemir','AK Parti','https://akpartiistanbul.com/'))
            for card in soup('ist-ak').select('.info'):
                title = card.select_one('.title')
                if title and title.text.endswith(' İlçe Başkanı'):
                    district = districts.get(norm(title.text.removeprefix('AK Parti ').removesuffix(' İlçe Başkanı')))
                    if district:
                        groups[district].append(entry(district+' · District chair',card.select_one('.name').text,
                            'AK Parti','https://akpartiistanbul.com/ak-siteler/ilce-baskanliklari'))
            for i,x in enumerate(soup('kad-council').select('[data-id=tab1] h4')):
                groups['Kadıköy'].append(entry('Kadıköy · '+('District council' if i else 'District mayor'),
                    x.text,x.parent.span.get_text(strip=True),'https://www.kadikoy.bel.tr/belediye-meclisi'))
        if slug not in ('ankara','adana'):
            continue
        province = next(x for x in soup('mps').select('ul.tbmm-list-ul') if norm(x.li.text)==slug)
        links = soup('Ankara30' if slug=='ankara' else 'Adana29').select_one('table').select('a[href]')
        wiki = {norm(a.text):'tr:'+a['href'].split('/wiki/')[1] for a in links if '/wiki/' in a['href'] and '?' not in a['href']}
        for m in province.select('li')[1:]:
            name = m.a.get_text(strip=True)
            party = m.select_one('.text-right').get_text(strip=True)
            url = TBMM+m.a['href']
            if slug=='adana':
                info['city'].append(dict(entry('TBMM · Adana',name,party,url),wiki=wiki.get(norm(name))))
            else:
                region, = [i for i,s in SURNAMES.items() if norm(name.split()[-1]) in map(norm,s.split())]
                for district in REGIONS[region]:
                    groups[district].append(dict(entry(f'TBMM · Ankara {region}. Bölge',name,party,url),wiki=wiki.get(norm(name))))
    info = data['ankara']
    groups = info['groups']
    for page in ['abb2']+[f'abb-page{i}' for i in range(2,9)]:
        for card in soup(page).select('.council-member'):
            district = card.select('span')[-1].text.strip()
            if district not in groups or not card.select_one('.party'):
                continue
            role = card.select_one('.type')
            title = 'Metropolitan council'
            if role and role.get_text(strip=True):
                title += ' · '+role.get_text(strip=True)
            groups[district].append(entry(district+' · '+title,card.strong.text,card.select_one('.party').text.strip(),ABB))
    def council(district,name,party,url):
        groups[district].append(entry(district+' · District council',name,party,url))
    for card in soup('council').select('a.member-card'):
        council('Çankaya',card.h3.text,card.span.text.strip(),card['href'])
    for card in soup('kecioren-c').select('.team-txt'):
        if card.h6 and card.strong:
            council('Keçiören',card.h6.text,card.strong.text,'https://www.kecioren.bel.tr/meclis-uyeleri.html')
    for card in soup('altindag-c').select('.personnel-footer h3'):
        council('Altındağ',card.text,None,'https://www.altindag.bel.tr/tr/meclis-uyeleri')
    for card in soup('etimesgut-c').select('h2'):
        if 'card-title' in card.get('class',[]):
            council('Etimesgut',card.text,party,'https://www.etimesgut.bel.tr/meclis-uyeleri')
        else:
            party = card.get_text(strip=True)
    ids = {(u['district'],norm(u['name'])):u['id'] for u in units('ankara')}
    info['units'] = {}
    def muhtar(district,area,name,url):
        uid = ids.get((district,norm(area)))
        if uid and name.strip():
            assert uid not in info['units'] and not re.search(r'\d',name)
            info['units'][uid] = [entry('Muhtar',name,None,url)]
    for tr in soup('muhtar').select('tr')[1:]:
        cells = [x.get_text(strip=True) for x in tr.select('td')]
        if len(cells)>=2:
            muhtar('Çankaya',*cells[:2],'https://www.cankaya.bel.tr/rehber/muhtarlarimiz/muhtarlarimiz')
    for x in soup('mamak-m').select('button.accordion'):
        pair = x.text.split(' - ',1)
        if len(pair)==2:
            muhtar('Mamak',*pair,'https://www.mamak.bel.tr/mamak/muhtarlarimiz/')
    for x in soup('kecioren-m').select('.event-list-box h6'):
        pair = x.text.split(' Mahallesi Muhtarı ',1)
        if len(pair)==2:
            muhtar('Keçiören',*pair,'https://www.kecioren.bel.tr/kecioren_muhtarliklari.html')
    for tr in soup('pursaklar-m').select('tr')[2:]:
        cells = [x.get_text(strip=True) for x in tr.select('td')]
        muhtar('Pursaklar',cells[1].split(' Mah.')[0],cells[2],'https://www.pursaklar.bel.tr/pursaklar/muhtarlar')
    for i in ('','2','3'):
        for card in soup('altindag-m'+i).select('.heading:has(h5.tag)'):
            muhtar('Altındağ',card.h5.text.split(' Mah.')[0],card.h3.text,
                   'https://www.altindag.bel.tr/tr/muhtarliklar'+('?page='+i if i else ''))
    (SITE/'officials.json').write_text(json.dumps(data,ensure_ascii=False,indent=1,sort_keys=True))


if __name__ == '__main__':
    build()
