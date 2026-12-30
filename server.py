from audience import install, editorial
import time,threading,logging,json,datetime,zipfile,tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from flask import Flask,abort,send_file,request
from engine import render,discover,srt

app=Flask(__name__,static_folder=None)
app.config['MAX_CONTENT_LENGTH']=1024
library={a['id']:a for a in json.loads(Path('catalog.json').read_text())}
install(app,library)
pool=ThreadPoolExecutor(max_workers=1)
mutex=threading.RLock()
pending={}
latest=0
def output(uid):
 baked=Path('clips')/(uid+'.mp4')
 return baked if baked.is_file() else Path('/tmp')/(uid+'.mp4')
def status(uid):
 if output(uid).is_file():return 'ready'
 return pending.get(uid,'available')
def produce(uid):
 try:
  with mutex:pending[uid]='rendering'
  render(library[uid],output(uid))
  with mutex:pending.pop(uid,None)
 except Exception:
  logging.exception('Montage %s',uid)
  with mutex:pending[uid]='failed'
def schedule(uid):
 with mutex:
  if status(uid) in ('available','failed') and list(pending.values()).count('queued')<12:
   pending[uid]='queued'
   pool.submit(produce,uid)
  return status(uid)
def refresh():
 try:
  with mutex:known=set(library)
  for a in discover(known):
   with mutex:
    if len(library)>=24:break
    library.setdefault(a['id'],a)
    if not any(t in ('queued','rendering') for t in pending.values()):schedule(a['id'])
 except Exception:logging.exception('Actualisation du catalogue')
def wake():
 global latest
 with mutex:
  if time.time()-latest<21600:return
  latest=time.time()
  threading.Thread(target=refresh,daemon=True).start()
  ids=[k for k in library if status(k)=="available"]
  if ids:schedule(ids[datetime.date.today().toordinal()%len(ids)])
@app.after_request
def headers(r):
 r.headers['X-Content-Type-Options']='nosniff'
 r.headers.setdefault('Referrer-Policy','strict-origin-when-cross-origin')
 r.headers['X-Frame-Options']='DENY'
 if request.path.startswith('/api/'):r.headers['Cache-Control']='no-store'
 return r
from easy import install_easy
install_easy(app,library)

@app.get('/studio')
def index():return send_file('index.html',max_age=0)
@app.get('/healthz')
def health():return {'ok':True,'sources':len(library),'ready':sum(status(k)=='ready' for k in list(library))}
@app.get('/api/library')
def catalog():
 wake()
 with mutex:
  return {'items':[{**{k:v for k,v in a.items() if k not in ('video','audio','cues')},**editorial.get(uid,{}),'text':' '.join(c[2] for c in a['cues']),'status':status(uid),'cover':cover(uid).exists(),'credits':credits(a)} for uid,a in library.items()]}
@app.route('/api/clip/<uid>',methods=['GET','POST'])
def clip(uid):
 if uid not in library:abort(404)
 if request.method=='POST':
  if request.headers.get('X-Klipe')!='studio':abort(403)
  return {'status':schedule(uid)}
 return {'status':status(uid)}
@app.get('/media/<uid>')
@app.get('/media/<uid>.mp4')
def media(uid):
 if uid not in library or status(uid)!='ready':abort(404)
 return send_file(output(uid).resolve(),mimetype='video/mp4',conditional=True,as_attachment='download' in request.args,download_name='Klipe-'+uid[:8]+('-2' if uid.endswith('-2') else '')+'.mp4')

def credits(a):
 return ('Extrait de « '+a['name']+' » — '+a['author']+
         ' · '+str(int(a['start']//60))+':'+str(int(a['start']%60)).zfill(2)+
         '\n'+a['source']+'\nAdaptation verticale, montage et sous-titres · CC BY https://creativecommons.org/licenses/by/4.0/')

def cover(uid):return Path('covers')/(uid+'.jpg')

@app.get('/cover/<uid>')
def poster(uid):
 if uid not in library or not cover(uid).exists():abort(404)
 return send_file(cover(uid).resolve(),max_age=3600)

@app.get('/pack')
def bundle():
 ids=list(dict.fromkeys(request.args.getlist('id')))
 if not 1<=len(ids)<=10 or any(uid not in library for uid in ids):abort(400)
 if any(status(uid)!='ready' for uid in ids):abort(409)
 # Stream from a temporary file so large bundles don't occupy the server's RAM.
 data=tempfile.TemporaryFile()
 try:
  with zipfile.ZipFile(data,'w',allowZip64=True) as z:
   manifest=[]
   for n,uid in enumerate(ids,1):
    a=library[uid]
    base=f'{n:02d}-{uid[:6]}/'
    z.write(output(uid),base+'clip.mp4')
    if cover(uid).is_file():z.write(cover(uid),base+'couverture.jpg')
    z.writestr(base+'sous-titres.srt',srt(a))
    z.writestr(base+'legende.txt',a.get('post',a['title'])+'\n\n'+credits(a))
    manifest.append(f"{n:02d} · {a['title']}\n{a['length']:.0f} s · {a['topic']}\n"+credits(a))
   z.writestr('Sources.txt','Conserver les crédits lors de la publication. Vérifier la transcription et les droits des tiers. Le MP4 inclut les sous-titres. Le SRT est fourni séparément pour réutilisation.\n\n'+'\n\n'.join(manifest))
  length=data.tell()
  data.seek(0)
  response=send_file(data,mimetype='application/zip',as_attachment=True,download_name='Klipe-'+str(len(ids))+'-clips.zip',conditional=False)
  response.content_length=length
  response.call_on_close(data.close)
  return response
 except Exception:
  data.close()
  raise

from direct import install_direct
install_direct(app,library,editorial,output)
from daily import start_daily
start_daily(library,schedule,mutex)
from daily_clips import install_daily_clips
install_daily_clips(app)
