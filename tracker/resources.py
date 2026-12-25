"""Conservative resource identity. Preserve versions and case-sensitive paths."""
import re
from urllib.parse import urlsplit

TYPES = {'io':'投入产出表','flow':'物质流与存量','trade':'贸易数据','footprint':'环境足迹','timeseries':'时间序列','longitudinal':'纵向与面板数据'}
RULES = {
    'io': r'input[– -]output (?:tables?|data|accounts?|matrices)|supply (?:and|&) use tables?',
    'flow': r'material flows?|stocks? and flows?',
    'trade': r'(?:international|bilateral|global|merchandise) trade|trade flows?|customs data',
    'footprint': r'(?:biodiversity|carbon|water|ecological|environmental) footprints?',
    'timeseries':r'time[ -]series', 'longitudinal':r'longitudinal|panel data'
}

def tags(title, original):
    hits = [k for k,p in RULES.items() if re.search(p,title,re.I)]
    if not hits:
        return original
    return [x for x in original if x != 'other' and not (x=='panel' and set(hits)&{'timeseries','longitudinal'})] + hits

def identity(d):
    url = (d['url'] or '').strip()
    try:
        u = urlsplit(url)
        host = (u.hostname or '').lower()
    except ValueError:
        return None
    if u.scheme not in ('http','https') or not host:
        return None
    path = u.path.rstrip('/')
    if not path and not u.query:
        return None
    if host in ('identifiers.org','www.identifiers.org') and re.fullmatch(r'/(?:ncbi/)?[a-zA-Z.\-_]+',path):
        return None
    if host in ('doi.org','dx.doi.org','www.doi.org'):
        return 'doi:'+path[1:].lower() if re.match(r'/10\.\d+/.+',path) else None
    if host in ('github.com','www.github.com'):
        if path.count('/') < 2:
            return None
        if path.count('/') == 2:
            path = path.lower().removesuffix('.git')
    return u.netloc.lower()+path+('?' + u.query if u.query else '')+('#'+u.fragment if u.fragment else '')

def prepare(records,counts):
    kept = {}
    for row in records:
        key = identity(row)
        if not key:
            counts['excluded'] += 1
            continue
        d = dict(row, key=key)
        if key in kept:
            counts['merged'] += 1
            if kept[key]['label'] or not d['label']:
                continue
        kept[key] = d
    return list(kept.values())
