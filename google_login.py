"""Google sign-in for Klipe and separate, optional YouTube consent."""
import base64
import hashlib
import hmac
import json
import os
import secrets
from urllib.parse import urlencode

from cryptography.fernet import InvalidToken
from flask import abort, jsonify, redirect, request
from google.auth.transport.requests import Request
from google.oauth2.id_token import verify_oauth2_token

from providers import api, ORIGIN, CALLBACK, YT, require

SESSION = '__Host-klipe-account'
FLOW = '__Host-klipe-flow'
LIFETIME = 30*24*3600
YOUTUBE = ('https://www.googleapis.com/auth/youtube.upload',
           'https://www.googleapis.com/auth/youtube.readonly')


def credentials():
    try:
        config = json.loads(os.getenv('GOOGLE_OAUTH_JSON') or '{}').get('web', {})
        client = config.get('client_id') or os.getenv('GOOGLE_CLIENT_ID', '')
        secret = config.get('client_secret') or os.getenv('GOOGLE_CLIENT_SECRET', '')
        if client.endswith('.apps.googleusercontent.com') and secret:
            return client, secret
    except (ValueError, AttributeError):
        pass
    return '', ''


def pack(vault, purpose, data):
    return vault.encrypt(json.dumps([purpose,data]).encode()).decode()


def unpack(vault, purpose, ttl):
    token = request.cookies.get(purpose)
    if not (token and vault):
        return None
    try:
        kind, data = json.loads(vault.decrypt(token.encode(), ttl=ttl))
        return data if kind == purpose else None
    except (InvalidToken, ValueError, TypeError):
        return None


def current(vault):
    return unpack(vault, SESSION, LIFETIME)


def protected(response):
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['X-Robots-Tag'] = 'noindex'
    return response


def write_cookie(response, name, value, ttl):
    response.set_cookie(name, value, secure=True, httponly=True, samesite='Lax',
                        max_age=ttl, path='/')


def verify_identity(tokens, client, nonce):
    claims = verify_oauth2_token(tokens['id_token'], Request(), client)
    require(hmac.compare_digest(claims.get('nonce',''),nonce))
    require(claims.get('email_verified') is True and claims.get('sub') and claims.get('email'))
    return claims


def install_google(app, vault, workspace, save_channel):
    @app.get('/api/google')
    def info():
        user = current(vault)
        return protected(jsonify(ready=bool(vault and credentials()[0]),
                                 email=user.get('email') if user else None,
                                 method=user.get('method') if user else None,
                                 label=('Klipe '+user['owner'][:6].upper()) if user and user.get('owner') else None))

    @app.post('/api/google/<action>')
    def start(action):
        if request.headers.get('Origin') != ORIGIN or request.headers.get('X-Klipe') != 'studio':
            abort(403)
        if action == 'logout':
            response = jsonify(ok=True)
            for name in (FLOW, SESSION, '__Host-klipe-key'):
                response.delete_cookie(name, secure=True, httponly=True, samesite='Lax')
            return protected(response)
        if action not in ('signin','youtube'):
            abort(404)
        client, secret = credentials()
        personal = action=='youtube' and not client
        if personal:
            data=request.get_json(silent=True) or {}
            client,secret=data.get('client',''),data.get('secret','')
            if not isinstance(client,str) or not client.endswith('.apps.googleusercontent.com') or not isinstance(secret,str):
                return jsonify(error='Client Google Web non valide.'),400
        if not (vault and client and secret):
            return jsonify(error='Activation Google requise par le propriétaire du studio.'), 503
        state = secrets.token_urlsafe(32)
        verifier = secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
        flow = dict(action=action,state=state,verifier=verifier,nonce=secrets.token_urlsafe(32))
        if personal:
            flow['personal'] = [client,secret]
        params = dict(client_id=client,redirect_uri=CALLBACK,response_type='code',
                      state=state,code_challenge=challenge,code_challenge_method='S256')
        if action == 'signin':
            params.update(scope='openid email',nonce=flow['nonce'],prompt='select_account')
        else:
            try:
                flow['owner'] = workspace()
            except Exception:
                return jsonify(error='Impossible de vérifier cet espace. Reconnecte-toi.'),409
            if not flow['owner']:
                return jsonify(error='Rouvre la fenêtre Réseaux avant de relier YouTube.'),409
            params.update(scope=' '.join(YOUTUBE),access_type='offline',prompt='consent select_account')
        response = jsonify(url='https://accounts.google.com/o/oauth2/v2/auth?'+urlencode(params))
        write_cookie(response,FLOW,pack(vault,FLOW,flow),600)
        return protected(response)

    @app.get('/google-return')
    def complete():
        flow = unpack(vault,FLOW,600)
        def finish(result):
            response = redirect('/?google='+result+'#reseaux',303)
            response.delete_cookie(FLOW,secure=True,httponly=True,samesite='Lax')
            return protected(response)
        if not flow or not hmac.compare_digest(flow['state'].encode(),request.args.get('state','').encode()):
            return finish('expired')
        if request.args.get('error') == 'access_denied':
            return finish('cancelled')
        if not request.args.get('code'):
            return finish('failed')
        client, secret = flow.get('personal') or credentials()
        try:
            require(client and secret)
            tokens = api('POST','https://oauth2.googleapis.com/token',data={
                'client_id':client,'client_secret':secret,'redirect_uri':CALLBACK,
                'code':request.args['code'],'code_verifier':flow['verifier'],'grant_type':'authorization_code'})
            if flow['action']=='signin':
                claims = verify_identity(tokens,client,flow['nonce'])
                response = finish('connected')
                user = dict(subject=claims['sub'],email=claims['email'])
                write_cookie(response,SESSION,pack(vault,SESSION,user),LIFETIME)
                return response
            require(flow['owner']==workspace())
            require(tokens.get('refresh_token') and set(YOUTUBE)<=set(tokens.get('scope','').split()))
            channels = api('GET',YT+'/channels',tokens['access_token'],params={'part':'snippet','mine':'true'})['items']
            require(len(channels)==1)
            channel = channels[0]
            save_channel(flow['owner'],dict(platform='youtube',uid=channel['id'],
                         label=channel['snippet']['title'][:100],client=client,refresh=tokens['refresh_token'],
                         secret=secret if flow.get('personal') else None))
            return finish('youtube')
        except Exception:
            # Browser redirects, errors and logs must never contain authorization codes or tokens.
            return finish('failed' if flow['action']=='signin' else 'channel_error')
