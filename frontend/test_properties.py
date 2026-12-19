import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from followup.demo import create_demo
from frontend.views import mount_properties_page


class PropertiesPageTests(unittest.TestCase):
    def test_page_serves_assets_without_exposing_inbox_or_token(self):
        with tempfile.TemporaryDirectory() as folder:
            app = create_demo(Path(folder) / "demo.sqlite3", "private-session-token")
            mount_properties_page(app)
            with TestClient(app, base_url="http://127.0.0.1") as client:
                page = client.get("/mis-propiedades")
                self.assertEqual(page.status_code, 200)
                self.assertIn("Mis propiedades", page.text)
                self.assertIn("Simulación", page.text)
                self.assertIn("frame-ancestors 'none'", page.headers["Content-Security-Policy"])
                self.assertNotIn("private-session-token", page.text)
                for name in ("predial.css", "predial.js"):
                    self.assertEqual(client.get("/mis-propiedades/assets/" + name).status_code, 200)
                path = "/v1/property-follow-ups"
                self.assertEqual(client.get(path).status_code, 401)
                session = client.get(path, headers={"Authorization": "Bearer private-session-token"}).json()
                self.assertEqual(session["alerts"], [])
                self.assertEqual(session["properties"][0]["commune_name"], "Buin")


if __name__ == "__main__":
    unittest.main()
