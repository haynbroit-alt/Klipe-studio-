import os
import unittest
from unittest.mock import patch
from urllib.parse import urlparse,parse_qs

from cryptography.fernet import Fernet
from flask import Flask

import direct
import google_login as login


class Google(unittest.TestCase):
 def setUp(self):
  self.vault=Fernet(Fernet.generate_key())
  self.config={'GOOGLE_CLIENT_ID':'test.apps.googleusercontent.com','GOOGLE_CLIENT_SECRET':'SERVER_SECRET','GOOGLE_OAUTH_JSON':''}
  for ctx in (patch.dict(os.environ,self.config),patch.object(direct,'VAULT',self.vault),patch('direct.queue',return_value={})):
   ctx.start()
   self.addCleanup(ctx.stop)
  app=Flask(__name__)
  self.saved=[]
  login.install_google(app,self.vault,direct.workspace,lambda owner,a:self.saved.append((owner,a)))
  self.client=app.test_client()
  self.app=app
  self.headers={'Origin':login.ORIGIN,'X-Klipe':'studio'}
 def start(self,action='signin',data=None):
  result=self.client.post('/api/google/'+action,headers=self.headers,json=data or {})
  self.assertEqual(result.status_code,200)
  self.assertNotIn('SERVER_SECRET',result.text)
  self.assertIn('HttpOnly',result.headers['Set-Cookie'])
  self.assertIn('Secure',result.headers['Set-Cookie'])
  url=urlparse(result.json['url'])
  self.assertEqual(url.hostname,'accounts.google.com')
  return {k:v[0] for k,v in parse_qs(url.query).items()}
 def finish(self,params,**kwargs):
  return self.client.get('/google-return',query_string={'state':params['state'],'code':'dummy',**kwargs})
 def signin(self):
  params=self.start()
  self.assertEqual(params['scope'],'openid email')
  self.assertEqual(params['code_challenge_method'],'S256')
  self.assertEqual(params['redirect_uri'],login.CALLBACK)
  claims=dict(email='test@example.org',email_verified=True,nonce=params['nonce'],sub='account')
  with patch.object(login,'api',return_value={'id_token':'fake'}) as api,patch.object(login,'verify_oauth2_token',return_value=claims):
   response=self.finish(params)
   self.assertEqual(api.call_args.kwargs['data']['client_secret'],'SERVER_SECRET')
  self.assertIn('connected',response.location)
  self.assertEqual(response.headers['Referrer-Policy'],'no-referrer')
  self.assertEqual(self.client.get('/api/google').json['email'],'test@example.org')
  self.assertIn('expired',self.finish(params).location)
 def test_session_logout(self):
  self.signin()
  self.assertIsNone(self.app.test_client().get('/api/google').json['email'])
  self.assertEqual(self.client.post('/api/google/logout',headers=self.headers).status_code,200)
  self.assertIsNone(self.client.get('/api/google').json['email'])
 def test_failed_or_cancelled(self):
  self.assertEqual(self.client.post('/api/google/signin').status_code,403)
  with patch.object(login,'api') as api:
   self.assertIn('expired',self.finish(self.start(),state='wrong').location)
   self.assertIn('cancelled',self.finish(self.start(),error='access_denied').location)
   api.assert_not_called()
  with patch.object(login,'api',return_value={'id_token':'x'}),patch.object(login,'verify_oauth2_token',return_value={'nonce':'invalid'}):
   self.assertIn('failed',self.finish(self.start()).location)
  self.assertIsNone(self.client.get('/api/google').json['email'])
 def test_youtube_consent(self):
  self.signin()
  params=self.start('youtube')
  self.assertEqual(params['access_type'],'offline')
  result=[{'access_token':'x','refresh_token':'y','scope':params['scope']},{'items':[{'id':'channel','snippet':{'title':'Test'}}]}]
  with patch.object(login,'api',side_effect=result):
   self.assertIn('youtube',self.finish(params).location)
  owner,channel=self.saved[0]
  self.assertEqual(owner,direct.digest('google','account'))
  self.assertIsNone(channel['secret'])
  self.assertEqual(channel['refresh'],'y')
 def test_unconfigured(self):
  with patch.dict(os.environ,{'GOOGLE_CLIENT_ID':''}):
   self.assertFalse(self.client.get('/api/google').json['ready'])
   self.assertEqual(self.client.post('/api/google/signin',headers=self.headers).status_code,503)
   self.client.set_cookie(direct.COOKIE,'a'*43,secure=True)
   params=self.start('youtube',{'client':self.config['GOOGLE_CLIENT_ID'],'secret':'SERVER_SECRET'})
   self.assertNotIn('openid',params['scope'])
