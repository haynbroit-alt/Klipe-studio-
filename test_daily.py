import datetime, json, unittest
from daily import already_today, generate_one

DAY = datetime.date(2026, 12, 30)
UID = 'aaaaaaaa-1111-4111-8111-111111111111'

def fake_fetch(url):
    if '/captions' in url:
        return json.dumps({'data': [{'language': {'id': 'fr'}, 'fileUrl': 'https://skeptikon.fr/c.vtt'}]})
    if url.endswith('/c.vtt'):
        return 'WEBVTT'
    if '/api/v1/videos?' in url:
        return json.dumps({'data': [{'uuid': UID, 'duration': 900}]})
    return json.dumps({'uuid': UID})

def fake_prepare(video, raw, exclude=(), suffix=1):
    return {'id': UID if suffix <= 1 else f'{UID}-{suffix}', 'title': 'Nouveau sujet',
            'start': 300.0, 'length': 70.0}

class DailyTest(unittest.TestCase):
    def test_adds_one_new(self):
        clip = generate_one([], DAY, fetch=fake_fetch, prepare_entry=fake_prepare)
        self.assertEqual(clip['id'], UID)
        self.assertEqual(clip['generated_for'], '2026-12-30')
        self.assertEqual(clip['licence'], 'CC BY 4.0')

    def test_idempotent_same_day(self):
        catalog = [{'id': UID, 'title': 'X', 'start': 0, 'length': 70,
                    'generated_for': '2026-12-30'}]
        self.assertTrue(already_today(catalog, DAY))
        self.assertIsNone(generate_one(catalog, DAY, fetch=fake_fetch,
                                       prepare_entry=fake_prepare))

    def test_published_passage_not_reused(self):
        # Même source déjà publiée : nouvel extrait non chevauchant, id suffixé.
        catalog = [{'id': UID, 'title': 'Ancien', 'start': 0, 'length': 70}]
        clip = generate_one(catalog, DAY, fetch=fake_fetch, prepare_entry=fake_prepare)
        self.assertEqual(clip['id'], UID + '-2')
        self.assertGreaterEqual(clip['start'], 70)

if __name__ == '__main__':
    unittest.main()
