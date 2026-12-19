"""Unit coverage for institutional signing intents. No Fuji writes."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import json
import os
import unittest

from runtime import participant_ops as ops
from runtime.participant_ops import OpsError

PLAN = Path(__file__).with_name("e2e_execution_manifest.json")
PUBLIC = Path(__file__).resolve().parents[1] / "public" / "app.js"
ACTOR = SimpleNamespace(actor_id="10000000-0000-4000-8000-000000000011", roles=frozenset({"gestor"}))
REQUESTER = "0x14099E209BA3De3bCf7D22E87F87314513ae0a86"
UNKNOWN = "0x1111111111111111111111111111111111111111"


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
        ops.STORE.reset()
        self.env = patch.dict(os.environ, {"FOJASIA_PARTICIPANT_OPS": "1"}, clear=False)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(ops.STORE.reset)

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
        self.assertIn("eip6963:announceProvider", public)
        self.assertIn("window.avalanche", public)

    def test_wrong_wallet_cannot_create_intent(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
            with self.assertRaises(OpsError) as raised:
                ops.create_intent(ACTOR, "R1", UNKNOWN, 43113)
        self.assertEqual(raised.exception.code, "wallet_role_mismatch")

    def test_wrong_chain_is_rejected(self):
        with self.assertRaises(OpsError) as raised:
            ops.create_intent(ACTOR, "R1", REQUESTER, 1)
        self.assertEqual(raised.exception.code, "wrong_chain")

    def test_sequence_lock_blocks_r2_before_r1(self):
        with patch.object(ops, "_run", side_effect=self.fake_run):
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
                ops.create_intent(ACTOR, "R1", "0xD84228dAC7635B57c9543955014eb61976EABcF5", 43113)
        self.assertEqual(registrar.exception.code, "operation_locked")
        self.assertEqual(verifier.exception.status, 403)

    def test_tampered_destination_is_rejected(self):
        ops.STORE.intents["intent"] = {
            "intentId": "intent", "operationId": "R1", "account": REQUESTER,
            "to": "0x5209348F7840cbde9d4FEACF12E71159E6D72128", "data": "0x84355b17",
            "nonce": 0, "chainId": 43113,
        }
        with patch.object(ops, "submit_allowed", return_value=True):
            with self.assertRaises(OpsError) as raised:
                ops.report_submission("intent", {
                    "txHash": "0x" + "ab" * 32,
                    "to": "0x1111111111111111111111111111111111111111",
                    "data": "0x84355b17",
                })
        self.assertEqual(raised.exception.code, "destination_tampered")

    def test_fuji_report_is_blocked_even_with_tx_hash(self):
        ops.STORE.intents["intent"] = {
            "intentId": "intent", "operationId": "R1", "account": REQUESTER,
            "to": "0x5209348F7840cbde9d4FEACF12E71159E6D72128", "data": "0x84355b17",
            "nonce": 0, "chainId": 43113,
        }
        with self.assertRaises(OpsError) as raised:
            ops.report_submission("intent", {"txHash": "0x" + "ab" * 32})
        self.assertEqual(raised.exception.code, "fuji_write_blocked")

    def test_signature_rejection_does_not_confirm(self):
        ops.STORE.intents["intent"] = {"intentId": "intent", "operationId": "R1"}
        result = ops.reject_signature("intent")
        self.assertEqual(result["status"], "SIGNATURE_REJECTED")
        self.assertNotEqual(ops.STORE.operations["R1"]["status"], "CONFIRMED")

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
        raise AssertionError(command)
