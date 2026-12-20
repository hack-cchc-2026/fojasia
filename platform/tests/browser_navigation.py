"""Exercise the public CN-00 shell in Chromium against synthetic HTTP responses."""

from base64 import b64encode
from copy import deepcopy
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from os import environ
from pathlib import Path
import re
from threading import Event, Thread
import unittest

from playwright.sync_api import expect, sync_playwright


ASSETS = Path(__file__).resolve().parents[1] / "public"
PREVIEW = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGNQckkDAAFYAM11wf4aAAAAAElFTkSuQmCC"
FUJI_PUBLIC_CONTRACTS = {
    "ParticipantRegistry": "0x4EA3664EeE022d279b20F8EF100e192E6f881471",
    "CaseRegistry": "0x5209348F7840cbde9d4FEACF12E71159E6D72128",
    "HandoffRegistry": "0x2d75dD7614c210b9F57086A36B682215d8fe8CF3",
    "DocumentRegistry": "0x1235806bd3977D92Df0130518B16ED1478C19e80",
    "ApprovalRegistry": "0xCBCE6aAD88522700057eF45C8824DB262fc36E76",
    "ManifestRegistry": "0xFd11F4ecc612800f119fBF82b8860217addfb18B",
}
CASE = {
    "id": "10000000-0000-4000-8000-000000000001",
    "reference": "FJ-0001", "role": "gestor",
    "document": None, "approval": None, "review": None, "checklist": [],
    "institutional": {
        "chainId": 43113, "rpcProfileId": "fuji-fojasia-institutional",
        "note": "El expediente operativo FJ-0001 no está anclado como caso institucional.",
        "binding": "unbound", "freshness": "current", "observedAt": "2026-12-19T12:00:00Z",
        "blockNumber": 62925735, "observationScope": "single-block",
        "case": {"status": "unbound", "confirmed": False},
        "handoff": {"status": "unbound", "confirmed": False},
        "approval": {"status": "unbound", "confirmed": False},
        "manifest": {"status": "unbound", "confirmed": False},
        "documents": {
            "expediente": {"status": "unbound", "confirmed": False},
            "smoke": {"confirmed": True, "version": 1, "txHash": "0x" + "ef" * 32, "verification": "match", "purpose": "infrastructure"},
        },
        "contracts": {
            "ParticipantRegistry": {"address": "0x" + "11" * 20},
            "HandoffRegistry": {"address": "0x" + "22" * 20},
            "DocumentRegistry": {"address": "0x" + "cd" * 20},
            "CaseRegistry": {"address": "0x" + "33" * 20},
            "ApprovalRegistry": {"address": "0x" + "44" * 20},
            "ManifestRegistry": {"address": "0x" + "55" * 20},
        },
        "participants": {
            "admin": "0x" + "ab" * 20,
            "organizations": {"source": {"id": "0x" + "66" * 32, "registered": True},
                              "recipient": {"id": "0x" + "77" * 32, "registered": True}},
            "roles": {"reviewer": {"account": "0x" + "88" * 20, "enabled": True}},
        },
    },
}


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def end_headers(self):
        caddyfile = ASSETS.parent / "deploy" / "Caddyfile"
        policy = re.search(r'Content-Security-Policy "([^"]+)"', caddyfile.read_text())
        self.send_header("Content-Security-Policy", policy[1])
        super().end_headers()


class NavigationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=ASSETS))
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(cls.server.shutdown)
        cls.browser = cls.enterClassContext(sync_playwright()).chromium.launch(channel="chromium")
        cls.addClassCleanup(cls.browser.close)
        cls.base = f"http://127.0.0.1:{cls.server.server_port}/"

    def setUp(self):
        self.page = self.browser.new_page()
        self.addCleanup(self.page.close)
        self.opened = []
        self.case = deepcopy(CASE)
        self.page.route("**/v1/cn-00/status", lambda route: route.fulfill(json={"status": "ok"}))
        self.page.route("**/v1/cn-00/contribuciones-publicas", lambda route: route.fulfill(json={
            "mode": "live", "status": "manual_required",
        }))
        self.page.route("**/v1/cn-00/fuji-publico", lambda route: route.fulfill(json={
            "status": "observed", "chainId": 43113, "freshness": "current", "blockNumber": 62925735,
            "observedAt": "2026-12-19T12:00:00Z", "contracts": dict(FUJI_PUBLIC_CONTRACTS),
            "verification": {"status": "match", "txHash": "0x" + "ef" * 32, "version": 1},
        }))

        def dossier(route):
            self.opened.append(route.request.url)
            if route.request.headers.get("authorization") == "Bearer local-browser-fixture":
                route.fulfill(json=self.case)
            else:
                route.fulfill(status=401, json={"code": "invalid_credential"})

        self.page.route("**/v1/cn-00", dossier)

        def workspace(route):
            if route.request.method == "DELETE":
                route.fulfill(status=204)
            elif route.request.post_data_json == {"invite": "a" * 43}:
                route.fulfill(json={"token": "local-browser-fixture"})
            else:
                route.fulfill(status=401, json={"code": "workspace_invite_invalid"})

        self.page.route("**/v1/cn-00/sesion", workspace)

    def follow_workspace_link(self, invite="a" * 43):
        target = self.page.url.partition("#")[2]
        self.page.evaluate("hash => { location.hash = hash; }", f"acceso/{invite}/{target}")

    def open_case(self):
        self.follow_workspace_link()
        expect(self.page.get_by_role("banner").get_by_text("Gestor documental", exact=True)).to_be_visible(timeout=15_000)
        self.assertNotIn("#acceso/", self.page.url)

    def select_commune(self, commune, region="13"):
        self.page.get_by_label("Región", exact=True).select_option(region)
        self.page.get_by_label("Comuna", exact=True).select_option(label=commune)

    def test_logo_qr_and_whatsapp_stay_in_the_common_header(self):
        public_url = "https://fojasia.layontronic.com/"
        self.page.set_viewport_size({"width": 1440, "height": 900})
        header = self.page.get_by_role("banner")
        home = header.get_by_role("link", name="Inicio de FojasIA")
        logo = home.get_by_role("img", name="Data Bien Raíz Chile")
        qr = header.get_by_role("link", name="Escanea para acceder a FojasIA")
        whatsapp = header.get_by_role("link", name="Contactar por WhatsApp")
        canvas = qr.locator("canvas")
        for route in ("inicio", "agente", "mis-propiedades", "cero-reparo", "llaves", "cn-00/expediente"):
            self.page.goto(self.base + "#" + route)
            expect(home).to_have_attribute("href", "#inicio")
            expect(logo).to_be_visible()
            expect(logo).to_have_js_property("naturalWidth", 480)
            expect(qr).to_be_visible()
            expect(header.get_by_text("Escanea para acceder a FojasIA", exact=True)).to_have_count(0)
            expect(qr).to_have_attribute("href", public_url)
            expect(whatsapp).to_have_attribute("href", "https://wa.me/56978188928")
            expect(whatsapp).to_have_attribute("target", "_blank")
            expect(whatsapp.locator("svg")).to_be_visible()
            expect(canvas).to_have_attribute("width", "111")
            box = qr.bounding_box()
            menu = header.get_by_role("navigation", name="Principal").bounding_box()
            contact = whatsapp.bounding_box()
            self.assertLess(menu["x"] + menu["width"], contact["x"])
            self.assertLess(contact["x"] + contact["width"], box["x"])

        self.open_case()
        expect(qr).to_have_attribute("href", public_url)
        self.page.set_viewport_size({"width": 320, "height": 740})
        self.assertEqual(self.page.evaluate("document.documentElement.scrollWidth"), 320)
        box = qr.bounding_box()
        brand = logo.bounding_box()
        self.assertLessEqual(brand["width"], 128)
        contact = whatsapp.bounding_box()
        self.assertLess(brand["x"] + brand["width"], contact["x"])
        self.assertLess(contact["x"] + contact["width"], box["x"])
        self.assertGreaterEqual(contact["width"], 44)
        expect(canvas).to_be_visible()
        whatsapp.focus()
        expect(whatsapp).to_be_focused()
        qr.focus()
        expect(qr).to_be_focused()
        self.page.route(public_url, lambda route: route.fulfill(body="Demo pública"))
        self.page.keyboard.press("Enter")
        expect(self.page).to_have_url(public_url)

    def test_institutional_trace_keeps_unregistered_stages_pending(self):
        self.page.set_viewport_size({"width": 320, "height": 740})
        self.page.goto(self.base + "#cn-00/expediente")
        self.open_case()
        expect(self.page.get_by_role("heading", name="Registro digital del expediente")).to_be_visible()
        self.page.get_by_text("Infraestructura de red (técnico)", exact=True).click()
        expect(self.page.get_by_text("no acredita documentos ni decisiones de FJ-0001", exact=False)).to_be_visible()
        self.page.get_by_text("Lectura institucional (tabla técnica)", exact=True).click()
        expect(self.page.get_by_text("Sin vinculación institucional", exact=True)).to_have_count(6)
        self.assertEqual(self.page.evaluate("document.documentElement.scrollWidth"), 320)

    def test_document_mismatch_is_not_shown_as_pending_registration(self):
        self.case["institutional"]["binding"] = "bound"
        self.case["institutional"]["documents"]["expediente"] = {
            "status": "mismatch", "confirmed": False, "version": "1",
        }
        self.page.set_viewport_size({"width": 320, "height": 740})
        self.page.goto(self.base + "#cn-00/expediente")
        self.open_case()
        self.page.get_by_text("Lectura institucional (tabla técnica)", exact=True).click()
        expect(self.page.get_by_text("No coincide", exact=True)).to_be_visible()
        expect(self.page.get_by_text("Pendiente de registro", exact=True)).to_have_count(0)
        self.assertEqual(self.page.evaluate("document.documentElement.scrollWidth"), 320)

    def test_institutional_rpc_failure_still_opens_the_operational_case(self):
        self.case["institutional"] = {
            "status": "not_verifiable", "reason": "RPC_UNAVAILABLE", "freshness": "not_verifiable",
        }
        self.page.goto(self.base + "#cn-00/expediente")
        self.open_case()
        expect(self.page.get_by_role("heading", name="Inscripción de prueba")).to_be_visible()
        expect(self.page.get_by_text("No verificable", exact=False)).to_have_count(2)

    def test_landing_loads_the_video_and_opens_the_agent(self):
        self.page.set_viewport_size({"width": 390, "height": 844})
        with self.page.expect_response("**/video-proceso.mp4") as video:
            self.page.goto(self.base)
        self.assertIn("video/mp4", video.value.headers["content-type"])
        player = self.page.get_by_label("Video del proceso de estudio de títulos")
        expect(player).to_be_visible()
        element = player.element_handle()
        self.page.wait_for_function("video => !video.paused && video.currentTime > 0.15", arg=element)
        self.assertTrue(player.evaluate("video => video.autoplay && video.loop && video.controls && video.muted && video.playsInline"))
        player.evaluate("video => { video.currentTime = video.duration - 0.3; }")
        self.page.wait_for_function("video => !video.seeking && !video.paused && video.currentTime < 1", arg=element)
        self.assertEqual(self.page.evaluate("document.documentElement.scrollWidth"), 390)
        self.page.get_by_role("link", name="Iniciar el agente").click()
        expect(self.page.get_by_label("Rol predial")).to_be_visible()

    def test_public_landing_loads_the_cover_and_keeps_accessible_shortcuts(self):
        with self.page.expect_response("**/portada-predial.jpg") as image:
            self.page.goto(self.base + "#agente")
        self.assertTrue(image.value.ok)
        self.assertIn("image/jpeg", image.value.headers["content-type"])
        expect(self.page.get_by_role("heading", name="¿Qué necesitas de una propiedad?")).to_be_visible()
        expect(self.page.locator(".product-feature")).to_have_css("background-image", re.compile("portada-predial"))
        shortcuts = self.page.get_by_role("navigation", name="Accesos al expediente")
        shortcuts.get_by_role("link", name="Integridad del manifiesto", exact=False).click()
        expect(self.page.get_by_role("heading", name="Verificar evidencia", exact=True)).to_be_visible()
        expect(self.page.get_by_label("Rol predial")).to_be_visible()
        expect(self.page.locator('input[type="password"]')).to_have_count(0)
        self.assertEqual(self.opened, [])

    def test_public_menu_precedes_authentication_and_keeps_the_chosen_stage(self):
        self.page.goto(self.base + "#agente")
        expect(self.page.get_by_role("heading", name="Propiedad de ejemplo")).to_have_count(0)
        expect(self.page.get_by_role("link", name="Ver un gemelo digital")).to_be_visible()
        menu = self.page.get_by_role("navigation", name="Principal", exact=True)
        self.assertEqual(menu.get_by_role("link").all_text_contents(), ["Agente", "Propiedades", "Cero Reparo", "Llaves"])
        self.page.get_by_role("link", name="Antecedentes del predio", exact=False).click()
        nav = self.page.get_by_role("navigation", name="Etapas del expediente")
        expect(nav.get_by_role("link")).to_have_count(8)
        expect(self.page.get_by_role("heading", name="Checklist", exact=True)).to_be_visible()
        expect(self.page.get_by_role("heading", name="Buscar expediente")).to_be_visible()
        self.assertEqual(self.opened, [])
        self.open_case()
        expect(self.page.get_by_role("heading", name="Antecedentes del expediente")).to_be_visible()
        expect(self.page.get_by_text("Entrega pendiente", exact=True)).to_be_visible()
        expect(self.page.get_by_text("Formulario iniciado", exact=True)).to_be_visible()
        expect(self.page.get_by_text("SERVIU-DEMO-v1", exact=False)).to_be_visible()
        expect(self.page.get_by_text("Folio de formulario de prueba", exact=False)).to_be_visible()
        expect(nav.get_by_role("link", name="Checklist")).to_have_attribute("aria-current", "step")

    def test_public_product_views_and_mobile_consultation_need_no_login(self):
        self.page.set_viewport_size({"width": 390, "height": 844})
        protected_requests = []

        def observe(request):
            if "/v1/" in request.url and not request.url.endswith(("/status", "/fuji-publico")):
                protected_requests.append(request.url)

        self.page.on("request", observe)
        self.page.goto(self.base + "#agente")
        expect(self.page.get_by_role("heading", name="Propiedad de ejemplo")).to_have_count(0)
        expect(self.page.get_by_role("link", name="Ver un gemelo digital")).to_be_visible()
        menu = self.page.get_by_role("navigation", name="Principal", exact=True)
        for label, heading in (
            ("Propiedades", "Mis propiedades"),
            ("Cero Reparo", "Gemelo digital"),
            ("Llaves", "Llaves de consulta"),
        ):
            link = menu.get_by_role("link", name=label, exact=True)
            link.click()
            expect(link).to_have_attribute("aria-current", "page")
            expect(self.page.get_by_role("heading", name=heading, exact=True)).to_be_visible()
            expect(self.page.locator('input[type="password"]')).to_have_count(0)

        self.page.get_by_role("link", name="Abrir ejemplo de consulta").click()
        expect(self.page.get_by_role("heading", name="Consulta de propiedad")).to_be_visible()
        expect(self.page.get_by_text("Solo consulta", exact=True)).to_be_visible()
        self.page.get_by_text("Dominio vigente", exact=True).click()
        expect(self.page.get_by_text("Acredita quién figura", exact=False)).to_be_visible()
        expect(self.page.get_by_role("link", name="Área de trabajo")).to_have_count(0)
        expect(self.page.locator('input[type="password"]')).to_have_count(0)
        self.assertEqual(self.page.evaluate("document.documentElement.scrollWidth"), 390)
        self.assertEqual(protected_requests, [])

    def test_cero_reparo_connects_the_public_receipt_and_private_case_separately(self):
        self.page.goto(self.base + "#cero-reparo")
        expect(self.page.get_by_role("heading", name="Confianza y trazabilidad digital")).to_be_visible()
        expect(self.page.get_by_role("heading", name="Dominio, avalúo y contribuciones")).to_be_visible()
        expect(self.page.get_by_role("heading", name="Detalle de cada antecedente")).to_have_count(0)
        self.page.get_by_text("Dominio vigente", exact=True).click()
        expect(self.page.get_by_text("Acredita quién figura", exact=False)).to_be_visible()
        self.assertTrue(self.page.evaluate("""() => {
          const a = document.querySelector('section.property-antecedents');
          const t = document.querySelector('#public-trust-card');
          return a && t && Boolean(a.compareDocumentPosition(t) & Node.DOCUMENT_POSITION_FOLLOWING);
        }"""))
        expect(self.page.get_by_role("heading", name="Red Fuji · vista pública")).to_have_count(0)
        self.page.get_by_text("Detalles técnicos de infraestructura", exact=True).click()
        expect(self.page.get_by_role("heading", name="Información técnica avanzada")).to_be_visible()
        contract_links = self.page.get_by_role("link", name="Ver contrato en Snowtrace (Fuji)")
        expect(contract_links).to_have_count(6)
        for technical, address in FUJI_PUBLIC_CONTRACTS.items():
            expect(self.page.locator(f'a.contract-explorer-link[href="https://testnet.snowtrace.io/address/{address}"]')).to_have_count(1)
        receipt = self.page.get_by_role("link", name="Ver comprobante en Snowtrace (Fuji)")
        expect(receipt).to_have_attribute("href", "https://testnet.snowtrace.io/tx/0x" + "ef" * 32)
        expect(self.page.get_by_text("62925735", exact=False).first).to_be_visible()
        expect(self.page.get_by_role("heading", name="Registro digital del expediente")).to_have_count(0)
        self.assertEqual(self.opened, [])

        self.open_case()
        self.page.get_by_role("navigation", name="Principal", exact=True).get_by_role("link", name="Cero Reparo").click()
        expect(self.page.get_by_role("heading", name="Registro digital del expediente")).to_be_visible()
        expect(self.page.get_by_role("heading", name="Verificar evidencia")).to_be_visible()
        institutional = self.page.get_by_role("heading", name="Registro digital del expediente").locator("xpath=ancestor::section[1]")
        institutional.get_by_text("Lectura institucional (tabla técnica)", exact=True).click()
        expect(institutional.get_by_text("Sin vinculación institucional", exact=True)).to_have_count(6)
        self.page.get_by_text("Detalles técnicos de infraestructura", exact=True).click()
        receipt = self.page.get_by_role("link", name="Ver comprobante en Snowtrace (Fuji)")
        expect(receipt).to_be_visible()
        self.assertEqual(len(self.opened), 1)

    def test_agent_assessment_submits_the_parcel_without_an_access_link(self):
        requests = []

        def assess(route):
            requests.append((route.request.post_data_json, route.request.headers.get("authorization")))
            route.fulfill(json={"mode": "live", "status": "ok", "amountClp": 12000000,
                                "observedAt": "2026-12-19T12:00:00Z"})

        self.page.route("**/v1/cn-00/avaluo-publico?includeCertificate=true", assess)
        self.page.goto(self.base + "#agente")
        role = self.page.get_by_label("Rol predial")
        role.fill("12345")
        self.select_commune("Ñuñoa")
        self.assertFalse(role.evaluate("(field) => field.checkValidity()"))
        role.fill("123-45")
        self.page.get_by_role("button", name="Consultar con el agente").click()
        expect(self.page.locator('input[type="password"]')).to_have_count(0)
        center = self.page.get_by_role("region", name="Interacción del agente")
        expect(center.get_by_text("Avalúo fiscal vigente", exact=False)).to_be_visible()
        expect(self.page.get_by_role("link", name="Obtener el PDF en el SII")).to_be_visible()
        self.assertEqual(requests, [({"role": "123-45", "commune": "Ñuñoa"}, None)])
        expect(self.page.get_by_label("Región", exact=True)).to_have_value("13")
        expect(self.page.get_by_label("Comuna", exact=True)).to_have_value("Ñuñoa")
        self.assertEqual(self.opened, [])
        self.page.get_by_role("link", name="Ver avalúo en Cero Reparo").click()
        expect(self.page.get_by_role("heading", name="Avalúo oficial del SII")).to_be_visible()
        expect(self.page.get_by_text("Ñuñoa · Rol 123-45", exact=True)).to_be_visible()

    def test_agent_region_limits_and_resets_the_commune(self):
        self.page.goto(self.base + "#agente")
        expect(self.page.get_by_text("API y agente conectados", exact=True)).to_be_visible()
        region = self.page.get_by_label("Región", exact=True)
        commune = self.page.get_by_label("Comuna", exact=True)
        expect(commune).to_be_disabled()
        codes = region.locator('option[value]:not([value=""])').evaluate_all("items => items.map(item => item.value)")
        self.assertEqual(len(codes), 16)
        count = 0
        for code in codes:
            region.select_option(code)
            count += commune.locator('option[value]:not([value=""])').count()
        self.assertEqual(count, 346)

        self.select_commune("Paine")
        self.page.get_by_label("Rol predial").fill("9001-42")
        region.select_option("05")
        expect(commune).to_have_value("")
        expect(commune.locator('option[value="Paine"]')).to_have_count(0)
        expect(commune.locator('option[value="Viña del Mar"]')).to_have_count(1)
        expect(self.page.get_by_label("Rol predial")).to_have_value("9001-42")
        self.assertFalse(commune.evaluate("element => element.checkValidity()"))
        self.page.set_viewport_size({"width": 390, "height": 844})
        expect(region).to_be_visible()
        expect(commune).to_be_visible()
        self.assertEqual(self.page.evaluate("document.documentElement.scrollWidth"), 390)

    def test_public_assessment_explains_source_errors_and_discards_fixture_results(self):
        responses = iter((
            {"mode": "live", "status": "not_found"},
            {"mode": "live", "status": "manual_required"},
            {"mode": "fixture", "status": "ok", "amountClp": 12000000},
        ))
        self.page.route("**/v1/cn-00/avaluo-publico?includeCertificate=true", lambda route: route.fulfill(json=next(responses)))
        self.page.goto(self.base + "#agente")
        self.page.get_by_label("Rol predial").fill("123-45")
        self.select_commune("Paine")
        action = self.page.get_by_role("button", name="Consultar con el agente")
        for expected in ("El SII informó que no encontró el predio.",
                         "El portal requiere una verificación en el navegador.",
                         "El SII no respondió al agente."):
            action.click()
            expect(self.page.get_by_text(expected, exact=False)).to_be_visible()
            expect(self.page.get_by_text("Avalúo fiscal vigente", exact=False)).to_have_count(0)

    def test_guided_status_prepares_tgr_and_waits_before_showing_cbr(self):
        requests = []

        def assessment(route):
            requests.append(("sii", route.request.post_data_json))
            route.fulfill(json={"mode": "live", "status": "ok", "amountClp": 100})

        def contributions(route):
            self.assertIsNone(route.request.headers.get("authorization"))
            requests.append(("tgr", route.request.post_data_json))
            events = [
                {"stage": "portal", "preview": PREVIEW}, {"stage": "form", "preview": PREVIEW},
                {"result": {"mode": "live", "status": "manual_required", "reviewReason": "awaiting_search"}},
            ]
            route.fulfill(content_type="text/event-stream",
                          body="".join(f"data: {json.dumps(event)}\n\n" for event in events))

        self.page.route("**/v1/cn-00/avaluo-publico?includeCertificate=true", assessment)
        self.page.route("**/v1/cn-00/contribuciones-publicas", contributions)
        self.page.clock.install(time=0)
        self.page.clock.pause_at(1000)
        self.page.goto(self.base + "#agente")
        self.page.get_by_label("Rol predial").fill("137-902")
        self.select_commune("Paine")
        self.page.get_by_role("button", name="Consultar con el agente").click()
        center = self.page.get_by_role("region", name="Interacción del agente")
        plan = self.page.get_by_role("complementary", name="Plan y actividad")
        expect(center.get_by_text("Avalúo fiscal vigente", exact=False)).to_be_visible()
        expect(plan.get_by_text("Comienza en 5 segundos", exact=True)).to_be_visible()
        self.page.clock.run_for(4999)
        self.assertEqual(requests, [("sii", {"role": "137-902", "commune": "Paine"})])
        self.page.clock.run_for(1)
        expect(center.get_by_text("Esperando que presiones Buscar", exact=True)).to_be_visible()
        player = center.locator("#conversation-interaction")
        sii = player.locator('[data-browser-entry="sii"]')
        tgr = player.locator('[data-browser-entry="tgr"]')
        cbr = player.locator('[data-browser-entry="cbr"]')
        expect(tgr.get_by_role("button", name="Reproducir recorrido")).to_be_enabled()
        expect(sii.get_by_text("Avalúo fiscal vigente", exact=False)).to_be_visible()
        expect(tgr.get_by_role("link", name="Abrir portal oficial de TGR")).to_have_attribute(
            "href", "https://tgr.gob.cl/tramites-tgr/certificado-de-deuda-de-contribuciones/"
        )
        expect(cbr).to_have_count(0)
        tgr.get_by_role("button", name="Ya presioné Buscar").click()
        expect(tgr.get_by_text("El certificado de contribuciones sigue por verificar.", exact=False)).to_be_visible()
        expect(cbr.get_by_text("Índice registral pendiente.", exact=False)).to_be_visible()
        self.assertEqual(player.locator("[data-browser-entry]").evaluate_all(
            "entries => entries.map(entry => entry.dataset.browserEntry)"
        ), ["sii", "tgr", "cbr"])
        self.assertEqual(requests, [
            ("sii", {"role": "137-902", "commune": "Paine"}),
            ("tgr", {"role": "137-902", "commune": "Paine", "region": 13, "prepareOnly": True}),
        ])

    def test_guided_status_selects_the_cbr_by_commune(self):
        self.page.route("**/v1/cn-00/avaluo-publico?includeCertificate=true",
                        lambda route: route.fulfill(json={"mode": "live", "status": "ok", "amountClp": 100}))
        self.page.clock.install(time=0)
        self.page.clock.pause_at(1000)
        self.page.goto(self.base + "#agente")
        self.page.get_by_label("Rol predial").fill("456-78")
        cbr = self.page.locator('[data-browser-entry="cbr"]')
        plan = self.page.get_by_role("complementary", name="Plan y actividad")
        for commune, region, label, url in (
            ("Providencia", "13", "CBR de Santiago · Índice de propiedad",
             "https://www.conservador.cl/consultas-en-linea/indices/indice-del-registro-de-propiedad"),
            ("Paine", "13", "CBR Buin–Paine · Índice de propiedad",
             "https://www.cbrbuin.cl/solicitudes/indices/indices_propiedad.php"),
            ("La Florida", "13", "CBR de Santiago · Verificar jurisdicción",
             "https://www.conservador.cl/informacion/acerca/jurisdiccion"),
        ):
            self.select_commune(commune, region)
            self.page.get_by_role("button", name="Consultar con el agente").click()
            expect(plan.get_by_text("Comienza en 5 segundos", exact=True)).to_be_visible()
            self.page.clock.run_for(5000)
            self.page.get_by_role("button", name="Ya presioné Buscar").click()
            expect(cbr.get_by_role("link", name=label)).to_have_attribute("href", url)
        self.select_commune("Rancagua", "06")
        self.page.get_by_role("button", name="Consultar con el agente").click()
        expect(plan.get_by_text("Comienza en 5 segundos", exact=True)).to_be_visible()
        self.page.clock.run_for(5000)
        self.page.get_by_role("button", name="Ya presioné Buscar").click()
        expect(cbr.get_by_text("Verifica qué conservador corresponde a la comuna.")).to_be_visible()
        expect(cbr.get_by_role("link", name="CBR de Santiago", exact=False)).to_have_count(0)

    def test_public_guided_status_shows_sii_and_tgr_review(self):
        requests = []

        def assessment(route):
            self.assertIsNone(route.request.headers.get("authorization"))
            requests.append(route.request.post_data_json)
            route.fulfill(json={"mode": "live", "status": "ok", "amountClp": 12345678})

        self.page.route("**/v1/cn-00/avaluo-publico?includeCertificate=true", assessment)
        self.page.goto(self.base + "#agente")
        expect(self.page.get_by_role("region", name="Consultar status")).to_be_visible()
        expect(self.page.locator("textarea")).to_have_count(0)
        run = self.page.get_by_role("button", name="Consultar con el agente")
        run.click()
        self.assertEqual(requests, [])
        self.page.get_by_label("Rol predial").fill("456-78")
        self.select_commune("Paine")
        run.click()
        center = self.page.get_by_role("region", name="Interacción del agente")
        expect(center.get_by_text("Avalúo fiscal vigente", exact=False)).to_be_visible()
        report = center.get_by_role("region", name="Estado de la propiedad")
        expect(center.get_by_role("link", name="Obtener el PDF en el SII")).to_have_attribute(
            "href", "https://www2.sii.cl/vicana/Menu/ConsultarAntecedentesSC"
        )
        expect(report.get_by_text("Estudio de títulos pendiente.")).to_be_visible()
        expect(report.get_by_text("Vigencia de dominio y gravámenes por verificar.")).to_be_visible()
        expect(report.get_by_text("Situación tributaria por confirmar con el certificado de TGR.")).to_be_visible()
        player = center.locator("#conversation-interaction")
        expect(player.get_by_text("Esperando que presiones Buscar", exact=True)).to_be_visible(timeout=10_000)
        expect(player.get_by_role("button", name="Reproducir estado")).to_be_enabled()
        plan = self.page.get_by_role("complementary", name="Plan y actividad")
        expect(plan.get_by_text("Pendiente de que confirmes la búsqueda en TGR.")).to_be_visible()
        self.assertEqual(requests, [{"role": "456-78", "commune": "Paine"}])
        self.assertEqual(self.opened, [])

        def unlinked(route):
            self.assertEqual(route.request.headers.get("authorization"), "Bearer local-browser-fixture")
            route.fulfill(status=403, json={"code": "workspace_diagnosis_forbidden"})

        self.case["conversationalWorkspace"] = True
        self.page.route("**/v1/cn-00/conversacion/diagnostico", unlinked)
        self.page.route("**/v1/cn-00/conversacion", lambda route: route.fulfill(json={
            "steps": [], "revision": 0, "messages": [], "planVersion": 0,
        }))
        self.open_case()
        with self.page.expect_response("**/v1/cn-00/conversacion"):
            self.page.get_by_role("link", name="Agente", exact=True).click()
        expect(run).to_be_enabled()
        self.page.get_by_label("Rol predial").fill("456-79")
        run.click()
        expect(report.get_by_text("Paine · Rol 456-79")).to_be_visible()
        self.assertEqual(requests[-1], {"role": "456-79", "commune": "Paine"})
        expect(plan.get_by_text("Pendiente de que confirmes la búsqueda en TGR.")).to_be_visible(timeout=10_000)

    def test_public_assessment_shows_each_screen_before_the_result(self):
        requests = []
        release_form = Event()
        release_result = Event()
        pdf = (ASSETS / "copia-sintetica.pdf").read_bytes()
        fixture_path = ASSETS.parents[1] / "institutional_lookup" / "fixtures" / "sii.html"
        fixture = self.browser.new_page(viewport={"width": 460, "height": 222})
        try:
            fixture.set_content(fixture_path.read_text())
            portal_preview = b64encode(fixture.get_by_role("heading", name="Consulta de avalúo fiscal").screenshot()).decode()
            form_preview = b64encode(fixture.screenshot()).decode()
        finally:
            fixture.close()

        class StreamingHandler(Handler):
            def do_POST(self):
                requests.append((self.path, self.headers["Accept"], self.headers["Authorization"],
                                 json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()

                def send(event):
                    self.wfile.write(("data: " + json.dumps(event) + "\n\n").encode())
                    self.wfile.flush()

                send({"stage": "portal", "preview": portal_preview})
                release_form.wait(8)
                send({"stage": "form", "preview": form_preview})
                send({"stage": "waiting", "preview": None})
                release_result.wait(8)
                send({"result": {"mode": "live", "status": "ok", "amountClp": 12_345_678},
                      "certificate": b64encode(pdf).decode("ascii")})

        video_path = environ.get("FOJASIA_PLAYWRIGHT_VIDEO")
        if video_path:
            self.page.screencast.start(path=video_path, size={"width": 1280, "height": 800})
            self.addCleanup(self.page.screencast.stop)
        with ThreadingHTTPServer(("127.0.0.1", 0), partial(StreamingHandler, directory=ASSETS)) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                self.page.goto(f"http://127.0.0.1:{server.server_port}/#agente")
                self.page.get_by_label("Rol predial").fill("123-45")
                self.select_commune("Paine")
                self.page.get_by_role("button", name="Consultar con el agente").click()
                center = self.page.get_by_role("region", name="Interacción del agente")
                sii = center.locator('[data-browser-entry="sii"]')
                expect(sii.get_by_label("Vista sanitizada de Portal abierto")).to_be_visible()
                video = sii.locator("video")
                expect(video).to_be_visible()
                video.evaluate("element => { window.vidPrueba = element; }")
                self.page.wait_for_function("() => window.vidPrueba.currentTime > 0")
                self.assertEqual(video.evaluate("element => [element.videoWidth, element.videoHeight]"), [640, 340])
                expect(center.get_by_text("Avalúo fiscal vigente", exact=False)).to_have_count(0)
                release_form.set()
                expect(sii.get_by_label("Vista sanitizada de Formulario abierto")).to_be_visible()
                self.assertTrue(video.evaluate("element => element === window.vidPrueba && !element.paused"))
                expect(sii.get_by_role("status").get_by_text("Esperando respuesta")).to_be_visible()
                expect(center.get_by_text("Avalúo fiscal vigente", exact=False)).to_have_count(0)
                release_result.set()
                expect(center.get_by_text("Avalúo fiscal vigente", exact=False)).to_be_visible()
                open_pdf = sii.get_by_role("link", name="Abrir PDF del SII")
                expect(open_pdf).to_have_attribute("href", re.compile(r"^blob:"))
                expect(open_pdf).to_have_attribute("target", "_blank")
                expect(sii.get_by_role("link", name="Obtener el PDF en el SII")).to_have_count(0)
                with self.page.expect_download() as certificate_download:
                    sii.get_by_role("link", name="Descargar PDF del SII").click()
                self.assertEqual(certificate_download.value.path().read_bytes(), pdf)
                expect(self.page.get_by_label("Rol predial")).to_have_value("123-45")
                expect(video).to_have_count(0)
                self.page.wait_for_function("() => window.vidPrueba.srcObject.getVideoTracks()[0].readyState === 'ended'")
                self.page.get_by_role("button", name="Ver recorrido de SII").click()
                sii.get_by_role("button", name="Portal", exact=True).click()
                expect(sii.get_by_label("Vista sanitizada de Portal abierto")).to_be_visible()
                self.assertEqual(sii.locator("canvas").evaluate("element => [element.width, element.height]"), [920, 444])
                sii.get_by_role("button", name="Reproducir recorrido").click()
                replay = sii.get_by_label("Repetición del recorrido de Playwright")
                expect(replay).to_be_visible()
                expect(replay).to_have_attribute("width", "640")
                expect(replay).to_have_attribute("height", "340")
                expect(sii.get_by_role("status").get_by_text("Lectura confirmada")).to_be_visible(timeout=12000)
                expect(sii.locator(".agent-browser-screen")).not_to_have_attribute("aria-busy", "true")
                with self.page.expect_download() as recording:
                    sii.get_by_role("button", name="Guardar video").click()
                download = recording.value
                self.assertEqual(download.suggested_filename, "recorrido-sii.webm")
                payload = download.path().read_bytes()
                self.assertTrue(payload.startswith(b"\x1a\x45\xdf\xa3"))
                self.assertGreater(len(payload), 1024)
                if video_path:
                    download.save_as(Path(video_path).with_stem(Path(video_path).stem + "-descargado"))
                self.assertEqual(requests, [("/v1/cn-00/avaluo-publico?includeCertificate=true", "text/event-stream", None,
                                             {"role": "123-45", "commune": "Paine"})])
            finally:
                release_form.set()
                release_result.set()
                server.shutdown()

    def test_agent_page_reuses_the_case_evidence_endpoint_with_session(self):
        self.page.goto(self.base + "#cn-00/evidencia")
        self.open_case()
        calls = []

        def get_evidence(route):
            calls.append(route.request.post_data_json)
            self.assertEqual(route.request.headers.get("authorization"), "Bearer local-browser-fixture")
            route.fulfill(json={"answer": "Respuesta basada en el expediente.", "status": "abstained", "citations": []})

        self.page.route("**/v1/expedientes/*/evidence-query", get_evidence)
        self.page.get_by_role("navigation", name="Principal", exact=True).get_by_role("link", name="Agente").click()
        expect(self.page.get_by_role("heading", name="¿Qué necesitas de una propiedad?")).to_be_visible()
        self.page.get_by_role("link", name="Evidencia del expediente", exact=False).click()
        self.page.get_by_label("Pregunta sobre el expediente").fill("Información del certificado")
        self.page.get_by_role("button", name="Consultar evidencia").click()
        expect(self.page.get_by_text("Respuesta basada en el expediente.", exact=False)).to_be_visible()
        self.assertEqual(calls, [{"question": "Información del certificado"}])

    def test_identity_keeps_dark_preferences_readable_and_keyboard_focus_visible(self):
        self.page.emulate_media(color_scheme="dark")
        self.page.set_viewport_size({"width": 320, "height": 740})
        self.page.goto(self.base + "#agente")
        role = self.page.get_by_label("Rol predial")
        for _ in range(20):
            self.page.keyboard.press("Tab")
            if role.evaluate("input => input === document.activeElement"):
                break
        expect(role).to_be_focused()
        expect(role).to_have_css("outline-style", "solid")
        expect(role).to_have_css("outline-width", "3px")
        expect(self.page.locator("html")).to_have_css("color-scheme", "light")
        self.assertEqual(self.page.evaluate("document.documentElement.scrollWidth"), 320)

    def test_agent_uses_the_authorized_tgr_parcel_without_asking_again(self):
        self.case["tgrLookup"] = True
        calls = []

        def check_tgr(route):
            calls.append(route.request.method)
            self.assertIsNone(route.request.post_data)
            self.assertEqual(route.request.headers.get("authorization"), "Bearer local-browser-fixture")
            route.fulfill(json={"mode": "live", "status": "manual_required", "certificateAvailable": None})

        self.page.route("**/v1/cn-00/fuentes/tgr", check_tgr)
        self.page.goto(self.base + "#cn-00/evidencia")
        self.open_case()
        self.page.get_by_role("button", name="Consultar certificado TGR").click()
        expect(self.page.get_by_text("Revisión asistida. TGR requiere intervención para continuar.")).to_be_visible()
        self.assertEqual(calls, ["POST"])

    def test_agent_records_the_case_assessment_and_renders_the_saved_citation(self):
        self.case["siiEvidenceLookup"] = True
        source = "https://www2.sii.cl/vicana/Menu/ConsultarAntecedentesSC"
        instant = "2026-12-19T15:00:00Z"
        version = "a" * 64

        def check_assessment(route):
            self.assertEqual(route.request.method, "POST")
            self.assertIsNone(route.request.post_data)
            self.assertEqual(route.request.headers.get("authorization"), "Bearer local-browser-fixture")
            route.fulfill(json={"mode": "live", "status": "ok", "sourceUrl": source,
                                "amountClp": 12_345_678, "period": None, "observedAt": instant,
                                "flowVersion": "2", "evidenceVersion": version})

        def evidence(route):
            self.assertEqual(route.request.post_data_json, {"question": "¿Cuál es el avalúo fiscal?"})
            route.fulfill(json={"status": "review_required", "answer": "Fragmentos recuperados para revisión.",
                                "citations": [{"quote": "El SII informó un avalúo fiscal de $12.345.678 CLP.",
                                               "source": "Servicio de Impuestos Internos (SII)", "officialUrl": source,
                                               "version": version, "observedAt": instant, "sourceFlowVersion": "2"}]})

        self.page.route("**/v1/cn-00/fuentes/sii", check_assessment)
        self.page.route("**/v1/expedientes/*/evidence-query", evidence)
        self.page.goto(self.base + "#cn-00/evidencia")
        self.open_case()
        self.page.get_by_role("button", name="Consultar avalúo del expediente").click()
        expect(self.page.get_by_text("Período fiscal sin informar", exact=False)).to_be_visible()
        self.page.get_by_label("Pregunta sobre el expediente").fill("¿Cuál es el avalúo fiscal?")
        self.page.get_by_role("button", name="Consultar evidencia").click()
        expect(self.page.get_by_role("link", name="Servicio de Impuestos Internos (SII)")).to_have_attribute("href", source)
        expect(self.page.get_by_text("Flujo 2", exact=False)).to_be_visible()
        expect(self.page.get_by_text(version[:12], exact=True)).to_be_visible()

    def test_guided_workspace_switches_the_central_preview_through_all_three_sources(self):
        self.case["conversationalWorkspace"] = True
        state = {"revision": 0, "planVersion": 0, "messages": [], "steps": [], "preview": None,
                 "diagnosis": None, "browserJourneys": {}}
        sent = []
        sii = {"id": "00000000-0000-4000-8000-000000000055", "tool": "sii", "title": "Consultar avalúo fiscal",
               "institution": "SII", "status": "planned", "phase": None, "result": None, "events": []}
        tgr = {"id": "00000000-0000-4000-8000-000000000056", "tool": "tgr", "title": "Consultar certificado",
               "institution": "TGR", "status": "planned", "phase": None, "result": None, "events": []}
        cbr = {"id": "00000000-0000-4000-8000-000000000057", "tool": "cbr", "title": "Consultar índice de propiedad",
               "institution": "CBR de Buin", "status": "planned", "phase": None, "result": None, "events": []}
        checks = [{"tool": item["tool"], "status": "planned", "mode": "fixture", "detail": "Consulta pendiente."}
                  for item in (sii, tgr, cbr)]

        def advance(index):
            item = (sii, tgr, cbr)[index]
            item.update(status="running", phase="portal", mode="fixture", attempt=item["id"],
                        events=[{"stage": "portal"}])
            checks[index]["status"] = "running"
            state["browserJourneys"][item["attempt"]] = {"portal": PREVIEW}
            state["revision"] += 1

        def diagnose(route):
            self.assertEqual(route.request.headers.get("authorization"), "Bearer local-browser-fixture")
            sent.append(route.request.post_data_json)
            state.update(planVersion=1, steps=[sii, tgr, cbr],
                         diagnosis={"parcel": {"commune": "PAINE", "block": 123, "lot": 45}, "checks": checks,
                                    "assistTgr": True})
            advance(0)
            route.fulfill(json=state)

        self.page.route("**/v1/cn-00/conversacion", lambda route: route.fulfill(json=state))
        self.page.route("**/v1/cn-00/conversacion/diagnostico", diagnose)

        def certificate(route):
            self.assertEqual(route.request.headers.get("authorization"), "Bearer local-browser-fixture")
            route.fulfill(content_type="application/pdf", body=(ASSETS / "copia-sintetica.pdf").read_bytes())

        self.page.route(f"**/v1/cn-00/conversacion/pasos/{sii['id']}/certificado", certificate)

        def confirm_tgr(route):
            body = route.request.post_data_json
            self.assertEqual((body["action"], body["attemptId"]), ("confirm_review", tgr["attempt"]))
            tgr.pop("review")
            tgr["result"]["reviewReason"] = "search_confirmed"
            checks[1].update(detail="El certificado sigue por verificar.")
            advance(2)
            route.fulfill(json=state)

        self.page.route(f"**/v1/cn-00/conversacion/pasos/{tgr['id']}", confirm_tgr)

        def upload_tgr(route):
            self.assertEqual(route.request.headers.get("authorization"), "Bearer local-browser-fixture")
            if route.request.method == "POST":
                self.assertEqual(route.request.headers.get("content-type"), "application/pdf")
                self.assertTrue(route.request.url.endswith(f"?attempt_id={tgr['attempt']}"))
                self.assertEqual(route.request.post_data_buffer, (ASSETS / "copia-sintetica.pdf").read_bytes())
                tgr.update(status="ok", certificateReady=True,
                           result={"status": "ok", "certificateAvailable": True, "documentOrigin": "user_upload"})
                state["revision"] += 1
                route.fulfill(json=state)
            else:
                certificate(route)

        self.page.route(f"**/v1/cn-00/conversacion/pasos/{tgr['id']}/certificado*", upload_tgr)
        self.page.set_viewport_size({"width": 1440, "height": 900})
        self.page.goto(self.base + "#agente")
        left = self.page.get_by_role("region", name="Consultar status", exact=True)
        center = self.page.get_by_role("region", name="Interacción del agente")
        right = self.page.get_by_role("complementary", name="Plan y actividad")
        for panel in (left, center, right):
            expect(panel).to_be_visible()
        left_box, center_box, right_box = (panel.bounding_box() for panel in (left, center, right))
        self.assertEqual(left_box["y"], right_box["y"])
        self.assertEqual(left_box["y"], center_box["y"])
        self.assertLess(left_box["x"] + left_box["width"], center_box["x"])
        self.assertLess(center_box["x"] + center_box["width"], right_box["x"])
        expect(left.get_by_label("Rol predial")).to_be_visible()
        expect(left.get_by_label("Comuna")).to_be_visible()
        expect(self.page.locator("textarea")).to_have_count(0)
        self.open_case()
        with self.page.expect_response("**/v1/cn-00/conversacion"):
            self.page.get_by_role("link", name="Agente", exact=True).first.click()
        expect(left.get_by_role("button", name="Consultar con el agente")).to_be_enabled()
        left.get_by_label("Rol predial").fill("123-45")
        self.select_commune("Paine")
        left.get_by_role("button", name="Consultar con el agente").click()
        expect(center.get_by_text("SII · Consultar avalúo fiscal", exact=True)).to_be_visible()
        expect(center.get_by_label("Vista sanitizada de Portal abierto")).to_be_visible()
        self.assertEqual(len(sent), 1)
        self.assertEqual({key: sent[0][key] for key in ("role", "commune")}, {"role": "123-45", "commune": "Paine"})
        self.assertEqual(set(sent[0]), {"role", "commune", "requestId", "assistTgr"})
        self.assertIs(sent[0]["assistTgr"], True)
        sii.update(status="ok", phase=None, result={"status": "ok", "amountClp": 12_345_678})
        checks[0].update(status="ok", detail="Avalúo informado.")
        tgr.update(status="running", phase="between_sources", mode="fixture", attempt=tgr["id"],
                   events=[{"stage": "between_sources"}])
        checks[1]["status"] = "running"
        state["revision"] += 1
        expect(right.get_by_role("paragraph").filter(has_text="Pausa de 5 segundos antes de la consulta")).to_be_visible()
        expect(center.get_by_text("SII · Consultar avalúo fiscal", exact=True)).to_be_visible()
        expect(center.get_by_role("link", name="Obtener el PDF en el SII")).to_be_visible()
        sii["certificateReady"] = True
        state["revision"] += 1
        pdf = center.locator('iframe[title="Certificado de avalúo fiscal del SII"]')
        expect(pdf).to_be_visible()
        expect(pdf).to_have_attribute("src", re.compile(r"^blob:"))
        download_sii = center.get_by_role("button", name="Descargar certificado de avalúo SII")
        expect(download_sii).to_be_enabled()
        with self.page.expect_download() as event:
            download_sii.click()
        self.assertEqual(event.value.path().read_bytes(), (ASSETS / "copia-sintetica.pdf").read_bytes())
        advance(1)
        expect(center.get_by_text("TGR · Consultar certificado", exact=True)).to_be_visible()
        expect(download_sii).to_be_enabled()
        tgr_entry = center.locator(f'[data-browser-entry="{tgr["id"]}"]')
        self.assertLess(download_sii.bounding_box()["y"], tgr_entry.bounding_box()["y"])
        tgr.update(status="manual_required", phase=None,
                   result={"status": "manual_required", "reviewReason": "awaiting_search"},
                   review={"attemptId": tgr["attempt"], "expired": False})
        checks[1].update(status="manual_required", detail="Esperando que presiones Buscar en el portal oficial de TGR.")
        state["revision"] += 1
        expect(tgr_entry.get_by_role("status")).to_have_text("Esperando que presiones Buscar · Simulación · Portal de prueba")
        self.assertLess(pdf.bounding_box()["y"], tgr_entry.bounding_box()["y"])
        expect(center.get_by_text("CBR de Buin · Consultar índice de propiedad", exact=True)).to_have_count(0)
        tgr_entry.get_by_role("button", name="Ya presioné Buscar").click()
        expect(center.get_by_text("CBR de Buin · Consultar índice de propiedad", exact=True)).to_be_visible()
        expect(pdf).to_be_visible()
        expect(tgr_entry.get_by_text("El certificado sigue por verificar.")).to_be_visible()
        cbr.update(status="manual_required", phase=None, result={"status": "manual_required"})
        checks[2].update(status="manual_required", detail="El índice pide revisión asistida.")
        state["revision"] += 1
        expect(center.get_by_text("Estado de la propiedad", exact=True)).to_be_visible()
        expect(center.get_by_text("PAINE · Rol 123-45", exact=True)).to_be_visible()
        expect(center.get_by_text("El índice pide revisión asistida.")).to_be_visible()
        expect(center.get_by_text("Situación tributaria por confirmar", exact=False)).to_be_visible()
        expect(right.get_by_text("Plan 1 · 1 de 3 completados")).to_be_visible()
        for tool, title in (("SII", "SII · Consultar avalúo fiscal"), ("TGR", "TGR · Consultar certificado"),
                            ("CBR", "CBR de Buin · Consultar índice de propiedad")):
            entry = center.get_by_role("region", name=title, exact=True)
            right.get_by_role("button", name=f"Ver recorrido de {tool}").click()
            expect(entry.get_by_role("heading", name=title, exact=True)).to_be_focused()
            expect(entry.get_by_role("button", name="Guardar video")).to_be_enabled()
        portals = center.get_by_role("navigation", name="Portales oficiales")
        expect(portals.get_by_role("link")).to_have_count(4)
        expect(portals.get_by_role("link", name="CBR de Santiago · Índice de propiedad")).to_be_visible()
        self.page.reload()
        expect(center.get_by_role("region", name="Estado de la propiedad")).to_be_visible()
        with self.page.expect_download() as event:
            center.get_by_role("button", name="Descargar certificado de avalúo SII").click()
        self.assertEqual(event.value.suggested_filename, "certificado-avaluo-fiscal.pdf")
        self.assertEqual(event.value.path().read_bytes(), (ASSETS / "copia-sintetica.pdf").read_bytes())
        tgr_entry.get_by_label("PDF del certificado de TGR").set_input_files(str(ASSETS / "copia-sintetica.pdf"))
        tgr_entry.get_by_role("button", name="Adjuntar certificado de TGR").click()
        expect(tgr_entry.get_by_role("status")).to_contain_text("Certificado adjuntado")
        with self.page.expect_download() as event:
            tgr_entry.get_by_role("button", name="Descargar certificado TGR").click()
        self.assertEqual(event.value.suggested_filename, "certificado-contribuciones.pdf")
        self.assertEqual(event.value.path().read_bytes(), (ASSETS / "copia-sintetica.pdf").read_bytes())
        self.page.set_viewport_size({"width": 320, "height": 740})
        self.assertEqual(self.page.evaluate("document.documentElement.scrollWidth"), 320)
        self.assertLess(left.bounding_box()["y"], center.bounding_box()["y"])
        self.assertLess(center.bounding_box()["y"], right.bounding_box()["y"])

    def test_workspace_confirms_a_paused_review_against_the_displayed_attempt(self):
        self.case["conversationalWorkspace"] = True
        attempt = "00000000-0000-4000-8000-000000000057"
        review = {"attemptId": attempt, "expiresAt": "2026-12-19T19:15:00Z", "expired": False,
                  "sourceUrl": "https://tgr.gob.cl/tramites-tgr/certificado-de-deuda-de-contribuciones/",
                  "responsible": "Cuenta que inició la lectura",
                  "requirement": "Completa la verificación solicitada por la institución en su portal.",
                  "nextStep": "Vuelve al plan y confirma la revisión para iniciar otra consulta."}
        step = {"id": "00000000-0000-4000-8000-000000000055", "tool": "tgr", "title": "Consultar certificado",
                "institution": "TGR", "status": "manual_required", "mode": "fixture", "phase": None,
                "result": {"status": "manual_required"}, "events": [{"stage": "manual_required"}], "review": review}
        state = {"revision": 1, "planVersion": 1, "messages": [], "steps": [step], "preview": None}
        requests = []

        def action(route):
            self.assertEqual(route.request.headers.get("authorization"), "Bearer local-browser-fixture")
            requests.append(route.request.post_data_json)
            if len(requests) == 1:
                step.pop("review")
                step.update(status="ok", result={"status": "ok", "certificateAvailable": True,
                                                 "certificateEmailOffered": True, "nextAction": "use_official_email"},
                            events=[{"stage": "review_confirmed"}])
                state.update(revision=2)
            route.fulfill(json=state)

        self.page.route("**/v1/cn-00/conversacion", lambda route: route.fulfill(json=state))
        self.page.route(f"**/v1/cn-00/conversacion/pasos/{step['id']}", action)
        self.page.goto(self.base + "#agente")
        self.open_case()
        self.page.goto(self.base + "#agente")
        plan = self.page.get_by_role("complementary", name="Plan y actividad")
        expect(plan.get_by_text(review["requirement"])).to_be_visible()
        portal = plan.get_by_role("link", name="Abrir portal oficial")
        expect(portal).to_have_attribute("href", review["sourceUrl"])
        expect(portal).to_have_attribute("rel", "noopener noreferrer")
        expect(plan.get_by_role("button", name="Reintentar lectura")).to_have_count(0)
        self.page.reload()
        plan.get_by_role("button", name="Confirmar revisión y volver a consultar").click()
        expect(plan.get_by_text("Revisión confirmada por la cuenta")).to_be_visible()
        center = self.page.get_by_role("region", name="Interacción del agente")
        expect(center.get_by_text("Certificado visible en TGR.", exact=False)).to_be_visible()
        expect(center.get_by_role("link", name="Abrir TGR para solicitar la copia")).to_have_attribute(
            "href", review["sourceUrl"])
        expect(center.get_by_role("button", name="Descargar certificado TGR")).to_have_count(0)
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0].keys(), {"action", "attemptId", "requestId"})
        self.assertEqual((requests[0]["action"], requests[0]["attemptId"]), ("confirm_review", attempt))

        step.update(certificateReady=True)
        step["result"]["nextAction"] = "download_pdf"
        state.update(revision=3)
        self.page.reload()
        expect(center.get_by_text("PDF recibido", exact=False)).to_be_visible()
        expect(center.get_by_role("button", name="Descargar certificado TGR")).to_be_visible()
        expect(center.get_by_role("link", name="Abrir TGR para solicitar la copia")).to_have_count(0)

        step.pop("certificateReady")
        state.update(revision=4)
        self.page.reload()
        expect(center.get_by_text("La copia temporal venció o ya no está disponible.")).to_be_visible()
        expect(center.get_by_role("button", name="Obtener nueva copia TGR")).to_be_visible()
        expect(center.get_by_role("link", name="Abrir TGR para solicitar la copia")).to_have_count(0)

        review.update(expired=True, nextStep="Inicia una nueva consulta desde FojasIA.")
        step.update(status="manual_required", review=review, events=[{"stage": "manual_required"}])
        state.update(revision=5)
        self.page.reload()
        expect(plan.get_by_text("La confirmación anterior venció.")).to_be_visible()
        expect(plan.get_by_role("button", name="Confirmar revisión y volver a consultar")).to_have_count(0)
        plan.get_by_role("button", name="Iniciar nueva consulta").click()
        self.assertEqual((requests[1]["action"], requests[1]["attemptId"]), ("execute", attempt))
        self.assertNotEqual(requests[0]["requestId"], requests[1]["requestId"])

    def test_compraventa_reuses_the_case_and_future_scenarios_stay_browsable(self):
        self.case["document"] = {"document_type": "cn00_inscripcion", "version": 2, "sha256": "a" * 64}
        api_requests = []

        def record_api_request(request):
            if "/v1/" in request.url:
                api_requests.append(request.url)

        self.page.on("request", record_api_request)
        self.page.goto(self.base + "#cn-01/expediente")
        self.open_case()
        expect(self.page.get_by_text("API y agente conectados")).to_be_visible()
        expect(self.page.get_by_text("FJ-0001", exact=True)).to_be_visible()
        expect(self.page.get_by_text("Versión 2 guardada en el expediente.")).to_be_visible()
        api_requests.clear()
        for scenario, title in (
            ("cn-02", "CN-02 · Proyecto SERVIU"),
            ("cn-03", "CN-03 · Financiamiento privado"),
            ("cn-04", "CN-04 · Energía e infraestructura"),
        ):
            with self.subTest(scenario=scenario):
                self.page.get_by_label("Escenario").select_option(scenario)
                expect(self.page.get_by_role("heading", name=title)).to_be_focused()
                expect(self.page.get_by_role("navigation", name="Etapas del expediente")).to_have_count(0)
                expect(self.page.get_by_role("main").get_by_role("button")).to_have_count(0)
                self.page.get_by_role("link", name="Volver a CN-00").click()
                expect(self.page.get_by_text("FJ-0001", exact=True)).to_be_visible()
                expect(self.page.get_by_text("Versión 2 guardada en el expediente.")).to_be_visible()
        self.page.get_by_label("Escenario").select_option("cn-01")
        expect(self.page.get_by_text("Versión 2 guardada en el expediente.")).to_be_visible()
        self.assertEqual(len(self.opened), 1)
        self.page.get_by_role("link", name="Roadmap", exact=True).click()
        expect(self.page.get_by_role("heading", name="Roadmap")).to_be_visible()
        self.assertEqual(api_requests, [])

    def test_case_access_shows_loading_error_and_empty_document_state(self):
        pending = []

        def hold_case(route):
            pending.append(route)

        self.page.route("**/v1/cn-00", hold_case)
        self.page.goto(self.base + "#agente")
        with self.page.expect_request("**/v1/cn-00"):
            self.follow_workspace_link()
        expect(self.page.get_by_text("Esperando respuesta del servidor…")).to_be_visible()
        expect(self.page.locator('input[type="password"]')).to_have_count(0)
        pending.pop().fulfill(status=503, json={"code": "service_unavailable"})
        expect(self.page.get_by_text("El servicio no pudo completar la operación. Vuelve a intentarlo.")).to_be_visible()
        self.page.unroute("**/v1/cn-00", hold_case)
        self.open_case()
        expect(self.page.get_by_text("Asocia el documento sintético de Buin al expediente.")).to_be_visible()
        expect(self.page.get_by_role("button", name="Registrar inscripción")).to_be_enabled()

    def test_dossier_selects_parcel_before_requesting_access(self):
        self.page.goto(self.base + "#cn-00/checklist")
        role = self.page.get_by_label("Rol predial")
        login = self.page.locator('input[type="password"]')
        expect(role).to_have_attribute("type", "text")
        expect(login).to_have_count(0)
        unregistered = environ.get("FOJASIA_E2E_PARCEL_ROLE", "223-554").replace("-", "")
        role.fill(unregistered)
        role.press("Enter")
        expect(self.page.get_by_text(f"El piloto no tiene un expediente para el rol {unregistered}.")).to_be_visible()
        expect(login).to_have_count(0)
        self.assertEqual(self.opened, [])

        for value in ("12345", "123-45"):
            role.fill(value)
            self.page.get_by_role("button", name="Buscar expediente").click()
            expect(login).to_have_count(0)
            expect(self.page.get_by_role("link", name="Ver ficha de ejemplo")).to_be_focused()
            expect(self.page.get_by_role("heading", name="Rol 123-45 · Buin")).to_be_visible()
            self.assertEqual(self.opened, [])
            if value == "12345":
                self.page.get_by_role("button", name="Cambiar rol").click()
                expect(role).to_be_focused()

        self.page.get_by_role("link", name="Área de trabajo").click()
        expect(self.page.get_by_role("heading", name="Área de trabajo")).to_be_visible()
        expect(login).to_have_count(0)
        self.page.go_back()
        expect(self.page.get_by_role("heading", name="Checklist", exact=True)).to_be_visible()
        self.open_case()
        expect(self.page.get_by_role("heading", name="Antecedentes del expediente")).to_be_visible()
        self.assertEqual(len(self.opened), 1)

    def test_review_proposal_shows_the_citation_and_pauses_when_unavailable(self):
        self.case["document"] = {"version": 1, "sha256": "a" * 64}
        plan = {"status": "proposed", "responsible": "gestor", "workflowVersion": 2, "action": "request_approval",
                "citation": {"quote": "Certificado sintético", "source": "Inscripción", "page": 1, "version": "a" * 64}}

        def proposal(route):
            self.assertEqual(route.request.method, "GET")
            route.fulfill(json=plan)

        self.page.route("**/v1/cn-00/propuesta", proposal)
        self.page.goto(self.base + "#cn-00/solicitud")
        self.open_case()
        self.page.get_by_role("button", name="Revisar propuesta del agente").click()
        expect(self.page.get_by_text("Certificado sintético", exact=True)).to_be_visible()
        expect(self.page.get_by_role("button", name="Solicitar aprobación")).to_be_enabled()
        plan.update(status="paused", action="review_sources", responsible="profesional", citation=None)
        self.page.get_by_role("button", name="Revisar propuesta del agente").click()
        expect(self.page.get_by_text("Propuesta en pausa", exact=True)).to_be_visible()
        expect(self.page.get_by_role("button", name="Solicitar aprobación")).to_be_disabled()

    def test_evidence_query_shows_versioned_citation_then_abstains(self):
        self.page.set_viewport_size({"width": 320, "height": 740})
        version = "d9559e571666580212495d473ff8c3ab9a0da270b42d61cc223b489404697385"
        quote = ("Certificado de prueba para CN-00. Revisar la inscripción y cotejar el rol "
                 "de la propiedad antes de solicitar el antecedente.")
        questions = iter(("certificado", "¿Está disponible el certificado de TGR?", "astronomía"))
        tgr_quote = "La consulta oficial de TGR confirmó la disponibilidad del certificado de deuda de contribuciones."
        tgr_url = "https://tgr.gob.cl/tramites-tgr/certificado-de-deuda-de-contribuciones/"

        def evidence(route):
            question = next(questions)
            self.assertEqual(route.request.method, "POST")
            self.assertEqual(route.request.post_data_json, {"question": question})
            if question == "certificado":
                route.fulfill(json={
                    "status": "review_required", "answer": "Fragmentos recuperados para revisión.",
                    "citations": [{"quote": quote, "source": "cn00-inscripcion", "page": 1, "version": version}],
                })
            elif "TGR" in question:
                route.fulfill(json={
                    "status": "review_required", "answer": "Fragmentos recuperados para revisión.",
                    "citations": [{
                        "quote": tgr_quote, "source": "Tesorería General de la República (TGR)",
                        "officialUrl": tgr_url, "page": None, "version": version,
                        "observedAt": "2026-12-19T08:47:26+00:00",
                    }],
                })
            else:
                route.fulfill(json={"status": "abstained", "answer": "Sin evidencia suficiente.", "citations": []})

        endpoint = f"**/v1/expedientes/{self.case['id']}/evidence-query"
        self.page.route(endpoint, evidence)
        self.page.goto(self.base + "#cn-00/evidencia")
        expect(self.page.get_by_role("heading", name="Buscar expediente")).to_be_visible()
        self.open_case()
        search = self.page.get_by_label("Pregunta sobre el expediente")
        submit = self.page.get_by_role("button", name="Consultar evidencia")
        search.fill("certificado")
        submit.click()
        expect(self.page.get_by_text("Revisión humana requerida", exact=True)).to_be_visible()
        expect(self.page.get_by_text(quote, exact=True)).to_be_visible()
        expect(self.page.get_by_text("cn00-inscripcion · pág. 1", exact=False)).to_be_visible()
        expect(self.page.get_by_text(version[:12], exact=True)).to_be_visible()
        search.fill("¿Está disponible el certificado de TGR?")
        submit.click()
        expect(self.page.get_by_text(tgr_quote, exact=False)).to_be_visible()
        expect(self.page.get_by_role("link", name="Tesorería General de la República (TGR)")).to_have_attribute(
            "href", tgr_url
        )
        expect(self.page.get_by_text("Recuperación extractiva · Evidencia institucional")).to_be_visible()
        expect(self.page.get_by_text("Consulta oficial", exact=False)).to_be_visible()
        expect(self.page.get_by_text("pág.", exact=False)).to_have_count(0)
        search.fill("astronomía")
        submit.click()
        expect(self.page.get_by_text("Abstención", exact=True)).to_be_visible()
        expect(self.page.get_by_text("Sin evidencia suficiente.", exact=False)).to_be_visible()
        expect(self.page.get_by_text(quote, exact=True)).to_have_count(0)
        self.assertEqual(list(questions), [])
        self.assertEqual(self.page.evaluate("document.documentElement.scrollWidth"), 320)

    def test_agent_tool_block_shows_reason_and_next_step_without_a_write(self):
        self.page.set_viewport_size({"width": 320, "height": 740})
        requests = []

        def block(route):
            requests.append(route.request.method)
            route.fulfill(json={"status": "blocked", "reason": "tool_not_allowed", "nextStep": "request_human_approval",
                                "externalExecutionAllowed": False})

        self.page.route("**/v1/cn-00/propuesta/bloqueo", block)
        self.page.goto(self.base + "#cn-00/solicitud")
        self.open_case()
        self.page.get_by_role("button", name="Comprobar bloqueo del agente").click()
        expect(self.page.get_by_text("Herramienta bloqueada", exact=True)).to_be_visible()
        expect(self.page.get_by_text("la decisión de aprobación corresponde", exact=False)).to_be_visible()
        expect(self.page.get_by_text("Revisa la propuesta y solicita aprobación", exact=False)).to_be_visible()
        self.assertEqual(requests, ["GET"])
        self.assertEqual(self.page.evaluate("document.documentElement.scrollWidth"), 320)

    def test_reception_shows_the_receipt_for_the_document_version_on_mobile(self):
        self.page.set_viewport_size({"width": 320, "height": 740})
        self.case.update(
            receptionStatus="received",
            approval={"status": "approved", "expiresAt": "2030-01-01T01:00:00Z", "eventId": "approval-event",
                      "workflowVersion": 2, "scopeSha256": "a" * 64, "destination": "synthetic:cn00-cbr"},
            review={"received_at": "2026-12-19T01:17:00Z"},
            document={"version": 2, "sha256": "a" * 64, "document_id": "doc-cn00"},
        )
        tx_hash = "0x" + "b" * 64
        result = {"status": "received", "document": {"version": 2, "sha256": "a" * 64},
                  "verification": {"status": "match", "chainId": 43113, "contractAddress": "0x" + "c" * 40,
                                   "txHash": tx_hash, "receipt": {"blockNumber": 123},
                                   "environment": "fuji-c-chain", "documentVersion": 2,
                                   "deploymentKind": "historical", "rpcProfileId": "fuji-c-chain"}}
        self.page.route("**/v1/cn-00/recepcion/evidencia", lambda route: route.fulfill(json=result))
        self.page.goto(self.base + "#cn-00/expediente")
        self.open_case()
        self.page.get_by_role("navigation", name="Etapas del expediente").get_by_role("link", name="Recepción", exact=True).click()
        expect(self.page.get_by_role("heading", name="Recepción manual")).to_be_visible(timeout=10_000)
        self.page.get_by_role("button", name="Comprobar registro en la red").click()
        expect(self.page.get_by_text("Confirmada en red de pruebas", exact=False)).to_be_visible(timeout=10_000)
        expect(self.page.get_by_text("Versión documental", exact=False)).to_be_visible()
        reception = self.page.get_by_role("heading", name="Recepción manual").locator("xpath=ancestor::section[1]")
        audit = reception.locator(":scope > details.audit-disclosure > summary")
        expect(audit).to_have_count(1)
        expect(audit).to_have_text("Detalles de auditoría")
        audit.click()
        expect(reception.get_by_text("Coincide", exact=True)).to_be_visible()
        expect(reception.get_by_text("Documento versión 2", exact=False)).to_be_visible()
        handoff = reception.locator('article[data-dimension="handoff"]')
        handoff.get_by_text("Detalles de auditoría", exact=True).click()
        expect(handoff.get_by_text("Versión 2", exact=False)).to_be_visible()
        handoff.get_by_text("Información técnica blockchain", exact=True).click()
        expect(handoff.locator("dd", has_text="fuji-c-chain").first).to_be_visible()
        expect(handoff.get_by_text("Despliegue histórico", exact=True)).to_be_visible()
        transaction = handoff.get_by_role("link", name="Ver transacción en Snowtrace (Fuji)")
        expect(transaction).to_have_attribute("href", f"https://testnet.snowtrace.io/tx/{tx_hash}")
        self.assertEqual(self.page.evaluate("document.documentElement.scrollWidth"), 320)
        result = {"status": "approval_required", "verification": {"status": "not_verifiable"}}
        self.page.get_by_role("button", name="Comprobar registro en la red").click()
        expect(self.page.get_by_text("La versión vigente requiere una recepción y aprobación asociadas.")).to_be_visible()
        expect(self.page.get_by_text("Coincide", exact=True)).to_have_count(0)
        expect(transaction).to_have_count(0)
        result = {"status": "received", "document": {"version": 2, "sha256": "a" * 64},
                  "verification": {"status": "not_verifiable"}}
        self.page.get_by_role("button", name="Comprobar registro en la red").click()
        expect(self.page.get_by_text("No verificable", exact=True)).to_be_visible()
        expect(transaction).to_have_count(0)

    def test_property_role_filters_only_the_authenticated_property_list(self):
        role = environ.get("FOJASIA_E2E_PARCEL_ROLE", "223-554")
        self.assertIsNotNone(re.fullmatch(r"[1-9][0-9]{0,5}-[1-9][0-9]{0,5}", role))
        block, lot = map(int, role.split("-"))
        compact_role = role.replace("-", "")
        requests = []

        def list_properties(route):
            requests.append((route.request.method, route.request.headers.get("authorization")))
            route.fulfill(json={"properties": [
                {"id": "target", "commune": "Comuna de prueba", "block": block, "lot": lot,
                 "active": False, "latest": None, "alerts": []},
                {"id": "other", "commune": "Otra comuna de prueba", "block": 800000, "lot": 800001,
                 "active": False, "latest": None, "alerts": []},
            ]})

        self.page.route("**/v1/cn-00/mis-propiedades", list_properties)
        self.page.goto(self.base + "#mis-propiedades")
        access = self.page.locator('input[type="password"]')
        field = self.page.get_by_label("Rol predial")
        expect(access).to_have_count(0)
        expect(field).to_have_count(0)
        self.follow_workspace_link("b" * 43)
        expect(self.page.get_by_text("El enlace de acceso venció o ya se usó.", exact=False)).to_be_visible()
        expect(access).to_have_count(0)
        self.assertEqual(requests, [])

        self.open_case()
        expect(field).to_be_visible()
        target = self.page.get_by_role("heading", name="Comuna de prueba", exact=True)
        other = self.page.get_by_role("heading", name="Otra comuna de prueba", exact=True)
        expect(other).to_be_visible()
        for candidate in (compact_role, role):
            field.fill(candidate)
            self.page.get_by_role("button", name="Filtrar predios").click()
            expect(target).to_be_visible()
            expect(other).to_have_count(0)

        field.fill("999999-999998")
        self.page.get_by_role("button", name="Filtrar predios").click()
        expect(self.page.get_by_text("Ningún predio autorizado coincide con ese rol.")).to_be_visible()
        self.page.get_by_role("button", name="Quitar filtro").click()
        expect(target).to_be_visible()
        expect(other).to_be_visible()
        self.assertEqual(requests, [("GET", "Bearer local-browser-fixture")])

    def test_properties_load_the_persisted_notice_when_reopened(self):
        state = {"active": False, "notice": False, "reads": 0, "writes": 0}
        old = {"amount_clp": 70_000_000, "period": "2026-07-01"}
        new = {"amount_clp": 75_000_000, "period": "2026-12-01", "source": "Adaptador sintético"}

        def list_properties(route):
            state["reads"] += 1
            route.fulfill(json={"properties": [{"id": "parcel", "commune": "Buin", "block": 123, "lot": 45,
                                                "active": state["active"], "latest": new if state["notice"] else None,
                                                "alerts": [{"previous": old, "current": new, "next_step": "Solicitar revisión"}]
                                                if state["notice"] else []}]})

        def follow(route):
            self.assertEqual(route.request.method, "PUT")
            state["writes"] += 1
            state["active"] = route.request.post_data_json["active"]
            route.fulfill(json={"active": state["active"]})

        self.page.route("**/v1/cn-00/mis-propiedades", list_properties)
        self.page.route("**/v1/cn-00/mis-propiedades/parcel/seguimiento", follow)
        self.page.goto(self.base + "#mis-propiedades")
        expect(self.page.get_by_role("heading", name="Mis propiedades", exact=True)).to_be_visible()
        self.assertEqual(state["reads"], 0)
        self.open_case()
        self.page.get_by_role("button", name="Activar seguimiento").click()
        expect(self.page.get_by_text("Seguimiento activo", exact=True)).to_be_visible()
        self.page.get_by_role("link", name="Área de trabajo").click()
        state["notice"] = True
        self.page.get_by_role("link", name="Propiedades", exact=True).click()
        expect(self.page.get_by_text("Cambio de avalúo · Simulación")).to_have_count(1)
        expect(self.page.get_by_text("julio de 2026", exact=False)).to_be_visible()
        expect(self.page.get_by_text("diciembre de 2026", exact=False)).to_have_count(2)
        self.assertEqual(state["writes"], 1)

    def test_institutional_sources_show_their_observed_modes_after_access(self):
        self.page.goto(self.base + "#cn-00/solicitud")
        expect(self.page.get_by_role("heading", name="Fuentes y solicitud")).to_be_visible()
        self.open_case()
        expect(self.page.get_by_role("heading", name="Fuentes institucionales")).to_be_visible()
        expect(self.page.get_by_text("Lectura asistida", exact=True)).to_have_count(1)
        tgr = self.page.locator(".delivery-item").filter(has=self.page.get_by_role("link", name="TGR", exact=True))
        expect(tgr.get_by_text("Revisión asistida", exact=True)).to_be_visible()
        expect(tgr.get_by_text("Confirmación pendiente del certificado.", exact=True)).to_be_visible()
        expect(self.page.get_by_text("Intervención humana", exact=True)).to_be_visible()
        expect(self.page.get_by_role("link", name="SII", exact=True)).to_be_visible()
        expect(self.page.get_by_role("button", name="Solicitar aprobación")).to_be_disabled()

    def test_agent_browser_action_labels_simulation_and_clears_previous_result_on_failure(self):
        self.case["browserLookup"] = True
        responses = iter((
            {"status": "ok", "amountClp": 12_345_678, "observedAt": "2026-12-19T09:00:00Z"},
            {"status": "source_unavailable"},
        ))

        def preview(route):
            self.assertEqual(route.request.method, "POST")
            self.assertIsNone(route.request.post_data)
            route.fulfill(json=next(responses))

        self.page.route("**/v1/cn-00/fuentes/prueba", preview)
        self.page.goto(self.base + "#cn-00/solicitud")
        self.open_case()
        action = self.page.get_by_role("button", name="Consultar fuente de prueba con el agente")
        action.click()
        expect(self.page.get_by_text("Simulación · Portal ficticio SII")).to_be_visible()
        expect(self.page.get_by_text("12.345.678", exact=False)).to_be_visible()
        action.click()
        expect(self.page.get_by_text("La fuente de prueba no está disponible", exact=False)).to_be_visible()
        expect(self.page.get_by_text("12.345.678", exact=False)).to_have_count(0)

    def test_approval_history_names_rejection_and_keeps_its_document_version(self):
        self.page.set_viewport_size({"width": 320, "height": 740})
        self.case["timeline"] = [
            {"kind": "approval.decided", "state": "rejected", "at": "2026-12-19T01:19:00Z", "role": "aprobador",
             "documentVersion": 2, "simulated": True, "destination": "synthetic:cn00-cbr"},
            {"kind": "approval.decided", "state": "approved", "at": "2026-12-19T01:25:00Z", "role": "aprobador",
             "documentVersion": 3, "simulated": True, "destination": "synthetic:cn00-cbr"},
        ]
        self.page.goto(self.base + "#cn-00/aprobacion")
        self.open_case()
        rejected = self.page.locator(".timeline-list li").filter(has_text="Solicitud rechazada")
        expect(rejected.get_by_text("Versión del documento 2")).to_be_visible()
        expect(rejected.get_by_text("Aprobador", exact=False)).to_be_visible()
        expect(rejected.get_by_text("Simulación", exact=True)).to_be_visible()
        rejected.get_by_text("Destino técnico", exact=True).click()
        expect(rejected.get_by_text("synthetic:cn00-cbr", exact=True)).to_be_visible()
        expect(self.page.locator(".timeline-list li").first.get_by_text("Solicitud aprobada", exact=True)).to_be_visible()
        self.assertEqual(self.page.evaluate("document.documentElement.scrollWidth"), 320)

    def test_approval_timeline_and_fuji_show_the_server_evidence(self):
        digest = "a" * 64
        transaction = "0x" + "b" * 64
        copy = b'{"version": 2}'
        copy_digest = sha256(copy).hexdigest()
        verification_requests = iter((digest, copy_digest, digest))
        confirmed = True
        self.case.update(approval={"status": "pending", "expiresAt": "2030-01-01T01:00:00Z",
                                   "eventId": "approval-event", "workflowVersion": 2, "scopeSha256": digest,
                                   "destination": "synthetic:cn00-cbr"},
                         review={"manifest_sha256": digest},
                         timeline=[{"kind": "approval.requested", "at": "2026-12-19T01:17:00Z", "role": "gestor"}])

        def verify(route):
            candidate = route.request.post_data_json["sha256"]
            self.assertEqual(candidate, next(verification_requests))
            if not confirmed:
                route.fulfill(json={"status": "not_verifiable", "reason": "REGISTRATION_PENDING"})
                return
            route.fulfill(json={"status": "match" if candidate == digest else "mismatch",
                                "chainId": 43113, "contractAddress": "0x" + "c" * 40,
                                "txHash": transaction, "receipt": {"blockNumber": 123},
                                "environment": "fuji-c-chain", "documentVersion": 1,
                                "deploymentKind": "institutional", "rpcProfileId": "fuji-fojasia-institutional"})

        self.page.route("**/v1/cn-00/verify", verify)
        self.page.goto(self.base + "#cn-00/aprobacion")
        self.open_case()
        expect(self.page.get_by_role("heading", name="Bandeja de aprobación")).to_be_visible()
        expect(self.page.get_by_role("button", name="Rechazar")).to_be_disabled()
        expect(self.page.get_by_text("Solicitud en revisión", exact=True)).to_be_visible()
        self.page.get_by_role("link", name="Verificar evidencia").click()
        with self.page.expect_response("**/v1/cn-00/verify"):
            self.page.get_by_role("button", name="Verificar original").click()
        expect(self.page.get_by_text("Coincide", exact=True)).to_be_visible(timeout=10_000)
        proof = self.page.get_by_role("heading", name="Verificar evidencia", exact=True).locator("xpath=ancestor::section[1]")
        proof.get_by_text("Detalles de auditoría blockchain", exact=True).click()
        integrity = proof.locator('article[data-dimension="integrity"]')
        integrity.get_by_text("Información técnica blockchain", exact=True).click()
        expect(integrity.get_by_text("Despliegue institucional", exact=True)).to_be_visible()
        expect(integrity.locator("code", has_text=transaction)).to_be_visible()
        self.page.get_by_label("Copia del manifiesto").set_input_files(
            {"name": "copia.json", "mimeType": "application/json", "buffer": copy})
        self.page.get_by_role("button", name="Verificar copia en la red de pruebas").click()
        expect(self.page.get_by_text("No coincide", exact=True)).to_be_visible()
        proof.get_by_text("Detalles de auditoría blockchain", exact=True).click()
        integrity = proof.locator('article[data-dimension="integrity"]')
        integrity.get_by_text("Información técnica blockchain", exact=True).click()
        expect(integrity.locator("code", has_text=transaction)).to_be_visible()
        confirmed = False
        self.page.get_by_role("button", name="Verificar original").click()
        expect(self.page.get_by_text("No verificable", exact=True)).to_be_visible()
        expect(proof.locator("p[role='status'] + p")).to_have_text("Pendiente de confirmación.")
        expect(self.page.get_by_text("Evidencia no registrada.", exact=True)).to_have_count(0)
        expect(self.page.get_by_text("No coincide", exact=True)).to_have_count(0)
        expect(proof.locator("code", has_text=transaction)).to_have_count(0)
        self.assertEqual(list(verification_requests), [])

    def test_stage_navigation_and_approval_fit_a_narrow_viewport(self):
        self.page.set_viewport_size({"width": 320, "height": 740})
        self.case["approval"] = {"status": "pending", "expiresAt": "2030-01-01T01:00:00Z",
                                 "eventId": "approval-event", "workflowVersion": 2,
                                 "scopeSha256": "a" * 64, "destination": "synthetic:cn00-cbr"}
        self.page.goto(self.base + "#cn-00/checklist")
        self.open_case()
        expect(self.page.get_by_text("Formulario iniciado", exact=True)).to_be_visible()
        nav = self.page.get_by_role("navigation", name="Etapas del expediente")
        expect(nav.get_by_role("link")).to_have_count(8)
        nav.get_by_role("link", name="Aprobación").click()
        expect(self.page.get_by_role("heading", name="Bandeja de aprobación")).to_be_visible()
        expect(self.page.get_by_role("button", name="Aprobar")).to_be_disabled()
        self.assertEqual(self.page.evaluate("document.documentElement.scrollWidth"), 320)


if __name__ == "__main__":
    unittest.main()
