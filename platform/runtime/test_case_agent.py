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
from .browser_lookup import (AssessmentQuery, PublicAssessmentCache, authorized_parcel,
                             fixture_lookup, live_assessment, public_parcel)
from .case_agent import build_agent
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
    def test_public_scope_must_be_explicit_and_reuses_a_recent_live_response(self):
        parcel = {"commune": "Comuna de prueba", "block": 123, "lot": 45}
        role = AssessmentQuery(commune="Comuna de prueba", role="12345")
        self.assertIsNone(public_parcel("[]", role))
        self.assertEqual(public_parcel(json.dumps([parcel]), role), parcel)
        other = AssessmentQuery(commune="Otra comuna", role="12345")
        self.assertIsNone(public_parcel(json.dumps([parcel]), other))
        reader = Mock(return_value={"status": "ok", "mode": "live", "amountClp": 12345})
        self.now = 100
        cache = PublicAssessmentCache(reader, clock=lambda: self.now)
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
        payload = {"institution": "sii", "operation": "assessment", "mode": "live", "observed_at": NOW.isoformat()}
        for item, expected in (({"status": "ok", "amount_clp": 12345}, "ok"),
                               ({"status": "manual_required"}, "manual_required"),
                               ({"status": "ok", "mode": "fixture", "amount_clp": 12345}, "source_unavailable")):
            response.read.return_value = json.dumps(payload | item).encode()
            result = agent("assessment", case=CASE, parcel=parcel)
            self.assertEqual(result["mode"], "live")
            self.assertEqual(result["status"], expected)
        method, url, body, headers = connection.request.call_args.args
        self.assertEqual((method, url), ("POST", "/v1/lookups/sii/assessment"))
        self.assertEqual(json.loads(body), {"mode": "live", "fields": parcel})
        self.assertEqual(headers["Authorization"], "Bearer service-token")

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
