"""French CC BY talk catalogue and vertical clip renderer."""
import json,re,html,subprocess as sp, textwrap, tempfile, shutil
import urllib.request as web
from urllib.parse import urlparse
from pathlib import Path
from motion import compose

HOST='peertube.designersethiques.org'
ALLOWED={HOST,'pt-storage.designersethiques.org','skeptikon.fr'}
CURATED={
 '31cf':('Design','Qui a inventé le bouton « J’aime » ?',20.72,83.8),
 '5bae':('Intelligence artificielle','Les IA de poche vont-elles effacer les boutons ?',65.02,133.50),
 '3fe8':('Jeux vidéo','Pourquoi la 3D des années 90 revient-elle ?'),
 '0b15':('Technologie','Un écran sur une souris, pour quoi faire ?'),
 '1536':('Services publics','Les impôts changent d’interface'),
 '0692':('Psychologie','Comment les écrans captent ton attention'),
 '3cad':('Société','Où va le numérique ?'),
 'c670':('Logiciels libres','Un numérique plus démocratique ?'),
 'a437':('Algorithmes','Peut-on échapper aux recommandations ?')}
def safe(url):
 p=urlparse(url)
 return p.scheme=='https' and p.hostname in ALLOWED and p.port in (None,443) and not p.username
class Direct(web.HTTPRedirectHandler):
 def redirect_request(self,*args):return None
def get(url,limit=3500000,file=None):
 if not safe(url):raise ValueError('host')
 with web.build_opener(Direct()).open(url,timeout=32) as reply:
  if file is None:return reply.read(limit).decode('utf-8-sig')
  with open(file,'wb') as out:
   while chunk:=reply.read(131072):
    limit-=len(chunk)
    if limit<0:raise ValueError('oversize')
    out.write(chunk)
def seconds(t):
 n=0
 for part in t.split(':'):n=n*60+float(part)
 return n
def parse(raw):
 rows=[]
 for block in re.split(r'\n\s*\n',raw.replace('\r','')):
  m=re.search(r'([\d:.]+) --> ([\d:.]+).*?\n(.+)',block,re.S)
  if not m:continue
  t=' '.join(html.unescape(re.sub('<[^>]+>','',m[3])).split())
  if t:rows.append((seconds(m[1]),seconds(m[2]),t))
 return rows
def choose(rows,exclude=()):
 # Prefer complete sentences, short questions and a natural pause at the cut.
 candidates=[]
 for i,(start,_,t) in enumerate(rows):
  if start<12 or i and rows[i-1][2][-1] not in '?!.' or not t[0].isupper():continue
  for j in range(i,min(i+80,len(rows))):
   end=rows[j][1];duration=end-start
   if duration>86:break
   if any(start<e and end>s for s,e in exclude):continue
   if duration<62 or rows[j][2][-1] not in '?!.' or j==len(rows)-1:continue
   text=' '.join(a[2] for a in rows[i:j+1])
   if len(text)<440 or re.search('musique|générique|applaudissements|abonnez|https?://',text,re.I):continue
   score=4*('?' in text[:190])+3*bool(re.match('Pourquoi|Comment|Imagine|Quand|Si |Est-ce|Par exemple',t))+min(1,rows[j+1][0]-end)-abs(duration-66)/12
   candidates.append((score,start,end))
 if not candidates:raise ValueError('no excerpt')
 return max(candidates)[1:]
def prepare(a,raw,exclude=(),suffix=1):
 if not (a['licence']['id']==1 and a['downloadEnabled'] and not a['nsfw'] and a['language']['id']=='fr' and safe(a['url'])):raise ValueError('license')
 uid=a['uuid']; info=CURATED.get(uid[:4],('Podcast',re.split(' – | - | \\| ',a['name'])[0][:65]))
 files=[f for p in a['streamingPlaylists'] for f in p['files'] if safe(f['fileUrl'])]
 video=min((f for f in files if f['resolution']['id']>=360 and f['size']<290000000),key=lambda f:abs(f['resolution']['id']-480))
 audio=next(f for f in files if f['resolution']['id']==0 and f['size']<95000000)
 rows=parse(raw)
 start,end=info[2:] if len(info)>2 and not exclude else choose(rows,exclude)
 if not 60<=end-start<=90 or end>a['duration']:raise ValueError('duration')
 cues=[[round(max(0,s-start),3),round(min(end,e)-start,3),t] for s,e,t in rows if s<end and e>start]
 if not cues:raise ValueError('empty')
 return dict(id=uid if suffix<=1 else uid+'-'+str(suffix),title=info[1],topic=info[0],name=a['name'],author='Préférences Systèmes' if a['channel']['displayName']=='preferences_systemes' else a['channel']['displayName'],source=a['url'],duration=a['duration'],start=start,length=round(end-start,2),image=a['thumbnails'][-1]['fileUrl'],video=video['fileUrl'],audio=audio['fileUrl'],cues=cues)
def discover(known):
 url='https://'+HOST+'/api/v1/videos?licenceOneOf=1&languageOneOf=fr&nsfw=false&isLocal=true&count=30'
 for entry in json.loads(get(url))['data']:
  uid=entry['uuid']
  if uid in known or not 150<entry['duration']<3600 or entry['channel']['name']!='preferences_systemes' or not re.fullmatch('[a-f0-9-]{36}',uid):continue
  try:
   base='https://'+HOST+'/api/v1/videos/'+uid
   a=json.loads(get(base));cap=next(c for c in json.loads(get(base+'/captions'))['data'] if c['language']['id']=='fr')
   yield prepare(a,get(cap['fileUrl']))
  except Exception:continue

def lines(a):
 for start,end,t in a['cues']:
  bits=textwrap.wrap(t,width=37,break_long_words=False)
  weight=sum(len(b) for b in bits)
  now=start
  for bit in bits:
   until=now+(end-start)*len(bit)/weight
   yield now,until,bit
   now=until

def srt(a):
 def ts(t):
  ms=round(t*1000)
  return '00:%02d:%02d,%03d'%(ms//60000,ms//1000%60,ms%1000)
 return ''.join(f'{i+1}\n{ts(s)} --> {ts(e)}\n{t}\n\n' for i,(s,e,t) in enumerate(lines(a)))

def render(a,target,local=None):
 with tempfile.TemporaryDirectory() as td:
  folder=Path(td)
  inputs={}
  for key in ['video','audio']:
   f=folder/(key+'.mp4')
   if local:f=local[key]
   else:get(a[key],300000000 if key=='video' else 96000000,f)
   inputs[key]=f
  out=folder/'out.mp4'
  compose(a,inputs,out)
  probe=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=duration,codec_type,width,height','-of','json',str(out)]))
  tracks={s['codec_type']:s for s in probe['streams']}
  if any(float(tracks[k]['duration'])<60 for k in ('video','audio')) or tracks['video']['height']!=1280:raise ValueError('clip too short')
  shutil.move(out,target)
