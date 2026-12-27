"""Direct video delivery. No arbitrary hosts, redirects or remote errors in logs."""
import re
import time
from urllib.parse import urlsplit
import requests

GRAPH = 'https://graph.facebook.com/v24.0'
IG = 'https://graph.instagram.com/v24.0'
THREADS = 'https://graph.threads.net/v1.0'
TIKTOK = 'https://open.tiktokapis.com/v2'
YT = 'https://www.googleapis.com/youtube/v3'
MASTO = 'https://mastodon.social/api'
BSKY = 'https://bsky.social/xrpc/'
ORIGIN = 'https://klipe-studio.onrender.com'
CALLBACK = ORIGIN + '/google-return'
PLATFORMS = {'telegram','discord','mastodon','youtube','instagram','facebook','threads','tiktok','bluesky','linkedin','pinterest','reddit'}


class Refused(Exception):
    pass


def require(condition, message='Accès refusé. Vérifie le compte et ses autorisations.'):
    if not condition:
        raise Refused(message)


def api(method, url, token=None, raw=False, **kwargs):
    headers = kwargs.pop('headers', {})
    if token:
        headers['Authorization'] = 'Bearer ' + token
    response = requests.request(method, url, headers=headers, timeout=(6, 32),
                                allow_redirects=False, **kwargs)
    if response.status_code >= 500:
        raise IOError('remote')
    require(200 <= response.status_code < 300, {
        401: 'Accès expiré ou non valide. Reconnecte ce compte.',
        403: 'Le réseau refuse cette action. Vérifie les permissions de publication.',
        413: 'Vidéo trop volumineuse pour ce compte.',
        429: 'Quota du réseau atteint. Réessaie plus tard.',
    }.get(response.status_code, 'Le réseau a refusé la demande. Vérifie les accès, la vidéo et la légende.'))
    if raw:
        return response
    return response.json()


def trusted(url, *domains):
    u = urlsplit(url)
    require(u.scheme == 'https' and u.hostname and not u.username and
            any(u.hostname == d or u.hostname.endswith('.'+d) for d in domains))
    return url


def google(account, code=None):
    data = dict(client_id=account['client'], client_secret=account['secret'])
    if code:
        data.update(grant_type='authorization_code',code=code,redirect_uri=CALLBACK)
    else:
        data.update(grant_type='refresh_token',refresh_token=account['refresh'])
    result = api('POST','https://oauth2.googleapis.com/token',data=data)
    if code:
        require(result.get('refresh_token'), 'Autorise l’accès hors connexion dans Google.')
        account['refresh'] = result['refresh_token']
    return result['access_token']


def telegram(token):
    require(re.fullmatch(r'[0-9]{5,16}:[a-zA-Z0-9_-]{20,100}',token),'Jeton BotFather invalide.')
    return 'https://api.telegram.org/bot'+token+'/'


def bluesky(handle, password):
    return api('POST', BSKY+'com.atproto.server.createSession',
               json={'identifier':handle,'password':password})


def connect(platform, secret, target, client='', code=''):
    require(platform in PLATFORMS and secret and secret.isascii() and all(32 < ord(c) < 127 for c in secret))
    account = dict(platform=platform,secret=secret)
    if platform == 'telegram':
        base = telegram(secret)
        require(re.fullmatch(r'@[a-zA-Z0-9_]{4,32}|-100[0-9]{5,17}',target),'Indique la chaîne Telegram.')
        me = api('GET',base+'getMe')['result']
        channel = api('POST',base+'getChat',json={'chat_id':target})['result']
        require(channel['type']=='channel','Sélectionne une chaîne de diffusion.')
        rights = api('POST',base+'getChatMember',json={'chat_id':channel['id'],'user_id':me['id']})['result']
        require(rights.get('can_post_messages'),'Autorise ton bot à publier sur cette chaîne.')
        uid, label = str(channel['id']), channel['title']
    elif platform == 'discord':
        require(re.fullmatch(r'https://discord\.com/api/webhooks/[0-9]{12,24}/[\w.-]{30,180}',secret),
                'Colle le lien du webhook Discord de ton salon.')
        result = api('GET',secret)
        uid, label = result['id'],result['name']
    elif platform == 'youtube':
        require(client.endswith('.apps.googleusercontent.com') and code)
        account['client']=client
        token = google(account,code)
        channels = api('GET',YT+'/channels',token,params={'part':'snippet','mine':'true'})['items']
        require(len(channels)==1,'Sélectionne une seule chaîne YouTube dans Google.')
        uid, label = channels[0]['id'],channels[0]['snippet']['title']
    elif platform in ('instagram','threads','facebook'):
        root = dict(instagram=IG,threads=THREADS,facebook=GRAPH)[platform]
        field = 'name' if platform=='facebook' else 'username'
        fields = 'id,name,category' if platform=='facebook' else ('user_id,username' if platform=='instagram' else 'id,username')
        result = api('GET',root+'/me',secret,params={'fields':fields})
        uid,label = result.get('user_id') or result['id'], result[field]
    elif platform=='mastodon':
        result = api('GET',MASTO+'/v1/accounts/verify_credentials',secret)
        uid,label = result['id'],result['acct']
    elif platform=='linkedin':
        user = api('GET','https://api.linkedin.com/v2/userinfo',secret)
        uid,label = user['sub'],user['name']
    elif platform=='pinterest':
        require(re.fullmatch(r'[0-9]{5,32}',target),'Indique l’identifiant numérique du tableau Pinterest.')
        board = api('GET','https://api.pinterest.com/v5/boards/'+target,secret)
        uid,label = board['id'],board['name']
    elif platform=='reddit':
        require(re.fullmatch('[a-zA-Z0-9_]{2,21}',target),'Indique une communauté sans r/.')
        user = api('GET','https://oauth.reddit.com/api/v1/me',secret,headers=REDDIT_HEADERS)
        account['subreddit']=target
        uid,label = user['id']+'/'+target,user['name']+' → r/'+target
    elif platform=='tiktok':
        result = api('GET',TIKTOK+'/user/info/',secret,params={'fields':'open_id,display_name'})
        require(result.get('data',{}).get('user'),'Autorise user.info.basic et video.upload dans TikTok.')
        user = result['data']['user']
        uid,label = user['open_id'],user['display_name']
    else:
        require(re.fullmatch(r'[a-zA-Z]{4}(-[a-zA-Z]{4}){3}',secret),
                'Utilise un mot de passe d’application Bluesky, jamais ton mot de passe principal.')
        result = bluesky(target.lstrip('@'),secret)
        uid,label = result['did'],result['handle']
    account.update(uid=str(uid),label=str(label)[:100])
    return account


def container_post(a, url, caption):
    threads = a['platform']=='threads'
    token = a['secret']
    base = (THREADS if threads else IG)+'/'+a['uid']
    data = {'media_type':'VIDEO' if threads else 'REELS','video_url':url,
            'text' if threads else 'caption':caption}
    item = api('POST',base+('/threads' if threads else '/media'),token,data=data)['id']
    field = 'status' if threads else 'status_code'
    for _ in range(12):
        time.sleep(3)
        state = api('GET',(THREADS if threads else IG)+'/'+item,token,params={'fields':field})[field]
        require(state not in ('ERROR','EXPIRED'),'Le réseau a refusé le traitement vidéo.')
        if state=='FINISHED':
            post = api('POST',base+('/threads_publish' if threads else '/media_publish'),
                       token,data={'creation_id':item})
            return 'published','Publication confirmée · '+post['id'],''
    return 'failed','Traitement trop long. Publication finale non demandée.',''


def deliver(a, post, clip, path):
    platform,uid,token = a['platform'],a['uid'],a['secret']
    caption, title = post['caption'], post['title']
    url = ORIGIN+'/media/'+clip['id']+'.mp4'
    if platform in ('instagram','threads'):
        return container_post(a,url,caption)
    if platform=='telegram':
        result = api('POST',telegram(token)+'sendVideo',data={'chat_id':uid,'caption':caption,
                     'supports_streaming':'true'},files={'video':('clip.mp4',path.read_bytes(),'video/mp4')})['result']
        name = result['chat'].get('username')
        return 'published','Vidéo envoyée',('https://t.me/'+name+'/'+str(result['message_id'])) if name else ''
    if platform=='discord':
        import json
        body = json.dumps({'content':caption,'allowed_mentions':{'parse':[]}})
        result = api('POST',token+'?wait=true',data={'payload_json':body},
                     files={'files[0]':('clip.mp4',path.read_bytes(),'video/mp4')})
        return 'published','Message envoyé · '+result['id'],''
    if platform=='youtube':
        access = google(a)
        body = {'snippet':{'title':title[:100],'description':caption,'categoryId':'27'},
                'status':{'privacyStatus':post['visibility'],'selfDeclaredMadeForKids':post['kids']}}
        upload = api('POST','https://www.googleapis.com/upload/youtube/v3/videos',access,raw=True,
                     params={'part':'snippet,status','uploadType':'resumable'},json=body,
                     headers={'X-Upload-Content-Type':'video/mp4','X-Upload-Content-Length':str(path.stat().st_size)})
        dest = trusted(upload.headers['Location'],'googleapis.com')
        result = api('PUT',dest,access,data=path.read_bytes(),headers={'Content-Type':'video/mp4'})
        return 'accepted','Vidéo reçue par YouTube. Vérifie le traitement et la visibilité.','https://youtu.be/'+result['id']
    if platform=='facebook':
        endpoint = GRAPH+'/'+uid+'/video_reels'
        start = api('POST',endpoint,token,data={'upload_phase':'start'})
        dest = trusted(start['upload_url'],'rupload.facebook.com')
        upload = api('POST',dest,headers={'Authorization':'OAuth '+token,'file_url':url})
        require(upload.get('success'))
        finish = api('POST',endpoint,token,data={'upload_phase':'finish','video_id':start['video_id'],
                     'video_state':'PUBLISHED','description':caption,'title':title})
        require(finish.get('success'))
        return 'accepted','Reel transmis à Facebook. Vérifie son traitement.',''
    if platform=='linkedin':
        return linkedin(uid,token,path,caption,title)
    if platform=='pinterest':
        return pinterest(uid,token,path,caption,title)
    if platform=='reddit':
        result = api('POST','https://oauth.reddit.com/api/submit',token,
                     headers=REDDIT_HEADERS,data={'kind':'link','url':ORIGIN+'/videos/'+post['slug'],
                     'title':title,'sr':a['subreddit'],'api_type':'json','resubmit':'false'})
        require(not result['json']['errors'],'Lien refusé. Vérifie les règles de la communauté.')
        return 'published','Lien de la page vidéo envoyé',result['json']['data']['url']
    if platform=='tiktok':
        size = path.stat().st_size
        data = {'source_info':{'source':'FILE_UPLOAD','video_size':size,'chunk_size':size,'total_chunk_count':1}}
        item = api('POST',TIKTOK+'/post/publish/inbox/video/init/',token,json=data)
        require(item.get('data',{}).get('upload_url'),'Autorisation video.upload absente ou quota TikTok atteint.')
        dest = trusted(item['data']['upload_url'],'tiktokapis.com','tiktok.com')
        api('PUT',dest,raw=True,data=path.read_bytes(),headers={'Content-Type':'video/mp4',
            'Content-Range':f'bytes 0-{size-1}/{size}'})
        return 'draft','Ouvre ta boîte TikTok, ajoute la légende et confirme la publication.',''
    if platform=='mastodon':
        media = api('POST',MASTO+'/v2/media',token,files={'file':('clip.mp4',path.read_bytes(),'video/mp4')})
        for _ in range(12):
            if media.get('url'):
                result = api('POST',MASTO+'/v1/statuses',token,json={'status':caption,'visibility':'public',
                             'media_ids':[media['id']]}, headers={'Idempotency-Key':post['id']})
                return 'published','Publication confirmée',result['url']
            time.sleep(3)
            media = api('GET',MASTO+'/v1/media/'+media['id'],token)
        return 'failed','Traitement trop long. Publication finale non demandée.',''
    if platform=='bluesky':
        from datetime import datetime,timezone
        session = bluesky(uid,token)
        require(session['did']==uid)
        access = session['accessJwt']
        upload = api('POST',BSKY+'com.atproto.repo.uploadBlob',access,
                     data=path.read_bytes(),headers={'Content-Type':'video/mp4'})
        record = {'$type':'app.bsky.feed.post','text':caption,'langs':['fr'],
                  'createdAt':datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),
                  'embed':{'$type':'app.bsky.embed.video','video':upload['blob'],'alt':title,
                           'aspectRatio':{'width':9,'height':16}}}
        result = api('POST',BSKY+'com.atproto.repo.createRecord',access,json={
                     'repo':uid,'collection':'app.bsky.feed.post','record':record})
        return 'published','Publication confirmée','https://bsky.app/profile/'+uid+'/post/'+result['uri'].split('/')[-1]
    raise Refused('Compte incompatible.')

REDDIT_HEADERS = {'User-Agent':'web:klipe-studio:v1.0 (https://klipe-studio.onrender.com)'}


def linkedin(uid,token,path,caption,title):
    import os
    base = 'https://api.linkedin.com/rest/'
    headers = {'LinkedIn-Version':os.getenv('LINKEDIN_VERSION','202606'),'X-Restli-Protocol-Version':'2.0.0'}
    owner = 'urn:li:person:'+uid
    upload = api('POST',base+'videos?action=initializeUpload',token,headers=headers.copy(),json={
        'initializeUploadRequest':{'owner':owner,'fileSizeBytes':path.stat().st_size,
                                   'uploadCaptions':False,'uploadThumbnail':False}})['value']
    parts = []
    with path.open('rb') as media:
        for chunk in upload['uploadInstructions']:
            media.seek(chunk['firstByte'])
            block = media.read(chunk['lastByte']-chunk['firstByte']+1)
            location = trusted(chunk['uploadUrl'],'linkedin.com','licdn.com')
            response = api('PUT',location,raw=True,data=block,headers={'Content-Type':'application/octet-stream'})
            parts.append(response.headers['ETag'])
    api('POST',base+'videos?action=finalizeUpload',token,headers=headers.copy(),raw=True,json={
        'finalizeUploadRequest':{'video':upload['video'],'uploadToken':upload.get('uploadToken',''),
                                 'uploadedPartIds':parts}})
    api('POST',base+'posts',token,headers=headers.copy(),raw=True,json={
        'author':owner,'commentary':caption,'visibility':'PUBLIC','lifecycleState':'PUBLISHED',
        'distribution':{'feedDistribution':'MAIN_FEED','targetEntities':[],'thirdPartyDistributionChannels':[]},
        'content':{'media':{'id':upload['video'],'title':title}},'isReshareDisabledByAuthor':False})
    return 'accepted','Vidéo transmise à LinkedIn. Vérifie son traitement.',''


def pinterest(board,token,path,caption,title):
    base = 'https://api.pinterest.com/v5/'
    media = api('POST',base+'media',token,json={'media_type':'video'})
    destination = trusted(media['upload_url'],'amazonaws.com','pinterest.com')
    api('POST',destination,raw=True,data=media['upload_parameters'],
        files={'file':('clip.mp4',path.read_bytes(),'video/mp4')})
    for _ in range(12):
        time.sleep(3)
        info = api('GET',base+'media/'+media['media_id'],token)
        require(info['status']!='failed','Pinterest a refusé la vidéo.')
        if info['status']=='succeeded':
            pin = api('POST',base+'pins',token,json={'board_id':board,'title':title[:100],
                      'description':caption,'media_source':{'source_type':'video_id',
                      'media_id':media['media_id'],'cover_image_key_frame_time':1000}})
            return 'published','Épingle créée','https://www.pinterest.com/pin/'+pin['id']+'/'
    return 'failed','Traitement trop long. Épingle non créée.',''
