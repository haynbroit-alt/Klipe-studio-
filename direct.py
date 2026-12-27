"""Private per-device workspaces, encrypted account credentials and delivery."""
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from collections import defaultdict,deque

import requests
from cryptography.fernet import Fernet
from flask import abort,request,jsonify
from providers import ORIGIN,connect,deliver,Refused,require

AUTH = os.getenv('KLIPE_QUEUE_AUTH','')
ROOT = os.getenv('KLIPE_QUEUE_URL','')
VAULT = Fernet(os.environ['KLIPE_VAULT']) if os.getenv('KLIPE_VAULT') else None
limits = defaultdict(deque)
mutex = threading.Lock()
COOKIE = '__Host-klipedirect'


def digest(*values):
    return hashlib.sha256(json.dumps(values).encode()).hexdigest()


def seal(owner, category, data):
    return VAULT.encrypt(json.dumps([owner,category,data]).encode()).decode()


def unseal(owner,category,token):
    who,kind,data=json.loads(VAULT.decrypt(token.encode()))
    if (owner,category)!=(who,kind):
        raise ValueError('scope')
    return data


def queue(op,**params):
    r=requests.post(ROOT,headers={'Authorization':'Bearer '+AUTH},json=dict(op=op,**params),
                    timeout=(5,15),allow_redirects=False)
    require(r.status_code!=409,'Déjà en cours, terminé ou limite de comptes atteinte. Actualise le planning.')
    if r.status_code!=200:
        raise IOError('queue')
    return r.json()


def throttle(owner):
    with mutex:
        now=time.monotonic()
        if len(limits)>2048:
            for key in list(limits):
                if not limits[key] or limits[key][-1]<now-600:
                    del limits[key]
        for key,cap in ((owner,40),('global',250)):
            times=limits[key]
            while times and times[0]<now-600:
                times.popleft()
            require(len(times)<cap,'Trop de demandes. Réessaie dans quelques minutes.')
            times.append(now)


def dispatch(job_id,library,output):
    job=queue('claim',id=job_id).get('job')
    if not job:
        return
    try:
        account=unseal(job['owner'],'account/'+job['account'],job['vault'])
        post=unseal(job['owner'],'post/'+job_id,job['payload'])
        require(post['account']==job['account'])
        clip=library[post['clip']]
        state,note,link=deliver(account,post,clip,output(clip['id']))
    except Refused as exc:
        state,note,link='failed',str(exc),''
    except Exception:
        # Never log provider exceptions: URLs can contain webhook or bot tokens.
        state,note,link='unknown','Vérifie ton compte avant tout nouvel envoi.',''
    queue('finish',id=job_id,status=state,note=note[:220],link=link)


def enqueue(owner,data,library,permanent):
    uid=data.get('clip')
    require(uid in permanent and data.get('consent') is True,'Choisis un clip permanent et confirme les droits.')
    clip=library[uid]
    nonce=data.get('key')
    require(isinstance(nonce,str) and re.fullmatch('[a-f0-9-]{36}',nonce))
    now=int(time.time()*1000)
    due=data.get('due')
    require(due is None or type(due) is int and now+30000<=due<=now+30*86400000,
            'Programme entre une minute et 30 jours à l’avance.')
    choices=data.get('accounts')
    require(isinstance(choices,list) and 1<=len(choices)<=12 and len(set(choices))==len(choices))
    existing=queue('list',owner=owner)
    accounts={a['id']:a['platform'] for a in existing['accounts']}
    require(sum(j['status']=='scheduled' for j in existing['jobs'])+len(choices)<=100,'100 envois en attente au maximum.')
    rows=[]
    for aid in choices:
        require(aid in accounts,'Compte déconnecté. Actualise tes réseaux.')
        platform=accounts[aid]
        text=data.get('caption','').strip()
        require(all(s in text for s in (clip['source'],clip['author'],'https://creativecommons.org/licenses/by/4.0/')),
                'Conserve l’auteur, la source et la licence dans la légende.')
        maximum={'pinterest':500,'bluesky':300,'mastodon':500,'threads':500,'telegram':1024,'discord':2000}.get(platform,2200)
        require(len(text)<=maximum,f'Limite de {maximum} caractères pour {platform}.')
        if platform=='youtube':
            require(data.get('visibility') in ('public','private','unlisted') and type(data.get('kids')) is bool)
        jid=digest(owner,nonce,aid)
        post=dict(id=jid,account=aid,clip=uid,slug=permanent[uid]['slug'],title=permanent[uid]['headline'],caption=text,
                  visibility=data.get('visibility'),kids=data.get('kids'))
        rows.append(dict(id=jid,account=aid,clip=uid,due=due or now,payload=seal(owner,'post/'+jid,post)))
    queue('enqueue',owner=owner,rows=rows)
    return {'ids':[r['id'] for r in rows]}


def install_direct(app,library,permanent,output):
    @app.get('/google-return')
    def callback():
        return ("""<!doctype html><html lang="fr"><meta charset="utf-8">
        <title>Retour Klipe</title><p>Retourne dans l’onglet Klipe pour continuer.</p>
        <script>
        const args=new URLSearchParams(location.search)
        history.replaceState(null,'','/google-return')
        if(window.opener){
          opener.postMessage({code:args.get('code'),state:args.get('state')},location.origin)
          window.close()
        }
        </script></html>""",200,{'Cache-Control':'no-store','Referrer-Policy':'no-referrer'})

    @app.post('/api/dispatch')
    def internal():
        if not AUTH or not hmac.compare_digest(request.headers.get('Authorization',''),'Bearer '+AUTH):
            abort(403)
        try:
            dispatch(request.get_json()['id'],library,output)
            return {'ok':True}
        except Exception:
            return {'ok':False},503

    @app.post('/api/direct')
    def direct():
        request.max_content_length=32768
        if request.headers.get('Origin')!=ORIGIN or request.headers.get('X-Klipe')!='studio' or not request.is_json:
            abort(403)
        if not (ROOT and AUTH and VAULT):
            return {'error':'Publication directe non configurée sur cette installation.'},503
        data=request.get_json()
        if not isinstance(data,dict):
            abort(400)
        key=request.cookies.get(COOKIE,'')
        if not re.fullmatch('[a-zA-Z0-9_-]{43}',key):
            key=secrets.token_urlsafe(32)
        owner=digest(key)
        op=data.get('op')
        try:
            if op=='list':
                result=queue('list',owner=owner)
                for a in result['accounts']:
                    a['label']=unseal(owner,'label/'+a['id'],a['label'])
            else:
                throttle(owner)
                if op=='connect':
                    a=connect(*(str(data.get(k,'')).strip() for k in ('platform','secret','target','client','code')))
                    aid=digest(owner,a['platform'],a['uid'])
                    queue('connect',owner=owner,id=aid,platform=a['platform'],
                          label=seal(owner,'label/'+aid,a['label']),vault=seal(owner,'account/'+aid,a))
                    result={'id':aid}
                elif op=='enqueue':
                    result=enqueue(owner,data,library,permanent)
                elif op in ('cancel','unlink'):
                    require(re.fullmatch('[0-9a-f]{64}',data['id']))
                    result=queue(op,owner=owner,id=data['id'])
                else:
                    abort(400)
            response=jsonify(result)
            response.set_cookie(COOKIE,key,secure=True,httponly=True,samesite='Strict',max_age=31536000,path='/')
            return response
        except Refused as exc:
            return {'error':str(exc)},400
        except Exception:
            return {'error':'Connexion non confirmée. Actualise le planning avant de réessayer.'},503
