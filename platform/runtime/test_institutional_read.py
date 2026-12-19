"""FIA-080-R2 read adapters. Live Fuji reads stay separate from mocked snapshots."""

import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
import unittest

from .institutional_read import read_institutional

GATEWAY = Path(__file__).resolve().parents[2] / "blockchain"


class InstitutionalReadTests(unittest.TestCase):
    def test_pending_case_is_not_presented_as_historical_anchor(self):
        payload = {
            "chainId": 43113, "rpcProfileId": "fuji-fojasia-institutional", "deploymentKind": "institutional",
            "case": {"status": "pending_registration", "confirmed": False},
            "handoff": {"status": "pending_registration", "confirmed": False},
            "approval": {"status": "pending_registration", "confirmed": False},
            "manifest": {"status": "pending_registration", "confirmed": False},
            "documents": {"smoke": {"confirmed": True, "version": 1}},
            "participants": {"admin": "0x" + "ab" * 20},
        }
        runner = lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout=json.dumps(payload))
        result = read_institutional(runner)
        self.assertEqual(result["case"]["status"], "pending_registration")
        self.assertFalse(result["case"]["confirmed"])
        self.assertIn("no está anclado", result["note"])
        self.assertEqual(result["classification"]["case"], "pending_registration")
        self.assertEqual(result["classification"]["documents"], "on-chain")

    def test_snapshot_keeps_existing_case_read_authorization(self):
        source = (Path(__file__).resolve().parents[1] / "runtime" / "server.py").read_text()
        self.assertIn('def snapshot(actor: Principal = Depends(principal)):', source)
        self.assertIn('service.permission(actor, "case:read")', source)
        self.assertIn('"institutional": read_institutional()', source)
        self.assertNotIn("rpcUrl", source)

    def test_rpc_failure_is_not_a_blockchain_confirmation(self):
        def fail(*args, **kwargs):
            raise subprocess.TimeoutExpired(cmd="node", timeout=20)
        result = read_institutional(fail)
        self.assertEqual(result["status"], "not_verifiable")
        self.assertEqual(result["reason"], "RPC_UNAVAILABLE")

    @unittest.skipUnless((GATEWAY / "node_modules" / "ethers").exists(), "gateway dependencies unavailable")
    def test_live_fuji_read_matches_published_descriptors(self):
        result = read_institutional()
        deployment = json.loads((GATEWAY / "deployments/fuji-c-chain/fojasia-institutional/deployment.json").read_text())
        self.assertEqual(result["chainId"], 43113)
        self.assertEqual(result["activeProfile"], "fuji-c-chain")
        self.assertEqual(result["contracts"]["DocumentRegistry"]["address"], deployment["contracts"]["DocumentRegistry"]["address"])
        self.assertEqual(result["contracts"]["ManifestRegistry"]["address"], deployment["contracts"]["ManifestRegistry"]["address"])
        self.assertEqual(result["dependencies"]["finalizer"], deployment["contracts"]["ManifestRegistry"]["address"])
        self.assertTrue(result["documents"]["smoke"]["confirmed"])
        self.assertEqual(result["documents"]["registrationCount"], "1")
        self.assertFalse(result["case"]["confirmed"])
        self.assertEqual(result["historicalDocumentRegistry"], deployment["historicalDocumentRegistry"]["address"])
        smoke = json.loads((GATEWAY / "deployments/fuji-c-chain/fojasia-institutional/smoke-verification.json").read_text())
        self.assertEqual(result["documents"]["smoke"]["txHash"], smoke["txHash"])
        self.assertEqual(result["documents"]["smoke"]["verification"], "match")
        for role in result["participants"]["roles"].values():
            self.assertTrue(role["enabled"])
        for organization in result["participants"]["organizations"].values():
            self.assertTrue(organization["registered"])
