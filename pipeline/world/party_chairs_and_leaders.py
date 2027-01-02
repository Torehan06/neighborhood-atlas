"""Add London borough council leaders/mayors, Kazakhstan district Akims, and
verified city/regional party chairs across international cities.

Updates data/leadership.json idempotently. Run turkish_rosters.py afterwards
to rebuild site/officials.json.
"""
import json
import re
from pathlib import Path
from urllib.parse import unquote

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/directory"
UA = {"User-Agent": "neighborhood-atlas/1.0 (https://github.com/Torehan06/neighborhood-atlas)"}

PARTY_WIKI_PAGES = {
    "Labour_Party_(UK)", "Conservative_Party_(UK)", "Liberal_Democrats_(UK)",
    "Green_Party_of_England_and_Wales", "Reform_UK", "Aspire_(political_party)",
    "Independent_politician",
}

LONDON_PAGES = {
    "City of London": "City_of_London_Corporation",
    "Westminster": "Westminster_City_Council",
}

KZ_AKIMS = {
    "almaty": [
        ("Алатау ауданы", "Кирикбаев Данияр", "https://www.gov.kz/memleket/entities/almaty-alatau/about/structure?lang=ru"),
        ("Алмалы ауданы", "Шамшин Арман Нуржанович", "https://www.gov.kz/memleket/entities/almaty-almaly/about/structure?lang=ru"),
        ("Бостандық ауданы", "Алин Санджар Серикович", "https://www.gov.kz/memleket/entities/almaty-bostandyk/about/structure?lang=ru"),
        ("Жетісу ауданы", "Садибеков Курасбек", "https://www.gov.kz/memleket/entities/almaty-zhetysu/about/structure?lang=ru"),
        ("Медеу ауданы", "Оразалин Еркебулан Нурланович", "https://www.gov.kz/memleket/entities/almaty-medeu/about/structure?lang=ru"),
        ("Наурызбай ауданы", "Тогизбаева Назира Базаровна", "https://www.gov.kz/memleket/entities/almaty-nauryzbai/about/structure?lang=ru"),
        ("Түрксіб Ауданы", "Акежанов Дамир Нурсултанович", "https://www.gov.kz/memleket/entities/almaty-turksib/about/structure?lang=ru"),
        ("Әуезов ауданы", "Егембердиев Абзал Аканович", "https://www.gov.kz/memleket/entities/almaty-auezov/about/structure?lang=ru"),
    ],
    "astana": [
        ("Алматы ауданы", "Тауекелов Рустем", "https://www.gov.kz/memleket/entities/astana-almaty/about/structure?lang=ru"),
        ("Байқоңыр ауданы", "Алимжанов Нурлан", "https://www.gov.kz/memleket/entities/astana-baikonyr/about/structure?lang=ru"),
        ("Есіл ауданы", "Кыдырбек-улы Дарменияр", "https://www.gov.kz/memleket/entities/astana-esil/about/structure?lang=ru"),
        ("Нұра ауданы", "Турдыбеков Ришат", "https://www.gov.kz/memleket/entities/astana-nura/about/structure?lang=ru"),
        ("Сарайшық ауданы", "Саматұлы Максат", "https://www.gov.kz/org/astana/about/structure?lang=ru"),
        ("Сарыарқа ауданы", "Шаукентаев Жанасыл Камалиулы", "https://www.gov.kz/memleket/entities/astana-saryarka/about/structure?lang=ru"),
    ],
    "shymkent": [
        ("Абай ауданы", "Султанхан Шакир Асылханович", "https://www.gov.kz/memleket/entities/shymkent-abai/about/structure?lang=ru"),
        ("Еңбекші ауданы", "Есілбек Досбол Күздікбайұлы", "https://www.gov.kz/org/shymkent/about/structure?lang=ru"),
        ("Тұран ауданы", "Аширбеков Берик Айдарович", "https://www.gov.kz/memleket/entities/shymkent-turan/about/structure?lang=ru"),
        ("Қаратау ауданы", "Мулкеманов Ракымберды Жанысбекович", "https://www.gov.kz/memleket/entities/shymkent-karatau/about/structure?lang=ru"),
        ("Әл-Фараби ауданы", "Мыктыбеков Маратбек Саменбекович", "https://www.gov.kz/org/shymkent/about/structure?lang=ru"),
    ],
}

CITY_PARTY_LEADERS = {
    "berlin": [
        {"role": "Berlin · Party chair", "name": "Stefan Evers", "party": "CDU", "url": "https://cdu.berlin/", "wiki": "de:Stefan Evers"},
        {"role": "Berlin · Party chair", "name": "Bettina König", "party": "SPD", "url": "https://spd.berlin/", "wiki": "de:Bettina König"},
        {"role": "Berlin · Party chair", "name": "Steffen Krach", "party": "SPD", "url": "https://spd.berlin/", "wiki": "de:Steffen Krach"},
        {"role": "Berlin · Party chair", "name": "Nina Stahr", "party": "Bündnis 90/Die Grünen", "url": "https://gruene.berlin/", "wiki": "de:Nina Stahr"},
        {"role": "Berlin · Party chair", "name": "Philmon Ghirmai", "party": "Bündnis 90/Die Grünen", "url": "https://gruene.berlin/", "wiki": "de:Philmon Ghirmai"},
        {"role": "Berlin · Party chair", "name": "Kerstin Wolter", "party": "Die Linke", "url": "https://dielinke.berlin/", "wiki": "de:Kerstin Wolter"},
        {"role": "Berlin · Party chair", "name": "Maximilian Schirmer", "party": "Die Linke", "url": "https://dielinke.berlin/", "wiki": "de:Maximilian Schirmer"},
        {"role": "Berlin · Party chair", "name": "Kristin Brinker", "party": "AfD", "url": "https://afd.berlin/", "wiki": "de:Kristin Brinker"},
        {"role": "Berlin · Party chair", "name": "Christoph Meyer", "party": "FDP", "url": "https://www.fdp-berlin.de/"},
        {"role": "Berlin · Party chair", "name": "Alexander King", "party": "BSW", "url": "https://bsw.berlin/", "wiki": "de:Alexander King"},
        {"role": "Berlin · Party chair", "name": "Alina Lindemann", "party": "BSW", "url": "https://bsw.berlin/"},
    ],
    "london": [
        {"role": "London · Party chair", "name": "Maggi Ferncombe", "party": "Labour", "url": "https://labourinlondon.org.uk/"},
        {"role": "London · Party chair", "name": "Clare Hambro", "party": "Conservative", "url": "https://www.conservatives.com/"},
        {"role": "London · Party chair", "name": "Rob Aaron-Wilson", "party": "Liberal Democrats", "url": "https://www.londonlibdems.org.uk/"},
        {"role": "London Assembly · Party leader", "name": "Susan Hall", "party": "City Hall Conservatives", "url": "https://www.london.gov.uk/who-we-are/what-london-assembly-does/london-assembly-members/susan-hall", "wiki": "en:Susan Hall"},
        {"role": "London Assembly · Party leader", "name": "Hina Bokhari", "party": "Liberal Democrats", "url": "https://www.london.gov.uk/who-we-are/what-london-assembly-does/london-assembly-members/hina-bokhari", "wiki": "en:Hina Bokhari"},
        {"role": "London Assembly · Party leader", "name": "Len Duvall", "party": "Labour", "url": "https://www.london.gov.uk/who-we-are/what-london-assembly-does/london-assembly-members/lord-duvall-woolwich-obe-am", "wiki": "en:Len Duvall, Baron Duvall"},
        {"role": "London Assembly · Party leader", "name": "Caroline Russell", "party": "City Hall Greens", "url": "https://www.london.gov.uk/who-we-are/what-london-assembly-does/london-assembly-members/caroline-russell", "wiki": "en:Caroline Russell"},
        {"role": "London Assembly · Party leader", "name": "Alex Wilson", "party": "Reform UK", "url": "https://www.london.gov.uk/who-we-are/what-london-assembly-does/london-assembly-members/alex-wilson", "wiki": "en:Alex Wilson (British politician)"},
    ],
    "amsterdam": [
        {"role": "Amsterdam · Party chair", "name": "Jaco van der Veen", "party": "PRO Amsterdam", "url": "https://amsterdam.progressiefnederland.nl/nieuws/voordracht-eerste-afdelingsbestuur-pro-amsterdam/"},
        {"role": "Amsterdam · Party chair", "name": "Jeroen Duin", "party": "VVD", "url": "https://www.vvd.nl/"},
        {"role": "Amsterdam · Party chair", "name": "Attie Wang", "party": "D66", "url": "https://d66.nl/amsterdam/"},
    ],
    "madrid": [
        {"role": "Community of Madrid · Party chair", "name": "Isabel Díaz Ayuso", "party": "Partido Popular", "url": "https://www.ppmadrid.es/", "wiki": "en:Isabel Díaz Ayuso"},
        {"role": "Community of Madrid · Party secretary general", "name": "Alfonso Serrano", "party": "Partido Popular", "url": "https://www.ppmadrid.es/"},
        {"role": "Community of Madrid · Party secretary general", "name": "Óscar López", "party": "PSOE-M", "url": "https://www.psoemadrid.es/", "wiki": "en:Óscar López Águeda"},
        {"role": "Community of Madrid · Party co-spokesperson", "name": "Mónica García", "party": "Más Madrid", "url": "https://masmadrid.org/", "wiki": "en:Mónica García"},
        {"role": "Community of Madrid · Party co-spokesperson", "name": "Manuela Bergerot", "party": "Más Madrid", "url": "https://masmadrid.org/", "wiki": "es:Manuela Bergerot"},
        {"role": "Community of Madrid · Party co-spokesperson", "name": "Rita Maestre", "party": "Más Madrid", "url": "https://masmadrid.org/", "wiki": "en:Rita Maestre"},
        {"role": "Community of Madrid · Party chair", "name": "José Antonio Fúster", "party": "Vox", "url": "https://www.voxespana.es/", "wiki": "es:José Antonio Fúster"},
    ],
    "barcelona": [
        {"role": "Catalonia · Party leader", "name": "Salvador Illa", "party": "PSC", "url": "https://www.socialistes.cat/", "wiki": "en:Salvador Illa"},
        {"role": "Catalonia · Party chair", "name": "Carles Puigdemont", "party": "Junts", "url": "https://junts.cat/", "wiki": "en:Carles Puigdemont"},
        {"role": "Catalonia · Party secretary general", "name": "Jordi Turull", "party": "Junts", "url": "https://junts.cat/", "wiki": "en:Jordi Turull"},
        {"role": "Catalonia · Party chair", "name": "Oriol Junqueras", "party": "ERC", "url": "https://www.esquerra.cat/", "wiki": "en:Oriol Junqueras"},
        {"role": "Catalonia · Party secretary general", "name": "Elisenda Alamany", "party": "ERC", "url": "https://www.esquerra.cat/", "wiki": "ca:Elisenda Alamany i Gutiérrez"},
    ],
    "milan": [
        {"role": "Milan · Party chair", "name": "Alessandro Capelli", "party": "Partito Democratico", "url": "https://pdmilano.it/"},
        {"role": "Milan · Party chair", "name": "Guglielmo Villani", "party": "Fratelli d'Italia", "url": "https://www.fratelli-italia.it/"},
        {"role": "Milan · Party chair", "name": "Samuele Piscina", "party": "Lega", "url": "https://legaonline.it/"},
        {"role": "Milan · Party chair", "name": "Cristina Rossello", "party": "Forza Italia", "url": "https://www.forzaitalialombardia.it/"},
        {"role": "Milan · Party chair", "name": "Graziano Musella", "party": "Forza Italia", "url": "https://www.forzaitalialombardia.it/"},
        {"role": "Milan · Party chair", "name": "Massimo De Rosa", "party": "MoVimento 5 Stelle", "url": "https://www.movimento5stelle.eu/"},
        {"role": "Milan · Party chair", "name": "Francesco Ascioti", "party": "Azione", "url": "https://tv.alanews.it/2026/06/29/milano-ascioti-azione-priorita-ai-temi-e-a-una-citta-europea-basta-personalismi/"},
    ],
    "toronto": [
        {"role": "Ontario · Party leader", "name": "Doug Ford", "party": "Progressive Conservative", "url": "https://www.ontariopc.ca/", "wiki": "en:Doug Ford"},
        {"role": "Ontario · Party leader", "name": "Navdeep Bains", "party": "Ontario Liberal", "url": "https://ontarioliberal.ca/", "wiki": "en:Navdeep Bains"},
        {"role": "Ontario · Party leader", "name": "Marit Stiles", "party": "Ontario NDP", "url": "https://www.ontariondp.ca/", "wiki": "en:Marit Stiles"},
        {"role": "Ontario · Party leader", "name": "Mike Schreiner", "party": "Green Party of Ontario", "url": "https://gpo.ca/", "wiki": "en:Mike Schreiner"},
    ],
    "sydney": [
        {"role": "New South Wales · Party leader", "name": "Chris Minns", "party": "Australian Labor Party", "url": "https://www.nswlabor.org.au/", "wiki": "en:Chris Minns"},
        {"role": "New South Wales · Party leader", "name": "Kellie Sloane", "party": "Liberal Party of Australia", "url": "https://nswliberal.org.au/", "wiki": "en:Kellie Sloane"},
        {"role": "New South Wales · Party leader", "name": "Gurmesh Singh", "party": "National Party of Australia", "url": "https://www.nswnationals.org.au/", "wiki": "en:Gurmesh Singh"},
    ],
    "melbourne": [
        {"role": "Victoria · Party leader", "name": "Jess Wilson", "party": "Liberal Party of Australia", "url": "https://vic.liberal.org.au/", "wiki": "en:Jess Wilson"},
        {"role": "Victoria · Party leader", "name": "Ben Carroll", "party": "Australian Labor Party", "url": "https://viclabor.com.au/", "wiki": "en:Ben Carroll"},
        {"role": "Victoria · Party leader", "name": "Ellen Sandell", "party": "Australian Greens", "url": "https://greens.org.au/vic", "wiki": "en:Ellen Sandell"},
        {"role": "Victoria · Party leader", "name": "Danny O'Brien", "party": "National Party of Australia", "url": "https://vic.nationals.org.au/", "wiki": "en:Danny O'Brien (politician)"},
    ],
    "tokyo": [
        {"role": "Tokyo · Party chair", "name": "井上信治", "party": "LDP", "url": "https://www.tokyo-jimin.jp/", "wiki": "ja:井上信治"},
        {"role": "Tokyo · Party chair", "name": "川名雄児", "party": "CDP", "url": "https://cdp-tokyo.jp/"},
        {"role": "Tokyo · Party chair", "name": "高木陽介", "party": "Komeito", "url": "https://www.komei.or.jp/", "wiki": "ja:高木陽介"},
        {"role": "Tokyo · Party leader", "name": "森村隆行", "party": "Tomin First no Kai", "url": "https://tomin1st.jp/", "wiki": "ja:森村隆行"},
        {"role": "Tokyo · Party chair", "name": "森ようすけ", "party": "DPFP", "url": "https://www.new-kokumin.tokyo/"},
        {"role": "Tokyo · Party chair", "name": "田辺良彦", "party": "JCP", "url": "https://www.jcp-tokyo.net/"},
        {"role": "Tokyo · Party leader", "name": "阿部司", "party": "Nippon Ishin no Kai", "url": "https://tokyo-ishin.jp/message/", "wiki": "ja:阿部司"},
    ],
    "osaka": [
        {"role": "Osaka · Party leader", "name": "吉村洋文", "party": "Osaka Ishin no Kai", "url": "https://oneosaka.jp/", "wiki": "en:Hirofumi Yoshimura"},
        {"role": "Osaka · Party chair", "name": "松川るい", "party": "LDP", "url": "https://www.osaka-jimin.jp/", "wiki": "en:Rui Matsukawa"},
        {"role": "Osaka · Party chair", "name": "石川ひろたか", "party": "Komeito", "url": "https://www.komei.or.jp/", "wiki": "en:Hirotaka Ishikawa"},
        {"role": "Osaka · Party chair", "name": "辻元清美", "party": "CDP", "url": "https://cdp-osaka.jp/", "wiki": "en:Kiyomi Tsujimoto"},
        {"role": "Osaka · Party chair", "name": "駒井正男", "party": "JCP", "url": "https://www.jcp-osaka.jp/"},
    ],
    "mexicocity": [
        {"role": "Mexico City · Party chair", "name": "Paulo Emilio García González", "party": "Morena", "url": "https://morena.org/"},
        {"role": "Mexico City · Party chair", "name": "Israel Betanzos", "party": "PRI", "url": "https://www.congresocdmx.gob.mx/"},
        {"role": "Mexico City · Party chair", "name": "Fernando Esteban", "party": "Movimiento Ciudadano", "url": "https://movimientociudadano.mx/"},
        {"role": "Mexico City · Party chair", "name": "Luisa Gutiérrez Ureña", "party": "PAN", "url": "https://www.pancdmx.org.mx/boletines/pan-cdmx-elige-a-luisa-gutierrez-como-su-proxima-presidenta/"},
        {"role": "Mexico City · Party chair", "name": "Jesús Sesma", "party": "PVEM", "url": "https://politico.mx/2026/09/15/morena-busca-construir-alianza-con-pt-y-pvem-en-cdmx-para-las-elecciones-de-2027/", "wiki": "es:Jesús Sesma Suárez"},
        {"role": "Mexico City · Party chair", "name": "Ernesto Villarreal Cantú", "party": "PT", "url": "https://politico.mx/2026/09/15/morena-busca-construir-alianza-con-pt-y-pvem-en-cdmx-para-las-elecciones-de-2027/"},
    ],
    "almaty": [
        {"role": "Almaty · Party chair", "name": "Станислав Канкуров", "party": "Әділет", "url": "https://exclusive.kz/novaja-vyveska-no-te-zhe-lica-kto-vozglavil-dilet-v-regionah/", "wiki": "en:Stanislav Kankurov"},
    ],
    "astana": [
        {"role": "Astana · Party chair", "name": "Мағжан Қыстаубаев", "party": "Әділет", "url": "https://exclusive.kz/novaja-vyveska-no-te-zhe-lica-kto-vozglavil-dilet-v-regionah/"},
    ],
    "shymkent": [
        {"role": "Shymkent · Party chair", "name": "Мұрат Жолдықожаев", "party": "Әділет", "url": "https://exclusive.kz/novaja-vyveska-no-te-zhe-lica-kto-vozglavil-dilet-v-regionah/"},
    ],
}

PARIS_CHAIRS = [
    {"role": "Paris · Party chair", "name": "Agnès Evren", "party": "Les Républicains", "url": "https://republicains.fr/", "wiki": "en:Agnès Evren"},
    {"role": "Paris · Party secretary", "name": "Jack-Yves Bohbot", "party": "Les Républicains", "url": "https://republicains.fr/"},
    {"role": "Paris · Party leader", "name": "Sophia Chikirou", "party": "La France insoumise", "url": "https://lafranceinsoumise.fr/", "wiki": "fr:Sophia Chikirou"},
    {"role": "Paris · Party leader", "name": "Lamia El Aaraje", "party": "Parti socialiste", "url": "https://www.ps-paris.org/", "wiki": "fr:Lamia El Aaraje"},
    {"role": "Paris · Party leader", "name": "David Belliard", "party": "Les Écologistes", "url": "https://paris.lesecologistes.fr/", "wiki": "fr:David Belliard"},
]

STOCKHOLM_CHAIRS = {
    "Stockholm": [
        {"role": "Stockholm · Party chair", "name": "Anders Ygeman", "party": "S", "url": "https://socialdemokraternaistockholm.se/", "wiki": "en:Anders Ygeman"},
        {"role": "Stockholm · Party chair", "name": "Johan Forssell", "party": "M", "url": "https://www.moderaterna.se/stockholm/", "wiki": "en:Johan Forssell"},
        {"role": "Greater Stockholm · Party chair", "name": "August Flensburg", "party": "V", "url": "https://storstockholm.vansterpartiet.se/"},
    ],
    "Solna": [
        {"role": "Stockholm County · Party chair", "name": "Åsa Westlund", "party": "S", "url": "https://socialdemokraternaistockholm.se/"},
        {"role": "Greater Stockholm · Party chair", "name": "August Flensburg", "party": "V", "url": "https://storstockholm.vansterpartiet.se/"},
    ],
    "Sundbyberg": [
        {"role": "Stockholm County · Party chair", "name": "Åsa Westlund", "party": "S", "url": "https://socialdemokraternaistockholm.se/"},
        {"role": "Greater Stockholm · Party chair", "name": "August Flensburg", "party": "V", "url": "https://storstockholm.vansterpartiet.se/"},
    ],
}


def replace_roles(rows, records, prefixes, append=True):
    filtered = [r for r in rows if not any(r.get("role", "").startswith(p) for p in prefixes)]
    if append:
        rows[:] = filtered + records
    else:
        rows[:] = records + filtered


def fetch_wiki_page(page):
    RAW.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", page)
    cache = RAW / f"enwiki_{safe}.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    r = requests.get(
        "https://en.wikipedia.org/w/api.php",
        params={"action": "parse", "page": page, "redirects": 1, "prop": "text", "format": "json"},
        headers=UA,
        timeout=20,
    )
    r.raise_for_status()
    data = r.json()
    cache.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def add_london_borough_leaders(data):
    count = 0
    for borough, members in sorted(data["london"]["groups"].items()):
        page = LONDON_PAGES.get(borough, f"{borough.replace(' ', '_')}_London_Borough_Council")
        parsed = fetch_wiki_page(page)["parse"]
        soup = BeautifulSoup(parsed["text"]["*"], "html.parser")
        rows = {}
        for tr in soup.select("table.infobox tr"):
            th, td = tr.select_one("th"), tr.select_one("td")
            if not th or not td:
                continue
            label = re.sub(r"\s+", " ", th.get_text(" ", strip=True))
            rows[label] = td

        # Pick executive head: Executive Mayor / directly elected Mayor / Lady Mayor, else Leader
        chosen_label = None
        for key in ("Executive Mayor", "Mayor", "Lady Mayor", "Leader"):
            if key in rows:
                # For boroughs with a ceremonial Mayor AND a Leader, Leader is the executive
                if key == "Mayor" and "Leader" in rows:
                    continue
                chosen_label = key
                break
        if not chosen_label:
            raise ValueError(f"No executive leader found for {borough}: {list(rows)}")

        td = rows[chosen_label]
        raw_text = re.sub(r"\[\s*\d+\s*\]", "", td.get_text(" ", strip=True))
        raw_text = re.sub(r"\s+since\s+.*$", "", raw_text, flags=re.I).strip()
        if "," in raw_text:
            name, party = [x.strip() for x in raw_text.split(",", 1)]
        else:
            name, party = raw_text, None

        role_title = {
            "Executive Mayor": "Executive mayor",
            "Mayor": "Mayor",
            "Lady Mayor": "Lady Mayor",
            "Leader": "Council leader",
        }[chosen_label]
        rec = {
            "role": f"{borough} · {role_title}",
            "name": name,
            "party": party,
            "url": f"https://en.wikipedia.org/wiki/{parsed['title'].replace(' ', '_')}",
        }
        anchor = td.select_one("a[href^='/wiki/']")
        if anchor:
            target = unquote(anchor["href"].split("/wiki/", 1)[1])
            if target not in PARTY_WIKI_PAGES and "redlink=1" not in anchor["href"]:
                rec["wiki"] = "en:" + target.replace("_", " ")

        # Keep London Assembly member at index 0; append borough leader after it
        prefixes = (f"{borough} · Council leader", f"{borough} · Executive mayor", f"{borough} · Mayor", f"{borough} · Lady Mayor")
        replace_roles(members, [rec], prefixes, append=True)
        count += 1
    print(f"London borough leaders: {count}")


def build():
    path = ROOT / "data/leadership.json"
    data = json.loads(path.read_text(encoding="utf-8"))

    # 1. London 33/33 borough leaders / mayors
    add_london_borough_leaders(data)

    # 2. Astana Akim wiki + Melbourne Premier update (Nov 2026 Victorian state election)
    for p in data["astana"]["city"]:
        if p.get("role") == "Akim" and p["name"] == "Nurlybek Nalibayev":
            p["wiki"] = "en:Nurlybek Nalibaev"
    for p in data["melbourne"]["city"]:
        if p.get("role") == "Premier · Victoria":
            p["name"] = "Jess Wilson"
            p["party"] = "Liberal Party of Australia"
            p["wiki"] = "en:Jess Wilson"

    # 3. Kazakhstan District Akims
    for city, items in KZ_AKIMS.items():
        groups = data[city].setdefault("groups", {})
        for district, name, url in items:
            replace_roles(
                groups.setdefault(district, []),
                [{"role": f"{district} · Akim", "name": name, "party": None, "url": url}],
                (f"{district} · Akim",),
            )
        print(f"KZ district Akims ({city}): {len(items)}")

    # 4. City / regional party chairs & leaders
    for city, records in CITY_PARTY_LEADERS.items():
        prefixes = tuple({r["role"] for r in records})
        replace_roles(data[city]["city"], [dict(r) for r in records], prefixes, append=True)

    # Paris city party chairs go only on Paris 1er..20e (not inner-suburb communes)
    paris_prefixes = tuple({r["role"] for r in PARIS_CHAIRS})
    for grp, members in data["paris"]["groups"].items():
        if grp.startswith("Paris "):
            replace_roles(members, [dict(r) for r in PARIS_CHAIRS], paris_prefixes, append=True)

    # Stockholm party chairs go into groups (city must stay empty)
    for grp, records in STOCKHOLM_CHAIRS.items():
        prefixes = tuple({r["role"] for r in records})
        replace_roles(data["stockholm"]["groups"][grp], [dict(r) for r in records], prefixes, append=True)

    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Party chairs updated across {len(CITY_PARTY_LEADERS) + 2} international cities.")


if __name__ == "__main__":
    build()
