"""Passwordless Klipe accounts. WebAuthn never sends biometrics to Klipe."""
import base64
import hashlib
import hmac
import json
import re
import secrets
from urllib.parse import urlsplit

from flask import abort, jsonify, request
from webauthn import (generate_registration_options, generate_authentication_options,
                      verify_registration_response, verify_authentication_response,
                      options_to_json)
from webauthn.helpers.structs import (AuthenticatorSelectionCriteria,
                                      ResidentKeyRequirement, UserVerificationRequirement)
from webauthn.helpers.exceptions import WebAuthnException

from google_login import SESSION, LIFETIME, current, pack, protected, unpack, write_cookie
from providers import ORIGIN, Refused, require

CHALLENGE = '__Host-klipe-key'
RP = urlsplit(ORIGIN).hostname
UV = UserVerificationRequirement.REQUIRED


def encode(data):
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode()


def decode(value):
    return base64.urlsafe_b64decode(value + '=' * (-len(value) % 4))


def index(kind, value):
    return hashlib.sha256((kind + '/' + value).encode()).hexdigest()


def options(mode, owner):
    challenge = secrets.token_bytes(32)
    handle = secrets.token_bytes(32)
    if mode == 'create':
        label = 'Klipe ' + owner[:6].upper()
        obj = generate_registration_options(
            rp_id=RP, rp_name='Klipe Studio', user_id=handle, user_name=label,
            user_display_name=label, challenge=challenge, timeout=120000,
            authenticator_selection=AuthenticatorSelectionCriteria(
                resident_key=ResidentKeyRequirement.REQUIRED, require_resident_key=True,
                user_verification=UV))
    else:
        obj = generate_authentication_options(rp_id=RP, challenge=challenge, timeout=120000,
                                              user_verification=UV)
    flow = dict(challenge=encode(challenge), handle=encode(handle), mode=mode, owner=owner)
    return json.loads(options_to_json(obj)),flow


def install_access(app, store):
    def begin_session(owner, method, code=None, created=False):
        response = jsonify(ok=True, code=code)
        data = dict(owner=owner, method=method)
        write_cookie(response, SESSION, pack(store.VAULT, SESSION, data), LIFETIME)
        response.delete_cookie(CHALLENGE, secure=True, httponly=True)
        if created:
            # The former guest workspace is now protected by this account.
            response.delete_cookie(store.COOKIE, secure=True, httponly=True)
        return protected(response)

    def enroll(owner, kind, value, record, counter=0, rotate=False):
        uid = index(kind,value)
        vault = store.seal(owner,'access/'+uid,record)
        saved = store.queue('access-code' if rotate else 'access-add',owner=owner,kind=kind,
                            vault=vault,id=uid,counter=counter)
        require(saved['added'], 'Cet espace a déjà une clé. Choisis « Me connecter ».') 

    def lookup(kind,value):
        uid = index(kind,value)
        entry = store.queue('access-read',id=uid,kind=kind)['entry']
        require(entry,'Accès non reconnu. Vérifie ton code ou choisis une autre clé.')
        owner = entry['owner']
        record = store.unseal(owner,'access/'+uid,entry['vault'])
        require(record['kind']==kind)
        return uid,owner,record,entry['counter']

    def complete(data):
        flow = unpack(store.VAULT, CHALLENGE, 300)
        require(flow and flow['mode']==data.get('mode'), 'Demande expirée. Relance la connexion.')
        cred = data['credential']
        expected = dict(expected_rp_id=RP, expected_origin=ORIGIN,
                        expected_challenge=decode(flow['challenge']),require_user_verification=True)
        if flow['mode']=='create':
            result = verify_registration_response(credential=cred,**expected)
            owner = flow['owner']
            enroll(owner,'passkey',encode(result.credential_id),
                   dict(kind='passkey',key=encode(result.credential_public_key),handle=flow['handle']),
                   result.sign_count)
            return begin_session(owner,'passkey',created=True)
        uid,owner,record,counter = lookup('passkey',cred['id'])
        require(cred['response'].get('userHandle')==record['handle'])
        result = verify_authentication_response(credential=cred,
                  credential_public_key=decode(record['key']),credential_current_sign_count=counter,
                  **expected)
        require(hmac.compare_digest(encode(result.credential_id),cred['id']))
        used = store.queue('access-use',id=uid,proof=index('proof',flow['challenge']),
                           counter=result.new_sign_count)
        require(used['valid'],'Demande déjà utilisée. Relance la connexion.')
        return begin_session(owner,'passkey')

    @app.post('/api/access/<action>')
    def access(action):
        request.max_content_length=32768
        if request.headers.get('Origin')!=ORIGIN or request.headers.get('X-Klipe')!='studio' or not request.is_json:
            abort(403)
        if not (store.ROOT and store.AUTH and store.VAULT):
            return jsonify(error='Service de connexion indisponible.'),503
        data=request.get_json()
        if not isinstance(data,dict):
            abort(400)
        try:
            signed=current(store.VAULT)
            guest=request.cookies.get(store.COOKIE,'')
            owner=store.digest(guest) if re.fullmatch('[a-zA-Z0-9_-]{43}',guest) else secrets.token_hex(32)
            store.throttle(store.digest('auth',request.remote_addr,guest))
            if action=='issue':
                require(not signed or signed.get('owner'), 'Déconnecte ton compte Google au préalable.')
                code=base64.b32encode(secrets.token_bytes(15)).decode()
                owner=signed['owner'] if signed else owner
                enroll(owner,'code',code,dict(kind='code'),rotate=bool(signed))
                display='-'.join(code[i:i+4] for i in range(0,len(code),4))
                return begin_session(owner,signed['method'] if signed else 'code',display,not signed)
            require(not signed,'Tu es déjà connecté. Actualise la page.')
            if action=='code':
                code=re.sub(r'[\s-]','',data['code']).upper()
                require(re.fullmatch('[A-Z2-7]{24}',code),'Vérifie les 24 caractères de ton code.')
                _,owner,_,_=lookup('code',code)
                return begin_session(owner,'code')
            if action=='begin':
                require(data.get('mode') in ('create','login'))
                public,flow=options(data['mode'],owner)
                response=jsonify(public)
                write_cookie(response,CHALLENGE,pack(store.VAULT,CHALLENGE,flow),300)
                return protected(response)
            if action=='finish':
                return complete(data)
            return jsonify(error='Action inconnue.'),404
        except Refused as exc:
            return jsonify(error=str(exc)),400
        except (ValueError,TypeError,KeyError,AttributeError,WebAuthnException):
            return jsonify(error='Clé non validée. Utilise la clé de cet espace ou réessaie.'),400
        except Exception:
            return jsonify(error='Service temporairement indisponible. Réessaie dans un instant.'),503
