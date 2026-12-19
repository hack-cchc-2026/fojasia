"""R4.3 coverage for G01 recovery, G02 registrar exclusion and G03 reservation."""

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
from runtime.participant_ops import OpsError
from runtime.test_participant_ops import ACTOR, REQUESTER, SIM, catalog_payload

PLAN = json.loads(Path(__file__).with_name("e2e_execution_manifest.json").read_text())
REGISTRAR = "0xEDe7049B8cfd995E96BF43dd0c1DF61a24D19eB4"
A5_PREPARED = {
    "from": REGISTRAR,
    "to": "0x1235806bd3977D92Df0130518B16ED1478C19e80",
    "data": "0xdead",
    "gasLimit": 85821,
    "gasPrice": "25000000000",
    "maxFeeWei": "2145525000000000",
    "estimate": "70000",
}


class ParticipantOpsR43Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.journal = str(Path(self.tmp.name) / "ops.sqlite")
        self.env = patch.dict(os.environ, {
            "FOJASIA_PARTICIPANT_OPS": "1",
            "FOJASIA_OPS_JOURNAL": self.journal,
            "FOJASIA_REGISTRAR_INGEST": "unit-ingest-token",
        }, clear=False)
        self.env.start()
        self.addCleanup(self.env.stop)
        ops.reset_journal(self.journal)
        self.addCleanup(ops.STORE.reset)
        self.observed = {}
        self.reconcile_status = "CONFIRMED"
        self.fee_wei = "1100"
        self.max_fee = A5_PREPARED["maxFeeWei"]

    def bind(self):
        challenge = ops.issue_challenge(ACTOR, REQUESTER, 43113)
        return ops.bind_wallet(ACTOR, REQUESTER, 43113, challenge["nonce"], "0x" + "ab" * 65)

    def seed_confirmed(self, *operation_ids):
        for operation_id in operation_ids:
            ops.journal().save_operation({
                "operation_id": operation_id, "status": "CONFIRMED", "chain_id": 43113, "value": "0",
            })

    def fake_run(self, command, payload=None):
        payload = payload or {}
        if command == "catalog":
            return catalog_payload()
        if command == "observe":
            return {"status": "ok"}
        if command == "identify":
            account = payload["account"].lower()
            if account == REQUESTER.lower():
                return {"account": payload["account"], "role": "requester", "enabled": True, "writable": True, "reason": None}
            if account == REGISTRAR.lower():
                return {"account": payload["account"], "role": "registrar", "enabled": True, "writable": False, "reason": "REGISTRAR_CUSTODY"}
            return {"account": payload["account"], "role": None, "enabled": False, "writable": False, "reason": "WALLET_UNKNOWN"}
        if command == "verify-message":
            if payload.get("signature") != "0x" + "ab" * 65:
                raise OpsError(409, "wallet_control_unproven")
            for line in payload.get("message", "").splitlines():
                if line.startswith("account: "):
                    return {"account": line.split(": ", 1)[1]}
            return {"account": REQUESTER}
        if command in {"simulate", "revalidate"}:
            if payload.get("operationId") in {"A5", "A6"}:
                return {
                    "from": REGISTRAR, "to": A5_PREPARED["to"], "data": A5_PREPARED["data"],
                    "nonce": 7, "nonceLatest": 7, "noncePending": 7, "simulation": "ok",
                    "fee": {
                        "gasPrice": A5_PREPARED["gasPrice"], "estimate": A5_PREPARED["estimate"],
                        "gasLimit": A5_PREPARED["gasLimit"], "maxFeeWei": self.max_fee, "withinBudget": True,
                    },
                }
            account = payload.get("from") or REQUESTER
            return {**SIM, "from": account, "operationId": payload.get("operationId", "R1"), "data": payload.get("data") or SIM["data"]}
        if command == "prepare":
            return {**A5_PREPARED, "operationId": payload.get("operationId", "A5"), "maxFeeWei": self.max_fee}
        if command == "nonce":
            return {"nonce": 7, "nonceLatest": 7, "noncePending": 7}
        if command == "manifest-digest":
            return {"digest": "ab" * 32}
        if command == "tx":
            tx_hash = payload["txHash"]
            if tx_hash not in self.observed:
                raise OpsError(409, "tx_not_found")
            return self.observed[tx_hash]
        if command == "reconcile":
            return {
                "status": self.reconcile_status, "txHash": payload["txHash"], "feeWei": self.fee_wei,
                "blockNumber": 9, "state": {},
            }
        raise AssertionError(command)

    def uncertain_intent(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
            self.bind()
            intent = ops.create_intent(ACTOR, "R1", REQUESTER, 43113)
            ops.mark_uncertain(ACTOR, intent["intentId"], REQUESTER, 43113)
        return intent

    def test_g01_rejects_malformed_hash_without_touching_reservation(self):
        intent = self.uncertain_intent()
        reserved = ops.journal().reserved_wei()
        with patch.object(ops, "_run", side_effect=self.fake_run):
            for bad in ("0x1234", "0x" + "gg" * 32, "77" * 32, "0x" + "77" * 31):
                with self.assertRaises(OpsError) as raised:
                    ops.recover_submission(ACTOR, intent["intentId"], REQUESTER, 43113, bad)
                self.assertEqual(raised.exception.code, "invalid_tx_hash")
        record = ops.journal().operation("R1")
        self.assertEqual(record["status"], "UNCERTAIN")
        self.assertIsNone(record.get("tx_hash"))
        self.assertEqual(ops.journal().reserved_wei(), reserved)

    def test_g01_missing_tx_stays_uncertain_and_does_not_store_hash(self):
        intent = self.uncertain_intent()
        reserved = ops.journal().reserved_wei()
        tx_hash = "0x" + "77" * 32
        with patch.object(ops, "_run", side_effect=self.fake_run):
            result = ops.recover_submission(ACTOR, intent["intentId"], REQUESTER, 43113, tx_hash)
        self.assertEqual(result["status"], "UNCERTAIN")
        self.assertEqual(result["reason"], "tx_not_found")
        self.assertIsNone(ops.journal().operation("R1").get("tx_hash"))
        self.assertEqual(ops.journal().reserved_wei(), reserved)

    def test_g01_foreign_hash_cannot_lock_original_operation(self):
        intent = self.uncertain_intent()
        reserved = ops.journal().reserved_wei()
        foreign = "0x" + "aa" * 32
        real = "0x" + "bb" * 32
        self.observed[foreign] = {
            "hash": foreign, "from": "0x1111111111111111111111111111111111111111", "nonce": 0,
            "to": SIM["to"], "data": SIM["data"], "chainId": 43113, "value": "0x0",
        }
        self.observed[real] = {
            "hash": real, "from": REQUESTER, "nonce": 0, "to": SIM["to"], "data": SIM["data"],
            "chainId": 43113, "value": "0x0",
        }
        with patch.object(ops, "_run", side_effect=self.fake_run):
            with self.assertRaises(OpsError) as raised:
                ops.recover_submission(ACTOR, intent["intentId"], REQUESTER, 43113, foreign)
            self.assertEqual(raised.exception.code, "tx_mismatch")
            self.assertIsNone(ops.journal().operation("R1").get("tx_hash"))
            recovered = ops.recover_submission(ACTOR, intent["intentId"], REQUESTER, 43113, real)
        self.assertEqual(recovered["status"], "CONFIRMED")
        self.assertEqual(ops.journal().operation("R1")["tx_hash"], real)
        self.assertEqual(ops.journal().reserved_wei(), 0)
        self.assertGreater(reserved, 0)

    def test_g01_restart_then_recover_matching_tx(self):
        intent = self.uncertain_intent()
        reserved = ops.journal().reserved_wei()
        tx_hash = "0x" + "cc" * 32
        ops.journal().close()
        ops.open_journal(self.journal)
        self.assertEqual(ops.journal().operation("R1")["status"], "UNCERTAIN")
        self.assertEqual(ops.journal().reserved_wei(), reserved)
        self.observed[tx_hash] = {
            "hash": tx_hash, "from": REQUESTER, "nonce": 0, "to": SIM["to"], "data": SIM["data"],
            "chainId": 43113, "value": "0",
        }
        with patch.object(ops, "_run", side_effect=self.fake_run):
            recovered = ops.recover_submission(ACTOR, intent["intentId"], REQUESTER, 43113, tx_hash)
        self.assertEqual(recovered["status"], "CONFIRMED")

    def test_g01_race_revalidates_intent_after_rpc(self):
        intent = self.uncertain_intent()
        tx_hash = "0x" + "dd" * 32
        self.observed[tx_hash] = {
            "hash": tx_hash, "from": REQUESTER, "nonce": 0, "to": SIM["to"], "data": SIM["data"],
            "chainId": 43113, "value": "0x0",
        }

        def racing(command, payload=None):
            if command == "tx":
                current = ops.journal().intent(intent["intentId"])
                current["nonce"] = 99
                ops.journal().save_intent(current)
            return self.fake_run(command, payload)

        with patch.object(ops, "_run", side_effect=racing):
            with self.assertRaises(OpsError) as raised:
                ops.recover_submission(ACTOR, intent["intentId"], REQUESTER, 43113, tx_hash)
        self.assertEqual(raised.exception.code, "intent_stale")
        self.assertIsNone(ops.journal().operation("R1").get("tx_hash"))

    def test_g02_g03_prepare_reserves_before_ingest(self):
        self.seed_confirmed("R1", "R2", "R3", "R4", "A1", "A2", "A3", "A4")
        request = dict(PLAN["registrarRequests"]["A5"])
        with patch.object(ops, "_run", side_effect=self.fake_run):
            with self.assertRaises(OpsError) as missing:
                ops.ingest_registrar("unit-ingest-token", "A5", request, "0x" + "11" * 32)
            self.assertEqual(missing.exception.code, "reservation_required")
            prepared = ops.prepare_registrar("unit-ingest-token", "A5", request)
        self.assertFalse(prepared["submitAllowed"])
        self.assertFalse(prepared["fujiWritesEnabled"])
        self.assertEqual(prepared["planHash"], ops.PLAN_HASH)
        self.assertEqual(prepared["deploymentId"], ops.DEPLOYMENT_ID)
        self.assertEqual(prepared["requestId"], request["operationId"])
        self.assertEqual(prepared["idempotencyKey"], request["idempotencyKey"])
        self.assertEqual(int(prepared["reservedWei"]), int(self.max_fee))
        self.assertEqual(ops.journal().reserved_wei(), int(self.max_fee))
        again = None
        with patch.object(ops, "_run", side_effect=self.fake_run):
            again = ops.prepare_registrar("unit-ingest-token", "A5", request)
        self.assertEqual(again["intentId"], prepared["intentId"])
        self.assertEqual(ops.journal().reserved_wei(), int(self.max_fee))

    def test_g02_rejects_concurrent_hash_substitution_and_keeps_confirmed(self):
        self.seed_confirmed("R1", "R2", "R3", "R4", "A1", "A2", "A3", "A4")
        request = dict(PLAN["registrarRequests"]["A5"])
        first = "0x" + "21" * 32
        second = "0x" + "22" * 32
        self.observed[first] = {
            "hash": first, "from": REGISTRAR, "nonce": 7, "to": A5_PREPARED["to"], "data": A5_PREPARED["data"],
            "chainId": 43113, "value": "0x0",
        }
        self.observed[second] = {**self.observed[first], "hash": second}
        with patch.object(ops, "_run", side_effect=self.fake_run):
            ops.prepare_registrar("unit-ingest-token", "A5", request)
            confirmed = ops.ingest_registrar("unit-ingest-token", "A5", request, first)
            self.assertEqual(confirmed["status"], "CONFIRMED")
            with self.assertRaises(OpsError) as raised:
                ops.ingest_registrar("unit-ingest-token", "A5", request, second)
        self.assertEqual(raised.exception.code, "confirmed_immutable")
        self.assertEqual(ops.journal().operation("A5")["tx_hash"], first)

    def test_g02_wrong_registrar_or_nonce_is_rejected_before_reconcile(self):
        self.seed_confirmed("R1", "R2", "R3", "R4", "A1", "A2", "A3", "A4")
        request = dict(PLAN["registrarRequests"]["A5"])
        tx_hash = "0x" + "33" * 32
        self.observed[tx_hash] = {
            "hash": tx_hash, "from": REQUESTER, "nonce": 7, "to": A5_PREPARED["to"], "data": A5_PREPARED["data"],
            "chainId": 43113, "value": "0x0",
        }
        with patch.object(ops, "_run", side_effect=self.fake_run):
            ops.prepare_registrar("unit-ingest-token", "A5", request)
            with self.assertRaises(OpsError) as raised:
                ops.ingest_registrar("unit-ingest-token", "A5", request, tx_hash)
        self.assertEqual(raised.exception.code, "tx_mismatch")
        self.assertIsNone(ops.journal().operation("A5").get("tx_hash"))
        self.assertEqual(ops.journal().operation("A5")["status"], "AWAITING_SIGNATURE")

    def test_g02_a7_stays_locked_until_a5_and_a6(self):
        self.seed_confirmed("R1", "R2", "R3", "R4", "A1", "A2", "A3", "A4")
        request = dict(PLAN["registrarRequests"]["A5"])
        with patch.object(ops, "_run", side_effect=self.fake_run):
            ops.prepare_registrar("unit-ingest-token", "A5", request)
            with self.assertRaises(OpsError) as raised:
                ops.create_intent(ACTOR, "A7", "0x918263ab70a889540dd8d0b7c841d5f7b56d42c5", 43113)
        self.assertEqual(raised.exception.code, "operation_locked")

    def test_g03_zero_and_exhausted_budget_are_rejected(self):
        self.seed_confirmed("R1", "R2", "R3", "R4", "A1", "A2", "A3", "A4")
        request = dict(PLAN["registrarRequests"]["A5"])
        self.max_fee = "0"
        with patch.object(ops, "_run", side_effect=self.fake_run):
            with self.assertRaises(OpsError) as zero:
                ops.prepare_registrar("unit-ingest-token", "A5", request)
        self.assertEqual(zero.exception.code, "zero_reservation")
        self.max_fee = A5_PREPARED["maxFeeWei"]
        ops.journal().set_budget(ops.MAX_AGGREGATE_WEI, 0)
        with patch.object(ops, "_run", side_effect=self.fake_run):
            with self.assertRaises(OpsError) as exhausted:
                ops.prepare_registrar("unit-ingest-token", "A5", request)
        self.assertEqual(exhausted.exception.code, "aggregate_fee_limit")
        self.assertIsNone(ops.journal().reservation("A5"))

    def test_g03_reverted_receipt_records_fee_once_and_restart_keeps_reservation(self):
        self.seed_confirmed("R1", "R2", "R3", "R4", "A1", "A2", "A3", "A4")
        request = dict(PLAN["registrarRequests"]["A5"])
        with patch.object(ops, "_run", side_effect=self.fake_run):
            prepared = ops.prepare_registrar("unit-ingest-token", "A5", request)
        reserved = ops.journal().reserved_wei()
        ops.journal().close()
        ops.open_journal(self.journal)
        self.assertEqual(ops.journal().reserved_wei(), reserved)
        self.assertEqual(ops.journal().reservation("A5")["intent_id"], prepared["intentId"])
        tx_hash = "0x" + "44" * 32
        self.observed[tx_hash] = {
            "hash": tx_hash, "from": REGISTRAR, "nonce": 7, "to": A5_PREPARED["to"], "data": A5_PREPARED["data"],
            "chainId": 43113, "value": "0x0",
        }
        self.reconcile_status = "REVERTED"
        with patch.object(ops, "_run", side_effect=self.fake_run):
            reverted = ops.ingest_registrar("unit-ingest-token", "A5", request, tx_hash)
            spent = ops.journal().spent_wei()
            again = ops.ingest_registrar("unit-ingest-token", "A5", request, tx_hash)
        self.assertEqual(reverted["status"], "REVERTED")
        self.assertEqual(spent, 1100)
        self.assertEqual(ops.journal().spent_wei(), spent)
        self.assertEqual(again["status"], "REVERTED")

    def test_g03_concurrent_prepare_creates_one_reservation(self):
        self.seed_confirmed("R1", "R2", "R3", "R4", "A1", "A2", "A3", "A4")
        request = dict(PLAN["registrarRequests"]["A5"])
        results = []

        def worker():
            try:
                results.append(ops.prepare_registrar("unit-ingest-token", "A5", request))
            except OpsError as error:
                results.append(error.code)

        with patch.object(ops, "_run", side_effect=self.fake_run):
            threads = [Thread(target=worker) for _ in range(2)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        intent_ids = {item["intentId"] for item in results if isinstance(item, dict)}
        self.assertEqual(len(intent_ids), 1)
        self.assertEqual(ops.journal().reserved_wei(), int(self.max_fee))

    def test_g03_uncertain_ingest_keeps_reservation(self):
        self.seed_confirmed("R1", "R2", "R3", "R4", "A1", "A2", "A3", "A4")
        request = dict(PLAN["registrarRequests"]["A5"])
        with patch.object(ops, "_run", side_effect=self.fake_run):
            ops.prepare_registrar("unit-ingest-token", "A5", request)
            reserved = ops.journal().reserved_wei()
            result = ops.ingest_registrar("unit-ingest-token", "A5", request, "0x" + "55" * 32)
        self.assertEqual(result["status"], "UNCERTAIN")
        self.assertEqual(ops.journal().reserved_wei(), reserved)
        self.assertEqual(ops.journal().operation("A5")["status"], "UNCERTAIN")


if __name__ == "__main__":
    unittest.main()
