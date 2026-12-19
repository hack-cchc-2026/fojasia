"""Unit coverage for institutional signing intents. No Fuji writes."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from types import SimpleNamespace
from unittest.mock import patch
import json
import os
import unittest

from runtime import participant_ops as ops
from runtime.ops_journal import OpsJournal
from runtime.participant_ops import OpsError

PLAN = Path(__file__).with_name("e2e_execution_manifest.json")
PUBLIC = Path(__file__).resolve().parents[1] / "public" / "app.js"
ORG = "10000000-0000-4000-8000-000000000002"
ACTOR = SimpleNamespace(
    actor_id="10000000-0000-4000-8000-000000000011", organization_id=ORG,
    roles=frozenset({"gestor"}),
    permissions=frozenset({"case:create", "case:read", "document:upload", "approval:request"}),
)
OTHER = SimpleNamespace(
    actor_id="10000000-0000-4000-8000-000000000012", organization_id=ORG,
    roles=frozenset({"aprobador"}),
    permissions=frozenset({"case:read", "approval:decide"}),
)
READER = SimpleNamespace(
    actor_id="10000000-0000-4000-8000-000000000013", organization_id=ORG,
    roles=frozenset({"profesional"}), permissions=frozenset({"case:read"}),
)
REQUESTER = "0x14099E209BA3De3bCf7D22E87F87314513ae0a86"
UNKNOWN = "0x1111111111111111111111111111111111111111"
SIM = {
    "to": "0x5209348F7840cbde9d4FEACF12E71159E6D72128",
    "data": "0x84355b17",
    "nonce": 0, "nonceLatest": 0, "noncePending": 0,
    "method": "open", "contract": "CaseRegistry", "decoded": [],
    "simulation": "ok", "codeHash": "0x" + "11" * 32,
    "fee": {"gasPrice": "25000000000", "estimate": "90000", "gasLimit": 154372,
            "maxFeeWei": "3859300000000000", "withinBudget": True},
}


def catalog_payload():
    plan = json.loads(PLAN.read_text())
    operations = []
    roles = {
        "R1": "requester", "R2": "source", "R3": "receiver", "R4": "reviewer",
        "A1": "requester", "A2": "source", "A3": "receiver", "A4": "reviewer",
        "A5": "registrar", "A6": "registrar", "A7": "reviewer",
    }
    depends = {
        "R1": [], "R2": ["R1"], "R3": ["R2"], "R4": ["R3"],
        "A1": ["R4"], "A2": ["A1"], "A3": ["A2"], "A4": ["A3"],
        "A5": ["A4"], "A6": ["A5"], "A7": ["A5", "A6"],
    }
    for item in plan["operations"]:
        operations.append({
            "id": item["id"], "role": roles[item["id"]], "dependsOn": depends[item["id"]],
            "custody": "institutional" if item["id"] in {"A5", "A6"} else "participant",
            "method": "open", "contract": "CaseRegistry", "purpose": item["id"],
            "contractAddress": item["to"], "expectedSigner": item["from"], "gasLimit": item["gasLimit"],
        })
    return {
        "network": "Avalanche Fuji C-Chain", "limits": plan["limits"], "operations": operations,
    }


class ParticipantOpsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.journal = str(Path(self.tmp.name) / "ops.sqlite")
        self.env = patch.dict(os.environ, {
            "FOJASIA_PARTICIPANT_OPS": "1", "FOJASIA_OPS_JOURNAL": self.journal,
        }, clear=False)
        self.env.start()
        self.addCleanup(self.env.stop)
        ops.reset_journal(self.journal)
        self.addCleanup(ops.STORE.reset)

    def bind(self, actor, account, run):
        challenge = ops.issue_challenge(actor, account, 43113)
        return ops.bind_wallet(actor, account, 43113, challenge["nonce"], "0x" + "ab" * 65)

    def test_plan_hash_matches_accepted_manifest(self):
        self.assertEqual(ops.canonical_plan_hash(), ops.PLAN_HASH)

    def test_feature_flag_defaults_off(self):
        with patch.dict(os.environ, {"FOJASIA_PARTICIPANT_OPS": ""}, clear=False):
            os.environ.pop("FOJASIA_PARTICIPANT_OPS", None)
            self.assertFalse(ops.feature_enabled())

    def test_fuji_writes_remain_blocked(self):
        self.assertFalse(ops.fuji_writes_enabled())
        self.assertFalse(ops.submit_allowed())

    def test_frontend_does_not_hardcode_rpc_or_contract_addresses(self):
        public = PUBLIC.read_text()
        self.assertNotIn("avax-test.network", public)
        self.assertNotIn("0x5209348F7840cbde9d4FEACF12E71159E6D72128", public)
        self.assertNotIn("0x1235806bd3977D92Df0130518B16ED1478C19e80", public)
        self.assertNotIn("keystore", public.lower())
        self.assertIn("eth_requestAccounts", public)
        self.assertIn("personal_sign", public)
        self.assertIn("eip6963:announceProvider", public)
        self.assertIn("window.avalanche", public)

    def test_wrong_wallet_cannot_create_intent(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
            self.bind(ACTOR, REQUESTER, self.fake_run)
            with self.assertRaises(OpsError) as raised:
                ops.create_intent(ACTOR, "R1", UNKNOWN, 43113)
        self.assertEqual(raised.exception.code, "account_changed")

    def test_wrong_chain_is_rejected(self):
        with self.assertRaises(OpsError) as raised:
            ops.create_intent(ACTOR, "R1", REQUESTER, 1)
        self.assertEqual(raised.exception.code, "wrong_chain")

    def test_sequence_lock_blocks_r2_before_r1(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
            self.bind(ACTOR, "0xFa282107229Dcb94Acb913cC1d4e0442734F4c23", self.fake_run)
            with self.assertRaises(OpsError) as raised:
                ops.create_intent(ACTOR, "R2", "0xFa282107229Dcb94Acb913cC1d4e0442734F4c23", 43113)
        self.assertEqual(raised.exception.code, "operation_locked")

    def test_registrar_and_verifier_cannot_sign_from_browser(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
            ops.STORE.operations["R4"] = {"status": "CONFIRMED"}
            ops.STORE.operations["A1"] = {"status": "CONFIRMED"}
            ops.STORE.operations["A2"] = {"status": "CONFIRMED"}
            ops.STORE.operations["A3"] = {"status": "CONFIRMED"}
            ops.STORE.operations["A4"] = {"status": "CONFIRMED"}
            with self.assertRaises(OpsError) as registrar:
                ops.create_intent(ACTOR, "A5", "0xEDe7049B8cfd995E96BF43dd0c1DF61a24D19eB4", 43113)
            with self.assertRaises(OpsError) as verifier:
                ops.identify("0xD84228dAC7635B57c9543955014eb61976EABcF5")
                self.bind(ACTOR, "0xD84228dAC7635B57c9543955014eb61976EABcF5", self.fake_run)
                ops.create_intent(ACTOR, "R1", "0xD84228dAC7635B57c9543955014eb61976EABcF5", 43113)
        self.assertEqual(registrar.exception.code, "operation_locked")
        self.assertEqual(verifier.exception.status, 403)

    def test_tampered_destination_is_rejected(self):
        ops.STORE.intents["intent"] = {
            "intentId": "intent", "operationId": "R1", "account": REQUESTER,
            "to": "0x5209348F7840cbde9d4FEACF12E71159E6D72128", "data": "0x84355b17",
            "nonce": 0, "chainId": 43113, "actor": str(ACTOR.actor_id),
        }
        with patch.object(ops, "_run", side_effect=self.fake_run):
            self.bind(ACTOR, REQUESTER, self.fake_run)
            with patch.object(ops, "submit_allowed", return_value=True):
                with self.assertRaises(OpsError) as raised:
                    ops.report_submission(ACTOR, "intent", {
                        "account": REQUESTER, "chainId": 43113,
                        "txHash": "0x" + "ab" * 32,
                        "to": "0x1111111111111111111111111111111111111111",
                        "data": "0x84355b17",
                    })
        self.assertEqual(raised.exception.code, "destination_tampered")

    def test_fuji_report_is_blocked_even_with_tx_hash(self):
        ops.STORE.intents["intent"] = {
            "intentId": "intent", "operationId": "R1", "account": REQUESTER,
            "to": "0x5209348F7840cbde9d4FEACF12E71159E6D72128", "data": "0x84355b17",
            "nonce": 0, "chainId": 43113, "actor": str(ACTOR.actor_id),
        }
        with patch.object(ops, "_run", side_effect=self.fake_run):
            self.bind(ACTOR, REQUESTER, self.fake_run)
            with self.assertRaises(OpsError) as raised:
                ops.report_submission(ACTOR, "intent", {
                    "account": REQUESTER, "chainId": 43113, "txHash": "0x" + "ab" * 32,
                })
        self.assertEqual(raised.exception.code, "fuji_write_blocked")

    def test_signature_rejection_does_not_confirm(self):
        ops.STORE.intents["intent"] = {
            "intentId": "intent", "operationId": "R1", "account": REQUESTER, "actor": str(ACTOR.actor_id),
        }
        with patch.object(ops, "_run", side_effect=self.fake_run):
            self.bind(ACTOR, REQUESTER, self.fake_run)
            result = ops.reject_signature(ACTOR, "intent", REQUESTER, 43113)
        self.assertEqual(result["status"], "SIGNATURE_REJECTED")
        self.assertNotEqual(ops.STORE.operations["R1"]["status"], "CONFIRMED")

    def test_t21_reader_cannot_execute(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
            with self.assertRaises(OpsError) as raised:
                ops.create_intent(READER, "R1", REQUESTER, 43113)
        self.assertEqual(raised.exception.code, "institutional_execute_denied")

    def test_t22_second_actor_cannot_touch_foreign_intent(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
            self.bind(ACTOR, REQUESTER, self.fake_run)
            intent = ops.create_intent(ACTOR, "R1", REQUESTER, 43113)
            self.bind(OTHER, REQUESTER, self.fake_run)
            with self.assertRaises(OpsError) as raised:
                ops.reject_signature(OTHER, intent["intentId"], REQUESTER, 43113)
        self.assertEqual(raised.exception.code, "intent_owner_mismatch")

    def test_t23_declared_wallet_without_proof_is_rejected(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
            with self.assertRaises(OpsError) as raised:
                ops.create_intent(ACTOR, "R1", REQUESTER, 43113)
        self.assertEqual(raised.exception.code, "wallet_unbound")

    def test_t24_wallet_challenge_replay_is_rejected(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
            challenge = ops.issue_challenge(ACTOR, REQUESTER, 43113)
            ops.bind_wallet(ACTOR, REQUESTER, 43113, challenge["nonce"], "0x" + "ab" * 65)
            with self.assertRaises(OpsError) as raised:
                ops.bind_wallet(ACTOR, REQUESTER, 43113, challenge["nonce"], "0x" + "ab" * 65)
        self.assertEqual(raised.exception.code, "challenge_replayed")

    def test_t25_concurrent_intents_are_exclusive(self):
        results = []
        with patch.object(ops, "_run", side_effect=self.fake_run):
            self.bind(ACTOR, REQUESTER, self.fake_run)

            def worker():
                try:
                    results.append(ops.create_intent(ACTOR, "R1", REQUESTER, 43113)["intentId"])
                except OpsError as error:
                    results.append(error.code)

            threads = [Thread(target=worker) for _ in range(2)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        self.assertEqual(sum(1 for item in results if item in {"operation_locked", "intent_conflict"}), 1)
        self.assertEqual(sum(1 for item in results if item not in {"operation_locked", "intent_conflict"}), 1)

    def test_t26_restart_recovers_pending_intent(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
            self.bind(ACTOR, REQUESTER, self.fake_run)
            intent = ops.create_intent(ACTOR, "R1", REQUESTER, 43113)
        ops.journal().close()
        ops.open_journal(self.journal)
        recovered = ops.journal().intent(intent["intentId"])
        self.assertEqual(recovered["status"], "AWAITING_SIGNATURE")
        self.assertEqual(ops.STORE.operations["R1"]["status"], "AWAITING_SIGNATURE")

    def test_t27_reconcile_counts_fee_once(self):
        ops.STORE.operations["R1"] = {
            "status": "SUBMITTED", "txHash": "0x" + "11" * 32, "from": REQUESTER,
            "nonce": 0, "to": SIM["to"], "data": SIM["data"],
        }
        receipt = {"status": "CONFIRMED", "txHash": "0x" + "11" * 32, "feeWei": "1000", "state": {}}
        with patch.object(ops, "_run", return_value=receipt):
            first = ops.reconcile(ACTOR, "R1")
            second = ops.reconcile(ACTOR, "R1")
        self.assertEqual(first["status"], "CONFIRMED")
        self.assertEqual(second["status"], "CONFIRMED")
        self.assertEqual(ops.journal().spent_wei(), 1000)

    def test_t28_repeated_simulation_does_not_lock_operation(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
            first = ops.simulate_operation(READER, "R1", REQUESTER, 43113)
            second = ops.simulate_operation(READER, "R1", REQUESTER, 43113)
        self.assertTrue(first["readOnly"] and second["readOnly"])
        self.assertNotIn("R1", ops.STORE.operations)

    def test_t29_expired_unsigned_intent_can_be_released(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
            self.bind(ACTOR, REQUESTER, self.fake_run)
            intent = ops.create_intent(ACTOR, "R1", REQUESTER, 43113)
        expired = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
        record = ops.journal().operation("R1")
        record["expires_at"] = expired
        record["signature_requested"] = 0
        ops.journal().save_operation(record)
        stored = ops.journal().intent(intent["intentId"])
        stored["expiresAt"] = expired
        stored["signatureRequested"] = False
        ops.journal().save_intent(stored)
        ops.expire_stale()
        self.assertEqual(ops.journal().operation("R1")["status"], "READY")

    def test_t30_nonce_change_blocks_revalidation(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
            self.bind(ACTOR, REQUESTER, self.fake_run)
            intent = ops.create_intent(ACTOR, "R1", REQUESTER, 43113)
        stale = dict(SIM, nonce=1, noncePending=1, nonceLatest=1, from_address=REQUESTER)
        def fake(command, payload=None):
            if command == "revalidate":
                return {**SIM, "from": REQUESTER, "nonce": 1, "nonceLatest": 1, "noncePending": 1, "data": SIM["data"]}
            return self.fake_run(command, payload)
        with patch.object(ops, "_run", side_effect=fake):
            with self.assertRaises(OpsError) as raised:
                ops.revalidate(ACTOR, intent["intentId"], REQUESTER, 43113)
        self.assertEqual(raised.exception.code, "intent_stale")

    def test_t31_gas_above_limit_is_rejected(self):
        def fake(command, payload=None):
            if command in {"simulate", "revalidate"}:
                return {**SIM, "from": REQUESTER, "fee": {**SIM["fee"], "estimate": "999999"}}
            return self.fake_run(command, payload)
        with patch.object(ops, "_run", side_effect=fake):
            self.bind(ACTOR, REQUESTER, self.fake_run)
            with self.assertRaises(OpsError) as raised:
                ops.create_intent(ACTOR, "R1", REQUESTER, 43113)
        self.assertEqual(raised.exception.code, "gas_limit")

    def test_t32_fee_increase_is_rejected_on_revalidate(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
            self.bind(ACTOR, REQUESTER, self.fake_run)
            intent = ops.create_intent(ACTOR, "R1", REQUESTER, 43113)
        def fake(command, payload=None):
            if command == "revalidate":
                return {**SIM, "from": REQUESTER, "fee": {**SIM["fee"], "maxFeeWei": str(10**16 + 1), "withinBudget": False}}
            return self.fake_run(command, payload)
        with patch.object(ops, "_run", side_effect=fake):
            with self.assertRaises(OpsError) as raised:
                ops.revalidate(ACTOR, intent["intentId"], REQUESTER, 43113)
        self.assertEqual(raised.exception.code, "fee_limit")

    def test_t33_failed_r4_simulation_is_not_skipped(self):
        def fake(command, payload=None):
            if command == "simulate":
                return {**SIM, "from": REQUESTER, "simulation": "reverted"}
            return self.fake_run(command, payload)
        with patch.object(ops, "_run", side_effect=fake):
            ops.STORE.operations["R1"] = {"status": "CONFIRMED"}
            ops.STORE.operations["R2"] = {"status": "CONFIRMED"}
            ops.STORE.operations["R3"] = {"status": "CONFIRMED"}
            self.bind(ACTOR, "0x918263ab70a889540DD8d0B7c841d5f7b56d42C5", self.fake_run)
            with self.assertRaises(OpsError) as raised:
                ops.create_intent(ACTOR, "R4", "0x918263ab70a889540DD8d0B7c841d5f7b56d42C5", 43113)
        self.assertEqual(raised.exception.code, "simulation_reverted")

    def test_t34_non_canonical_block_blocks_sequence(self):
        ops.STORE.operations["R1"] = {
            "status": "SUBMITTED", "txHash": "0x" + "22" * 32, "from": REQUESTER,
            "nonce": 0, "to": SIM["to"], "data": SIM["data"],
        }
        with patch.object(ops, "_run", return_value={"status": "NOT_VERIFIABLE", "reason": "NON_CANONICAL_BLOCK"}):
            result = ops.reconcile(ACTOR, "R1")
        self.assertEqual(result["status"], "NOT_VERIFIABLE")
        with patch.object(ops, "_run", side_effect=self.fake_run):
            catalog = ops.catalog()
        status = {item["id"]: item["status"] for item in catalog["operations"]}
        self.assertEqual(status["R2"], "LOCKED")

    def test_t35_wrong_event_or_digest_stays_uncertain(self):
        ops.STORE.operations["A5"] = {
            "status": "SUBMITTED", "txHash": "0x" + "33" * 32, "from": "0xEDe7049B8cfd995E96BF43dd0c1DF61a24D19eB4",
            "nonce": 0, "to": "0x1235806bd3977D92Df0130518B16ED1478C19e80", "data": "0xe8f83f9f",
        }
        with patch.object(ops, "_run", return_value={"status": "UNCERTAIN", "reason": "STATE_OR_EVENT_MISMATCH"}):
            result = ops.reconcile(ACTOR, "A5")
        self.assertEqual(result["status"], "UNCERTAIN")

    def test_t36_uncertain_submission_is_persisted(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
            self.bind(ACTOR, REQUESTER, self.fake_run)
            intent = ops.create_intent(ACTOR, "R1", REQUESTER, 43113)
            result = ops.mark_uncertain(ACTOR, intent["intentId"], REQUESTER, 43113)
        self.assertEqual(result["status"], "UNCERTAIN")
        self.assertIn("No repetir", result["note"])
        self.assertEqual(ops.STORE.operations["R1"]["status"], "UNCERTAIN")

    def test_t40_fuji_send_gate_stays_closed(self):
        self.assertFalse(ops.fuji_writes_enabled())
        source = Path(ops.__file__).read_text()
        self.assertIn("return False", source)
        self.assertNotIn("FOJASIA_FUJI_WRITES", source)

    def test_t42_plan_keeps_historical_profile(self):
        plan = json.loads(PLAN.read_text())
        self.assertEqual(plan["activeProfile"], "fuji-c-chain")
        self.assertEqual(plan["planHash"] if "planHash" in plan else ops.PLAN_HASH, ops.PLAN_HASH)

    def test_b01_gas_price_increase_adjusts_reservation(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
            self.bind(ACTOR, REQUESTER, self.fake_run)
            intent = ops.create_intent(ACTOR, "R1", REQUESTER, 43113)
        reserved_before = ops.journal().reserved_wei()
        higher = {
            **SIM, "from": REQUESTER,
            "fee": {**SIM["fee"], "gasPrice": "26000000000", "maxFeeWei": "4013672000000000", "withinBudget": True},
        }
        def fake(command, payload=None):
            if command == "revalidate":
                return higher
            return self.fake_run(command, payload)
        with patch.object(ops, "_run", side_effect=fake):
            checked = ops.revalidate(ACTOR, intent["intentId"], REQUESTER, 43113)
        self.assertEqual(checked["maxFeeWei"], "4013672000000000")
        self.assertGreater(ops.journal().reserved_wei(), reserved_before)
        self.assertEqual(ops.journal().reserved_wei(), 4013672000000000)
        self.assertFalse(checked["signatureRequested"])

    def test_b01_aggregate_reservation_blocks_revalidation(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
            self.bind(ACTOR, REQUESTER, self.fake_run)
            intent = ops.create_intent(ACTOR, "R1", REQUESTER, 43113)
        ops.journal().set_budget(ops.MAX_AGGREGATE_WEI - 1000, ops.journal().reserved_wei())
        higher = {
            **SIM, "from": REQUESTER,
            "fee": {**SIM["fee"], "gasPrice": "26000000000", "maxFeeWei": "4013672000000000", "withinBudget": True},
        }
        def fake(command, payload=None):
            if command == "revalidate":
                return higher
            return self.fake_run(command, payload)
        with patch.object(ops, "_run", side_effect=fake):
            with self.assertRaises(OpsError) as raised:
                ops.revalidate(ACTOR, intent["intentId"], REQUESTER, 43113)
        self.assertEqual(raised.exception.code, "aggregate_fee_limit")

    def test_b01_reverted_fee_is_counted_once(self):
        ops.STORE.operations["R1"] = {
            "status": "SUBMITTED", "txHash": "0x" + "44" * 32, "from": REQUESTER,
            "nonce": 0, "to": SIM["to"], "data": SIM["data"],
        }
        receipt = {"status": "REVERTED", "txHash": "0x" + "44" * 32, "feeWei": "2000", "blockNumber": 9}
        with patch.object(ops, "_run", return_value=receipt):
            first = ops.reconcile(ACTOR, "R1")
            second = ops.reconcile(ACTOR, "R1")
        self.assertEqual(first["status"], "REVERTED")
        self.assertEqual(second["status"], "REVERTED")
        self.assertEqual(ops.journal().spent_wei(), 2000)

    def test_b02_repeated_report_keeps_confirmed_receipt(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
            self.bind(ACTOR, REQUESTER, self.fake_run)
            intent = ops.create_intent(ACTOR, "R1", REQUESTER, 43113)
        tx_hash = "0x" + "55" * 32
        receipt = {"status": "CONFIRMED", "txHash": tx_hash, "feeWei": "1500", "blockNumber": 3, "state": {}}
        with patch.object(ops, "submit_allowed", return_value=True):
            with patch.object(ops, "_run", side_effect=lambda command, payload=None: receipt if command == "reconcile" else self.fake_run(command, payload)):
                first = ops.report_submission(ACTOR, intent["intentId"], {
                    "account": REQUESTER, "chainId": 43113, "txHash": tx_hash,
                })
                second = ops.report_submission(ACTOR, intent["intentId"], {
                    "account": REQUESTER, "chainId": 43113, "txHash": tx_hash,
                })
        self.assertEqual(first["status"], "CONFIRMED")
        self.assertEqual(second["status"], "CONFIRMED")
        self.assertEqual(ops.journal().spent_wei(), 1500)

    def test_b02_stale_intent_cannot_mutate_later_operation(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
            self.bind(ACTOR, REQUESTER, self.fake_run)
            first = ops.create_intent(ACTOR, "R1", REQUESTER, 43113)
            ops.reject_signature(ACTOR, first["intentId"], REQUESTER, 43113)
            record = ops.journal().operation("R1")
            record["status"] = "READY"
            record["intent_id"] = None
            ops.journal().save_operation(record)
            second = ops.create_intent(ACTOR, "R1", REQUESTER, 43113)
            with self.assertRaises(OpsError) as raised:
                ops.reject_signature(ACTOR, first["intentId"], REQUESTER, 43113)
        self.assertEqual(raised.exception.code, "intent_stale")
        self.assertEqual(ops.journal().operation("R1")["intent_id"], second["intentId"])

    def test_b02_concurrent_rejects_are_exclusive(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
            self.bind(ACTOR, REQUESTER, self.fake_run)
            intent = ops.create_intent(ACTOR, "R1", REQUESTER, 43113)
        results = []

        def worker():
            try:
                results.append(ops.reject_signature(ACTOR, intent["intentId"], REQUESTER, 43113)["status"])
            except OpsError as error:
                results.append(error.code)

        threads = [Thread(target=worker) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(results.count("SIGNATURE_REJECTED"), 1)
        self.assertEqual(len(results), 2)

    def test_b03_budget_violation_keeps_mined_fee(self):
        ops.STORE.operations["R1"] = {
            "status": "SUBMITTED", "txHash": "0x" + "66" * 32, "from": REQUESTER,
            "nonce": 0, "to": SIM["to"], "data": SIM["data"],
        }
        receipt = {
            "status": "UNCERTAIN", "reason": "PARAM_OR_BUDGET_VIOLATION",
            "txHash": "0x" + "66" * 32, "feeWei": "3000", "blockNumber": 4, "paramViolation": True,
        }
        with patch.object(ops, "_run", return_value=receipt):
            result = ops.reconcile(ACTOR, "R1")
        self.assertEqual(result["status"], "UNCERTAIN")
        self.assertEqual(ops.journal().operation("R1")["tx_hash"], "0x" + "66" * 32)
        self.assertEqual(ops.journal().spent_wei(), 3000)

    def test_b04_recover_lost_tx_hash(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
            self.bind(ACTOR, REQUESTER, self.fake_run)
            intent = ops.create_intent(ACTOR, "R1", REQUESTER, 43113)
            ops.mark_uncertain(ACTOR, intent["intentId"], REQUESTER, 43113)
        reserved = ops.journal().reserved_wei()
        self.assertGreater(reserved, 0)
        tx_hash = "0x" + "77" * 32
        def fake(command, payload=None):
            if command == "tx":
                return {
                    "hash": tx_hash, "from": REQUESTER, "nonce": 0, "to": SIM["to"],
                    "data": SIM["data"], "chainId": 43113, "value": "0x0",
                }
            if command == "reconcile":
                return {"status": "CONFIRMED", "txHash": tx_hash, "feeWei": "1100", "blockNumber": 5, "state": {}}
            return self.fake_run(command, payload)
        with patch.object(ops, "_run", side_effect=fake):
            recovered = ops.recover_submission(ACTOR, intent["intentId"], REQUESTER, 43113, tx_hash)
        self.assertEqual(recovered["status"], "CONFIRMED")
        self.assertEqual(ops.journal().spent_wei(), 1100)

    def test_b04_restart_keeps_uncertain_reservation(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
            self.bind(ACTOR, REQUESTER, self.fake_run)
            intent = ops.create_intent(ACTOR, "R1", REQUESTER, 43113)
            ops.mark_uncertain(ACTOR, intent["intentId"], REQUESTER, 43113)
        reserved = ops.journal().reserved_wei()
        ops.journal().close()
        ops.open_journal(self.journal)
        self.assertEqual(ops.journal().operation("R1")["status"], "UNCERTAIN")
        self.assertEqual(ops.journal().reserved_wei(), reserved)
        expired = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
        record = ops.journal().operation("R1")
        record["expires_at"] = expired
        ops.journal().save_operation(record)
        ops.expire_stale()
        self.assertEqual(ops.journal().operation("R1")["status"], "UNCERTAIN")
        self.assertEqual(ops.journal().reserved_wei(), reserved)

    def test_b05_anvil_journal_rejected_in_fuji_context(self):
        fixture = Path(self.tmp.name) / "fixture.json"
        fixture.write_text(json.dumps({
            "profiles": {"profiles": {"fuji-fojasia-institutional": {"rpcUrl": "http://127.0.0.1:8545"}}},
            "deployment": {"deploymentId": "anvil-fia-080-r4-ops", "environment": "anvil"},
        }))
        anvil_path = str(Path(self.tmp.name) / "anvil.sqlite")
        with patch.dict(os.environ, {"FOJASIA_OPS_FIXTURE": str(fixture), "FOJASIA_OPS_JOURNAL": anvil_path}):
            journal = OpsJournal(anvil_path)
            self.assertEqual(journal.identity()["environment"], "anvil")
            journal.close()
        with self.assertRaises(Exception) as raised:
            OpsJournal(anvil_path)
        self.assertEqual(raised.exception.code, "journal_identity_mismatch")

    def test_b05_world_writable_journal_is_rejected(self):
        path = Path(self.journal)
        path.chmod(0o666)
        with self.assertRaises(Exception) as raised:
            OpsJournal(str(path))
        self.assertEqual(raised.exception.code, "journal_permissions")

    def fake_run(self, command, payload=None):
        payload = payload or {}
        if command == "catalog":
            return catalog_payload()
        if command == "observe":
            return {"status": "ok"}
        if command == "identify":
            account = payload["account"].lower()
            roles = {
                REQUESTER.lower(): "requester",
                "0xfa282107229dcb94acb913cc1d4e0442734f4c23": "source",
                "0x918263ab70a889540dd8d0b7c841d5f7b56d42c5": "reviewer",
                "0xd84228dac7635b57c9543955014eb61976eabc f5".replace(" ", ""): "verifier",
                "0xede7049b8cfd995e96bf43dd0c1df61a24d19eb4": "registrar",
            }
            role = roles.get(account)
            if role == "verifier":
                return {"account": payload["account"], "role": "verifier", "enabled": True, "writable": False, "reason": "VERIFIER_READ_ONLY"}
            if role == "registrar":
                return {"account": payload["account"], "role": "registrar", "enabled": True, "writable": False, "reason": "REGISTRAR_CUSTODY"}
            if not role:
                return {"account": payload["account"], "role": None, "enabled": False, "writable": False, "reason": "WALLET_UNKNOWN"}
            return {"account": payload["account"], "role": role, "enabled": True, "writable": True, "reason": None}
        if command == "verify-message":
            if payload.get("signature") != "0x" + "ab" * 65:
                raise OpsError(409, "wallet_control_unproven")
            for line in payload.get("message", "").splitlines():
                if line.startswith("account: "):
                    return {"account": line.split(": ", 1)[1]}
            return {"account": REQUESTER}
        if command in {"simulate", "revalidate"}:
            account = payload.get("from") or REQUESTER
            return {**SIM, "from": account, "operationId": payload.get("operationId", "R1"), "data": payload.get("data") or SIM["data"]}
        if command == "tx":
            return {
                "hash": payload["txHash"], "from": REQUESTER, "nonce": 0, "to": SIM["to"],
                "data": SIM["data"], "chainId": 43113, "value": "0x0",
            }
        raise AssertionError(command)
