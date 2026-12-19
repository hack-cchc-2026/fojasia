"""FIA-080 dual DocumentRegistry verification without Fuji writes."""

from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest

from .deployments import (
    CATALOG_FIELDS, GATEWAY, HISTORICAL_PROFILE, INSTITUTIONAL_PROFILE,
    OriginError, load_catalog, resolve_origin, verify_proof,
)


ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "platform" / "public"
SERVER = Path(__file__).with_name("server.py")
HISTORICAL = "0x80F5ec1E80f227438d490A22c522aC94c1Ed086c"
INSTITUTIONAL = "0x1235806bd3977D92Df0130518B16ED1478C19e80"
HISTORICAL_EVIDENCE = {
    "kind": "document_version", "reference": "ev-" + "a" * 32,
    "version": 1, "sha256": "d05117ddba41fd8adcec4ffe1ce2853c937da428a17d51fb39b2839344d95170",
    "synthetic": True,
}
INSTITUTIONAL_EVIDENCE = {
    "kind": "document_version", "reference": "ev-66955dd66a355cb8e9023104f267e7ea",
    "version": 1, "sha256": "cb1eb478324659e5d071506abc64f97824f5a4f6db50600470e92d262e2c24bc",
    "synthetic": True,
}


def historical_proof(**overrides):
    destination = {
        "deploymentId": "1dae874e-7820-4606-830f-5d4b72b34066",
        "chainId": 43113, "contractAddress": HISTORICAL, "contractVersion": "1.0.0",
        "abiVersion": "1.0.0",
        "codeHash": "0xd969213d73ed89e45bfd6fdb156920af4b1607480f81416065c62815ba2e1afb",
        "rpcProfileId": HISTORICAL_PROFILE,
    }
    destination.update(overrides)
    return {
        "schemaVersion": "1.0.0", "kind": "register", "state": "confirmed",
        "operationId": "00000000-0000-4000-8000-000000000001",
        "destination": destination, "txHash": "0x" + "8c" * 32,
        "registrar": "0x862b325d19d2747D4A5DFE1457BBa8F76F644541",
        "evidence": HISTORICAL_EVIDENCE,
        "receipt": {"txHash": "0x" + "8c" * 32, "blockNumber": 61999608,
                    "blockHash": "0x" + "97" * 32, "eventIndex": 0},
    }


def institutional_proof():
    return json.loads((GATEWAY / "deployments/fuji-c-chain/fojasia-institutional/smoke-register.json").read_text())


class FakeRunner:
    def __init__(self, result, code=0):
        self.result = result
        self.code = code
        self.calls = []

    def __call__(self, command, cwd, capture_output, timeout, check):
        self.calls.append({"command": command, "cwd": cwd})
        proof = json.loads(Path(command[command.index("--evidence") + 1]).read_text())
        payload = dict(self.result)
        payload.setdefault("contractAddress", proof["destination"]["contractAddress"])
        payload.setdefault("chainId", proof["destination"]["chainId"])
        payload.setdefault("txHash", proof["txHash"])
        payload.setdefault("receipt", proof.get("receipt"))
        return SimpleNamespace(returncode=self.code, stdout=json.dumps(payload), stderr="")


class DeploymentCatalogTests(unittest.TestCase):
    def setUp(self):
        self.catalog = load_catalog()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.proofs = Path(self.temp.name)

    def write_proof(self, proof):
        path = self.proofs / f"{proof['evidence']['reference']}.json"
        path.write_text(json.dumps(proof))
        return path

    def test_t01_historical_original_still_matches(self):
        self.write_proof(historical_proof())
        runner = FakeRunner({"status": "match"})
        result = verify_proof(HISTORICAL_EVIDENCE, HISTORICAL_EVIDENCE["sha256"],
                              proofs_dir=self.proofs, runner=runner, catalog=self.catalog)
        self.assertEqual(result["status"], "match")
        self.assertEqual(result["contractAddress"].lower(), HISTORICAL.lower())
        self.assertEqual(result["deploymentKind"], "historical")
        self.assertEqual(result["rpcProfileId"], HISTORICAL_PROFILE)

    def test_t02_historical_altered_copy_mismatches(self):
        self.write_proof(historical_proof())
        runner = FakeRunner({"status": "mismatch"}, code=3)
        result = verify_proof(HISTORICAL_EVIDENCE, "b" * 64, proofs_dir=self.proofs,
                              runner=runner, catalog=self.catalog)
        self.assertEqual(result["status"], "mismatch")
        self.assertEqual(result["deploymentKind"], "historical")

    def test_t03_institutional_smoke_resolves_to_new_registry(self):
        proof = institutional_proof()
        self.write_proof(proof)
        runner = FakeRunner({"status": "match"})
        result = verify_proof(INSTITUTIONAL_EVIDENCE, INSTITUTIONAL_EVIDENCE["sha256"],
                              proofs_dir=self.proofs, runner=runner, catalog=self.catalog)
        self.assertEqual(result["status"], "match")
        self.assertEqual(result["contractAddress"].lower(), INSTITUTIONAL.lower())
        self.assertEqual(result["deploymentId"], "df7306cd-020d-4e30-8161-09f74ec16ddb")
        self.assertEqual(result["rpcProfileId"], INSTITUTIONAL_PROFILE)
        self.assertEqual(result["deploymentKind"], "institutional")

    def test_t04_institutional_evidence_is_not_checked_against_historical_registry(self):
        proof = institutional_proof()
        self.write_proof(proof)
        runner = FakeRunner({"status": "match"})
        result = verify_proof(INSTITUTIONAL_EVIDENCE, INSTITUTIONAL_EVIDENCE["sha256"],
                              proofs_dir=self.proofs, runner=runner, catalog=self.catalog)
        command = runner.calls[0]["command"]
        queried = json.loads(Path(command[command.index("--evidence") + 1]).read_text())
        self.assertEqual(queried["destination"]["contractAddress"].lower(), INSTITUTIONAL.lower())
        self.assertNotEqual(result["contractAddress"].lower(), HISTORICAL.lower())
        self.assertNotIn(HISTORICAL.lower(), " ".join(map(str, command)).lower())

    def test_t05_unknown_or_tampered_destination_is_rejected(self):
        tampered = historical_proof(contractAddress="0x" + "11" * 20)
        self.write_proof(tampered)
        runner = FakeRunner({"status": "match"})
        result = verify_proof(HISTORICAL_EVIDENCE, HISTORICAL_EVIDENCE["sha256"],
                              proofs_dir=self.proofs, runner=runner, catalog=self.catalog)
        self.assertEqual(result, {"status": "not_verifiable", "reason": "ORIGIN_UNKNOWN"})
        self.assertEqual(runner.calls, [])
        with self.assertRaises(OriginError):
            resolve_origin(historical_proof(codeHash="0x" + "00" * 32)["destination"], self.catalog)

    def test_t06_restricted_routes_keep_server_authentication(self):
        source = SERVER.read_text()
        self.assertIn('def read_reception_evidence(actor: Principal = Depends(principal)):', source)
        self.assertIn('service.permission(actor, "case:read")', source)
        self.assertIn('def verify_manifest(body: Candidate, actor: Principal = Depends(principal)):', source)
        self.assertIn("identity.authenticate", source)

    def test_f01_receipt_unavailable_is_not_unregistered_or_mismatch(self):
        self.write_proof(historical_proof())
        runner = FakeRunner({"status": "not_verifiable", "reason": "RECEIPT_UNAVAILABLE"}, code=2)
        result = verify_proof(HISTORICAL_EVIDENCE, HISTORICAL_EVIDENCE["sha256"],
                              proofs_dir=self.proofs, runner=runner, catalog=self.catalog)
        self.assertEqual(result["status"], "not_verifiable")
        self.assertEqual(result["reason"], "RECEIPT_UNAVAILABLE")
        public = (PUBLIC / "app.js").read_text()
        self.assertIn('RECEIPT_UNAVAILABLE: "Recibo no disponible."', public)
        self.assertNotIn('RECEIPT_UNAVAILABLE: "Evidencia no registrada."', public)
        self.assertIn('REGISTRATION_PENDING: "Pendiente de confirmación."', public)
        self.assertIn('ORIGIN_UNKNOWN: "Origen inválido o desconocido."', public)

    def test_f01_pending_unregistered_and_mismatch_remain_distinct(self):
        self.write_proof(historical_proof())
        pending = verify_proof(HISTORICAL_EVIDENCE, HISTORICAL_EVIDENCE["sha256"], proofs_dir=self.proofs,
                               runner=FakeRunner({"status": "not_verifiable", "reason": "REGISTRATION_PENDING"}, code=2),
                               catalog=self.catalog)
        missing = verify_proof(HISTORICAL_EVIDENCE | {"reference": "ev-" + "c" * 32}, "d" * 64,
                               proofs_dir=self.proofs, runner=FakeRunner({"status": "match"}), catalog=self.catalog)
        mismatch = verify_proof(HISTORICAL_EVIDENCE, "b" * 64, proofs_dir=self.proofs,
                                runner=FakeRunner({"status": "mismatch"}, code=3), catalog=self.catalog)
        self.assertEqual(pending["reason"], "REGISTRATION_PENDING")
        self.assertEqual(missing, {"status": "not_verifiable", "reason": "EVIDENCE_UNREGISTERED"})
        self.assertEqual(mismatch["status"], "mismatch")

    def test_t07_rpc_failure_is_not_presented_as_mismatch(self):
        self.write_proof(historical_proof())
        runner = FakeRunner({"status": "not_verifiable", "reason": "RPC_UNAVAILABLE"}, code=2)
        result = verify_proof(HISTORICAL_EVIDENCE, HISTORICAL_EVIDENCE["sha256"],
                              proofs_dir=self.proofs, runner=runner, catalog=self.catalog)
        self.assertEqual(result["status"], "not_verifiable")
        self.assertEqual(result["reason"], "RPC_UNAVAILABLE")
        self.assertNotEqual(result["status"], "mismatch")

    def test_t08_client_cannot_control_rpc_or_contract_addresses(self):
        source = SERVER.read_text()
        public = (PUBLIC / "app.js").read_text()
        self.assertIn('class Candidate(BaseModel):', source)
        self.assertIn('extra="forbid"', source)
        self.assertNotIn("rpcUrl", source)
        self.assertNotIn(HISTORICAL, public)
        self.assertNotIn(INSTITUTIONAL, public)
        self.assertNotIn("avax-test.network", public)
        with self.assertRaises(OriginError):
            resolve_origin(historical_proof()["destination"] | {"rpcUrl": "https://example.invalid"}, self.catalog)

    def test_t09_frontend_keeps_existing_verification_states(self):
        public = (PUBLIC / "app.js").read_text()
        self.assertIn('match: "Coincide"', public)
        self.assertIn('mismatch: "No coincide"', public)
        self.assertIn('not_verifiable: "No verificable"', public)
        self.assertIn('POST", body: {sha256}', public)
        self.assertIn("/recepcion/evidencia", public)
        self.assertIn("result.contractAddress", public)
        self.assertIn("result.deploymentKind", public)
        self.assertIn("result.rpcProfileId", public)
        self.assertIn("Despliegue institucional", public)
        self.assertIn("Despliegue histórico", public)

    def test_t10_active_profile_remains_fuji_c_chain(self):
        profiles = json.loads((GATEWAY / "config/profiles.json").read_text())
        self.assertEqual(profiles["activeProfile"], "fuji-c-chain")
        self.assertEqual(self.catalog["activeProfile"], "fuji-c-chain")
        self.assertEqual(self.catalog["institutional"]["rpcProfileId"], INSTITUTIONAL_PROFILE)

    def test_t11_published_descriptors_and_historical_registry_remain_intact(self):
        deployment = json.loads((GATEWAY / "deployments/fuji-c-chain/fojasia-institutional/deployment.json").read_text())
        smoke = json.loads((GATEWAY / "deployments/fuji-c-chain/fojasia-institutional/smoke-verification.json").read_text())
        self.assertEqual(deployment["historicalDocumentRegistry"]["address"], HISTORICAL)
        self.assertTrue(deployment["historicalDocumentRegistry"]["preserved"])
        self.assertEqual(deployment["contracts"]["DocumentRegistry"]["address"], INSTITUTIONAL)
        self.assertEqual(smoke["registrationCount"], {"institutional": 1, "historical": 4})
        self.assertEqual(self.catalog["historical"]["codeHash"], deployment["historicalDocumentRegistry"]["codeHash"])
        self.assertTrue((GATEWAY / "src" / "cli.mjs").is_file())

    def test_t12_changes_and_results_contain_no_secrets(self):
        files = [
            Path(__file__).with_name("deployments.py"), SERVER, PUBLIC / "app.js",
            GATEWAY / "deployments/fuji-c-chain/fojasia-institutional/smoke-register.json",
        ]
        blob = "\n".join(path.read_text() for path in files)
        self.assertNotRegex(blob, r"(?i)(BEGIN (EC |OPENSSH )?PRIVATE KEY|mnemonic|FOJASIA_PASSWORD_FILE\s*=)")
        self.assertNotIn("keystore", blob.lower())

    def test_historical_proof_without_invented_deployment_id_keeps_persisted_origin(self):
        proof = historical_proof()
        del proof["destination"]["deploymentId"]
        origin = resolve_origin(proof["destination"], self.catalog)
        self.assertEqual(origin["id"], "historical")
        self.assertNotIn("deploymentId", origin)

    def test_catalog_fields_come_from_canonical_descriptors(self):
        institutional = json.loads((GATEWAY / "deployments/fuji-c-chain/fojasia-institutional/document-registry.json").read_text())
        for field in CATALOG_FIELDS:
            self.assertEqual(self.catalog["institutional"][field], institutional["destination"][field])
        self.assertEqual(self.catalog["historical"]["contractAddress"], HISTORICAL)
        self.assertNotEqual(
            sha256((PUBLIC / "app.js").read_bytes()).hexdigest(),
            "",
        )
