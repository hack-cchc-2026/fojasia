import json
from contextlib import nullcontext
from datetime import UTC, datetime
from unittest import TestCase
from unittest.mock import Mock
from uuid import uuid4

from .tgr_evidence import AT_INSTANT, INSERT, LATEST, OFFICIAL_URL, TgrRead, register, with_tgr_evidence


RECEIPT = {
    "institution": "tgr",
    "operation": "contribution-debt",
    "mode": "live",
    "status": "ok",
    "source_url": OFFICIAL_URL,
    "observed_at": "2026-12-19T08:47:26+00:00",
    "flow_version": "1",
    "amount_present": False,
    "period_present": False,
    "certificate_available": True,
}


class TgrEvidenceTests(TestCase):
    def setUp(self):
        self.read = TgrRead.from_receipt(RECEIPT)
        self.scope = (uuid4(), uuid4())
        self.query = Mock(tenant=str(self.scope[0]), case=str(self.scope[1]), text="¿Hay certificado TGR?")
        self.connection = Mock()
        self.connection.transaction.return_value = nullcontext()

    def test_receipt_accepts_sanitized_live_fields_only(self):
        self.assertEqual(self.read.observed_at, datetime(2026, 12, 19, 8, 47, 26, tzinfo=UTC))
        for fields in (
            {"mode": "fixture"}, {"block": 123}, {"pdf": "private"},
            {"source_url": OFFICIAL_URL + "?rol=private"}, {"amount_present": True},
            {"flow_version": "secret"}, {"certificate_available": 1},
            {"observed_at": "2026-12-19T08:47:26"}, {"status": "layout_changed"},
        ):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                TgrRead.from_receipt(RECEIPT | fields)
        failed = TgrRead.from_receipt(RECEIPT | {"status": "layout_changed", "certificate_available": None})
        self.assertNotEqual(failed.version, self.read.version)

    def test_register_is_idempotent_and_rejects_a_conflicting_receipt(self):
        for previous, inserted in ((None, True), (self.read.version, False), ("different", None)):
            def execute(statement, params):
                if statement == INSERT:
                    self.assertEqual(params, self.scope + (
                        self.read.observed_at, self.read.flow_version, self.read.status, self.read.version,
                    ))
                    return Mock(fetchone=Mock(return_value=(self.read.version,) if previous is None else None))
                self.assertEqual(statement, AT_INSTANT)
                self.assertEqual(params, self.scope + (self.read.observed_at,))
                return Mock(fetchone=Mock(return_value=(previous,)))
            self.connection.execute.side_effect = execute
            if inserted is None:
                with self.assertRaisesRegex(ValueError, "conflicting_tgr_receipt"):
                    register(self.connection, *self.scope, self.read)
            else:
                self.assertIs(register(self.connection, *self.scope, self.read), inserted)

    def retrieval(self, row, *, allowed=True):
        def execute(statement, params=None):
            if statement == "SET TRANSACTION READ ONLY":
                return
            if "pre_rag.session_tenant()" in statement:
                return Mock(fetchone=Mock(return_value=(self.query.tenant, self.query.case, allowed)))
            self.assertEqual(statement, LATEST)
            self.assertEqual(params, self.scope)
            return Mock(fetchone=Mock(return_value=row))
        self.connection.execute.side_effect = execute

    def test_official_citation_contains_only_metadata_and_fixed_text(self):
        self.retrieval((self.read.observed_at, self.read.flow_version, self.read.status, self.read.version))
        fallback = Mock()
        result = with_tgr_evidence(fallback)(self.connection, self.query, [], model_revision="test")
        citation, = result["citations"]
        self.assertEqual(citation["officialUrl"], OFFICIAL_URL)
        self.assertEqual(citation["observedAt"], self.read.observed_at.isoformat())
        self.assertEqual(citation["version"], self.read.version)
        self.assertIsNone(citation["page"])
        self.assertIn("requieren revisar el documento", citation["quote"])
        for private in (*map(str, self.scope), "block", "lot", "amount_clp"):
            self.assertNotIn(private, json.dumps(citation))
        fallback.assert_not_called()

    def test_pending_missing_or_unscoped_tgr_never_falls_back_to_fixture(self):
        fallback = Mock()
        find = with_tgr_evidence(fallback)
        for row in (None, (self.read.observed_at, self.read.flow_version, "layout_changed", self.read.version)):
            self.retrieval(row)
            self.assertEqual(find(self.connection, self.query, [], model_revision="test")["citations"], [])
        self.retrieval(None, allowed=False)
        with self.assertRaises(ValueError):
            find(self.connection, self.query, [], model_revision="test")
        fallback.assert_not_called()

    def test_availability_does_not_answer_questions_on_debt(self):
        fallback = Mock()
        find = with_tgr_evidence(fallback)
        self.retrieval((self.read.observed_at, self.read.flow_version, "ok", self.read.version))
        for question in ("¿Cuánto debo en TGR?", "¿Está sin deuda de contribuciones?", "¿Cuál es el saldo de TGR?"):
            self.query.text = question
            self.assertFalse(find(self.connection, self.query, [], model_revision="test")["citations"])
        fallback.assert_not_called()

    def test_other_questions_reuse_the_existing_reader(self):
        fallback = Mock()
        self.query.text = "¿Qué acredita la inscripción?"
        find = with_tgr_evidence(fallback)
        self.assertIs(find(self.connection, self.query, [], model_revision="test"), fallback.return_value)
        fallback.assert_called_once_with(self.connection, self.query, [], model_revision="test")
        self.connection.execute.assert_not_called()
