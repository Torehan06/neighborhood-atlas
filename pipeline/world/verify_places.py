"""Validate all venue account joins against the committed place directories."""
from collections import Counter
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_env_site = os.environ.get('ATLAS_SITE_DIR')
site = (Path(_env_site) if Path(_env_site).is_absolute() else ROOT / _env_site) if _env_site else (ROOT / 'dist' if (ROOT / 'dist' / 'cities.json').exists() else ROOT / 'site')
RESERVED = {'search', 'home', 'intent', 'share', 'explore', 'hashtag', 'i', 'twitter', 'x', 'status', 'tos', 'privacy'}
data = json.loads((site / 'place-accounts.json').read_text())
wd = json.loads((site / 'place-wikidata.json').read_text())
matched = set()
handles = set()
types = Counter()
cities = set()
total = 0
for file in sorted(site.glob('*/places.json')):
    slug = file.parent.name
    cities.add(slug)
    listings = json.loads(file.read_text())
    assert data[slug].keys() <= listings.keys()
    for uid, rows in listings.items():
        matches = {tuple(r[:4]): r[4] for r in data[slug].get(uid, [])}
        for r in rows:
            total += 1
            handle = matches.pop(tuple(r[:4]), None)
            if len(r) > 5 and r[5] in wd:
                assert not handle and r[5] not in matched
                matched.add(r[5])
                handle = wd[r[5]]
            if handle:
                assert re.fullmatch(r'[A-Za-z0-9_]{1,15}', handle)
                assert handle.lower() not in RESERVED, handle
                assert handle.lower() not in handles
                handles.add(handle.lower())
                types[r[1]] += 1
        assert not matches, (slug, uid, matches)
assert cities == set(data)
assert matched == set(wd)
print(len(cities), total, sum(types.values()), types.most_common())
