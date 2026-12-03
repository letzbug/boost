import json, os, urllib.request, urllib.parse, datetime, re
from zoneinfo import ZoneInfo
cfg = open('config.js', encoding='utf-8').read()
def config(name): return re.search(r'\b'+name+r':\s*"([^"]+)"', cfg).group(1)
base = config('SUPABASE_URL') + '/rest/v1/'
key = os.environ['SUPABASE_SERVICE_ROLE_KEY']
if not key: raise RuntimeError('Missing BOOST_SUPABASE_SERVICE_ROLE_KEY')
def request(url, data=None, headers=None):
    req=urllib.request.Request(url, data=None if data is None else json.dumps(data).encode(), headers=headers or {})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw=r.read(); return json.loads(raw) if raw else None
headers={'apikey':key,'Content-Type':'application/json','Prefer':'resolution=ignore-duplicates,return=minimal'}
if not key.startswith('sb_secret_'):
    headers['Authorization']='Bearer '+key
def pick(c, keys, fallback=None):
    return next((c[k] for k in keys if k in c and c[k] is not None and c[k]!=''),fallback)
def ident(c):
    return str(pick(c,['coursCode','code','coursId','id']) or (str(pick(c,['intitule','title','titre','nom'],'Cours UniPop'))+'|'+str(pick(c,['dateDebut'],''))))
def count(c):
    v=pick(c,['nbInscrits','inscriptions','participants','registered','nbParticipants'])
    try:
        n=float(v); return int(n) if n>=0 and n.is_integer() and not isinstance(v,bool) else None
    except (ValueError,TypeError,OverflowError): return None
now=datetime.datetime.now(ZoneInfo('Europe/Luxembourg')); today=now.date()
feed=request(config('DATA_URL')+'?_boost_stats='+str(int(now.timestamp())))
if isinstance(feed,dict): feed=next((feed[k] for k in ['trainings','courses','data'] if isinstance(feed.get(k),list)),None)
if not isinstance(feed,list) or not feed: raise RuntimeError('Invalid or empty course feed')
index={}
for c in feed:
    i=ident(c); index[i]=count(c) if i not in index else None
# Capture through the Thursday following publication (local calendar).
since=(now-datetime.timedelta(days=8)).isoformat()
campaigns=request(base+'boost_stat_campaigns?'+urllib.parse.urlencode({'select':'published_at,courses','published_at':'gte.'+since}),headers=headers)
rows=[]
for campaign in campaigns:
    p=datetime.datetime.fromisoformat(campaign['published_at']).astimezone(now.tzinfo).date()
    end=p+datetime.timedelta(days=(3-p.weekday())%7 or 7)
    if p<=today<=end:
        rows.append({'published_at':campaign['published_at'],'observed_on':str(today),'counts':{str(c['id']):index.get(str(c['id'])) for c in campaign['courses']}})
if rows: request(base+'boost_stat_observations',rows,headers)
print(f'Captured {len(rows)} campaigns; existing daily snapshots preserved.')
