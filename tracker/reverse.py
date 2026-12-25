"""Search public DataCite records by article title and related DOI. Cache completed batches."""
import html,json,re,time,threading,requests,unicodedata
import config
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode
from . import store

ROOT=Path(__file__).resolve().parents[1]
CACHE=ROOT/'cache'/'reverse.jsonl'
RESULT=ROOT/'data'/'reverse.json'
lock=threading.Lock()
next_req=0

def words(t):
    return re.findall(r'[^\W_]+',unicodedata.normalize('NFKC',t).lower())

def params(batch, title_only=False):
    titles=' OR '.join('"'+ ' '.join(words(r['title'])[:11])+'"' for r in batch)
    dois=' OR '.join('"'+r['doi']+'"' for r in batch)
    q=f'(titles.title:({titles}) OR relatedIdentifiers.relatedIdentifier:({dois}))'
    if title_only:q=f'titles.title:({titles})'
    return {'query':q,'resource-type-id':'dataset','fields[dois]':'titles,creators,relatedIdentifiers,publisher,types,publicationYear','page[size]':200}

def request(batch, title_only=False):
    global next_req
    for attempt in range(5):
        with lock:
            time.sleep(max(0,next_req-time.time()))
            next_req=time.time()+0.56
        try:
            r=requests.get('https://api.datacite.org/dois',params=params(batch,title_only),timeout=25)
            if r.status_code in (400,413,414,431): break
            if r.status_code==429:
                with lock: next_req=time.time()+max(15,int(r.headers.get('Retry-After','30')))
                continue
            r.raise_for_status()
            obj=r.json()
            if obj['meta']['total']>len(obj['data']):
                if not title_only and obj['meta']['total']>600: return request(batch,True)
                if len(batch)>1:
                    mid=len(batch)//2
                    return request(batch[:mid],title_only)+request(batch[mid:],title_only)
                # One article may have hundreds of data records.
                page=1
                while len(obj['data'])<obj['meta']['total']:
                    page+=1
                    time.sleep(1)
                    more=requests.get('https://api.datacite.org/dois',
                        params={**params(batch,title_only),'page[number]':page},timeout=35)
                    more.raise_for_status()
                    extra=more.json()['data']
                    if not extra:raise ValueError('incomplete pagination')
                    obj['data'].extend(extra)
            records=[]
            for rec in obj['data']:
                a=rec['attributes']
                if a['types']['resourceTypeGeneral']!='Dataset':continue
                records.append(dict(id=rec['id'],titles=[t['title'] for t in a['titles'] if t.get('title')],
                    names=[c.get('familyName') or (c.get('name') or '').split(',')[0] for c in a['creators'][:60]],
                    links=[[l.get('relationType'),l.get('relatedIdentifier')] for l in a.get('relatedIdentifiers',[]) if l.get('relatedIdentifierType')=='DOI'],
                    year=a.get('publicationYear'),publisher=a.get('publisher')))
            item=[int(time.time()),{b['doi']:b['title'] for b in batch},records,'title' if title_only else 'both']
            with lock, CACHE.open('a') as f:print(json.dumps(item,ensure_ascii=False),file=f)
            return len(batch)
        except (requests.RequestException,ValueError,KeyError,TypeError) as e:
            if attempt==3:break
            time.sleep(2**attempt)
    if not title_only:return request(batch,True)
    if len(batch)<2: return 0
    mid=len(batch)//2
    return request(batch[:mid],title_only)+request(batch[mid:],title_only)

def cached():
    if CACHE.exists():
        with CACHE.open() as f:
            for line in f:
                try:yield json.loads(line)
                except ValueError:continue

def scan(rows,log=print,force=False):
    CACHE.parent.mkdir(exist_ok=True)
    previous=json.loads(RESULT.read_text()) if RESULT.exists() else {}
    seen={d:(v['stamp'],v.get('title','')) for d,v in previous.items()}
    for stamp,b,_,*mode in cached():
        seen.update({d:(stamp,t) for d,t in b.items() if stamp>seen.get(d,(0,''))[0]})
    batches=[];batch=[]
    for row in rows:
        stamp,title=seen.get(row['doi'],(0,''))
        days=14 if time.time()-time.mktime(time.strptime((row['pub_date'] or '1900-01-01')[:10],'%Y-%m-%d'))<120*86400 else 90
        if previous.get(row['doi'],{}).get('mode')=='title': days=7
        if not force and title==row['title'] and time.time()-stamp<days*86400:continue
        if batch and len(urlencode(params(batch+[row])))>5100:
            batches.append(batch);batch=[]
        batch.append(row)
    if batch:batches.append(batch)
    log(f'DataCite: {sum(map(len,batches))} papers / {len(batches)} batches')
    total=0
    with ThreadPoolExecutor(max_workers=5) as pool:
        for i,n in enumerate(pool.map(request,batches)):
            total+=n
            if i%25==0:log(f'{i+1}/{len(batches)} batches, {total} papers')
    return total

def articles():
    return list(store.connect().execute("select doi,title,authors,pub_date from items where coalesce(is_retracted,0)=0 and title is not null order by pub_date desc"))



def plain(text):
    return ' '.join(html.unescape(re.sub('<[^>]*>', ' ', text)).split())

def match(batch, records, papers):
    """Match within each query batch, never by rank alone."""
    for doi,title in batch.items():
        if doi not in papers or papers[doi]['title']!=title:
            continue
        key=' '.join(words(plain(title)))
        authors={a.rsplit(' ',1)[0].casefold() for a in json.loads(papers[doi]['authors'] or '[]')}
        year=int((papers[doi]['pub_date'] or '1900')[:4])
        hits={}
        for rec in records:
            rid=rec['id'].lower()
            if not re.fullmatch(r'10\.\d{4,9}/[^\s<>"]+',rid) or not rec['titles']:continue
            links=rec['links']
            if 'parent' not in rec:rec['parent']=any(k=='HasVersion' for k,v in links)
            if rec['parent']:continue
            if 'relations' not in rec:
                rec['relations']={}
                for k,v in links:rec['relations'].setdefault((v or '').lower(),set()).add(k)
            relations=rec['relations'].get(doi.lower(),set())
            direct=relations & {'IsSupplementTo','IsDescribedBy','IsDocumentedBy','IsPublishedIn'}
            if 'normalized' not in rec:rec['normalized']=[' '.join(words(plain(t))) for t in rec['titles']]
            titles=rec['normalized']
            exact=key in titles
            contained=len(key)>36 and any(' '+key+' ' in ' '+t+' ' for t in titles)
            common=authors & {n.casefold() for n in rec['names'] if n}
            near=abs(int(rec['year'] or 0)-year)<=3
            if direct:
                source='related'
            elif (exact or contained) and len(key)>24 and common and near:
                source='title'
            elif (exact or contained) and len(key)>24 or (common and 'IsReferencedBy' in relations and near):
                source='candidate'
            else:continue
            family=next(((v or '').lower() for k,v in links if k=='IsVersionOf' and v),None)
            family=family or re.sub(r'\.v\d+$','',rid) if 'figshare.' in rid or 'zenodo.' in rid else rid
            version=re.search(r'(?:zenodo\.|\.v)(\d+)$',rid)
            rank=({'related':3,'title':2,'candidate':1}[source],int(version[1]) if version else 0)
            if family in hits and hits[family][0]>=rank:continue
            repo=config.repo_for_doi(rid) or str(rec['publisher'] or '其他仓库')[:65]
            hits[family]=(rank,dict(ident=rid,repo=repo,label=plain(rec['titles'][0])[:450],source=source,
                family=family,kind='doi',url='https://doi.org/'+rid,conf='high' if direct else 'med'))
        yield doi,[item for _,item in hits.values()]

def compile_results(rows,log=print):
    papers={r['doi']:r for r in rows}
    results=json.loads(RESULT.read_text()) if RESULT.exists() else {}
    for stamp,batch,records,*mode in cached():
        todo={}
        for d,title in batch.items():
            old=results.get(d,{})
            delta=stamp-old.get('stamp',0)
            if abs(delta)<86400 and old.get('mode')=='both' and mode==['title']:
                continue
            if delta>0 or (abs(delta)<86400 and old.get('mode')=='title' and (not mode or mode[0]=='both')):
                todo[d]=title
        for doi,hits in match(todo,records,papers):
            results[doi]=dict(stamp=stamp,title=batch[doi],hits=hits,mode=mode[0] if mode else 'both')
    temp=RESULT.with_suffix('.tmp')
    temp.write_text(json.dumps(results,ensure_ascii=False,indent=1))
    temp.replace(RESULT)
    log(f'DataCite 已检查 {len(papers.keys() & results.keys())}/{len(rows)}')
    return results

def run(log=print,force=False):
    rows=articles()
    n=scan(rows,log,force)
    results=compile_results(rows,log)
    if n:log(f'本次完成查询 {n} 篇')
    # The compact result holds timestamps and matches. Keep only interrupted work.
    if CACHE.exists() and all(d in results and results[d]['stamp']>=stamp
            for stamp,b,*_ in cached() for d in b):
        CACHE.write_text('')
    return {'completed':n,'covered':sum(r['doi'] in results for r in rows)}

def combine(ds,result,counts):
    candidates=[]
    original=bool(ds)
    idx={d['key']:d for d in ds}
    for hit in result.get('hits',[]):
        key='doi:'+hit['ident']
        existing=idx.get(key)
        if existing:
            existing['label']=hit['label']
            if hit['source']!='candidate':existing['match']=hit['source']
            continue
        if hit['source']=='candidate':
            candidates.append([hit['label'],hit['url'],hit['repo']])
            continue
        family=hit['family']
        old=next((d for d in ds if d['ident']==family or ('figshare.' in family and re.sub(r'\.v\d+$','',d['ident'])==family)),None)
        if old:
            old['match']=hit['source']
            if not old['label']:old['label']=hit['label']
            continue
        ds.append(dict(hit,key=key,match=hit['source']))
        counts['new_links']+=1
    counts['recovered']+=int(not original and bool(ds))
    counts['candidates']+=len(candidates)
    counts['checked']+=int(bool(result))
    counts['title_only']+=int(result.get('mode')=='title')
    ds.sort(key=lambda d: not d.get('match'))
    return candidates
