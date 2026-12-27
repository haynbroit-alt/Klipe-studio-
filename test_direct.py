import json,time,unittest,uuid
from unittest.mock import patch,Mock
from cryptography.fernet import Fernet
import direct,server,providers


class Direct(unittest.TestCase):
 def setUp(self):
  self.client=server.app.test_client()
  self.headers={'Origin':direct.ORIGIN,'X-Klipe':'studio'}
  self.state={'accounts':[],'jobs':[]}
  self.uid=next(iter(server.editorial))
  self.data={'op':'enqueue','clip':self.uid,'caption':server.credits(server.library[self.uid]),
             'key':str(uuid.uuid4()),'due':None,'consent':True}
  for ctx in (patch.multiple(direct,AUTH='test',ROOT='mock',VAULT=Fernet(Fernet.generate_key())),
              patch('direct.queue',side_effect=self.queue)):
   ctx.start()
   self.addCleanup(ctx.stop)
 def call(self,data):
  return self.client.post('/api/direct',headers=self.headers,json=data)
 def queue(self,op,**args):
  if op=='connect':
   self.account=args
   self.state['accounts'].append({k:args[k] for k in ('id','label','platform')})
  if op=='list':return json.loads(json.dumps(self.state))
  if op=='enqueue':self.rows=args['rows']
  if op=='claim':
   if getattr(self,'claimed',False):return {}
   self.claimed=True
   return {'job':{**self.rows[0],'owner':self.account['owner'],'vault':self.account['vault']}}
  if op=='finish':self.outcome=args
  return {}
 def add(self):
  with patch('direct.connect',return_value=dict(platform='bluesky',uid='stable',label='Test',secret='sensitive')):
   res=self.call({'op':'connect'})
  self.assertEqual(res.status_code,200)
  self.data['accounts']=[res.json['id']]
 def test_privacy(self):
  self.assertEqual(self.client.post('/api/direct',json={'op':'list'}).status_code,403)
  self.assertEqual(self.client.post('/api/dispatch',json={}).status_code,403)
  self.add()
  res=self.call({'op':'list'})
  self.assertIn('HttpOnly',res.headers['Set-Cookie'])
  self.assertIn('Secure',res.headers['Set-Cookie'])
  self.assertEqual(res.json['accounts'][0]['label'],'Test')
  self.assertNotIn('secret',res.text)
  self.assertNotIn('sensitive',self.account['vault'])
  with self.assertRaises(ValueError):
   direct.unseal('other','account/'+self.account['id'],self.account['vault'])
 def test_consent(self):
  self.add()
  for changes in (dict(consent=False),dict(due=1),dict(caption='sans auteur'),dict(accounts=['autre']),dict(due=int(time.time()*1000)+32*86400000)):
   self.assertEqual(self.call({**self.data,**changes}).status_code,400)
 def test_idempotence(self):
  self.add()
  job=self.call(self.data).json['ids'][0]
  self.assertEqual(self.call(self.data).json['ids'][0],job)
  self.assertNotIn(self.data['caption'],self.rows[0]['payload'])
  with patch('direct.deliver',return_value=('published','ok','')) as send:
   for _ in range(2):direct.dispatch(job,server.library,server.output)
   send.assert_called_once()
   self.assertEqual(self.outcome['status'],'published')
 def test_uncertain(self):
  self.add()
  job=self.call(self.data).json['ids'][0]
  with patch('direct.deliver',side_effect=Exception('SECRET')):
   direct.dispatch(job,server.library,server.output)
  self.assertEqual(self.outcome['status'],'unknown')
  self.assertNotIn('SECRET',str(self.outcome))
 def test_security(self):
  with self.assertRaises(providers.Refused):
   providers.connect('discord','https://example.org','')
  with self.assertRaises(providers.Refused):
   providers.trusted('https://googleapis.com.example.org','googleapis.com')
 def test_delivery_adapters(self):
  post={**self.data,'id':'id','kids':False,'visibility':'private','title':'Sujet','slug':'sujet'}
  for platform,answers,expected in [
   ('reddit',[{'json':{'errors':[],'data':{'url':'https://reddit.com'}}}],'published'),
   ('pinterest',[{'upload_url':'https://s3.amazonaws.com/upload','upload_parameters':{},'media_id':'id'},Mock(),{'status':'succeeded'},{'id':'id'}],'published'),
   ('linkedin',[{'value':{'uploadInstructions':[{'firstByte':0,'lastByte':10,'uploadUrl':'https://upload.linkedin.com'}],'video':'id'}},Mock(headers={'ETag':'e'}),Mock(),Mock()],'accepted'),
   ('instagram',[{'id':'one'},{'status_code':'FINISHED'},{'id':'two'}],'published'),
   ('threads',[{'id':'one'},{'status':'FINISHED'},{'id':'two'}],'published'),
   ('facebook',[{'video_id':'id','upload_url':'https://rupload.facebook.com/upload'},{'success':True},{'success':True}],'accepted'),
   ('youtube',[{'access_token':'token'},Mock(headers={'Location':'https://www.googleapis.com/upload'}),{'id':'ok'}],'accepted'),
   ('discord',[{'id':'message'}],'published'),
   ('telegram',[{'result':{'chat':{'username':'test'},'message_id':8}}],'published'),
   ('tiktok',[{'data':{'upload_url':'https://open-upload.tiktokapis.com/upload'}},Mock()],'draft'),
   ('mastodon',[{'id':'ok','url':'ok'},{'url':'https://mastodon.social/post'}],'published'),
   ('bluesky',[{'did':'id','accessJwt':'token'},{'blob':{}},{'uri':'at://did/ok'}],'published')]:
   with self.subTest(platform=platform),patch('providers.api',side_effect=answers),patch('providers.time.sleep'):
    acct=dict(platform=platform,subreddit='test',uid='id',secret='123456:'+'t'*30,client='test',refresh='token')
    result=providers.deliver(acct,post,server.library[self.uid],server.output(self.uid))
    self.assertEqual(result[0],expected)
