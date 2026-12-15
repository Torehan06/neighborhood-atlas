"""Kazakhstan city returns. Counts transcribed in publication order from linked
CEC resolutions and their annexes and municipal election commission notices.
Use only named cities. The former South Kazakhstan region is not Shymkent.
"""
import json
from wcommon import ROOT

CEC = 'https://www.election.gov.kz/rus/news/'
CITY = 'https://www.gov.kz/org/'
CITIES = ['astana', 'almaty', 'shymkent']
AGAINST = 'Против всех'
PEOPLE = 'Народная партия Казахстана'
COMMUNIST = 'Коммунистическая народная партия Казахстана'
OSDP = 'Общенациональная социал-демократическая партия'
ELECTIONS = [
    (2007, 'Majilis', CEC+'messages/index.php?ID=2225',
     [OSDP, 'Нур Отан', 'Партия Патриотов Казахстана', 'Ауыл', 'Ақ Жол', 'Руханият', COMMUNIST],
     [[9962,92660,1175,1806,6254,634,1757], [48663,136440,5842,3648,13657,1502,4494], None]),
    (2016, 'Majilis', CEC+'messages/index.php?ID=3294',
     ['Нұр Отан', COMMUNIST, 'Ақ Жол', 'Бірлік', OSDP, 'Ауыл'],
     [[263051,21741,16055,1051,6423,495], [244980,24917,30753,4124,34912,9786], None]),
    (2019, 'President', CEC+'acts/index.php?ID=5287',
     ['Ахметбеков Жамбыл', 'Еспаева Дания', 'Косанов Амиржан', 'Рахимбеков Толеутай',
      'Таспихов Амангельди', 'Токаев Касым-Жомарт', 'Тугел Садыбек'],
     [[15026,36099,91038,27307,11536,275346,8838], [39375,43489,50366,19982,30560,392167,11754],
      [9704,17413,71684,9934,13807,257394,3605]]),
    (2021, 'Majilis', CEC+'acts/index.php?ID=6196',
     [PEOPLE, 'Nur Otan', 'Ауыл', 'Ақ Жол', 'ADAL'],
     [[38752,173732,21745,44695,14394], [43337,178461,31802,48887,18835], [21281,223027,42755,27349,15998]]),
    (2022, 'President', CEC+'acts/index.php?ID=8018',
     ['Абден Қарақат', 'Ауесбаев Нурлан', 'Дайрабаев Жигули', 'Кажыкен Мейрам', 'Токаев Касым-Жомарт',
      'Турсынбекова Салтанат', AGAINST],
     [[9017,7109,13516,10850,288093,10404,19716], [10375,11902,13959,6243,196178,10945,41874],
      [10327,7859,11985,9351,307722,5871,9701]]),
    (2023, 'Majilis', CEC+'acts/index.php?ID=8916',
     ['AMANAT', 'Ауыл', 'Respublica', PEOPLE, 'Байтақ', 'Ақ Жол', OSDP, AGAINST],
     [[186496,17445,24283,34957,5137,32055,17579,15611], [150312,14604,29208,33688,13887,19203,19144,18606],
      [187747,7443,12499,21476,3324,17244,19261,15085]]),
    (2023, 'Maslikhat', CITY+'astana/press/article/details/119164?directionId=28095&lang=ru',
     ['AMANAT', 'Ауыл', 'Respublica', PEOPLE, 'Байтақ', 'Ақ Жол', AGAINST],
     [[227307,2147,5401,18174,18154,56045,3269], None, None]),
    (2023, 'Maslikhat', CITY+'almaty/press/article/details/119175?directionId=25370&lang=ru',
     ['AMANAT', 'Ауыл', 'Respublica', PEOPLE, 'Байтақ', 'Ақ Жол', AGAINST],
     [None, [151531,8264,38369,38563,23266,15273,16490], None]),
    (2026, 'Maslikhat', CITY+'almaty/press/article/details/256935?lang=ru',
     [PEOPLE, 'Respublica', 'Ақ Жол', 'Әділет', AGAINST],
     [None, [67768,45314,68015,292832,8718], None]),
    (2026, 'Maslikhat', CITY+'shymkent-maslihat/press/news/details/1340196?lang=ru',
     ['Ауыл', 'Respublica', 'Ақ Жол', 'Байтақ', 'Әділет', AGAINST],
     [None, None, [41170,20711,22975,19092,217834,1813]]),
]


def build():
    for i, slug in enumerate(CITIES):
        events = []
        for year, office, url, names, counts in ELECTIONS:
            if counts[i] is None:
                continue
            votes = dict(zip(names, counts[i], strict=True))
            assert len(votes) == len(names)
            label = f"{year} {office}" + (" · party lists" if office != 'President' else '')
            event = dict(year=year, label=label, url=url, votes=votes, listed=sum(votes.values()))
            events.append(event)
        (ROOT / 'site' / slug / 'city_elections.json').write_text(
            json.dumps(events, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')


if __name__ == '__main__':
    build()
