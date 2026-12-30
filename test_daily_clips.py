import unittest
import server


class DailyClipsIntegrationTest(unittest.TestCase):
    def setUp(self):
        self.app = server.app.test_client()

    def test_existing_routes_untouched(self):
        self.assertEqual(self.app.get("/healthz").status_code, 200)
        self.assertEqual(self.app.get("/studio").status_code, 200)
        self.assertEqual(self.app.get("/").status_code, 200)
        lib = self.app.get("/api/library")
        self.assertEqual(lib.status_code, 200)
        self.assertGreaterEqual(len(lib.get_json()["items"]), 20)

    def test_daily_clips_api_and_ui(self):
        r = self.app.get("/api/daily-clips")
        self.assertEqual(r.status_code, 200)
        data = r.get_json()
        self.assertIn("batches", data)
        self.assertIn("model_id", data)
        ui = self.app.get("/daily-clips/ui.js")
        self.assertEqual(ui.status_code, 200)
        self.assertIn(b"Clips du jour", ui.data)

    def test_daily_clips_media_if_present(self):
        data = self.app.get("/api/daily-clips").get_json()
        if data["today"] and data["today"]["clips"]:
            c = data["today"]["clips"][0]
            self.assertEqual(self.app.get(c["cover_url"]).status_code, 200)
            m = self.app.get(c["media_url"])
            self.assertEqual(m.status_code, 200)
            self.assertEqual(m.mimetype, "video/mp4")
            m.close()


if __name__ == "__main__":
    unittest.main()
