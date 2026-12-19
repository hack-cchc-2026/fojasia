"""Exercise the public CN-00 shell in Chromium against synthetic HTTP responses."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import unittest

from playwright.sync_api import expect, sync_playwright


ASSETS = Path(__file__).resolve().parents[1] / "public"
CASE = {
    "id": "10000000-0000-4000-8000-000000000001",
    "reference": "FJ-0001", "role": "gestor",
    "document": None, "approval": None, "review": None, "checklist": [],
}


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


class NavigationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=ASSETS))
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(cls.server.shutdown)
        cls.browser = cls.enterClassContext(sync_playwright()).chromium.launch()
        cls.addClassCleanup(cls.browser.close)
        cls.base = f"http://127.0.0.1:{cls.server.server_port}/"

    def setUp(self):
        self.page = self.browser.new_page()
        self.addCleanup(self.page.close)
        self.opened = []
        self.page.route("**/v1/cn-00/status", lambda route: route.fulfill(json={"status": "ok"}))

        def dossier(route):
            self.opened.append(route.request.url)
            if route.request.headers.get("authorization") == "Bearer local-browser-fixture":
                route.fulfill(json=CASE)
            else:
                route.fulfill(status=401, json={"code": "invalid_credential"})

        self.page.route("**/v1/cn-00", dossier)

    def open_case(self):
        self.page.get_by_label("Credencial de tu rol").fill("local-browser-fixture")
        self.page.get_by_role("button", name="Abrir expediente").click()
        expect(self.page.get_by_text("Gestor documental", exact=True)).to_be_visible()

    def test_public_menu_precedes_authentication_and_keeps_the_chosen_stage(self):
        self.page.goto(self.base)
        nav = self.page.get_by_role("navigation", name="Etapas del expediente")
        expect(nav.get_by_role("link")).to_have_count(8)
        nav.get_by_role("link", name="Checklist").click()
        expect(self.page.get_by_role("heading", name="Checklist", exact=True)).to_be_visible()
        expect(self.page.get_by_role("heading", name="Acceso al expediente")).to_be_visible()
        self.assertEqual(self.opened, [])
        self.open_case()
        expect(self.page.get_by_role("heading", name="Antecedentes del expediente")).to_be_visible()
        expect(self.page.get_by_text("Entrega pendiente", exact=True)).to_be_visible()
        expect(self.page.get_by_text("Formulario iniciado", exact=True)).to_be_visible()
        expect(self.page.get_by_text("SERVIU-DEMO-v1", exact=False)).to_be_visible()
        expect(self.page.get_by_text("Folio de formulario de prueba", exact=False)).to_be_visible()
        expect(nav.get_by_role("link", name="Checklist")).to_have_attribute("aria-current", "step")

    def test_compraventa_reuses_the_case_and_future_scenarios_stay_browsable(self):
        self.page.goto(self.base + "#cn-01/expediente")
        self.open_case()
        expect(self.page.get_by_text("FJ-0001", exact=True)).to_be_visible()
        self.page.get_by_label("Escenario").select_option("cn-02")
        expect(self.page.get_by_role("heading", name="CN-02 · Proyecto SERVIU")).to_be_visible()
        self.page.get_by_role("link", name="Volver a CN-00").click()
        expect(self.page.get_by_text("FJ-0001", exact=True)).to_be_visible()
        self.assertEqual(len(self.opened), 1)
        self.page.get_by_role("link", name="Roadmap", exact=True).click()
        expect(self.page.get_by_role("heading", name="Roadmap")).to_be_visible()


if __name__ == "__main__":
    unittest.main()
