"""Join OSM websites to exact place records, per city."""
import json
import re
from urllib.parse import urlsplit
from place_accounts import SITE, extract


def website(value):
    url = value.strip()
    if not url or re.search(r'[\s\\<>"|;]', url):
        return
    if '://' not in url:
        url = 'https://' + url
    try:
        parts = urlsplit(url)
        host = parts.hostname or ''
        if (parts.scheme in ('http', 'https') and '@' not in parts.netloc and not parts.port
                and re.fullmatch(r'[\w.-]+\.[^\W\d_]{2,}', host)
                and host.removeprefix('www.') not in {'facebook.com','instagram.com','twitter.com','x.com','t.me','linktr.ee'}):
            return url
    except ValueError:
        return


def build(file):
    matches = extract(file.parent.name, ('website', 'contact:website'), website)
    result = {}
    for uid, rows in json.loads(file.read_text()).items():
        for row in rows:
            urls = matches.get(tuple(row[:4]))
            if urls and len(urls) == 1:
                result.setdefault(uid, []).append(row[:4] + [next(iter(urls))])
    file.with_name('websites.json').write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':'))+'\n')
    print(file.parent.name, sum(map(len, result.values())), flush=True)


if __name__ == '__main__':
    for file in sorted(SITE.glob('*/places.json')):
        build(file)
