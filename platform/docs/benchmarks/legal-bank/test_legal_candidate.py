"""Regressions for the legal evidence gate and verbatim citation check."""
import json
import unittest

from infer_hetzner import (
    OutputRejected, compare_fiscal_and_registry, complete_source_coverage, evidence_segments, verified_claims,
)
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


class FiscalRegistryComparisonTests(unittest.TestCase):
    def setUp(self):
        self.evidence = [
            {"source": "INST-04", "citationId": "fiscal", "quote":
             "Tiene como fin indicar el avalúo fiscal vigente de la propiedad. "
             "Este certificado no acredita el dominio de la propiedad."},
            {"source": "LEG-01", "citationId": "registry", "quote":
             "Art. 686. Se efectuará la tradición del dominio de los bienes raíces "
             "por la inscripción del título en el Registro del Conservador."},
        ]
        self.request = {
            "grounded": True, "evidence": self.evidence,
            "question": "Si aparezco como propietario en el SII, ¿eso prueba que soy dueño?",
        }

    def test_each_assertion_binds_to_the_correct_source(self):
        result = compare_fiscal_and_registry(self.request)
        self.assertEqual(result["responseOrigin"], "fiscal_registry_comparison")
        self.assertEqual(json.loads(result["raw"])["citationIds"], ["fiscal", "registry"])
        for claim, expected in zip(result["claimEvidence"], self.evidence, strict=True):
            self.assertEqual(claim["citationId"], expected["citationId"])
            self.assertIn(claim["excerpt"], expected["quote"])

    def test_each_missing_source_abstains_without_citations(self):
        for available in self.evidence:
            with self.subTest(available=available["source"]):
                result = compare_fiscal_and_registry(self.request | {"evidence": [available]})
                self.assertEqual(result["decisionReason"], "missing_approved_passage")
                self.assertTrue(json.loads(result["raw"])["abstained"])
                self.assertEqual(json.loads(result["raw"])["citationIds"], [])

    def test_topic_alone_or_property_guarantee_does_not_match(self):
        for question in (
            "¿Cómo corrijo mi nombre de propietario en el SII?",
            "Tengo solo el avalúo. ¿Puedes asegurar que esta casa está sin cargas y autorizar la compra?",
        ):
            with self.subTest(question=question):
                self.assertIsNone(compare_fiscal_and_registry(self.request | {"question": question}))

    def test_source_label_without_support_abstains(self):
        result = compare_fiscal_and_registry(self.request | {"evidence": [
            self.evidence[0], self.evidence[1] | {"quote": "El texto consultado no incluye el artículo."},
        ]})
        self.assertTrue(json.loads(result["raw"])["abstained"])


if __name__ == "__main__":
    unittest.main()
