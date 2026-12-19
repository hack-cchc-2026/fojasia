from datetime import datetime, timezone
import unittest
from uuid import UUID

from .workflow_plan import check_execution_tool, prepare_plan


CASE = {"id": str(UUID(int=1)), "organizationId": str(UUID(int=2)), "workflowVersion": 3}
DOCUMENT = {"id": UUID(int=4)}
NOW = datetime(2026, 12, 19, tzinfo=timezone.utc)
CITATION = {"source": "inscripción", "page": 1, "version": "a" * 64, "quote": "Certificado de prueba."}
HIT = {"status": "review_required", "citations": [CITATION]}


class WorkflowPlanTests(unittest.TestCase):
    def test_proposal_uses_the_document_version_and_scoped_citation(self):
        plan = prepare_plan(CASE, DOCUMENT, HIT, now=NOW)
        self.assertEqual(plan["status"], "proposed")
        self.assertEqual(plan["action"], "request_approval")
        self.assertEqual(plan["citation"], CITATION)
        self.assertEqual(plan["versionId"], str(DOCUMENT["id"]))
        self.assertEqual(plan["workflowVersion"], 3)
        self.assertFalse(plan["externalExecutionAllowed"])

    def test_missing_document_pauses_before_retrieval(self):
        plan = prepare_plan(CASE, None)
        self.assertEqual(plan["status"], "paused")
        self.assertEqual(plan["action"], "register_inscription")

    def test_guard_denies_agent_execution_and_leaves_approval_to_platform(self):
        result = check_execution_tool(CASE)
        self.assertEqual(result, {"status": "blocked", "reason": "tool_not_allowed",
                                  "nextStep": "request_human_approval", "externalExecutionAllowed": False})

    def test_abstention_and_expired_capability_pause(self):
        absent = prepare_plan(CASE, DOCUMENT, {"status": "abstained", "citations": []}, now=NOW)
        expired = prepare_plan(CASE, DOCUMENT, HIT, now=datetime(2027, 1, 1, tzinfo=timezone.utc))
        self.assertEqual(absent["reason"], "insufficient_evidence")
        self.assertEqual(expired["reason"], "proposal_unavailable")
        for plan in (absent, expired):
            self.assertEqual(plan["status"], "paused")
            self.assertEqual(plan["action"], "review_sources")
            self.assertIsNone(plan["citation"])
