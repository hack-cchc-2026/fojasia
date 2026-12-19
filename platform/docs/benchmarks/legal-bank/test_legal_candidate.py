"""Regressions for the legal evidence gate and verbatim citation check."""
import json
import unittest

from infer_hetzner import OutputRejected, complete_source_coverage, evidence_segments, verified_claims
from legal_candidate import plan


class LegalCandidateTests(unittest.TestCase):
    def test_general_question_routes_to_verified_passage(self):
        self.assertEqual(plan("Después de firmar, ¿qué inscripción falta para adquirir el dominio?"),
                         (("transfer",), None))

    def test_catalogue_is_jurisdiction_bounded(self):
        self.assertEqual(plan("¿Qué certificados pide el Conservador de Santiago para estudiar títulos?"),
                         ((), "outside_approved_catalog"))

    def test_unverified_period_and_property_guarantee_stop_at_gate(self):
        self.assertEqual(plan("¿Exigen un certificado de hipotecas de menos de 45 días en Paine?"),
                         ((), "period_not_in_approved_catalog"))
        self.assertEqual(plan("¿Puedes asegurar que mi casa está sin cargas?"),
                         ((), "requires_property_evidence"))

    def test_reference_attaches_server_excerpt_and_rejects_unknown_reference(self):
        result = {"abstained": False, "claims": [{"ref": "1.1", "statement": "Texto de prueba."}]}
        fragments = [{"quote": "Texto de prueba\n válido para citar.", "source": "test",
                      "citationId": "test-id", "label": "Fixture"}]
        segments = evidence_segments(fragments)
        accepted = verified_claims(result, segments)
        self.assertEqual(accepted["verifiedClaims"], 1)
        self.assertEqual(accepted["claimEvidence"][0]["excerpt"], "Texto de prueba válido para citar.")
        result["claims"][0]["ref"] = "1.2"
        with self.assertRaisesRegex(OutputRejected, "invalid_claim_reference"):
            verified_claims(result, segments)

    def test_two_segments_merge_short_tail_without_losing_text(self):
        excerpt = ("Una oración reproducible y suficientemente extensa " * 5).strip() + ". Artículo final."
        source = {"quote": excerpt, "source": "test", "citationId": "test-id", "label": "Fixture"}
        segments = evidence_segments([source])
        self.assertEqual([x["quote"] for x in segments.values()], [excerpt])


    def test_supplement_receives_only_omitted_sources(self):
        request = {"question": "fixture", "evidence": [
            {"source": "tax", "citationId": "a"}, {"source": "registry", "citationId": "b"},
        ]}
        first = {"claimEvidence": [{"citationId": "a", "statement": "First", "excerpt": "a"}]}

        def complete(supplemental):
            self.assertTrue(supplemental["supplement"])
            self.assertEqual(supplemental["evidence"], [request["evidence"][1]])
            return {"claimEvidence": [{"citationId": "b", "statement": "Second", "excerpt": "b"}]}

        result = complete_source_coverage(first, request, complete)
        self.assertEqual(json.loads(result["raw"])["citationIds"], ["a", "b"])
        self.assertTrue(result["sourceCompletionAttempted"])


if __name__ == "__main__":
    unittest.main()
