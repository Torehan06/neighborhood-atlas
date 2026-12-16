"""Extract place-level public X tags from the same PBFs as directory.py."""
import json
import re
from collections import defaultdict
from pathlib import Path

import osmium
import shapely
from directory import CATEGORIES, RAW, SITE


def handle(value):
    match = re.fullmatch(r'(?:(?:https?://)?(?:(?:www|mobile)\.)?(?:twitter|x)\.com/)?@?([A-Za-z0-9_]{1,15})/?(?:\?[^#]*)?', value.strip(), re.I)
    if match and match[1].lower() not in {'intent','share','home','search','none','no','yes','i','hashtag','explore','twitter','x'}:
        return match[1]


def extract(slug, fields=('contact:twitter', 'twitter', 'contact:x', 'social_media:twitter'), parse=handle):
    source = {'astana': 'almaty', 'shymkent': 'almaty'}.get(slug, slug)
    path = RAW / f'{source}-filtered.osm.pbf'
    if not path.exists():
        path = RAW.parent / 'world' / slug / 'city.osm.pbf'
        if slug == 'istanbul':
            path = RAW.parent / 'world/pbf/Istanbul-metro.osm.pbf'
    factory = osmium.geom.WKBFactory()
    stream = osmium.FileProcessor(path).with_locations().with_areas().with_filter(osmium.filter.KeyFilter(*fields))
    accounts = defaultdict(set)
    for obj in stream:
        if not (obj.is_node() or obj.is_area()):
            continue
        kind = next((obj.tags[k] for k, values in CATEGORIES.items() if obj.tags.get(k) in values), None)
        name = obj.tags.get('name', '').strip()
        if not kind or not name:
            continue
        try:
            pt = shapely.Point(obj.lon, obj.lat) if obj.is_node() else shapely.from_wkb(factory.create_multipolygon(obj)).representative_point()
        except (RuntimeError, shapely.errors.GEOSException):
            continue
        key = (name, kind, round(pt.y, 6), round(pt.x, 6))
        for field in fields:
            account = parse(obj.tags.get(field, ''))
            if account:
                accounts[key].add(account)
    return accounts


if __name__ == '__main__':
    for file in sorted(SITE.glob('*/places.json')):
        slug = file.parent.name
        target = Path(f'osm-{slug}.json')
        if target.exists():
            continue
        accounts = extract(slug)
        out = {}
        for uid, rows in json.loads(file.read_text()).items():
            for row in rows:
                values = accounts.get(tuple(row[:4]), set())
                if len(values) == 1:
                    out.setdefault(uid, []).append(row[:4] + [next(iter(values))])
        target.write_text(json.dumps(out, ensure_ascii=False))
        print(slug, sum(map(len, out.values())), flush=True)

    # Avoid assigning a shared chain account to individual branches.
    from collections import Counter
    snapshot = {f.parent.name: json.loads(Path(f'osm-{f.parent.name}.json').read_text())
                for f in SITE.glob('*/places.json')}
    counts = Counter(row[-1].lower() for city in snapshot.values() for group in city.values() for row in group)
    for city in snapshot.values():
        for uid, group in list(city.items()):
            city[uid] = [r for r in group if counts[r[-1].lower()] == 1]
            if not city[uid]:
                del city[uid]
    Path('place-accounts.json').write_text(json.dumps(snapshot, ensure_ascii=False, sort_keys=True, separators=(',', ':')))
