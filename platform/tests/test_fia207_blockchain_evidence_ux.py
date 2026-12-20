"""Smoke checks for blockchain evidence UX cards (#207 / #80)."""

from pathlib import Path
import unittest


APP = Path(__file__).resolve().parents[1] / "public" / "app.js"


class Fia207BlockchainEvidenceUxTest(unittest.TestCase):
    def test_blockchain_evidence_helpers_exist(self):
        text = APP.read_text(encoding="utf-8")
        self.assertIn("renderBlockchainDimension", text)
        self.assertIn("renderWeb3TrustPanel", text)
        self.assertIn("renderPublicTrustCard", text)
        self.assertIn("Confianza y trazabilidad digital", text)
        self.assertIn("blockchainCertificationSummary", text)
        self.assertIn("Verificar evidencia", text)
        self.assertIn("renderReceptionManual", text)
        self.assertNotIn("humo de despliegue", text)
        self.assertNotIn("Verificar en Fuji", text)
        self.assertIn("Información técnica avanzada", text)
        self.assertIn("fujiContractExplorerHref", text)
        self.assertIn("renderInstitutionalContractExplorerLinks", text)
        self.assertIn("Ver contrato en Snowtrace (Fuji)", text)
        self.assertIn("Registro de participantes", text)
        self.assertIn("ParticipantRegistry", text)


if __name__ == "__main__":
    unittest.main()