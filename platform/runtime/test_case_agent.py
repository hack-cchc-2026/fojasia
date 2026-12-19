from contextlib import contextmanager
from http.client import HTTPConnection
import socket
from threading import Thread
import unittest
from unittest.mock import Mock, patch

import uvicorn

from institutional_lookup.api import create_app
from .browser_lookup import fixture_lookup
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
