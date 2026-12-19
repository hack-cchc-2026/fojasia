"""Real FastAPI coverage for FIA-080 evidence routes.

These tests talk to the CN-00 API process. They do not use evidence_http.py.
Set FOJASIA_FASTAPI_URL and FOJASIA_CONFIG to run them. Mocked helper tests and
live Fuji catalog reads stay in separate modules.
"""

from hashlib import sha256
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import UUID, uuid4, uuid5
import json
import os
import sys
import unittest

PLATFORM = Path(__file__).resolve().parents[1]
if str(PLATFORM) not in sys.path:
    sys.path.insert(0, str(PLATFORM))
GATEWAY = PLATFORM.parent / "blockchain"
CASE = UUID("10000000-0000-4000-8000-000000000001")
BASE = os.environ.get("FOJASIA_FASTAPI_URL", "").rstrip("/")
CONFIG = Path(os.environ["FOJASIA_CONFIG"]) if os.environ.get("FOJASIA_CONFIG") else None
PROOFS = Path(os.environ["FOJASIA_PROOFS"]) if os.environ.get("FOJASIA_PROOFS") else None
SMOKE = json.loads((GATEWAY / "deployments/fuji-c-chain/fojasia-institutional/smoke-register.json").read_text())
HISTORICAL = "0x80F5ec1E80f227438d490A22c522aC94c1Ed086c"
INSTITUTIONAL = "0x1235806bd3977D92Df0130518B16ED1478C19e80"


def token(role):
    return (CONFIG / f"token-{role}").read_text().strip()


def request(path, role=None, body=None, method="GET", status=None):
    headers = {"Accept": "application/json"}
    if role:
        headers["Authorization"] = "Bearer " + (token(role) if role in {"gestor", "aprobador", "profesional"} else role)
    data = None if body is None else json.dumps(body).encode()
    if data is not None:
        headers["Content-Type"] = "application/json"
    if method == "POST" and (path.endswith(("/inscripcion", "/propuesta", "/recepcion", "/revision", "/decisions"))):
        headers["Idempotency-Key"] = str(uuid4())
    try:
        with urlopen(Request(BASE + path, data=data, headers=headers, method=method), timeout=30) as response:
            payload = json.load(response)
            if status is not None and response.status != status:
                raise AssertionError((path, response.status, status, payload))
            return response.status, payload
    except HTTPError as error:
        try:
            payload = json.load(error)
        finally:
            error.close()
        if status is not None and error.code != status:
            raise AssertionError((path, error.code, status, payload))
        return error.code, payload


def evidence_ref(kind, evidence_id):
    return "ev-" + uuid5(CASE, f"{kind}:{evidence_id}").hex


def write_proof(reference, evidence, destination, tx_hash, receipt, registrar, state="confirmed"):
    proof = {
        "schemaVersion": "1.0.0", "kind": "register", "state": state,
        "operationId": "78000000-0000-4000-8000-000000000099",
        "destination": destination, "txHash": tx_hash, "registrar": registrar,
        "evidence": evidence, "receipt": receipt, "fixture": "fia-080-r3-fastapi",
    }
    (PROOFS / f"{reference}.json").write_text(json.dumps(proof))
    return proof


@unittest.skipUnless(BASE and CONFIG and CONFIG.is_dir(), "real FastAPI environment unavailable")
class FastApiAuthorizationTests(unittest.TestCase):
    def test_unauthenticated_requests_are_rejected(self):
        self.assertEqual(request("/v1/cn-00/recepcion/evidencia")[0], 401)
        self.assertEqual(request("/v1/cn-00/verify", body={"sha256": "a" * 64}, method="POST")[0], 401)

    def test_unknown_bearer_is_rejected(self):
        self.assertEqual(request("/v1/cn-00/recepcion/evidencia", "token-desconocido-" + "f" * 24)[0], 401)
        self.assertEqual(request("/v1/cn-00/verify", "token-desconocido-" + "f" * 24,
                                 {"sha256": "a" * 64}, "POST")[0], 401)

    def test_actor_without_upload_permission_is_forbidden(self):
        status, payload = request("/v1/cn-00/inscripcion", "profesional", method="POST")
        self.assertEqual(status, 403)
        self.assertEqual(payload["code"], "forbidden")

    def test_authorized_roles_can_read_evidence_and_verify(self):
        for role in ("gestor", "aprobador", "profesional"):
            status, payload = request("/v1/cn-00/recepcion/evidencia", role)
            self.assertEqual(status, 200, payload)
            self.assertIn(payload["status"], {"approval_required", "received", "pending"})
        status, payload = request("/v1/cn-00/verify", "profesional", {"sha256": "a" * 64}, "POST")
        self.assertEqual(status, 200, payload)
        self.assertIn(payload["status"], {"match", "mismatch", "not_verifiable"})

    def test_second_authorized_client_reads_the_same_case(self):
        first = request("/v1/cn-00/recepcion/evidencia", "gestor", status=200)[1]
        second = request("/v1/cn-00/recepcion/evidencia", "aprobador", status=200)[1]
        self.assertEqual(first["status"], second["status"])
        if first["status"] == "received":
            self.assertEqual(first["document"]["sha256"], second["document"]["sha256"])

    def test_client_cannot_inject_rpc_or_contract(self):
        status, payload = request("/v1/cn-00/verify", "aprobador", {
            "sha256": "a" * 64,
            "rpcUrl": "https://example.invalid",
            "contractAddress": "0x" + "11" * 20,
        }, "POST")
        self.assertEqual(status, 422)
        self.assertEqual(payload["code"], "invalid_input")


class RuntimeBoundaryTests(unittest.TestCase):
    def test_runtime_does_not_import_the_test_helper(self):
        source = (PLATFORM / "runtime" / "server.py").read_text()
        self.assertNotIn("evidence_http", source)
        self.assertIn('service.permission(actor, "case:read")', source)
        self.assertIn("identity.authenticate", source)
        self.assertFalse((PLATFORM / "runtime" / "evidence_http.py").exists())


@unittest.skipUnless(BASE and CONFIG and PROOFS and PROOFS.is_dir(), "real FastAPI proofs unavailable")
class FastApiCatalogVerificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        request("/v1/cn-00/inscripcion", "gestor", method="POST", status=200)
        snapshot = request("/v1/cn-00", "gestor", status=200)[1]
        if not snapshot.get("approval") or snapshot["approval"]["status"] != "approved":
            proposal = request("/v1/cn-00/propuesta", "gestor", method="POST", status=200)[1]
            decision = f"/v1/expedientes/{CASE}/approvals/{proposal['approvalId']}/decisions"
            request(decision, "aprobador", {
                "synthetic": True, "decision": "approve", "scopeSha256": proposal["scopeSha256"],
            }, "POST", status=200)
        request("/v1/cn-00/recepcion", "gestor", method="POST", status=200)
        reviewed = request("/v1/cn-00", "profesional", status=200)[1]
        if not reviewed.get("review") or not reviewed["review"].get("manifest_sha256"):
            request("/v1/cn-00/revision", "profesional", {
                "observation": "Comparé la inscripción y registré el antecedente sintético.",
            }, "POST", status=200)
        cls.reception = request("/v1/cn-00/recepcion/evidencia", "gestor", status=200)[1]
        cls.snapshot = request("/v1/cn-00", "profesional", status=200)[1]

    def test_evidence_isolation_uses_the_persisted_document(self):
        self.assertEqual(self.reception["status"], "received")
        self.assertEqual(self.reception["document"]["sha256"], self.snapshot["document"]["sha256"])
        self.assertNotIn("reference", self.reception)
        status, payload = request("/v1/cn-00/verify", "profesional", {
            "sha256": self.snapshot["review"]["manifest_sha256"],
        }, "POST")
        self.assertEqual(status, 200)
        self.assertNotEqual(payload.get("reason"), "EVIDENCE_MISMATCH")

    def test_historical_fixture_resolves_through_the_catalog(self):
        document = self.reception["document"]
        reference = evidence_ref("document_version", document["versionId"])
        evidence = {
            "kind": "document_version", "reference": reference, "version": document["version"],
            "sha256": document["sha256"], "synthetic": True,
        }
        write_proof(reference, evidence, {
            "deploymentId": "1dae874e-7820-4606-830f-5d4b72b34066",
            "chainId": 43113, "contractAddress": HISTORICAL, "contractVersion": "1.0.0",
            "abiVersion": "1.0.0",
            "codeHash": "0xd969213d73ed89e45bfd6fdb156920af4b1607480f81416065c62815ba2e1afb",
            "rpcProfileId": "fuji-c-chain",
        }, "0x" + "8c" * 32, {"txHash": "0x" + "8c" * 32, "blockNumber": 61999608,
                               "blockHash": "0x" + "97" * 32, "eventIndex": 0},
        "0x862b325d19d2747D4A5DFE1457BBa8F76F644541")
        status, payload = request("/v1/cn-00/recepcion/evidencia", "profesional", status=200)
        self.assertEqual(status, 200)
        verification = payload["verification"]
        self.assertEqual(verification.get("deploymentKind"), "historical")
        self.assertEqual(verification.get("rpcProfileId"), "fuji-c-chain")
        self.assertIn(verification["status"], {"match", "mismatch", "not_verifiable"})
        self.assertNotEqual(verification.get("contractAddress", HISTORICAL).lower(), INSTITUTIONAL.lower())

    def test_institutional_fixture_resolves_through_the_catalog(self):
        review = self.snapshot["review"]
        reference = evidence_ref("manifest", review["approval_id"])
        evidence = {
            "kind": "manifest", "reference": reference, "version": 1,
            "sha256": review["manifest_sha256"], "synthetic": True,
        }
        destination = dict(SMOKE["destination"])
        write_proof(reference, evidence, destination, "0x" + "11" * 32, None,
                    SMOKE["registrar"], state="pending")
        status, payload = request("/v1/cn-00/verify", "gestor", {"sha256": review["manifest_sha256"]}, "POST")
        self.assertEqual(status, 200)
        self.assertEqual(payload.get("deploymentKind"), "institutional")
        self.assertEqual(payload.get("rpcProfileId"), "fuji-fojasia-institutional")
        self.assertEqual(payload.get("contractAddress", INSTITUTIONAL).lower(), INSTITUTIONAL.lower())
        self.assertEqual(payload["status"], "not_verifiable")
        self.assertEqual(payload.get("reason"), "REGISTRATION_PENDING")
        persisted = json.loads((PROOFS / f"{reference}.json").read_text())
        self.assertEqual(persisted["evidence"]["sha256"], review["manifest_sha256"])
        self.assertNotEqual(persisted["evidence"]["reference"], SMOKE["evidence"]["reference"])
        self.assertNotEqual(persisted["txHash"], SMOKE["txHash"])
        self.assertEqual(SMOKE["evidence"]["reference"], "ev-66955dd66a355cb8e9023104f267e7ea")
        self.assertEqual(SMOKE["txHash"], "0xf937f7dcdca9849d29f3f6618fc461b0f635ad12a0b7bbd1592ce1b3aaeb77ab")


@unittest.skipUnless((GATEWAY / "node_modules" / "ethers").exists(), "gateway dependencies unavailable")
class LiveCatalogSmokeTests(unittest.TestCase):
    def test_confirmed_smoke_still_matches_without_changing_references(self):
        from runtime.deployments import load_catalog, verify_proof
        import tempfile
        catalog = load_catalog()
        with tempfile.TemporaryDirectory() as tmp:
            proofs = Path(tmp)
            target = proofs / f"{SMOKE['evidence']['reference']}.json"
            target.write_text(json.dumps(SMOKE))
            result = verify_proof(SMOKE["evidence"], SMOKE["evidence"]["sha256"], proofs_dir=proofs, catalog=catalog)
            persisted = json.loads(target.read_text())
        self.assertEqual(result["status"], "match")
        self.assertEqual(result["deploymentKind"], "institutional")
        self.assertEqual(result["rpcProfileId"], "fuji-fojasia-institutional")
        self.assertEqual(result["txHash"], SMOKE["txHash"])
        self.assertEqual(persisted["evidence"], SMOKE["evidence"])
        self.assertEqual(persisted["receipt"], SMOKE["receipt"])
        self.assertEqual(sha256(json.dumps(SMOKE["evidence"], sort_keys=True).encode()).hexdigest()[:8],
                         sha256(json.dumps(persisted["evidence"], sort_keys=True).encode()).hexdigest()[:8])


if __name__ == "__main__":
    unittest.main()
