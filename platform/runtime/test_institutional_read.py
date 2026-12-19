"""FIA-080-R2/R3 read adapters. Live Fuji reads stay separate from mocked snapshots."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
from time import monotonic, sleep
from types import SimpleNamespace
import unittest

from .institutional_read import clear_institutional_cache, load_binding, public_deployment, read_institutional

GATEWAY = Path(__file__).resolve().parents[2] / "blockchain"


def observed(**overrides):
    payload = {
        "status": "observed", "chainId": 43113, "rpcProfileId": "fuji-fojasia-institutional",
        "deploymentKind": "institutional",
        "observedAt": "2026-12-19T12:00:00Z", "blockNumber": 12, "freshness": "current",
        "case": {"status": "unbound", "confirmed": False},
        "handoff": {"status": "unbound", "confirmed": False},
        "approval": {"status": "unbound", "confirmed": False},
        "manifest": {"status": "unbound", "confirmed": False},
        "documents": {
            "expediente": {"status": "unbound", "confirmed": False},
            "smoke": {"confirmed": True, "version": 1, "purpose": "infrastructure"},
        },
        "participants": {"admin": "0x" + "ab" * 20},
    }
    payload.update(overrides)
    return payload


class InstitutionalReadTests(unittest.TestCase):
    def setUp(self):
        clear_institutional_cache()

    def test_historical_fj0001_has_no_invented_binding(self):
        self.assertIsNone(load_binding("FJ-0001"))

    def test_public_projection_contains_only_infrastructure_receipts(self):
        snapshot = observed(
            binding="bound", case={"caseId": "only-in-private"},
            contracts={"DocumentRegistry": {"address": "0x" + "cd" * 20}, "Unknown": {"address": "0x" + "ab" * 20}},
            documents={"expediente": {"txHash": "only-in-private"},
                       "smoke": {"confirmed": True, "purpose": "infrastructure", "txHash": "0x" + "ef" * 32}},
        )
        result = public_deployment(snapshot)
        self.assertEqual(result["contracts"], {"DocumentRegistry": "0x" + "cd" * 20})
        self.assertEqual(result["verification"]["txHash"], "0x" + "ef" * 32)
        self.assertNotIn("only-in-private", json.dumps(result))
        self.assertNotIn("participants", result)
        snapshot["documents"]["smoke"]["purpose"] = "expediente"
        self.assertEqual(public_deployment(snapshot)["verification"], {"status": "not_verifiable"})
        self.assertEqual(public_deployment({"status": "not_verifiable", "reason": "RPC_TIMEOUT"}),
                         {"status": "not_verifiable", "reason": "RPC_TIMEOUT"})

    def test_unbound_case_is_not_presented_as_historical_anchor(self):
        runner = lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout=json.dumps(observed()))
        result = read_institutional(runner, cache=False)
        self.assertEqual(result["binding"], "unbound")
        self.assertEqual(result["classification"]["case"], "unbound")
        self.assertEqual(result["classification"]["infrastructure"], "on-chain")
        self.assertIn("no está anclado", result["note"])
        self.assertNotEqual(result["documents"]["smoke"]["purpose"], "expediente")

    def test_bound_pending_case_uses_server_identifiers(self):
        binding = {"caseId": "0x" + "11" * 32, "handoffId": "0x" + "22" * 32}
        seen = {}

        def runner(command, **kwargs):
            seen["command"] = command
            payload = observed(
                binding="bound",
                case={"status": "pending_registration", "confirmed": False},
                handoff={"status": "pending_registration", "confirmed": False},
                approval={"status": "pending_registration", "confirmed": False},
                manifest={"status": "pending_registration", "confirmed": False},
                documents={"expediente": {"status": "pending_registration", "confirmed": False},
                           "smoke": {"confirmed": True, "version": 1}},
            )
            return SimpleNamespace(returncode=0, stdout=json.dumps(payload))

        result = read_institutional(runner, binding=binding, cache=False)
        self.assertIn("--case-id", seen["command"])
        self.assertIn(binding["caseId"], seen["command"])
        self.assertEqual(result["classification"]["case"], "pending_registration")
        self.assertEqual(result["binding"], "bound")

    def test_snapshot_keeps_existing_case_read_authorization(self):
        source = (Path(__file__).resolve().parents[1] / "runtime" / "server.py").read_text()
        self.assertIn('def snapshot(actor: Principal = Depends(principal)):', source)
        self.assertIn('service.permission(actor, "case:read")', source)
        self.assertIn('read_institutional(binding=load_binding("FJ-0001"))', source)
        self.assertNotIn("rpcUrl", source)
        self.assertNotIn("caseId", source.split("def snapshot", 1)[1].split("return {", 1)[0])

    def test_rpc_failure_is_not_a_blockchain_confirmation(self):
        def fail(*args, **kwargs):
            raise subprocess.TimeoutExpired(cmd="node", timeout=20)
        result = read_institutional(fail, cache=False)
        self.assertEqual(result["status"], "not_verifiable")
        self.assertEqual(result["freshness"], "not_verifiable")

    def test_cache_isolates_cases_and_avoids_repeated_blocking_reads(self):
        calls = []

        def runner(command, **kwargs):
            calls.append(tuple(command))
            sleep(0.05)
            return SimpleNamespace(returncode=0, stdout=json.dumps(observed(caseId=command[-1] if "--case-id" in command else None)))

        first = {"caseId": "0x" + "aa" * 32, "handoffId": "0x" + "bb" * 32}
        second = {"caseId": "0x" + "cc" * 32, "handoffId": "0x" + "dd" * 32}
        started = monotonic()
        read_institutional(runner, binding=first)
        cached = read_institutional(runner, binding=first)
        elapsed = monotonic() - started
        other = read_institutional(runner, binding=second)
        self.assertEqual(len(calls), 2)
        self.assertEqual(cached["freshness"], "current")
        self.assertLess(elapsed, 0.2)
        self.assertNotEqual(calls[0], calls[1])
        self.assertEqual(other["binding"], "bound")

    def test_concurrent_reads_do_not_mix_case_bindings(self):
        def runner(command, **kwargs):
            marker = command[command.index("--case-id") + 1] if "--case-id" in command else "unbound"
            sleep(0.02)
            return SimpleNamespace(returncode=0, stdout=json.dumps(observed(marker=marker, binding="bound" if marker != "unbound" else "unbound")))

        bindings = [
            {"caseId": "0x" + "11" * 32, "handoffId": "0x" + "21" * 32},
            {"caseId": "0x" + "12" * 32, "handoffId": "0x" + "22" * 32},
        ]
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda binding: read_institutional(runner, binding=binding), bindings))
        self.assertEqual({item["marker"] for item in results}, {bindings[0]["caseId"], bindings[1]["caseId"]})

    def test_stale_cache_survives_a_later_timeout(self):
        runner_ok = lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout=json.dumps(observed()))
        read_institutional(runner_ok, now=lambda: 100)
        def fail(*args, **kwargs):
            raise subprocess.TimeoutExpired(cmd="node", timeout=20)
        stale = read_institutional(fail, now=lambda: 130)
        self.assertEqual(stale["freshness"], "stale")
        self.assertEqual(stale["status"], "observed")

    def test_integrity_mismatch_is_not_verifiable(self):
        runner = lambda *args, **kwargs: SimpleNamespace(
            returncode=1, stdout="", stderr=json.dumps({"code": "DEPLOYMENT_MISMATCH"}),
        )
        result = read_institutional(runner, cache=False)
        self.assertEqual(result["status"], "not_verifiable")
        self.assertEqual(result["reason"], "DEPLOYMENT_MISMATCH")

    @unittest.skipUnless((GATEWAY / "node_modules" / "ethers").exists(), "gateway dependencies unavailable")
    def test_live_fuji_read_matches_published_descriptors(self):
        result = read_institutional(cache=False)
        deployment = json.loads((GATEWAY / "deployments/fuji-c-chain/fojasia-institutional/deployment.json").read_text())
        self.assertEqual(result["chainId"], 43113)
        self.assertEqual(result["activeProfile"], "fuji-c-chain")
        self.assertEqual(result["integrity"], "matched")
        self.assertEqual(result["binding"], "unbound")
        self.assertEqual(result["contracts"]["DocumentRegistry"]["address"], deployment["contracts"]["DocumentRegistry"]["address"])
        self.assertEqual(result["contracts"]["ManifestRegistry"]["address"], deployment["contracts"]["ManifestRegistry"]["address"])
        self.assertEqual(result["dependencies"]["finalizer"], deployment["contracts"]["ManifestRegistry"]["address"])
        self.assertTrue(result["documents"]["smoke"]["confirmed"])
        self.assertEqual(result["documents"]["registrationCount"], "1")
        self.assertFalse(result["case"]["confirmed"])
        self.assertEqual(result["case"]["status"], "unbound")
        self.assertEqual(result["historicalDocumentRegistry"], deployment["historicalDocumentRegistry"]["address"])
        smoke = json.loads((GATEWAY / "deployments/fuji-c-chain/fojasia-institutional/smoke-verification.json").read_text())
        self.assertEqual(result["documents"]["smoke"]["txHash"], smoke["txHash"])
        self.assertEqual(result["documents"]["smoke"]["verification"], "match")
        self.assertEqual(result["documents"]["smoke"]["purpose"], "infrastructure")
        self.assertTrue(result["blockNumber"])
        self.assertEqual(result["observationScope"], "single-block")
        for role in result["participants"]["roles"].values():
            self.assertTrue(role["enabled"])
        for organization in result["participants"]["organizations"].values():
            self.assertTrue(organization["registered"])

    @unittest.skipUnless((GATEWAY / "node_modules" / "@foundry-rs" / "anvil").exists(), "anvil unavailable")
    def test_anvil_adapter_reads_server_bound_synthetic_cases(self):
        fixture_path = Path("/tmp/fojasia-r3-anvil-fixture.json")
        process = subprocess.Popen(
            ["node", "scripts/anvil-institutional-fixture.mjs", str(fixture_path)],
            cwd=GATEWAY, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )

        def stop_fixture():
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
            if process.stdout:
                process.stdout.close()
            if process.stderr:
                process.stderr.close()

        self.addCleanup(stop_fixture)
        ready = process.stdout.readline().strip()
        self.assertEqual(ready, "FIXTURE_READY", process.stderr.read() if process.poll() is not None else ready)
        fixture = json.loads(fixture_path.read_text())
        previous = os.environ.get("FOJASIA_OBSERVE_FIXTURE")
        os.environ["FOJASIA_OBSERVE_FIXTURE"] = str(fixture_path)
        self.addCleanup(lambda: os.environ.__setitem__("FOJASIA_OBSERVE_FIXTURE", previous) if previous else os.environ.pop("FOJASIA_OBSERVE_FIXTURE", None))

        pending = read_institutional(binding=fixture["cases"]["pending"], cache=False)
        self.assertEqual(pending["binding"], "bound")
        self.assertEqual(pending["case"]["status"], "open")
        self.assertEqual(pending["handoff"]["status"], "pending_registration")
        self.assertEqual(pending["classification"]["case"], "on-chain")

        confirmed = read_institutional(binding=fixture["cases"]["confirmed"], cache=False)
        self.assertEqual(confirmed["case"]["status"], "open")
        self.assertEqual(confirmed["handoff"]["status"], "acknowledged")
        self.assertEqual(confirmed["documents"]["expediente"]["status"], "confirmed")
        self.assertTrue(pending["case"].get("openedBy"))
        self.assertNotEqual(fixture["cases"]["pending"]["caseId"], fixture["cases"]["confirmed"]["caseId"])
