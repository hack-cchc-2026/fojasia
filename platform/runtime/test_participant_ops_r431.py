"""R4.3.1 coverage for H01 common validation, H02 reservation lifecycle and H03 signing gate."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch
import json
import os
import unittest

from runtime import participant_ops as ops
from runtime.participant_ops import OpsError
from runtime.test_participant_ops import ACTOR, REQUESTER, SIM
from runtime.test_participant_ops_r43 import A5_PREPARED, PLAN, REGISTRAR, ParticipantOpsR43Tests


class ParticipantOpsR431Tests(ParticipantOpsR43Tests):
    def ready_a5(self):
        self.seed_confirmed("R1", "R2", "R3", "R4", "A1", "A2", "A3", "A4")
        return dict(PLAN["registrarRequests"]["A5"])

    def signed_intent(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
            self.bind()
            intent = ops.create_intent(ACTOR, "R1", REQUESTER, 43113)
            ops.mark_uncertain(ACTOR, intent["intentId"], REQUESTER, 43113)
        return intent

    def observed_tx(self, tx_hash, **overrides):
        payload = {
            "hash": tx_hash, "from": REQUESTER, "nonce": 0, "to": SIM["to"],
            "data": SIM["data"], "chainId": 43113, "value": "0x0",
        }
        payload.update(overrides)
        self.observed[tx_hash] = payload
        return payload

    def test_h01_report_rejects_foreign_hash_without_persisting(self):
        intent = self.signed_intent()
        reserved = ops.journal().reserved_wei()
        foreign = "0x" + "aa" * 32
        self.observed_tx(foreign, **{"from": "0x1111111111111111111111111111111111111111"})
        with patch.object(ops, "submit_allowed", return_value=True):
            with patch.object(ops, "_run", side_effect=self.fake_run):
                with self.assertRaises(OpsError) as raised:
                    ops.report_submission(ACTOR, intent["intentId"], {
                        "account": REQUESTER, "chainId": 43113, "txHash": foreign,
                    })
        self.assertEqual(raised.exception.code, "tx_mismatch")
        self.assertIsNone(ops.journal().operation("R1").get("tx_hash"))
        self.assertEqual(ops.journal().reserved_wei(), reserved)

    def test_h01_rpc_hash_mismatch_is_rejected(self):
        intent = self.signed_intent()
        tx_hash = "0x" + "bb" * 32
        self.observed_tx(tx_hash, hash="0x" + "cc" * 32)
        with patch.object(ops, "_run", side_effect=self.fake_run):
            with self.assertRaises(OpsError) as raised:
                ops.recover_submission(ACTOR, intent["intentId"], REQUESTER, 43113, tx_hash)
        self.assertEqual(raised.exception.code, "tx_hash_mismatch")
        self.assertIsNone(ops.journal().operation("R1").get("tx_hash"))

    def test_h01_missing_fields_are_not_defaulted(self):
        intent = self.signed_intent()
        tx_hash = "0x" + "dd" * 32
        self.observed[tx_hash] = {"hash": tx_hash, "from": REQUESTER, "nonce": 0, "to": SIM["to"], "data": SIM["data"]}
        with patch.object(ops, "_run", side_effect=self.fake_run):
            with self.assertRaises(OpsError) as raised:
                ops.recover_submission(ACTOR, intent["intentId"], REQUESTER, 43113, tx_hash)
        self.assertEqual(raised.exception.code, "tx_incomplete")
        self.assertIsNone(ops.journal().operation("R1").get("tx_hash"))

    def test_h01_pending_report_stays_uncertain_without_hash(self):
        intent = self.signed_intent()
        reserved = ops.journal().reserved_wei()
        with patch.object(ops, "submit_allowed", return_value=True):
            with patch.object(ops, "_run", side_effect=self.fake_run):
                result = ops.report_submission(ACTOR, intent["intentId"], {
                    "account": REQUESTER, "chainId": 43113, "txHash": "0x" + "ee" * 32,
                })
        self.assertEqual(result["status"], "UNCERTAIN")
        self.assertIsNone(ops.journal().operation("R1").get("tx_hash"))
        self.assertEqual(ops.journal().reserved_wei(), reserved)

    def test_h01_legitimate_recovery_and_late_result_cannot_degrade_confirmed(self):
        intent = self.signed_intent()
        tx_hash = "0x" + "12" * 32
        self.observed_tx(tx_hash)
        with patch.object(ops, "_run", side_effect=self.fake_run):
            recovered = ops.recover_submission(ACTOR, intent["intentId"], REQUESTER, 43113, tx_hash)
        self.assertEqual(recovered["status"], "CONFIRMED")
        late = ops._apply_reconcile("R1", {"status": "UNCERTAIN", "txHash": tx_hash}, "late-rpc")
        self.assertEqual(late["status"], "CONFIRMED")
        self.assertEqual(ops.journal().operation("R1")["status"], "CONFIRMED")

    def test_h02_expired_unused_reservation_is_released(self):
        request = self.ready_a5()
        with patch.object(ops, "_run", side_effect=self.fake_run):
            prepared = ops.prepare_registrar("unit-ingest-token", "A5", request)
        reservation = ops.journal().reservation("A5")
        reservation["expires_at"] = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
        ops.journal().save_reservation(reservation)
        record = ops.journal().operation("A5")
        record["expires_at"] = reservation["expires_at"]
        ops.journal().save_operation(record)
        ops.expire_stale()
        self.assertEqual(ops.journal().reserved_wei(), 0)
        self.assertEqual(ops.journal().reservation("A5")["status"], "EXPIRED")
        self.assertEqual(prepared["intentId"], reservation["intent_id"])

    def test_h02_uncertain_signature_keeps_reservation_across_restart(self):
        request = self.ready_a5()
        with patch.object(ops, "_run", side_effect=self.fake_run):
            prepared = ops.prepare_registrar("unit-ingest-token", "A5", request)
            authorized = ops.authorize_registrar("unit-ingest-token", "A5", prepared["intentId"], request)
        reserved = ops.journal().reserved_wei()
        ops.journal().close()
        ops.open_journal(self.journal)
        self.assertEqual(ops.journal().reservation("A5")["authorization_id"], authorized["authorizationId"])
        self.assertEqual(ops.journal().reserved_wei(), reserved)
        self.assertEqual(int(ops.journal().reservation("A5")["signature_requested"]), 1)

    def test_h02_reverted_receipt_requires_explicit_retry(self):
        request = self.ready_a5()
        tx_hash = "0x" + "44" * 32
        self.observed[tx_hash] = {
            "hash": tx_hash, "from": REGISTRAR, "nonce": 7, "to": A5_PREPARED["to"],
            "data": A5_PREPARED["data"], "chainId": 43113, "value": "0x0",
        }
        self.reconcile_status = "REVERTED"
        with patch.object(ops, "_run", side_effect=self.fake_run):
            ops.prepare_registrar("unit-ingest-token", "A5", request)
            reverted = ops.ingest_registrar("unit-ingest-token", "A5", request, tx_hash)
            self.assertEqual(reverted["status"], "REVERTED")
            self.assertEqual(ops.journal().spent_wei(), 1100)
            with self.assertRaises(OpsError) as raised:
                ops.prepare_registrar("unit-ingest-token", "A5", request)
            self.assertEqual(raised.exception.code, "retry_required")
            retried = ops.prepare_registrar("unit-ingest-token", "A5", request, retry=True)
        self.assertEqual(retried["status"], "AWAITING_SIGNATURE")

    def test_h03_execute_without_reservation_does_not_sign(self):
        request = self.ready_a5()
        calls = []
        with patch.object(ops, "_invoke_registrar_signer", side_effect=lambda *args: calls.append(args)):
            with self.assertRaises(OpsError) as raised:
                ops.execute_registrar("unit-ingest-token", "A5", "10000000-0000-4000-8000-000000000099", "10000000-0000-4000-8000-000000000098", request)
        self.assertEqual(raised.exception.code, "reservation_required")
        self.assertEqual(calls, [])

    def test_h03_expired_reservation_does_not_sign(self):
        request = self.ready_a5()
        calls = []
        with patch.object(ops, "_run", side_effect=self.fake_run):
            prepared = ops.prepare_registrar("unit-ingest-token", "A5", request)
        reservation = ops.journal().reservation("A5")
        reservation["expires_at"] = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
        ops.journal().save_reservation(reservation)
        with patch.object(ops, "_invoke_registrar_signer", side_effect=lambda *args: calls.append(args)):
            with self.assertRaises(OpsError) as raised:
                ops.authorize_registrar("unit-ingest-token", "A5", prepared["intentId"], request)
        self.assertEqual(raised.exception.code, "reservation_expired")
        self.assertEqual(calls, [])

    def test_h03_changed_nonce_does_not_sign(self):
        request = self.ready_a5()
        calls = []

        def changed(command, payload=None):
            result = self.fake_run(command, payload)
            if command == "simulate" and payload.get("operationId") == "A5":
                result = dict(result)
                result["nonce"] = 8
                result["nonceLatest"] = 8
                result["noncePending"] = 8
            return result

        with patch.object(ops, "_run", side_effect=self.fake_run):
            prepared = ops.prepare_registrar("unit-ingest-token", "A5", request)
        with patch.object(ops, "_run", side_effect=changed):
            with patch.object(ops, "_invoke_registrar_signer", side_effect=lambda *args: calls.append(args)):
                with self.assertRaises(OpsError) as raised:
                    ops.authorize_registrar("unit-ingest-token", "A5", prepared["intentId"], request)
        self.assertEqual(raised.exception.code, "nonce_changed")
        self.assertEqual(calls, [])

    def test_h03_insufficient_budget_does_not_sign(self):
        request = self.ready_a5()
        calls = []
        ops.journal().set_budget(ops.MAX_AGGREGATE_WEI, 0)
        with patch.object(ops, "_run", side_effect=self.fake_run):
            with patch.object(ops, "_invoke_registrar_signer", side_effect=lambda *args: calls.append(args)):
                with self.assertRaises(OpsError) as raised:
                    ops.prepare_registrar("unit-ingest-token", "A5", request)
        self.assertEqual(raised.exception.code, "aggregate_fee_limit")
        self.assertEqual(calls, [])

    def test_h03_reused_authorization_does_not_sign_again(self):
        request = self.ready_a5()
        calls = []

        def signer(operation_id, payload):
            calls.append(operation_id)
            return {"status": "confirmed", "txHash": "0x" + "77" * 32}

        with patch.object(ops, "_run", side_effect=self.fake_run):
            prepared = ops.prepare_registrar("unit-ingest-token", "A5", request)
            authorized = ops.authorize_registrar("unit-ingest-token", "A5", prepared["intentId"], request)
        reservation = ops.journal().reservation("A5")
        reservation["environment"] = "anvil"
        ops.journal().save_reservation(reservation)
        with patch.object(ops, "_run", side_effect=self.fake_run):
            with patch.object(ops, "anvil_writes_enabled", return_value=True):
                with patch.object(ops, "_journal_environment", return_value="anvil"):
                    with patch.object(ops, "_invoke_registrar_signer", side_effect=signer):
                        first = ops.execute_registrar(
                            "unit-ingest-token", "A5", prepared["intentId"], authorized["authorizationId"], request,
                        )
                        with self.assertRaises(OpsError) as raised:
                            ops.execute_registrar(
                                "unit-ingest-token", "A5", prepared["intentId"], authorized["authorizationId"], request,
                            )
        self.assertEqual(first["txHash"], "0x" + "77" * 32)
        self.assertEqual(raised.exception.code, "authorization_consumed")
        self.assertEqual(calls, ["A5"])

    def test_h03_failed_simulation_does_not_sign(self):
        request = self.ready_a5()
        calls = []

        def failed(command, payload=None):
            result = self.fake_run(command, payload)
            if command == "simulate" and payload.get("operationId") == "A5":
                result = dict(result)
                result["simulation"] = "reverted"
            return result

        with patch.object(ops, "_run", side_effect=failed):
            with patch.object(ops, "_invoke_registrar_signer", side_effect=lambda *args: calls.append(args)):
                with self.assertRaises(OpsError) as raised:
                    ops.prepare_registrar("unit-ingest-token", "A5", request)
        self.assertEqual(raised.exception.code, "simulation_reverted")
        self.assertEqual(calls, [])
        self.assertIsNone(ops.journal().reservation("A5"))

    def test_h03_fuji_without_write_authorization_does_not_sign(self):
        request = self.ready_a5()
        calls = []
        with patch.object(ops, "_run", side_effect=self.fake_run):
            prepared = ops.prepare_registrar("unit-ingest-token", "A5", request)
            authorized = ops.authorize_registrar("unit-ingest-token", "A5", prepared["intentId"], request)
        with patch.object(ops, "_run", side_effect=self.fake_run):
            with patch.object(ops, "_invoke_registrar_signer", side_effect=lambda *args: calls.append(args)):
                with self.assertRaises(OpsError) as raised:
                    ops.execute_registrar(
                        "unit-ingest-token", "A5", prepared["intentId"], authorized["authorizationId"], request,
                    )
        self.assertEqual(raised.exception.code, "fuji_write_blocked")
        self.assertEqual(calls, [])
        self.assertFalse(ops.fuji_writes_enabled())

    def test_h03_concurrent_execute_signs_once(self):
        request = self.ready_a5()
        calls = []

        def signer(operation_id, payload):
            calls.append(operation_id)
            return {"status": "confirmed", "txHash": "0x" + "88" * 32}

        with patch.object(ops, "_run", side_effect=self.fake_run):
            prepared = ops.prepare_registrar("unit-ingest-token", "A5", request)
            authorized = ops.authorize_registrar("unit-ingest-token", "A5", prepared["intentId"], request)
        results = []

        def worker():
            try:
                results.append(ops.execute_registrar(
                    "unit-ingest-token", "A5", prepared["intentId"], authorized["authorizationId"], request,
                ))
            except OpsError as error:
                results.append(error.code)

        reservation = ops.journal().reservation("A5")
        reservation["environment"] = "anvil"
        ops.journal().save_reservation(reservation)
        with patch.object(ops, "_run", side_effect=self.fake_run):
            with patch.object(ops, "anvil_writes_enabled", return_value=True):
                with patch.object(ops, "_journal_environment", return_value="anvil"):
                    with patch.object(ops, "_invoke_registrar_signer", side_effect=signer):
                        threads = [Thread(target=worker) for _ in range(2)]
                        for thread in threads:
                            thread.start()
                        for thread in threads:
                            thread.join()
        self.assertEqual(calls, ["A5"])
        self.assertEqual(sum(1 for item in results if isinstance(item, dict)), 1)


if __name__ == "__main__":
    unittest.main()
