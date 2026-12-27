import json,unittest,zipfile,io,time,subprocess
from pathlib import Path
import server

class Studio(unittest.TestCase):
 def setUp(self):
  server.latest=time.time()
  self.app=server.app.test_client()
  self.items=self.app.get('/api/library').get_json()['items']
 def test_visual_edition(self):
  from motion import typography,art
  from PIL import Image
  colors=set()
  for a in self.items:
   article=server.library[a['id']]
   self.assertEqual(len(a['display']),2)
   day,color,(first,last,*_)=art(article)
   self.assertEqual(day,a['day'])
   colors.add(color)
   with Image.open(server.cover(a['id'])) as poster:
    self.assertEqual(poster.size,(720,1280))
   for is_cover in (True,False):
    overlay=typography(article,is_cover)
    for phrase in (first,last,'CC BY'):
     self.assertIn(phrase,overlay)
    self.assertEqual('ABONNE-TOI' in overlay,not is_cover)
  self.assertEqual(len(colors),4)
  with self.app.get('/fonts/manrope.woff2') as webfont:
   self.assertTrue(webfont.data.startswith(b'wOF2'))
 def test_media(self):
  self.assertGreaterEqual(len(self.items),20)
  for a in self.items:
   uid=a['id']
   self.assertEqual(a['status'],'ready')
   path=server.output(uid)
   data=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=duration,codec_type,width,height','-of','json',str(path)]))
   tracks={s['codec_type']:s for s in data['streams']}
   for k in ('video','audio'):
    self.assertGreaterEqual(float(tracks[k]['duration']),60)
   self.assertEqual((tracks['video']['width'],tracks['video']['height']),(720,1280))
   self.assertTrue(server.cover(uid).is_file())
 def test_publish_urls(self):
  for a in self.items:
   with self.app.get('/media/'+a['id']+'.mp4',headers={'Range':'bytes=0-15'}) as r:
    self.assertEqual(r.status_code,206)
    self.assertIn(b'ftyp',r.data)
    self.assertEqual(r.mimetype,'video/mp4')
    self.assertNotIn('attachment',r.headers.get('Content-Disposition',''))
   self.assertIn(a['source'],a['credits'])
 def test_pack(self):
  with self.app.get('/pack',query_string=[('id',a['id']) for a in self.items[:3]]) as res:
   self.assertEqual(res.status_code,200)
   with zipfile.ZipFile(io.BytesIO(res.data)) as z:
    self.assertIsNone(z.testzip())
    self.assertEqual(len(z.namelist()),13)
    for a in self.items[:3]:
     self.assertIn(a['source'],z.read('Sources.txt').decode())
  self.assertEqual(self.app.get('/pack?id=unknown').status_code,400)
  self.assertEqual(self.app.post('/api/clip/'+self.items[0]['id']).status_code,403)
 def test_discovery(self):
  from xml.etree import ElementTree as ET
  import re
  gallery=self.app.get('/videos').get_data(as_text=True)
  sitemap=ET.fromstring(self.app.get('/sitemap.xml').data)
  rss=ET.fromstring(self.app.get('/flux.xml').data)
  self.assertEqual(len(rss.findall('channel/item')),20)
  self.assertEqual(len(sitemap.findall('.//{*}video')),20)
  self.assertIn(b'/sitemap.xml',self.app.get('/robots.txt').data)
  self.assertEqual(sorted(a['day'] for a in self.items),list(range(1,21)))
  self.assertEqual(self.app.get('/videos/missing').status_code,404)
  for a in self.items:
   path='/videos/'+a['slug']
   self.assertIn('href="'+path+'"',gallery)
   page=self.app.get(path).get_data(as_text=True)
   schema=json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',page).group(1))
   self.assertEqual(schema['@type'],'VideoObject')
   self.assertEqual(schema['transcript'],a['text'])
   self.assertTrue(schema['contentUrl'].endswith('/media/'+a['id']+'.mp4'))
   self.assertIn(a['source'],page)
   self.assertIn('Abonne-toi',a['cta'])
   self.assertEqual(len(a['tags']),3)
 def test_quick_home(self):
  home=self.app.get('/')
  self.assertEqual(home.status_code,200)
  self.assertIn('Partager la vidéo',home.text)
  self.assertIn('Autre clip',home.text)
  self.assertNotIn('Créer ma clé',home.text)
  self.assertEqual(self.app.get('/api/quick').json,{'linked':False})
  with self.app.get('/studio') as studio:
   self.assertIn('id="accessDialog"',studio.text)
  self.assertNotIn('qrBox',home.text)
  manifest=json.loads(self.app.get('/manifest.webmanifest').data)
  self.assertEqual(manifest['start_url'],'/')
  for size in (180,192,512):
   r=self.app.get(f'/app-icon/{size}.png')
   self.assertEqual(r.mimetype,'image/png')
   self.assertTrue(r.data.startswith(b'\x89PNG'))
  self.assertEqual(self.app.get('/app-icon/99999.png').status_code,404)
