"""Opt-in search of two fixed public WordPress REST endpoints."""
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from urllib.request import Request,urlopen
from urllib.parse import urlencode,urlsplit
import json,re,unicodedata

SOURCES={'Factly':'factly.in','Alt News':'www.altnews.in'}
IGNORE=set("""a am an will not every be in into the it they this that has was are there were have were you of to no from for on did recently at as by any about is fake real old true false shows show claims photo photograph video circulating says image picture new viral breaking news been and with people after क्या हैं है एक में से की को का और पर यह के कि था वीडियो नहीं तस्वीर खबर ఈ ఒక అని లో కి కు మరియు ఉంది వీడియో ఫోటో""".split())
class Plain(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts=[]
    def handle_data(self,d):
        self.parts.append(d)
def plain(s):
    p=Plain()
    p.feed(s)
    return ' '.join(' '.join(p.parts).split())
def terms(s):
    cleaned=''.join(c if unicodedata.category(c)[0] in 'LMN' else ' ' for c in s.casefold())
    return list(dict.fromkeys(w for w in cleaned.split() if w not in IGNORE and len(w)>1))
def find(source,query):
    host=SOURCES[source]
    url='https://'+host+'/wp-json/wp/v2/posts?'+urlencode(dict(search=query,per_page=5,_fields='title,link,date,excerpt'))
    req=Request(url,headers={'User-Agent':'Veriscope/2.0 (student research tool)','Accept':'application/json'})
    with urlopen(req,timeout=9) as r:
        if urlsplit(r.url).hostname not in {host,host.removeprefix('www.')}:
            raise ValueError('Unexpected source')
        rows=json.loads(r.read(1024**2))
    found=[]
    for entry in rows:
        link=urlsplit(entry['link'])
        if link.scheme!='https' or link.hostname not in {host,host.removeprefix('www.')}:
            continue
        title=plain(entry['title']['rendered'])[:300]
        summary=plain(entry['excerpt']['rendered'])[:420]
        found.append(dict(title=title,excerpt=summary,date=entry.get('date','')[:10],
                          url=entry['link'],publisher=source))
    return found
def lookup(claim,hint=''):
    words=terms(hint or claim)
    if not words:
        return dict(queries=[],sources=[],errors=['Enter keywords for this search.'])
    # Short queries work better for posts that use different wording.
    search=' '.join(words[:3])[:110]
    fallback=max(words[:5],key=len)[:60]
    def fetch(name):
        try:
            rows=find(name,search)
            if not rows and fallback!=search:return name,find(name,fallback),fallback,False
            return name,rows,search,False
        except Exception:
            return name,[],search,True
    with ThreadPoolExecutor(2) as executor:
        data=list(executor.map(fetch,SOURCES))
    out=dict(queries=list(dict.fromkeys(d[2] for d in data)),sources=[],errors=[])
    for pub,rows,_,failed in data:
        if failed:out['errors'].append(pub+' unavailable. Retry later.')
        for row in rows:
            matches=set(terms(row['title']+' '+row['excerpt'])).intersection(words)
            if matches:
                row['overlap']=len(matches)
                out['sources'].append(row)
    out['sources']=sorted(out['sources'],key=lambda r:(r['overlap'],r['date']),reverse=True)[:4]
    return out
