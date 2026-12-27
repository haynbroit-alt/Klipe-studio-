import json,unittest,zipfile,io,time,subprocess
from pathlib import Path
import server

class Studio(unittest.TestCase):
 def setUp(self):
  server.latest=time.time()
  self.app=server.app.test_client()
  self.items=self.app.get('/api/library').get_json()['items']
 def test_media(self):
  self.assertGreaterEqual(len(self.items),10)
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
