"""Historic Spanish election returns in their original section geography."""
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from wcommon import ROOT, get
from xls import read_xls
from xlsx import read_xlsx

RAW = ROOT / 'data/raw/world/es_votes'
CATALOG = Path(__file__).with_name('section_sources.json')
BCN = 'https://opendata-ajuntament.barcelona.cat/data/api/3/action/datastore_search'


def barcelona(rid):
    rows = defaultdict(Counter)
    seen = set()
    offset = 0
    while True:
        url = f'{BCN}?resource_id={rid}&limit=5000&offset={offset}'
        path = get(url, RAW / f'bcn_{rid[:8]}_{offset}.json')
        result = json.loads(path.read_text())['result']
        assert result['resource_id'] == rid and result['records']
        for r in result['records']:
            assert r['_id'] not in seen
            seen.add(r['_id'])
            if not r['Codi_Districte'] or not r['Seccio_Censal']:
                continue
            k = int(float(r['Codi_Districte'])), int(float(r['Seccio_Censal']))
            rows[k][r['Camp']] += int(float(r['Nombre'] or 0))
        offset += len(result['records'])
        if offset == result['total']:
            break
        assert offset < result['total']
    for key, counts in sorted(rows.items()):
        registered = counts.pop('Electors')
        cast = counts.pop('Votants')
        valid = counts.pop('Vots vàlids')
        for field in ('Nuls','Vots nuls','Blancs','Vots blancs'):
            counts.pop(field, None)
        yield key, registered, cast, valid, counts


def madrid(url):
    path = get(url, RAW / url.split('/')[-1])
    table = read_xlsx(path) if path.suffix == '.xlsx' else next(iter(read_xls(path).values()))
    header = next(r for r in table[:15] if any(str(x).upper() == 'TOTAL' for x in r[9:12]) and
                  any('PSOE' in str(x).replace('.', '') for x in r))
    start = next(i for i in (9,10,11) if str(header[i]).upper() == 'TOTAL') + 1
    parties = [' '.join(str(x or '').split()) for x in header[start:]]
    section = 1 if path.name.startswith(('210313-0-', '210313-2-')) else 2
    def number(x):
        return 0 if x in ('',None,'-') else int(float(x))
    for r in table:
        if not r or not re.fullmatch(r'\d+(?:\.0)?',str(r[0])):
            continue
        key = number(r[0]), number(r[section])
        counts = Counter()
        for party, value in zip(parties,r[start:]):
            if party:
                counts[party] += number(value)
        cast = number(r[start-5])
        valid = number(r[start-3]) if r[start-3] is not None else cast - number(r[start-4])
        yield key, number(r[start-7]), cast, valid, counts


def build(slug, sources):
    folder = ROOT / 'site' / slug / 'archive'
    folder.mkdir(exist_ok=True)
    districts = defaultdict(dict)
    for event in sources:
        label = event['label']
        sums = defaultdict(Counter)
        for (district,section), reg, cast, valid, parties in (madrid(event['url']) if slug == 'madrid' else barcelona(event['id'])):
            if district and section:
                sums[district, section].update(parties)
                sums[district, section].update({'_reg':reg, '_cast':cast, '_valid':valid})
        if label.startswith('1991-05-26'):
            assert len(sums)==932, label
        else:
            assert len(sums) >= 950, label
        for (district,section), counts in sums.items():
            reg,cast,valid = (counts.pop(k) for k in ('_reg','_cast','_valid'))
            if not reg and not cast:
                continue
            assert 0 <= sum(counts.values()) <= valid <= cast, (label,district,section,reg,cast,valid,sum(counts.values()))
            contest = districts[district].setdefault(label, {'url':event['url'], 'sections':{}})
            contest['sections'][section] = [reg,cast,valid,{p:v for p,v in sorted(counts.items(), key=lambda x: (-x[1],x[0])) if v}]
        print(slug,label,len(sums),flush=True)
    for district, contests in districts.items():
        (folder/f'{district:02d}.json').write_text(json.dumps(contests,ensure_ascii=False,separators=(',',':')))


if __name__ == '__main__':
    RAW.mkdir(exist_ok=True, parents=True)
    for slug, sources in json.loads(CATALOG.read_text()).items():
        build(slug, sources)
