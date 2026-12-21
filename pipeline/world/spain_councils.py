"""Madrid and Barcelona city councils (the Pleno), shown in every district the way TBMM MPs are shown per bölge.

The council is one city-wide constituency, so each district group gets the whole Pleno plus the district's own
councillor in charge (kept from data/leadership.json). Sources, all official:
  Madrid     transparencia.madrid.es, "Composición de los grupos políticos municipales": one page per municipal
             group (PP, Más Madrid, PSOE, Vox) plus the non-attached councillors, each member linked to a profile.
  Barcelona  ajuntament.barcelona.cat "Corporació municipal" (41 regidors by municipal group, popup ids) joined by
             id to the Organigrama "Consell Municipal" profile pages.
Wikipedia tags come only from the article links in the es/ca Wikipedia rosters (red links are skipped).

Writes data/leadership.json, then replaces only madrid and barcelona in data/snapshots/officials.json.gz
(same compact sorted JSON, gzip level 6, mtime 0). Raw pages are cached in data/raw/directory.
"""
import gzip
import io
import json
import re
import unicodedata
from urllib.parse import quote, urljoin

from bs4 import BeautifulSoup
from wcommon import get, ROOT

RAW = ROOT / 'data/raw/directory'
UA = {'headers': {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120 Safari/537.36'}}
MAD_GROUPS = ('https://transparencia.madrid.es/portales/transparencia/es/Organizacion/El-Pleno/Grupos-politicos/'
              'Composicion-de-los-grupos-politicos-municipales/?vgnextfmt=default&vgnextoid=95e5b7163d2e8810VgnVCM2000001f4a900aRCRD'
              '&vgnextchannel=0d12ad8d53a28510VgnVCM2000001f4a900aRCRD')
MAD_WIKI = 'https://es.wikipedia.org/w/api.php?action=parse&page=' + quote('Anexo:Pleno_del_Ayuntamiento_de_Madrid_2023-2027') + '&prop=text&format=json&formatversion=2'
BCN_CORP = 'https://ajuntament.barcelona.cat/ca/organitzacio-municipal/corporacio-municipal'
BCN_ORG = 'https://ajuntament.barcelona.cat/ca/organigrama-municipal/organ/Consell%20Municipal'
BCN_WIKI = 'https://ca.wikipedia.org/w/api.php?action=parse&page=' + quote('Eleccions_municipals_de_2023_a_Barcelona') + '&prop=text&format=json&formatversion=2'

MAD_ROLE = 'Ayuntamiento de Madrid · Concejal'
BCN_ROLE = 'Ajuntament de Barcelona · Regidor/a'
MAD_PARTY = {'Partido Popular': 'PP', 'Más Madrid': 'Más Madrid', 'Socialista de Madrid': 'PSOE', 'VOX': 'Vox'}
# Official 2023-2027 seats at the election; Madrid has since moved two Vox concejales to non-attached.
MAD_SEATS = {'PP': 29, 'Más Madrid': 12, 'PSOE': 11, 'Vox': 3, 'No adscrito': 2}
BCN_SEATS = {'Junts per Barcelona': 11, 'PSC': 10, 'Barcelona en Comú': 9, 'ERC': 5, 'PP': 4, 'Vox': 2}
PARTICLES = {'i', 'de', 'del', 'la', 'las', 'los', 'y'}


def norm(s):
    s = unicodedata.normalize('NFKD', s.replace('·', '')).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z ]+', ' ', s).split()


def key(s):
    return frozenset(t for t in norm(s) if t not in PARTICLES)


def page(url, name, **kw):
    return BeautifulSoup(get(url, RAW / name, **UA, **kw).read_text(encoding='utf-8'), 'html.parser')


def wiki_index(url, name, lang, table, col=0):
    """{token set of linked text: tag} for blue links in the wikitable's first cell of each row."""
    import json as _json
    path = get(url, RAW / name)
    soup = BeautifulSoup(_json.loads(path.read_text(encoding='utf-8'))['parse']['text'], 'html.parser')
    out = {}
    for row in soup.select('table.wikitable')[table].select('tr'):
        cell = row.select_one('td,th')
        a = cell.select_one('a[title]') if cell else None
        if a and 'new' not in a.get('class', []) and 'aún no redactado' not in a['title'] and 'redlink' not in a['href']:
            out[key(a.get_text())] = f"{lang}:{a['title']}"
    return out


def wiki_for(index, name):
    k = key(name)
    hits = {tag for tk, tag in index.items() if len(tk) >= 2 and (tk <= k or k <= tk)}
    return next(iter(hits)) if len(hits) == 1 else None


def madrid():
    comp = page(MAD_GROUPS, 'council-madrid-groups.html')
    members = []
    for i, a in enumerate(a for a in comp.select('a[href*="/Grupos-politicos/Grupo-Municipal-"], a[href*="/Grupos-politicos/Concejales-as-no-adscritos/"]')):
        href = urljoin(MAD_GROUPS, a['href'])
        title = ' '.join(a.get_text().split())
        party = 'No adscrito' if 'no adscritos' in title else next(v for k, v in MAD_PARTY.items() if k in title)
        grp = page(href, f'council-madrid-{i}.html')
        for li in grp.select('li'):
            m = li.select_one('a[href*="/El-Pleno/Grupos-politicos/"]')
            # A member's own list item: its text is just the linked name (not the breadcrumb or feedback links).
            if m and ' '.join(li.get_text().split()) == ' '.join(m.get_text().split()) \
                    and not re.search(r'Grupo-Municipal|no-adscritos|Te-ha-sido-util|/Grupos-politicos/\?', m['href']):
                members.append((' '.join(m.get_text().split()), party, urljoin(MAD_GROUPS, m['href'])))
    wiki = wiki_index(MAD_WIKI, 'council-madrid-wiki.json', 'es', 0)
    return [dict(role=MAD_ROLE, name=n, party=p, url=u, **({'wiki': w} if (w := wiki_for(wiki, n)) else {}))
            for n, p, u in members]


def barcelona():
    org = page(BCN_ORG, 'council-barcelona-organ.html')
    profile = {}
    for a in org.select('a[href*="/organigrama-municipal/perfil/"]'):
        profile[int(a['href'].split('/perfil/')[1].split('/')[0])] = (
            re.sub(r'^(Excm|Ima?)\.\s+', '', ' '.join(a.get_text().split())), a['href'])
    corp = page(BCN_CORP, 'council-barcelona-corporacio.html')
    wiki = wiki_index(BCN_WIKI, 'council-barcelona-wiki.json', 'ca', 5)
    out = []
    for box in corp.select('#grups-politics .grup'):
        party = ' '.join(box.h3.get_text().split())
        party = 'Vox' if party == 'VOX' else party
        for a in box.select('ul.grup-imatges a[href*="popup-data"]'):
            name, url = profile[int(a['href'].split('popup-data/')[1].split('/')[0])]
            out.append(dict(role=BCN_ROLE, name=name, party=party, url=url, **({'wiki': w} if (w := wiki_for(wiki, name)) else {})))
    return out


def seats(council):
    counts = {}
    for p in council:
        counts[p['party']] = counts.get(p['party'], 0) + 1
    return counts


def build():
    path = ROOT / 'data/leadership.json'
    data = json.loads(path.read_text())
    for slug, council, role, expected in [('madrid', madrid(), MAD_ROLE, MAD_SEATS),
                                          ('barcelona', barcelona(), BCN_ROLE, BCN_SEATS)]:
        if seats(council) != expected or len({p['url'] for p in council}) != len(council):
            raise ValueError((slug, seats(council)))
        for district, people in data[slug]['groups'].items():
            people[:] = [p for p in people if p['role'] != role]
            people.extend(dict(p) for p in council)
        print(slug, len(council), seats(council), sum('wiki' in p for p in council), 'wiki tags')
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n')

    snap = ROOT / 'data/snapshots/officials.json.gz'
    officials = json.loads(gzip.decompress(snap.read_bytes()))
    for slug in ('madrid', 'barcelona'):
        officials[slug] = data[slug]
    text = json.dumps(officials, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode='wb', mtime=0, compresslevel=6) as f:
        f.write(text.encode('utf-8'))
    snap.write_bytes(buf.getvalue())


if __name__ == '__main__':
    build()
