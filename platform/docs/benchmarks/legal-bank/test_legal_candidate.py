"""Regressions for the legal evidence gate and verbatim citation check."""
import unittest

from infer_hetzner import OutputRejected, verified_claims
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

    def test_exact_excerpt_accepts_layout_whitespace(self):
        result = {"abstained": False, "claims": [
            {"ref": "1", "statement": "Texto de prueba.", "support": "Texto de prueba válido para citar."},
        ]}
        fragments = [{"quote": "Texto de prueba\n válido para citar.", "source": "test"}]
        accepted = verified_claims(result, fragments, {"1": "test-id"})
        self.assertEqual(accepted["verifiedClaims"], 1)
        result["claims"][0]["support"] = "Texto de prueba alterado para citar."
        with self.assertRaisesRegex(OutputRejected, "nonverbatim_claim_support"):
            verified_claims(result, fragments, {"1": "test-id"})


if __name__ == "__main__":
    unittest.main()
