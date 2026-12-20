from contextlib import contextmanager
from http.client import HTTPConnection
import json
import socket
from threading import Thread
import unittest
from unittest.mock import Mock, patch
from uuid import UUID

import uvicorn

from institutional_lookup.api import create_app
from . import browser_lookup
from .browser_lookup import (AssessmentQuery, PublicParcelCache, assessment_with_progress, authorized_case_assessment, authorized_parcel,
                             authorized_tgr_parcel, fixture_lookup, live_assessment,
                             live_tgr_certificate, public_parcel, tgr_with_progress)
from .case_agent import build_agent
from .tgr_evidence import OFFICIAL_URL
from .test_workflow_plan import CASE, DOCUMENT, HIT, NOW


@contextmanager
def lookup_service():
    with patch.dict("os.environ", {"FOJASIA_LOOKUP_TOKEN": "a" * 40,
                                   "FOJASIA_LOOKUP_TOKEN_FILE": "", "FOJASIA_LOOKUP_LIVE": ""}):
        app = create_app()
    server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False))
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]
        worker = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        worker.start()
        try:
            yield lambda: HTTPConnection("127.0.0.1", port, timeout=15)
        finally:
            server.should_exit = True
            worker.join(timeout=20)


class CaseAgentTests(unittest.TestCase):
    def test_public_scope_uses_the_requested_commune_and_role(self):
        for commune, role, expected in (
            ("Otra comuna", "123-45", {"commune": "OTRA COMUNA", "block": 123, "lot": 45}),
            ("Mostazal", "00123-045", {"commune": "SAN FRANCISCO DE MOSTAZAL", "block": 123, "lot": 45}),
            ("San Francisco  de Mostazal", "2-104", {"commune": "SAN FRANCISCO DE MOSTAZAL", "block": 2, "lot": 104}),
            ("Otra comuna", "12345", None),
            ("Otra comuna", "0-45", None),
            ("Otra comuna", "45-0", None),
        ):
            with self.subTest(commune=commune, role=role):
                self.assertEqual(public_parcel(AssessmentQuery(commune=commune, role=role)), expected)

    def test_public_cache_reuses_a_recent_live_response(self):
        parcel = {"commune": "Comuna de prueba", "block": 123, "lot": 45}
        reader = Mock(return_value={"status": "ok", "mode": "live", "amountClp": 12345})
        self.now = 100
        cache = PublicParcelCache(reader, clock=lambda: self.now)
        self.assertEqual(cache.lookup(parcel)["amountClp"], 12345)
        self.assertEqual(cache.lookup(parcel)["mode"], "live")
        reader.assert_called_once_with(parcel)
        self.now += 120
        cache.lookup(parcel)
        self.assertEqual(reader.call_count, 2)

    def test_role_matches_only_the_grant_for_the_specific_actor_and_commune(self):
        actor = UUID(int=1)
        grant = {"actor_id": str(actor), "commune": "Comuna de prueba", "block": 123, "lot": 45}
        for role in ("12345", "123-45", "0123-045"):
            query = AssessmentQuery(commune="comuna de prueba", role=role)
            self.assertEqual(authorized_parcel(json.dumps([grant]), actor, query),
                             {"commune": "Comuna de prueba", "block": 123, "lot": 45})
            self.assertIsNone(authorized_parcel(json.dumps([grant]), UUID(int=2), query))
        ambiguous = AssessmentQuery(commune=grant["commune"], role="12345")
        self.assertIsNone(authorized_parcel(json.dumps([grant, grant | {"block": 12, "lot": 345}]), actor, ambiguous))
        other = AssessmentQuery(commune="Otra comuna", role="123-45")
        self.assertIsNone(authorized_parcel(json.dumps([grant]), actor, other))

    def test_assessment_passes_only_the_authorized_parcel_and_keeps_live_status(self):
        parcel = {"commune": "Comuna de prueba", "block": 123, "lot": 45}
        response = Mock(status=200)
        connection = Mock()
        connection.getresponse.return_value = response
        read_assessment = lambda fields: live_assessment("service-token", fields, connect=lambda: connection)
        agent = build_agent(Mock(), Mock(), read_assessment)
        payload = {"institution": "sii", "operation": "assessment", "mode": "live", "observed_at": NOW.isoformat(),
                   "flow_version": "2", "source_url": "https://www2.sii.cl/vicana/Menu/ConsultarAntecedentesSC"}
        for item, expected in (({"status": "ok", "amount_clp": 12345}, "ok"),
                               ({"status": "ok", "amount_clp": 0}, "ok"),
                               ({"status": "not_found"}, "not_found"),
                               ({"status": "manual_required"}, "manual_required"),
                               ({"status": "layout_changed"}, "layout_changed"),
                               ({"status": "ok", "source_url": "https://invalid.example", "amount_clp": 1}, "source_unavailable"),
                               ({"status": "ok", "mode": "fixture", "amount_clp": 12345}, "source_unavailable")):
            response.read.return_value = json.dumps(payload | item).encode()
            result = agent("assessment", case=CASE, parcel=parcel)
            self.assertEqual(result["mode"], "live")
            self.assertEqual(result["status"], expected)
            if expected == "ok":
                self.assertEqual(result["flowVersion"], "2")
                self.assertIsNone(result["period"])
        method, url, body, headers = connection.request.call_args.args
        self.assertEqual((method, url), ("POST", "/v1/lookups/sii/assessment"))
        self.assertEqual(json.loads(body), {"mode": "live", "fields": parcel})
        self.assertEqual(headers["Authorization"], "Bearer service-token")

    def test_case_assessment_requires_a_unique_grant_bound_to_case_and_actor(self):
        organization, case, actor = UUID(int=1), UUID(int=2), UUID(int=3)
        parcel = {"commune": "Comuna de prueba", "block": 123, "lot": 45}
        grant = parcel | {"organization_id": str(organization), "case_id": str(case), "actor_id": str(actor)}
        config = json.dumps([grant])
        self.assertEqual(authorized_case_assessment(config, organization, case, actor), parcel)
        for scope in ((UUID(int=4), case, actor), (organization, UUID(int=4), actor),
                      (organization, case, UUID(int=4))):
            self.assertIsNone(authorized_case_assessment(config, *scope))
        self.assertIsNone(authorized_case_assessment(json.dumps([grant, grant]), organization, case, actor))

    def test_certificate_use_is_forwarded_only_to_the_certificate_endpoint(self):
        organization, case, actor = UUID(int=1), UUID(int=2), UUID(int=3)
        parcel = {"commune": "Paine", "block": 123, "lot": 45}
        certificate_use = {"institution": "REGISTRO CIVIL E IDENTIFICACION", "reason": "Verificacion"}
        grant = parcel | {"organization_id": str(organization), "case_id": str(case), "actor_id": str(actor),
                          "certificate_use": certificate_use}
        fields = authorized_case_assessment(json.dumps([grant]), organization, case, actor)
        connection = Mock()
        connection.getresponse.return_value = Mock(status=503)
        for certificate, endpoint, expected in (
            (False, "progress", parcel),
            (True, "certificate-progress", parcel | {"certificate_use": certificate_use}),
        ):
            with self.subTest(certificate=certificate):
                assessment_with_progress("service-token", fields, Mock(), certificate=certificate,
                                         connect=lambda: connection)
                _, url, body, _ = connection.request.call_args.args
                self.assertEqual(url, f"/v1/lookups/sii/assessment/{endpoint}")
                self.assertEqual(json.loads(body)["fields"], expected)

    def test_assessment_progress_uses_previous_reader_only_if_stream_route_is_missing(self):
        first, second = Mock(), Mock()
        first.getresponse.return_value = Mock(status=404)
        second.getresponse.return_value = Mock(status=200, read=Mock(return_value=json.dumps({
            "institution": "sii", "operation": "assessment", "mode": "live", "observed_at": NOW.isoformat(),
            "flow_version": "2", "source_url": "https://www2.sii.cl/vicana/Menu/ConsultarAntecedentesSC",
            "status": "ok", "amount_clp": 123,
        }).encode()))
        progress = Mock()
        connect = Mock(side_effect=[first, second])
        result = assessment_with_progress("service-token", {"commune": "El Bosque", "block": 90, "lot": 42},
                                          progress, connect=connect)
        self.assertEqual((result["status"], result["amountClp"]), ("ok", 123))
        self.assertEqual(first.request.call_args.args[1], "/v1/lookups/sii/assessment/progress")
        self.assertEqual(second.request.call_args.args[1], "/v1/lookups/sii/assessment")
        progress.assert_not_called()

        first.getresponse.return_value = Mock(status=503)
        unavailable = Mock(return_value=first)
        self.assertEqual(assessment_with_progress("service-token", {}, progress, connect=unavailable)["status"],
                         "source_unavailable")
        unavailable.assert_called_once_with()

    def test_assessment_graph_only_downloads_the_pdf_for_the_private_task(self):
        with lookup_service() as connect:
            def read(parcel, progress, *, certificate=False):
                return browser_lookup.fixture_assessment_progress("a" * 40, progress, connect=connect,
                                                                  certificate=certificate)

            agent = build_agent(Mock(), Mock(), read)
            plain = agent("assessment", case=CASE, parcel={}, progress=Mock())
            document = agent("assessment_certificate", case=CASE, parcel={}, progress=Mock())
        self.assertNotIn("certificate", plain)
        self.assertEqual(plain["amountClp"], document["amountClp"])
        self.assertTrue(document["certificate"].startswith(b"%PDF-"))

    def test_tgr_loads_one_grant_for_the_authenticated_case_and_actor(self):
        organization, case, actor = UUID(int=1), UUID(int=2), UUID(int=3)
        parcel = {"region": 13, "commune": "Comuna de prueba", "block": 123, "lot": 45}
        grant = parcel | {"organization_id": str(organization), "case_id": str(case), "actor_id": str(actor)}
        config = json.dumps([grant])
        self.assertEqual(authorized_tgr_parcel(config, organization, case, actor), parcel)
        for scope in ((UUID(int=4), case, actor), (organization, UUID(int=4), actor),
                      (organization, case, UUID(int=4))):
            with self.subTest(scope=scope):
                self.assertIsNone(authorized_tgr_parcel(config, *scope))
        self.assertIsNone(authorized_tgr_parcel(json.dumps([grant, grant | {"lot": 46}]), organization, case, actor))

    def test_tgr_agent_calls_only_the_private_reader_and_validates_the_receipt(self):
        parcel = {"region": 13, "commune": "Comuna de prueba", "block": 123, "lot": 45}
        response = Mock(status=200)
        connection = Mock()
        connection.getresponse.return_value = response
        read_tgr = lambda fields: live_tgr_certificate("service-token", fields, connect=lambda: connection)
        retrieve = Mock()
        agent = build_agent(retrieve, Mock(), read_tgr=read_tgr)
        payload = {"institution": "tgr", "operation": "contribution-debt", "mode": "live",
                   "source_url": OFFICIAL_URL, "observed_at": NOW.isoformat(), "flow_version": "2",
                   "status": "ok", "certificate_available": True}
        for changes, expected, available in (
            ({}, "ok", True),
            ({"status": "manual_required", "certificate_available": None}, "manual_required", None),
            ({"status": "manual_required", "certificate_available": None, "certificate_email_offered": True},
             "source_unavailable", None),
            ({"certificate_email_offered": "true"}, "source_unavailable", None),
            ({"certificate_available": None}, "source_unavailable", None),
            ({"mode": "fixture"}, "source_unavailable", None),
            ({"source_url": "https://example.invalid"}, "source_unavailable", None),
        ):
            with self.subTest(changes=changes):
                response.read.return_value = json.dumps(payload | changes).encode()
                result = agent("tgr", case=CASE, parcel=parcel)
                self.assertEqual(result["status"], expected)
                self.assertIs(result["certificateAvailable"], available)
                self.assertEqual(result["sourceUrl"], OFFICIAL_URL)
                self.assertNotIn("commune", result)
                if expected == "manual_required":
                    self.assertEqual(result["nextAction"], "review_official_portal")
        method, path, body, headers = connection.request.call_args.args
        self.assertEqual((method, path), ("POST", "/v1/lookups/tgr/contribution-debt"))
        self.assertEqual(json.loads(body), {"mode": "live", "fields": parcel})
        self.assertEqual(headers["Authorization"], "Bearer service-token")
        retrieve.assert_not_called()

    def test_tgr_graph_routes_a_real_fixture_pdf_and_the_official_email_option(self):
        parcel = {"region": 13, "commune": "El Bosque", "block": 9001, "lot": 42}
        retrieve = Mock()
        with lookup_service() as connect:
            def read(fields, progress):
                return tgr_with_progress("a" * 40, fields, progress, mode="fixture",
                                         connect=connect, certificate=True)

            agent = build_agent(retrieve, Mock(), read_tgr=read)
            for lot, action in ((42, "download_pdf"), (44, "use_official_email"), (43, None)):
                with self.subTest(lot=lot):
                    progress = Mock()
                    result = agent("tgr", case=CASE, parcel=parcel | {"lot": lot}, progress=progress)
                    self.assertEqual(result.get("nextAction"), action)
                    self.assertEqual("certificate" in result, lot == 42)
                    self.assertEqual(result.get("certificateEmailOffered"), lot == 44)
                    self.assertEqual([event.args[0] for event in progress.call_args_list],
                                     ["portal", "form", "waiting"])
        retrieve.assert_not_called()

    def test_proposal_skips_retrieval_without_a_document_and_leaves_approval_to_backend(self):
        retrieve, read_source = Mock(return_value=HIT), Mock()
        agent = build_agent(retrieve, read_source)
        self.assertEqual(agent("proposal", case=CASE)["reason"], "document_required")
        retrieve.assert_not_called()
        plan = agent("proposal", case=CASE, document=DOCUMENT, at=NOW)
        self.assertEqual(plan["status"], "proposed")
        self.assertEqual(plan["reason"], "approval_required")
        self.assertFalse(plan["externalExecutionAllowed"])
        retrieve.assert_called_once_with(CASE)
        read_source.assert_not_called()

    def test_source_action_uses_the_real_service_with_a_playwright_fixture(self):
        retrieve = Mock()
        with lookup_service() as connect:
            bad_token = build_agent(retrieve, fixture_lookup("b" * 40, connect=connect))
            self.assertEqual(bad_token("source", case=CASE)["status"], "source_unavailable")
            agent = build_agent(retrieve, fixture_lookup("a" * 40, connect=connect))
            result = agent("source", case=CASE)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["mode"], "fixture")
        self.assertEqual(result["amountClp"], 12_345_678)
        self.assertEqual(set(result), {"source", "mode", "status", "amountClp", "observedAt"})
        retrieve.assert_not_called()
