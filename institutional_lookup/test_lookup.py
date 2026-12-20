import json
import os
from base64 import b64decode
from datetime import UTC, datetime
from pathlib import Path
from struct import unpack
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase, skipUnless
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from playwright.async_api import async_playwright

from .api import create_app
from .flows import (CATALOG, SII_PREVIEW, SII_SIMPLE_PDF_URL, TGR_PREVIEW, LookupStopped, Result, SiiCertificateForm, check_tgr_access,
                    intercept, lookup, portal_preview, wait_for_outcome)

PARCEL = {"commune": "El Bosque", "block": 9001, "lot": 42}
TOKEN = "test-token"


class WaitTests(IsolatedAsyncioTestCase):
    async def test_accepts_a_result_that_takes_more_than_nine_seconds(self):
        elapsed = 0.0

        async def sleep(interval):
            nonlocal elapsed
            elapsed += interval

        async def check():
            return {"amount_clp": 10} if elapsed >= 12 else None

        clock = SimpleNamespace(get_running_loop=lambda: SimpleNamespace(time=lambda: elapsed), sleep=sleep)
        with patch("institutional_lookup.flows.asyncio", clock):
            self.assertEqual(await wait_for_outcome(check), {"amount_clp": 10})


class ContractTests(TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {
            "FOJASIA_LOOKUP_TOKEN": TOKEN, "FOJASIA_LOOKUP_LIVE": "",
        })
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(create_app(), headers={"Authorization": f"Bearer {TOKEN}"})
        self.addCleanup(self.client.close)
        self.sii = "/v1/lookups/sii/assessment"

    def test_unauthenticated_unknown_invalid_and_live_disabled_do_not_launch(self):
        with patch("institutional_lookup.api.lookup", new_callable=AsyncMock) as run:
            self.assertEqual(self.client.post(self.sii, headers={"Authorization": ""}, json={
                "fields": PARCEL,
            }).status_code, 401)
            self.assertEqual(self.client.post("/v1/lookups/sii/export", json={
                "fields": PARCEL,
            }).status_code, 404)
            invalid = self.client.post(self.sii, json={
                "fields": {**PARCEL, "lot": -42, "url": "https://invalid.example"},
            })
            self.assertEqual(invalid.status_code, 422)
            self.assertEqual(invalid.json(), {"detail": "invalid_fields"})
            self.assertEqual(self.client.post(self.sii, json={
                "fields": PARCEL, "mode": "live",
            }).status_code, 403)
            run.assert_not_awaited()

    def test_uses_same_flow_for_repeated_requests(self):
        key = ("sii", "assessment")
        with patch("institutional_lookup.api.lookup", new_callable=AsyncMock) as run:
            run.return_value = Result(
                institution=key[0], operation=key[1], flow_version="1",
                mode="fixture", status="ok", observed_at=datetime.now(UTC),
                source_url=CATALOG[key].url, amount_clp=12_345_678,
            )
            for fields in (PARCEL, {**PARCEL, "lot": 43}):
                response = self.client.post(self.sii, json={"fields": fields})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers["Cache-Control"], "no-store")
                self.assertEqual(response.json()["mode"], "fixture")
                self.assertIsNone(response.json()["period"])
            self.assertEqual([call.args[0] for call in run.await_args_list], [key, key])
            self.assertEqual([call.args[1].lot for call in run.await_args_list], [42, 43])

    def test_enabled_live_is_explicit_and_scoped_by_operation(self):
        with patch.dict(os.environ, {"FOJASIA_LOOKUP_LIVE": "sii/assessment"}):
            with TestClient(create_app(), headers={"Authorization": f"Bearer {TOKEN}"}) as client:
                key = ("sii", "assessment")
                with patch("institutional_lookup.api.lookup", new_callable=AsyncMock) as run:
                    run.return_value = Result(
                        institution=key[0], operation=key[1], flow_version="1",
                        mode="live", status="manual_required", observed_at=datetime.now(UTC),
                        source_url=CATALOG[key].url,
                    )
                    self.assertEqual(client.post(self.sii, json={
                        "mode": "live", "fields": PARCEL,
                    }).json()["status"], "manual_required")
                    self.assertEqual(client.post("/v1/lookups/tgr/contribution-debt", json={
                        "mode": "live", "fields": {**PARCEL, "region": 13},
                    }).status_code, 403)
                    self.assertEqual(run.await_args.args[2], "live")
                    self.assertTrue(run.await_args.kwargs["sandbox_fixture"])

    def test_token_file_takes_precedence_over_environment_token(self):
        with TemporaryDirectory() as directory:
            token_file = Path(directory) / "token"
            token_file.write_bytes(b"private-fixture-token\n")
            with patch.dict(os.environ, {"FOJASIA_LOOKUP_TOKEN_FILE": str(token_file)}):
                with TestClient(create_app()) as client:
                    for supplied, status in ((TOKEN, 401), ("private-fixture-token", 404)):
                        response = client.post("/v1/lookups/sii/unknown",
                                               json={"fields": PARCEL}, headers={"Authorization": f"Bearer {supplied}"})
                        self.assertEqual(response.status_code, status)


    def test_progress_endpoint_preserves_private_auth_and_mode_policy(self):
        with patch("institutional_lookup.api.lookup", new_callable=AsyncMock) as run:
            for operation, fields in (("sii/assessment/progress", PARCEL),
                                      ("sii/assessment/certificate-progress", PARCEL),
                                      ("tgr/contribution-debt/certificate-progress", PARCEL | {"region": 13}),
                                      ("cbr-buin/property-index/progress", {"foja": 1, "number": 2, "year": 2026})):
                url = f"/v1/lookups/{operation}"
                request = {"fields": fields}
                self.assertEqual(self.client.post(url, headers={"Authorization": ""}, json=request).status_code, 401)
                self.assertEqual(self.client.post(url, json=request | {"mode": "live"}).status_code, 403)
            run.assert_not_awaited()

    def test_sii_certificate_use_is_accepted_only_by_the_certificate_route(self):
        use = {"institution": "REGISTRO CIVIL E IDENTIFICACION", "reason": "Verificacion"}
        request = {"fields": PARCEL | {"certificate_use": use}}
        with patch("institutional_lookup.api.lookup", new_callable=AsyncMock) as run:
            run.return_value = Result(institution="sii", operation="assessment", flow_version="3",
                                      mode="fixture", status="ok", observed_at=datetime.now(UTC),
                                      source_url=CATALOG[("sii", "assessment")].url, amount_clp=12_345_678)
            self.assertEqual(self.client.post(self.sii, json=request).status_code, 422)
            self.assertEqual(self.client.post(self.sii + "/progress", json=request).status_code, 422)
            self.assertEqual(self.client.post(self.sii + "/certificate-progress", json=request).status_code, 200)
            run.assert_awaited_once()
            self.assertEqual(run.await_args.args[1].certificate_use.model_dump(), use)


class PortalNetworkScopeTests(IsolatedAsyncioTestCase):
    async def test_live_scope_applies_to_resources_as_well_as_page_navigation(self):
        flow = CATALOG["sii", "assessment"]
        for url, allowed in ((flow.url, True), ("https://example.invalid/library.js", False),
                             ("https://www2.sii.cl:444/resource.js", False)):
            with self.subTest(url=url):
                route = SimpleNamespace(request=SimpleNamespace(url=url), abort=AsyncMock(), continue_=AsyncMock())
                await intercept(route, flow, "live")
                self.assertEqual(route.continue_.await_count, int(allowed))
                self.assertEqual(route.abort.await_count, int(not allowed))


@skipUnless(os.environ.get("FIA054_BROWSER_TESTS") == "1", "requires Chromium")
class PortalFixtureTests(IsolatedAsyncioTestCase):
    async def run_flow(self, institution, operation, **params):
        key = (institution, operation)
        return await lookup(key, CATALOG[key].model.model_validate(params), "fixture")

    async def test_sii_parses_the_matching_role_and_reuses_the_flow(self):
        found = await self.run_flow("sii", "assessment", **PARCEL)
        missing = await self.run_flow("sii", "assessment", **{**PARCEL, "lot": 43})
        self.assertEqual((found.status, found.amount_clp), ("ok", 12_345_678))
        self.assertIsNone(found.period)
        self.assertEqual(missing.status, "not_found")
        self.assertIsNone(missing.amount_clp)
        self.assertEqual(found.flow_version, missing.flow_version)

    async def test_sii_downloads_only_the_matching_simple_pdf_and_keeps_the_amount_on_failure(self):
        key = ("sii", "assessment")

        async def progress(stage, preview):
            pass

        for lot in (42, 44, 45):
            with self.subTest(lot=lot):
                documents = []
                form = CATALOG[key].model.model_validate(PARCEL | {"lot": lot})
                result = await lookup(key, form, "fixture", progress=progress, receive_certificate=documents.append)
                self.assertEqual((result.status, result.amount_clp), ("ok", 12_345_678))
                self.assertNotIn("certificate", result.model_dump(mode="json"))
                if lot == 42:
                    document, = documents
                    self.assertTrue(document.startswith(b"%PDF-"))
                    self.assertTrue(document.rstrip().endswith(b"%%EOF"))
                else:
                    self.assertEqual(documents, [])

    async def test_cbr_confirms_or_stops_before_submission_when_gated(self):
        for year, status in ((2021, "ok"), (2022, "manual_required"), (2023, "not_found")):
            with self.subTest(year=year):
                result = await self.run_flow("cbr-buin", "property-index", foja=9001, number=42, year=year)
                self.assertEqual(result.status, status)

    async def test_sii_public_view_returns_the_simple_pdf_without_using_the_download_form(self):
        key = ("sii", "assessment")
        for lot in (42, 45):
            with self.subTest(lot=lot):
                documents, requests = [], []

                async def progress(stage, preview):
                    pass

                async def record(route, flow, mode):
                    if route.request.method == "POST":
                        requests.append(route.request.url)
                    await intercept(route, flow, mode)

                form = SiiCertificateForm.model_validate(PARCEL | {"lot": lot, "view_only": True})
                with patch("institutional_lookup.flows.intercept", record):
                    result = await lookup(key, form, "fixture", progress=progress, receive_certificate=documents.append)
                self.assertEqual((result.status, result.amount_clp), ("ok", 12_345_678))
                self.assertEqual(requests, [SII_SIMPLE_PDF_URL])
                if lot == 42:
                    self.assertEqual(documents, [b64decode(Path(__file__).with_name("fixtures").joinpath("sii-simple-pdf.b64").read_bytes())])
                else:
                    self.assertEqual(documents, [])

    async def test_tgr_confirms_the_pdf_marker_without_exporting_the_payload(self):
        found = await self.run_flow("tgr", "contribution-debt", region=13, **PARCEL)
        missing = await self.run_flow("tgr", "contribution-debt", region=13, **{**PARCEL, "lot": 43})
        self.assertTrue(found.certificate_available)
        self.assertEqual(found.status, "ok")
        self.assertEqual(missing.status, "not_found")
        self.assertNotIn("JVBERi0", json.dumps(found.model_dump(mode="json")))

    async def test_tgr_relays_the_fixture_pdf_only_to_the_private_consumer(self):
        key = ("tgr", "contribution-debt")
        form = CATALOG[key].model.model_validate(PARCEL | {"region": 13})
        documents = []

        async def observe(stage, image):
            pass

        result = await lookup(key, form, "fixture", progress=observe, receive_certificate=documents.append)
        self.assertEqual(result.status, "ok")
        document, = documents
        self.assertTrue(document.startswith(b"%PDF-"))
        self.assertTrue(document.rstrip().endswith(b"%%EOF"))
        self.assertNotIn("certificate", result.model_dump(mode="json"))

    async def test_tgr_distinguishes_official_viewer_and_email_from_an_external_document(self):
        key = ("tgr", "contribution-debt")
        documents = []
        requests = []

        async def observe(stage, image):
            pass

        async def record(route, flow, mode):
            requests.append((route.request.method, route.request.url))
            await intercept(route, flow, mode)

        with patch("institutional_lookup.flows.intercept", record):
            found = await lookup(key, CATALOG[key].model.model_validate(PARCEL | {"region": 13, "lot": 44}),
                                 "fixture", progress=observe, receive_certificate=documents.append)
            rejected = await self.run_flow(*key, **(PARCEL | {"region": 13, "lot": 45}))
        self.assertEqual(found.status, "ok")
        self.assertTrue(found.certificate_available)
        self.assertTrue(found.certificate_email_offered)
        self.assertEqual(documents, [])
        self.assertEqual(rejected.status, "not_found")
        self.assertIsNone(rejected.certificate_email_offered)
        self.assertTrue(all(method == "GET" for method, _ in requests))
        self.assertNotIn("JVBERi0", json.dumps(found.model_dump(mode="json")))

    async def test_tgr_prepares_the_search_without_submitting_it(self):
        key = ("tgr", "contribution-debt")
        form = CATALOG[key].model.model_validate(PARCEL | {"region": 13, "prepare_only": True})
        stages, documents = [], []

        async def observe(stage, _image):
            stages.append(stage)

        result = await lookup(key, form, "fixture", progress=observe, receive_certificate=documents.append)
        self.assertEqual((result.status, result.review_reason), ("manual_required", "awaiting_search"))
        self.assertEqual(stages, ["portal", "form"])
        self.assertIsNone(result.certificate_available)
        self.assertEqual(documents, [])

    async def test_each_portal_emits_its_own_page_and_form_before_returning_the_result(self):
        portal_images = []
        for key, fields in ((('sii', 'assessment'), PARCEL), (('tgr', 'contribution-debt'), PARCEL | {'region': 13}),
                            (('cbr-buin', 'property-index'), {'foja': 9001, 'number': 42, 'year': 2021})):
            with self.subTest(key=key):
                milestones = []

                async def observe(stage, image):
                    milestones.append((stage, image))

                result = await lookup(key, CATALOG[key].model.model_validate(fields), "fixture", progress=observe)
                self.assertEqual((result.institution, result.status), (key[0], "ok"))
                self.assertEqual([step for step, _ in milestones], ["portal", "form", "waiting"])
                for _, encoded in milestones[:2]:
                    png = b64decode(encoded, validate=True)
                    self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
                    self.assertEqual(unpack(">II", png[16:24]), (920, 444))
                    self.assertLessEqual(len(png), 48 * 1024)
                self.assertNotEqual(milestones[0][1], milestones[1][1])
                self.assertIsNone(milestones[2][1])
                portal_images.append(milestones[0][1])
        self.assertEqual(len(set(portal_images)), 3)

    async def test_preview_omits_form_values_urls_messages_and_overlays(self):
        async with async_playwright() as driver:
            browser = await driver.chromium.launch()
            try:
                page = await browser.new_page()
                html = '<h1>Certificado de deuda de contribuciones</h1><input value="ROL-PRIVADO">'
                await page.set_content(html)
                expected = await portal_preview(page, "portal", TGR_PREVIEW)
                self.assertTrue(expected.startswith("iVBOR"))
                await page.set_content(html + '<a href="https://tgr.gob.cl/?rol=DESCONOCIDO">DATOS OCULTOS</a>'
                                       '<p style="position:fixed;inset:0;pointer-events:none">MONTO-PRIVADO</p>')
                self.assertEqual(await portal_preview(page, "portal", TGR_PREVIEW), expected)
                await page.set_content('<h1>Respuesta con datos del contribuyente</h1>')
                self.assertIsNone(await portal_preview(page, "portal", TGR_PREVIEW))
                await page.set_content('<h1>Consulta de avalúo fiscal</h1><input id="comunaR" value="COMUNA-PRIVADA">'
                                       '<input id="rolR" value="MANZANA-PRIVADA"><input id="nroR" value="PREDIO-PRIVADO">')
                masked = await portal_preview(page, "form", SII_PREVIEW)
                self.assertTrue(masked.startswith("iVBOR"))
                await page.locator("#rolR").fill("OTRO-ROL")
                self.assertEqual(await portal_preview(page, "form", SII_PREVIEW), masked)
            finally:
                await browser.close()

    async def test_tgr_stops_before_the_form_when_the_portal_requires_verification(self):
        requests = []

        async def serve_access_check(route, flow, mode):
            requests.append((route.request.method, route.request.url))
            await route.fulfill(
                status=202,
                content_type="text/html",
                body="<noscript>To continue, verify that you're not a robot.</noscript>",
            )

        with patch("institutional_lookup.flows.intercept", serve_access_check):
            result = await self.run_flow("tgr", "contribution-debt", region=13, **PARCEL)
        self.assertEqual(requests, [("GET", CATALOG["tgr", "contribution-debt"].url)])
        self.assertEqual(result.status, "manual_required")
        self.assertEqual(result.review_reason, "access_verification")
        self.assertIsNone(result.certificate_available)

    async def test_tgr_recognizes_a_visible_denial_alongside_the_browser_notice(self):
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            try:
                page = await browser.new_page()
                await page.set_content('<p>Internet Explorer 8 es incompatible con esta página.</p>'
                                       '<p id="response" hidden>La solicitud fue denegada<br>'
                                       'por controles de seguridad.</p>')
                await check_tgr_access(page)
                await page.locator("#response").evaluate("element => { element.hidden = false; }")
                with self.assertRaises(LookupStopped) as stopped:
                    await check_tgr_access(page)
                self.assertEqual(stopped.exception.status, "manual_required")
                self.assertEqual(stopped.exception.review_reason, "request_denied")
            finally:
                await browser.close()
