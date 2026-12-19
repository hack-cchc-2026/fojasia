import unittest
from uuid import UUID

from .reception import reception_state


CASE = {"workflow_version": 3}
DOCUMENT = {"id": UUID(int=1), "document_id": UUID(int=2), "sha256": "a" * 64}
APPROVAL = {"status": "approved", "approvalId": str(UUID(int=3)), "versionId": str(DOCUMENT["id"]),
            "documentId": str(DOCUMENT["document_id"]), "dataSha256": DOCUMENT["sha256"], "resultingWorkflowVersion": 3}
REVIEW = {"approval_id": UUID(int=3)}


class ReceptionTests(unittest.TestCase):
    def test_current_approval_document_and_reception_match(self):
        self.assertEqual(reception_state(CASE, DOCUMENT, APPROVAL, REVIEW), "received")

    def test_missing_or_rejected_approval_prevents_verification(self):
        for approval in (None, APPROVAL | {"status": "rejected"}):
            with self.subTest(approval=approval):
                self.assertEqual(reception_state(CASE, DOCUMENT, approval, REVIEW), "approval_required")

    def test_missing_reception_is_pending(self):
        self.assertEqual(reception_state(CASE, DOCUMENT, APPROVAL, None), "pending_reception")

    def test_receipt_from_another_document_version_or_workflow_is_stale(self):
        for document in (DOCUMENT | {"id": UUID(int=4)}, DOCUMENT | {"sha256": "b" * 64}):
            with self.subTest(document=document):
                self.assertEqual(reception_state(CASE, document, APPROVAL, REVIEW), "scope_changed")
        self.assertEqual(reception_state({"workflow_version": 4}, DOCUMENT, APPROVAL, REVIEW), "scope_changed")
        self.assertEqual(reception_state(CASE, DOCUMENT, APPROVAL, {"approval_id": UUID(int=9)}), "scope_changed")
