"""Collect unambiguous Wikidata official websites for individual representatives."""
from urllib.parse import urlsplit
from collections import Counter, defaultdict
import json
from enrich_profiles import SITE, collect_records, query_wikidata_claims
from websites import website

profiles = json.loads((SITE / 'profiles.json').read_text())
tags = {r[4] for r in collect_records(profiles) if r[4]}
print(len(tags), flush=True)
candidates = defaultdict(set)
query_wikidata_claims(tags, candidates)
counts = Counter(url.rstrip('/') for urls in candidates.values() for url in urls)
sites = {}
for tag, urls in candidates.items():
    domains = {}
    for url in sorted(urls, key=lambda u: (len(u), u)):
        if counts[url.rstrip('/')] != 1 or website(url) != url:
            continue
        host = urlsplit(url).hostname.removeprefix('www.')
        # A previous office's homepage can now belong to a different person.
        if set(host.split('.')) & {'gov', 'gob', 'gouv', 'go', 'parliament', 'senat', 'assemblee-nationale'}:
            continue
        domains.setdefault(host, url)
    if domains:
        sites[tag] = list(domains.values())
print(len(sites))
(SITE / 'official-sites.json').write_text(json.dumps(sites, ensure_ascii=False, sort_keys=True, indent=2)+'\n')
