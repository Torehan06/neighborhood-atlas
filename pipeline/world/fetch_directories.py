"""Cache public roster inputs in data/raw/directory. Review changes before updating snapshots."""
import argparse
from wcommon import ROOT, get
from local_seats import URLS

RAW = ROOT/'data/raw/directory'
CANKAYA = 'https://www.cankaya.bel.tr'
ABB = 'https://www.ankara.bel.tr/meclis/uyeler'
TIGER = 'https://www2.census.gov/geo/tiger/TIGER'
ONS = ('https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/'
       'Westminster_Parliamentary_Constituencies_July_2024_Boundaries_UK_BFC/FeatureServer/0/query')
FR = 'https://static.data.gouv.fr/resources/'


def sources():
    us = {'congress.json':'https://unitedstates.github.io/congress-legislators/legislators-current.json'}
    for st, code in [('06','ca'), ('17','il'), ('25','ma'), ('36','ny'), ('42','pa'), ('11','dc')]:
        if code != 'dc':
            us[code+'.csv'] = f'https://data.openstates.org/people/current/{code}.csv'
        for tier in (['CD'] if code == 'dc' else ['CD','SLDL','SLDU']):
            year, suffix = ('2026', 'cd120') if tier=='CD' else ('2025', tier.lower())
            us[f'{st}-{tier}.zip'] = f'{TIGER}{year}/{tier}/tl_{year}_{st}_{suffix}.zip'
    tr = {'abb2.html':ABB, 'mps.html':'https://www.tbmm.gov.tr/milletvekili/AllList',
          'Ankara30.html':'https://tr.wikipedia.org/wiki/Ankara_milletvekilleri_listesi',
          'Adana29.html':'https://tr.wikipedia.org/wiki/Adana_milletvekilleri_listesi',
          'kad-council.html':'https://www.kadikoy.bel.tr/belediye-meclisi',
          'ist-ak.html':'https://akpartiistanbul.com/ak-siteler/ilce-baskanliklari',
          'muhtar.html':CANKAYA+'/rehber/muhtarlarimiz/muhtarlarimiz',
          'council.html':CANKAYA+'/kurumsal/meclis-uyeleri',
          'mamak-m.html':'https://www.mamak.bel.tr/mamak/muhtarlarimiz/',
          'pursaklar-m.html':'https://www.pursaklar.bel.tr/pursaklar/muhtarlar',
          'kecioren-m.html':'https://www.kecioren.bel.tr/kecioren_muhtarliklari.html',
          'kecioren-c.html':'https://www.kecioren.bel.tr/meclis-uyeleri.html',
          'etimesgut-c.html':'https://www.etimesgut.bel.tr/meclis-uyeleri',
          'altindag-c.html':'https://www.altindag.bel.tr/tr/meclis-uyeleri',
          'altindag-m.html':'https://www.altindag.bel.tr/tr/muhtarliklar'}
    tr['bur-m.html'] = 'https://www.bursa.bel.tr/muhtarlar'
    tr['izm-m.json'] = ('https://www.izmir.bel.tr/tr/Muhtarliklar/MuhtarliklariGetirJS'
                        '?draw=1&start=0&length=2000&ilceId=&mahalleAdi=')
    for district in ('altindag','cankaya','etimesgut','golbasi','kecioren','mamak','pursaklar','sincan','yenimahalle'):
        pages = 3 if district=='cankaya' else 1 if district in ('altindag','etimesgut','pursaklar') else 2
        for page in range(1,pages+1):
            suffix = f'-{page}' if page>1 else ''
            query = f'?page={page}' if page>1 else ''
            tr[f'abb-m-{district}{suffix}.html'] = f'https://www.ankara.bel.tr/muhtarlar/{district}{query}'
    for i in range(2,9):
        tr[f'abb-page{i}.html'] = ABB+f'?page={i}'
    for i in (2,3):
        tr[f'altindag-m{i}.html'] = tr['altindag-m.html']+f'?page={i}'
    for city in ['ankara','istanbul','izmir','adana','bursa']:
        tr[city+'-chp.html'] = f'https://{city}.chp.org.tr/ilce-baskanlari'
        tr[city+'-il.html'] = f'https://{city}.chp.org.tr/il-yonetimi'
    tr.update({
        'mhp-il.html': 'https://www.mhp.org.tr/htmldocs/kadrolar/il/mhp/Il_Baskanliklari.html',
        'mhp-ist.html': 'https://www.mhpistanbul.org.tr/ilce-baskanliklari',
        'iyi-ist-il.html': 'https://iyipartiistanbul.org.tr/il-baskanimiz/',
        'iyi-ist.html': 'https://iyipartiistanbul.org.tr/ilce-baskanlarimiz/',
        'iyi-ank-il.html': 'https://iyipartiankara.org.tr/il-baskani/index.php',
        'yrp-il.html': 'https://yenidenrefahpartisi.org.tr/page/il-baskanlari/26',
        'anahtar.html': 'https://www.anahtarparti.org/anahtar-parti-il-ve-ilce-baskanliklari/',
        'zp-ist-il.html': 'https://istanbulzaferpartisi.com/istanbul-il-divani/',
        'bursa-bb.html': 'https://www.bursa.bel.tr/meclis-uyeleri',
        'izmir-bb.html': 'https://www.izmir.bel.tr/tr/MeclisUyeleri/29',
        'mamak-c.html': 'https://www.mamak.bel.tr/meclis_uyesi/',
        'pursaklar-c.html': 'https://meclis.pursaklar.bel.tr/',
        'golbasi-m.html': 'https://www.ankaragolbasi.bel.tr/muhtarliklar',
        'atasehir-c.html': 'https://www.atasehir.bel.tr/kurumsal/yonetim/meclis-uyeleri',
        'atasehir-m.html': 'https://www.atasehir.bel.tr/atasehir/muhtarliklar',
        'seyhan-c.html': 'https://www.seyhan.bel.tr/meclis-uyeleri.php',
    })
    for p in range(2, 20):
        tr[f'izmir-bb-{p}.html'] = f'https://www.izmir.bel.tr/tr/MeclisUyeleri/29?page={p}'
    for d in ('altindag','cankaya','etimesgut','golbasi','kecioren','mamak','pursaklar','sincan','yenimahalle'):
        tr[f'iyi-ank-{d}.html'] = f'https://iyipartiankara.org.tr/ilceler/{d}/index.php'
    tr['uskudar.html'] = 'https://www.uskudar.bel.tr/tr/main/mahalleler'
    tr['adana-council.html'] = 'https://www.adana.bel.tr/tr/meclis-ve-encumen/5'
    tr['adana-m.html'] = 'https://www.adana.bel.tr/tr/muhtar1'
    tr_wiki = 'https://tr.wikipedia.org/w/api.php?action=parse&prop=text&format=json&page='
    tr['tr-tbmm28.json'] = tr_wiki + 'TBMM_28._d%C3%B6nem_milletvekilleri_listesi'
    for city, page in [('ankara',"Ankara'n%C4%B1n_il%C3%A7eleri"), ('istanbul',"%C4%B0stanbul'un_il%C3%A7eleri"),
                       ('izmir',"%C4%B0zmir'in_il%C3%A7eleri"), ('bursa',"Bursa'n%C4%B1n_il%C3%A7eleri"),
                       ('adana',"Adana'n%C4%B1n_il%C3%A7eleri")]:
        tr[f'tr-ilce-{city}.json'] = tr_wiki + page
    uk = {'london.geojson':ONS+'?where=1%3D1&geometry=-0.55,51.2,0.36,51.72&geometryType=esriGeometryEnvelope'
          '&inSR=4326&outSR=4326&outFields=*&geometryPrecision=5&maxAllowableOffset=0.00002&f=geojson'}
    for i in range(33):
        uk[f'uk{i}.json'] = ('https://members-api.parliament.uk/api/Members/Search'
                             f'?House=1&IsCurrentMember=true&skip={20*i}&take=20')
    return {'councils':URLS, 'us':us, 'tr':tr, 'uk':uk, 'fr':{
        'fr.csv':FR+'deputes-actifs-de-lassemblee-nationale-informations-et-statistiques/20261116-020518/deputes-active.csv',
        'fr.geojson':FR+'contours-geographiques-des-circonscriptions-legislatives/20240613-191520/circonscriptions-legislatives-p10.geojson',
        'fr-maires.csv':FR+'repertoire-national-des-elus-1/20261120-104746/elus-maire-mai.csv'},
        'ca':{'canada.xml':'https://www.ourcommons.ca/members/en/search/xml?caucusId=all&province=ON&gender=all',
              'pd.zip':'https://www.elections.ca/res/cir/mapsCorner/vector/PollingDivisionBoundaries_2025_SHP.zip',
              'fed.zip':'https://www.elections.ca/res/rep/off/ovrGE45/62/data_donnees/pollresults_resultatsbureau35.zip'}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('countries', nargs='+', choices=sources())
    parser.add_argument('--refresh', action='store_true')
    args = parser.parse_args()
    RAW.mkdir(exist_ok=True, parents=True)
    for country in args.countries:
        for file,url in sources()[country].items():
            path = RAW/file
            if args.refresh or not path.exists():
                if file == 'adana-m.html':
                    import requests
                    response = requests.post(url, data={'query': ''}, timeout=60)
                    response.raise_for_status()
                else:
                    response = get(url)
                if not response.content:
                    raise ValueError(url)
                path.write_bytes(response.content)

        if country == 'tr':
            from bs4 import BeautifulSoup
            page = BeautifulSoup((RAW / 'uskudar.html').read_text(), 'html.parser')
            for a in page.select('a[href^="https://www.uskudar.bel.tr/tr/main/mahalleler/"]'):
                key = a['href'].split('/')[-1]
                if key.isdigit():
                    path = RAW / f'uskudar-{key}.html'
                    if args.refresh or not path.exists():
                        path.write_bytes(get(a['href']).content)
