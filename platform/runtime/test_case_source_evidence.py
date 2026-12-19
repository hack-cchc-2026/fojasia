from contextlib import nullcontext
from datetime import datetime, timezone
from unittest import TestCase
from unittest.mock import Mock
from uuid import uuid4

from .case_source_evidence import (
    AT_INSTANT, CBR_URL, INSERT, LATEST, SII_URL, Observation, register, with_case_sources,
)


class CaseSourceEvidenceTests(TestCase):
    def setUp(self):
        self.organization, self.case = uuid4(), uuid4()
        self.instant = datetime(2026, 12, 19, 14, tzinfo=timezone.utc)
        self.query = Mock(tenant=str(self.organization), case=str(self.case))
        self.connection = Mock()
        self.connection.transaction.return_value = nullcontext()
        self.assessment = {"mode": "live", "sourceUrl": SII_URL, "flowVersion": "2",
                           "observedAt": self.instant.isoformat(), "status": "ok", "amountClp": 12_345_678}
        self.cbr = {"institution": "cbr_buin", "operation": "property-index", "mode": "assisted",
                    "source_url": CBR_URL, "observed_at": self.instant.isoformat(), "status": "ok"}

    def test_assessment_keeps_only_the_confirmed_amount_and_optional_period(self):
        observed = Observation.from_assessment(self.assessment)
        self.assertEqual((observed.amount_clp, observed.period), (12_345_678, None))
        observed = Observation.from_assessment(self.assessment | {"amountClp": 0, "period": "2026-2"})
        self.assertEqual((observed.amount_clp, observed.period), (0, "2026-2"))
        for changes in ({"mode": "fixture"}, {"flowVersion": None}, {"period": "<script>"},
                        {"amountClp": True}, {"sourceUrl": SII_URL + "?id=1"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                Observation.from_assessment(self.assessment | changes)
        missed = Observation.from_assessment({"mode": "live", "sourceUrl": SII_URL, "status": "source_unavailable"})
        self.assertEqual((missed.status, missed.amount_clp, missed.flow_version), ("source_unavailable", None, None))

    def test_cbr_receipt_is_assisted_and_minimal(self):
        self.assertEqual(Observation.from_assisted_cbr(self.cbr).institution, "cbr_buin")
        for changes in ({"mode": "live"}, {"status": "coincide?"}, {"foja": 123}, {"source_url": CBR_URL + "?foja=1"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                Observation.from_assisted_cbr(self.cbr | changes)

    def test_observation_replay_keeps_the_same_version(self):
        observation = Observation.from_assessment(self.assessment)
        self.connection.execute.return_value.fetchone.return_value = ("inserted",)
        version = register(self.connection, self.organization, self.case, observation)
        self.connection.execute.assert_called_once_with(INSERT, (
            self.organization, self.case, "sii", self.instant, "2", "ok",
            version, 12_345_678, None, None, None,
        ))
        self.connection.reset_mock()
        self.connection.execute.side_effect = [Mock(fetchone=Mock(return_value=None)), Mock(fetchone=Mock(return_value=(version,)))]
        self.assertEqual(register(self.connection, self.organization, self.case, observation), version)
        self.connection.execute.assert_called_with(AT_INSTANT, (self.organization, self.case, "sii", self.instant))
        self.connection.execute.side_effect = [Mock(fetchone=Mock(return_value=None)), Mock(fetchone=Mock(return_value=("different",)))]
        with self.assertRaisesRegex(ValueError, "conflicting_source_observation"):
            register(self.connection, self.organization, self.case, observation)

    def retrieve(self, question, institution, row, *, allowed=True):
        self.query.text = question
        def execute(statement, params=None):
            if statement == "SET TRANSACTION READ ONLY":
                return
            if "pre_rag.session_tenant()" in statement:
                return Mock(fetchone=Mock(return_value=(self.query.tenant, self.query.case, allowed)))
            self.assertEqual(statement, LATEST)
            self.assertEqual(params, (self.organization, self.case, institution))
            return Mock(fetchone=Mock(return_value=row))
        self.connection.execute.side_effect = execute
        fallback = Mock(side_effect=AssertionError("institutional prompts must use case evidence"))
        return with_case_sources(fallback)(self.connection, self.query, [], model_revision="test")

    def test_cites_source_version_and_only_the_supported_claim(self):
        sii = (self.instant, "2", "ok", "sii-hash", 12_345_678, None)
        citation, = self.retrieve("¿Cuál es el avalúo fiscal?", "sii", sii)["citations"]
        self.assertIn("$12.345.678 CLP", citation["quote"])
        self.assertIn("no informó el período", citation["quote"])
        self.assertEqual((citation["version"], citation["sourceMode"], citation["sourceFlowVersion"]), ("sii-hash", "live", "2"))
        self.assertFalse(self.retrieve("¿Acredita dominio el avalúo fiscal?", "sii", sii)["citations"])

        cbr = (self.instant, "1", "ok", "cbr-hash", None, None)
        citation, = self.retrieve("¿Qué encontró el índice del CBR de Buin?", "cbr_buin", cbr)["citations"]
        self.assertEqual((citation["officialUrl"], citation["sourceMode"]), (CBR_URL, "assisted"))
        self.assertFalse(self.retrieve("¿El índice del CBR de Buin certifica los gravámenes?", "cbr_buin", cbr)["citations"])

    def test_failure_or_missing_evidence_abstains_and_unscoped_reader_is_rejected(self):
        for row in (None, (self.instant, "2", "source_unavailable", "failed", None, None)):
            self.assertEqual(self.retrieve("¿Cuál es el avalúo fiscal?", "sii", row)["citations"], [])
        with self.assertRaisesRegex(ValueError, "unprivileged_scoped_reader_required"):
            self.retrieve("¿Cuál es el avalúo fiscal?", "sii", None, allowed=False)
