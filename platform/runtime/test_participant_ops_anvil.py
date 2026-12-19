"""Anvil coverage for institutional signing. Synthetic wallets only. No Fuji writes."""

from pathlib import Path
from types import SimpleNamespace
import json
import os
import subprocess
import tempfile
import unittest

from runtime import participant_ops as ops

GATEWAY = Path(__file__).resolve().parents[2] / "blockchain"
ANVIL = GATEWAY / "node_modules" / "@foundry-rs" / "anvil"
ACTOR = SimpleNamespace(actor_id="anvil-actor")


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
        ops.STORE.reset()
        self.previous = {key: os.environ.get(key) for key in (
            "FOJASIA_PARTICIPANT_OPS", "FOJASIA_OPS_FIXTURE", "FOJASIA_ANVIL_WRITES",
        )}
        os.environ["FOJASIA_PARTICIPANT_OPS"] = "1"
        os.environ["FOJASIA_OPS_FIXTURE"] = self.fixture_file.name
        os.environ["FOJASIA_ANVIL_WRITES"] = "1"

    def tearDown(self):
        ops.STORE.reset()
        for key, value in self.previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def send(self, role, intent):
        result = subprocess.run(
            ["node", "scripts/anvil-send-intent.mjs", self.fixture_file.name, role,
             json.dumps({"to": intent["to"], "data": intent["data"], "nonce": intent["nonce"], "gasLimit": intent["gasLimit"]})],
            cwd=GATEWAY, capture_output=True, text=True, timeout=30, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def execute(self, operation_id, role):
        if ops.STORE.operations.get(operation_id, {}).get("status") == "CONFIRMED":
            return {"status": "CONFIRMED", "receipt": ops.STORE.operations[operation_id].get("receipt", {"state": {}})}
        account = self.fixture["deployment"]["roles"].get(role) or self.fixture["deployment"]["registrar"]
        intent = ops.create_intent(ACTOR, operation_id, account, 43113)
        checked = ops.revalidate(intent["intentId"], account, 43113)
        self.assertTrue(checked["submitAllowed"])
        tx_hash = self.send(role, checked)
        reported = ops.report_submission(intent["intentId"], {"txHash": tx_hash})
        self.assertEqual(reported["status"], "CONFIRMED", reported)
        return reported

    def execute_registrar(self, operation_id):
        prepared = ops._run("prepare", {"operationId": operation_id})
        nonce = ops._run("nonce", {"account": prepared["from"]})["nonce"]
        tx_hash = self.send("registrar", {**prepared, "nonce": nonce})
        ops.STORE.operations[operation_id] = {
            "status": "SUBMITTED", "txHash": tx_hash, "from": prepared["from"],
            "nonce": nonce, "to": prepared["to"], "data": prepared["data"],
        }
        reported = ops.reconcile(operation_id)
        self.assertEqual(reported["status"], "CONFIRMED", reported)
        return reported

    def test_t01_correct_wallet_and_authorized_role(self):
        identity = ops.identify(self.fixture["deployment"]["roles"]["requester"])
        self.assertEqual(identity["role"], "requester")
        self.assertTrue(identity["enabled"])

    def test_t02_unknown_wallet_is_blocked(self):
        identity = ops.identify("0x1111111111111111111111111111111111111111")
        self.assertEqual(identity["reason"], "WALLET_UNKNOWN")

    def test_t12_r2_locked_before_r1(self):
        ops.STORE.reset()
        catalog = ops.catalog()
        status = {item["id"]: item["status"] for item in catalog["operations"]}
        self.assertEqual(status["R1"], "READY")
        self.assertEqual(status["R2"], "LOCKED")

    def test_t16_verifier_cannot_write(self):
        identity = ops.identify(self.fixture["deployment"]["roles"]["verifier"])
        self.assertEqual(identity["reason"], "VERIFIER_READ_ONLY")
        with self.assertRaises(ops.OpsError) as raised:
            ops.create_intent(ACTOR, "R1", self.fixture["deployment"]["roles"]["verifier"], 43113)
        self.assertEqual(raised.exception.status, 403)

    def test_t17_registrar_has_no_browser_intent(self):
        identity = ops.identify(self.fixture["deployment"]["registrar"])
        self.assertEqual(identity["reason"], "REGISTRAR_CUSTODY")

    def test_t09_unknown_hash_stays_uncertain_and_blocks_next(self):
        account = self.fixture["deployment"]["roles"]["requester"]
        intent = ops.create_intent(ACTOR, "R1", account, 43113)
        ops.STORE.operations["R1"] = {
            "status": "SUBMITTED", "txHash": "0x" + "11" * 32, "from": account,
            "nonce": intent["nonce"], "to": intent["to"], "data": intent["data"],
        }
        result = ops.reconcile("R1")
        self.assertEqual(result["status"], "UNCERTAIN")
        catalog = ops.catalog()
        status = {item["id"]: item["status"] for item in catalog["operations"]}
        self.assertEqual(status["R2"], "LOCKED")
        ops.STORE.reset()

    def test_t14_t15_complete_rejection_and_approval_on_anvil(self):
        self.execute("R1", "requester")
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
        self.execute_registrar("A5")
        self.execute_registrar("A6")
        closed = self.execute("A7", "reviewer")
        self.assertEqual(closed["receipt"]["state"]["closedVersion"], "1")
        observation = ops.observe()
        self.assertEqual(observation["approval"]["closedVersion"], "1")
        self.assertTrue(observation["approval"]["manifestPresent"])

        recovered = ops.reconcile("R1")
        self.assertEqual(recovered["status"], "CONFIRMED")
        catalog = ops.catalog()
        self.assertEqual({item["id"]: item["status"] for item in catalog["operations"]}["R1"], "CONFIRMED")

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
        })
        self.assertEqual(result["status"], "REVERTED")
