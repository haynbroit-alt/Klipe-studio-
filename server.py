import os,time,threading,logging,json,datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from flask import Flask,abort,send_file,request
from engine import render,discover

app=Flask(__name__,static_folder=None)
app.config['MAX_CONTENT_LENGTH']=1024
library={a['id']:a for a in json.loads(Path('catalog.json').read_text())}
pool=ThreadPoolExecutor(max_workers=1)
mutex=threading.RLock()
pending={}
latest=0
def output(uid):
 return Path(uid[:4]+'.mp4') if uid in tuple(library)[:2] else Path('/tmp')/(uid+'.mp4')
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
 except Exception:logging.exception('Actualisation du catalogue')
def wake():
 global latest
 with mutex:
  if time.time()-latest<21600:return
  latest=time.time()
  threading.Thread(target=refresh,daemon=True).start()
  ids=list(library)[2:]
  if ids:schedule(ids[datetime.date.today().toordinal()%len(ids)])
@app.after_request
def headers(r):
 r.headers['X-Content-Type-Options']='nosniff'
 r.headers['Referrer-Policy']='strict-origin-when-cross-origin'
 r.headers['X-Frame-Options']='DENY'
 if request.path.startswith('/api/'):r.headers['Cache-Control']='no-store'
 return r
@app.get('/')
def index():return send_file('index.html',max_age=0)
@app.get('/healthz')
def health():return {'ok':True,'sources':len(library),'ready':sum(status(k)=='ready' for k in list(library))}
@app.get('/api/library')
def catalog():
 wake()
 with mutex:
  return {'items':[{**{k:v for k,v in a.items() if k not in ('video','audio','cues')},'text':' '.join(c[2] for c in a['cues']),'status':status(uid)} for uid,a in library.items()]}
@app.route('/api/clip/<uid>',methods=['GET','POST'])
def clip(uid):
 if uid not in library:abort(404)
 if request.method=='POST':
  if request.headers.get('X-Klipe')!='studio':abort(403)
  return {'status':schedule(uid)}
 return {'status':status(uid)}
@app.get('/media/<uid>')
def media(uid):
 if uid not in library or status(uid)!='ready':abort(404)
 return send_file(output(uid).resolve(),mimetype='video/mp4',conditional=True,as_attachment='download' in request.args,download_name='Klipe-'+uid[:8]+'.mp4')
