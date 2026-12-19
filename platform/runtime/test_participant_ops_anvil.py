"""Anvil coverage for institutional signing. Synthetic wallets only. No Fuji writes."""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json
import os
import subprocess
import tempfile
import unittest

from runtime import participant_ops as ops

GATEWAY = Path(__file__).resolve().parents[2] / "blockchain"
ANVIL = GATEWAY / "node_modules" / "@foundry-rs" / "anvil"
PLAN = json.loads(Path(__file__).with_name("e2e_execution_manifest.json").read_text())
ACTOR = SimpleNamespace(
    actor_id="anvil-actor", organization_id="10000000-0000-4000-8000-000000000002",
    roles=frozenset({"gestor"}),
    permissions=frozenset({"case:create", "case:read", "document:upload", "approval:request"}),
)


@unittest.skipUnless(ANVIL.exists(), "anvil unavailable")
class AnvilParticipantOpsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture_file = tempfile.NamedTemporaryFile(prefix="fojasia-r4-", suffix=".json", delete=False)
        cls.fixture_file.close()
        cls.process = subprocess.Popen(
            ["node", "scripts/anvil-e2e-ops-fixture.mjs", cls.fixture_file.name],
            cwd=GATEWAY, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        ready = cls.process.stdout.readline().strip()
        if ready != "FIXTURE_READY":
            err = cls.process.stderr.read()
            cls.process.kill()
            raise AssertionError(err or ready)
        cls.fixture = json.loads(Path(cls.fixture_file.name).read_text())

    @classmethod
    def tearDownClass(cls):
        if cls.process.poll() is None:
            cls.process.terminate()
            try:
                cls.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                cls.process.kill()
        Path(cls.fixture_file.name).unlink(missing_ok=True)

    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.journal = str(Path(self.tmp.name) / "ops.sqlite")
        self.previous = {key: os.environ.get(key) for key in (
            "FOJASIA_PARTICIPANT_OPS", "FOJASIA_OPS_FIXTURE", "FOJASIA_ANVIL_WRITES",
            "FOJASIA_OPS_JOURNAL", "FOJASIA_REGISTRAR_INGEST",
        )}
        os.environ["FOJASIA_PARTICIPANT_OPS"] = "1"
        os.environ["FOJASIA_OPS_FIXTURE"] = self.fixture_file.name
        os.environ["FOJASIA_ANVIL_WRITES"] = "1"
        os.environ["FOJASIA_OPS_JOURNAL"] = self.journal
        os.environ["FOJASIA_REGISTRAR_INGEST"] = "anvil-ingest-token"
        ops.reset_journal(self.journal)

    def tearDown(self):
        ops.STORE.reset()
        self.tmp.cleanup()
        for key, value in self.previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def bind(self, role, account):
        challenge = ops.issue_challenge(ACTOR, account, 43113)
        signed = subprocess.run(
            ["node", "scripts/anvil-sign-challenge.mjs", self.fixture_file.name, role, challenge["message"]],
            cwd=GATEWAY, capture_output=True, text=True, timeout=20, check=False,
        )
        self.assertEqual(signed.returncode, 0, signed.stderr)
        return ops.bind_wallet(ACTOR, account, 43113, challenge["nonce"], signed.stdout.strip())

    def send(self, role, intent):
        result = subprocess.run(
            ["node", "scripts/anvil-send-intent.mjs", self.fixture_file.name, role,
             json.dumps({
                 "to": intent["to"], "data": intent["data"], "nonce": intent["nonce"],
                 "gasLimit": intent["gasLimit"], "gasPrice": intent["gasPrice"],
             })],
            cwd=GATEWAY, capture_output=True, text=True, timeout=30, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def execute(self, operation_id, role):
        current = ops.STORE.operations.get(operation_id, {})
        if current.get("status") == "CONFIRMED":
            return {"status": "CONFIRMED", "receipt": current.get("receipt") or {"state": {}}}
        account = self.fixture["deployment"]["roles"].get(role) or self.fixture["deployment"]["registrar"]
        self.bind(role, account)
        simulated = ops.simulate_operation(ACTOR, operation_id, account, 43113)
        self.assertTrue(simulated["readOnly"])
        intent = ops.create_intent(ACTOR, operation_id, account, 43113)
        checked = ops.revalidate(ACTOR, intent["intentId"], account, 43113)
        self.assertTrue(checked["submitAllowed"])
        self.assertEqual(checked["data"], intent["data"])
        tx_hash = self.send(role, checked)
        reported = ops.report_submission(ACTOR, intent["intentId"], {
            "account": account, "chainId": 43113, "txHash": tx_hash,
        })
        self.assertEqual(reported["status"], "CONFIRMED", reported)
        return reported

    def gateway_register(self, operation_id, request):
        prepared = ops.prepare_registrar("anvil-ingest-token", operation_id, request)
        self.assertFalse(prepared["submitAllowed"])
        self.assertGreater(int(prepared["reservedWei"]), 0)
        request_file = Path(self.tmp.name) / f"{operation_id}-request.json"
        request_file.write_text(json.dumps(request))
        result = subprocess.run(
            ["node", "scripts/anvil-gateway-register.mjs", self.fixture_file.name, str(request_file)],
            cwd=GATEWAY, capture_output=True, text=True, timeout=40, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["status"], "confirmed", payload)
        ingested = ops.ingest_registrar("anvil-ingest-token", operation_id, request, payload["txHash"])
        self.assertEqual(ingested["status"], "CONFIRMED", ingested)
        return ingested

    def test_t01_correct_wallet_and_authorized_role(self):
        identity = ops.identify(self.fixture["deployment"]["roles"]["requester"])
        self.assertEqual(identity["role"], "requester")
        self.assertTrue(identity["enabled"])

    def test_t02_unknown_wallet_is_blocked(self):
        identity = ops.identify("0x1111111111111111111111111111111111111111")
        self.assertEqual(identity["reason"], "WALLET_UNKNOWN")

    def test_t12_r2_locked_before_r1(self):
        catalog = ops.catalog()
        status = {item["id"]: item["status"] for item in catalog["operations"]}
        self.assertEqual(status["R1"], "READY")
        self.assertEqual(status["R2"], "LOCKED")

    def test_t16_verifier_cannot_write(self):
        identity = ops.identify(self.fixture["deployment"]["roles"]["verifier"])
        self.assertEqual(identity["reason"], "VERIFIER_READ_ONLY")
        account = self.fixture["deployment"]["roles"]["verifier"]
        self.bind("verifier", account)
        with self.assertRaises(ops.OpsError) as raised:
            ops.create_intent(ACTOR, "R1", account, 43113)
        self.assertEqual(raised.exception.status, 403)

    def test_t17_registrar_has_no_browser_intent(self):
        identity = ops.identify(self.fixture["deployment"]["registrar"])
        self.assertEqual(identity["reason"], "REGISTRAR_CUSTODY")

    def test_t09_unknown_hash_stays_uncertain_and_blocks_next(self):
        account = self.fixture["deployment"]["roles"]["requester"]
        self.bind("requester", account)
        intent = ops.create_intent(ACTOR, "R1", account, 43113)
        ops.STORE.operations["R1"] = {
            "status": "SUBMITTED", "txHash": "0x" + "11" * 32, "from": account,
            "nonce": intent["nonce"], "to": intent["to"], "data": intent["data"],
        }
        result = ops.reconcile(ACTOR, "R1")
        self.assertEqual(result["status"], "UNCERTAIN")
        catalog = ops.catalog()
        status = {item["id"]: item["status"] for item in catalog["operations"]}
        self.assertEqual(status["R2"], "LOCKED")

    def recover_lost_hash(self, operation_id, role):
        account = self.fixture["deployment"]["roles"].get(role) or self.fixture["deployment"]["registrar"]
        self.bind(role, account)
        intent = ops.create_intent(ACTOR, operation_id, account, 43113)
        checked = ops.revalidate(ACTOR, intent["intentId"], account, 43113)
        tx_hash = self.send(role, checked)
        ops.mark_uncertain(ACTOR, intent["intentId"], account, 43113)
        reserved = ops.journal().reserved_wei()
        ops.journal().close()
        ops.open_journal(self.journal)
        self.assertEqual(ops.journal().operation(operation_id)["status"], "UNCERTAIN")
        self.assertEqual(ops.journal().reserved_wei(), reserved)
        recovered = ops.recover_submission(ACTOR, intent["intentId"], account, 43113, tx_hash)
        self.assertEqual(recovered["status"], "CONFIRMED", recovered)
        return recovered

    def test_t14_t15_t37_t38_complete_rejection_and_approval_on_anvil(self):
        self.recover_lost_hash("R1", "requester")
        self.execute("R2", "source")
        self.execute("R3", "receiver")
        rejected = self.execute("R4", "reviewer")
        self.assertFalse(rejected["receipt"]["state"]["approved"])
        observation = ops.observe()
        self.assertTrue(observation["rejection"]["caseOpen"])
        self.assertTrue(observation["rejection"]["acknowledged"])
        self.assertFalse(observation["rejection"]["isApproved"])
        self.assertEqual(observation["rejection"]["closedVersion"], "0")
        self.assertFalse(observation["rejection"]["manifestPresent"])
        denial = ops._run("finalize-denial")
        self.assertTrue(denial["denied"])

        self.execute("A1", "requester")
        self.execute("A2", "source")
        self.execute("A3", "receiver")
        approved = self.execute("A4", "reviewer")
        self.assertTrue(approved["receipt"]["state"]["approved"])
        with self.assertRaises(ops.OpsError) as blocked:
            self.bind("reviewer", self.fixture["deployment"]["roles"]["reviewer"])
            ops.create_intent(ACTOR, "A7", self.fixture["deployment"]["roles"]["reviewer"], 43113)
        self.assertEqual(blocked.exception.code, "operation_locked")

        a5 = dict(PLAN["registrarRequests"]["A5"])
        with self.assertRaises(ops.OpsError) as missing:
            ops.ingest_registrar("anvil-ingest-token", "A5", a5, "0x" + "11" * 32)
        self.assertEqual(missing.exception.code, "reservation_required")
        self.gateway_register("A5", a5)
        with self.assertRaises(ops.OpsError) as still_blocked:
            self.bind("reviewer", self.fixture["deployment"]["roles"]["reviewer"])
            ops.create_intent(ACTOR, "A7", self.fixture["deployment"]["roles"]["reviewer"], 43113)
        self.assertEqual(still_blocked.exception.code, "operation_locked")
        digest = ops._run("manifest-digest")["digest"]
        a6 = json.loads(json.dumps(PLAN["registrarRequests"]["A6"]))
        a6["evidence"]["sha256"] = digest
        self.gateway_register("A6", a6)
        closed = self.execute("A7", "reviewer")
        self.assertEqual(closed["receipt"]["state"]["closedVersion"], "1")
        observation = ops.observe()
        self.assertEqual(observation["approval"]["closedVersion"], "1")
        self.assertTrue(observation["approval"]["manifestPresent"])
        self.assertEqual(observation["activeProfile"], "fuji-c-chain")

        recovered = ops.reconcile(ACTOR, "R1")
        self.assertEqual(recovered["status"], "CONFIRMED")
        spent = ops.journal().spent_wei()
        again = ops.reconcile(ACTOR, "R1")
        self.assertEqual(again["status"], "CONFIRMED")
        self.assertEqual(ops.journal().spent_wei(), spent)

    def test_z_t10_reverted_receipt_is_not_confirmed(self):
        if ops.observe()["rejection"]["caseOpen"] is not True:
            self.execute("R1", "requester")
        account = self.fixture["deployment"]["roles"]["requester"]
        prepared = ops._run("prepare", {"operationId": "R1"})
        nonce = ops._run("nonce", {"account": account})["nonce"]
        tx_hash = self.send("requester", {**prepared, "nonce": nonce, "gasLimit": 154372})
        result = ops._run("reconcile", {
            "operationId": "R1", "txHash": tx_hash, "from": account,
            "nonce": nonce, "to": prepared["to"], "data": prepared["data"],
            "gasLimit": 154372, "gasPrice": prepared["gasPrice"], "maxFeeWei": prepared["maxFeeWei"],
        })
        self.assertEqual(result["status"], "REVERTED")
        self.assertTrue(result.get("feeWei"))
