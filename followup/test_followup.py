import json
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient

from followup.demo import create_demo
from followup.service import BUIN, Account, FollowUp, SimulatedAssessments, SourceUnavailable


class FollowUpTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.database = Path(temporary.name) / "followup.sqlite3"
        self.now = 100.0
        self.account = Account("team", "alice")
        self.other = Account("other-team", "alice")
        self.grants = {self.account: frozenset({BUIN}), self.other: frozenset({BUIN})}
        self.fixture = SimulatedAssessments(change_after=3)
        self.service = self.build(self.fixture)

    def build(self, source):
        return FollowUp(self.database, source, self.grants, interval=3, clock=lambda: self.now)

    def test_baseline_change_concurrent_workers_and_restart(self):
        self.service.set_active(self.account, BUIN, True)
        self.service.review_due()
        initial = self.service.property_view(self.account)
        self.assertEqual(initial["alerts"], [])
        self.assertEqual(initial["properties"][0]["last_observation"]["assessment_clp"], 70_000_000)

        self.now += 3
        second_process = self.build(self.fixture)
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(lambda worker: worker.review_due(), (self.service, second_process)))
        restarted = self.build(self.fixture)
        self.now += 3
        restarted.review_due()
        [alert] = restarted.property_view(self.account)["alerts"]
        self.assertEqual(
            (alert["commune"], alert["block"], alert["parcel"]),
            ("buin-demo", "9000", "001"),
        )
        self.assertEqual((alert["previous_clp"], alert["current_clp"]), (70_000_000, 75_000_000))
        self.assertEqual((alert["previous_period"], alert["current_period"]), ("2026-H1", "2026-H2"))
        self.assertEqual(alert["source_mode"], "simulated")
        self.assertTrue(alert["next_step"])
        self.assertEqual(restarted.property_view(self.other)["alerts"], [])

    def test_failed_read_keeps_baseline_and_retries_same_sample(self):
        self.service.set_active(self.account, BUIN, True)
        self.service.review_due()
        calls = []
        test = self

        class FaultOnce:
            def lookup(self, key, **kwargs):
                calls.append(kwargs["sample_at"])
                if len(calls) == 1:
                    raise SourceUnavailable
                return test.fixture.lookup(key, **kwargs)

        service = self.build(FaultOnce())
        self.now += 3
        service.review_due()
        failed = service.property_view(self.account)
        self.assertEqual(failed["alerts"], [])
        self.assertEqual(failed["properties"][0]["last_error"], "source_unavailable")
        self.assertEqual(failed["properties"][0]["last_observation"]["assessment_clp"], 70_000_000)
        self.now += 3
        service.review_due()
        self.assertEqual(calls, [103.0, 103.0])
        self.assertEqual(len(service.property_view(self.account)["alerts"]), 1)

    def test_paused_and_revoked_properties_are_excluded(self):
        self.service.set_active(self.account, BUIN, True)
        self.service.set_active(self.other, BUIN, True)
        self.service.review_due()
        self.service.set_active(self.account, BUIN, False)
        self.grants.pop(self.other)
        with self.assertRaises(LookupError):
            self.service.set_active(self.other, BUIN, True)
        self.now += 12
        self.service.review_due()
        self.assertEqual(self.service.property_view(self.account)["alerts"], [])
        self.assertEqual(self.service.property_view(self.other), {"properties": [], "alerts": []})
        self.service.set_active(self.account, BUIN, True)
        self.service.review_due()
        self.assertEqual(len(self.service.property_view(self.account)["alerts"]), 1)

    def test_server_publishes_without_http_requests_after_activation(self):
        app = create_demo(self.database, "local-test-token", interval=0.15)
        path = "/v1/property-follow-ups"
        headers = {"Authorization": "Bearer local-test-token"}
        with TestClient(app, base_url="http://127.0.0.1") as client:
            self.assertEqual(client.get(path).status_code, 401)
            self.assertEqual(client.put(
                f"{path}/buin-demo/9000/002", headers=headers, json={"active": True},
            ).status_code, 404)
            self.assertEqual(client.put(
                f"{path}/buin-demo/9000/001", headers=headers, json={"active": True},
            ).status_code, 204)
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                # Observe storage directly. The HTTP client sends no request while the scheduler runs.
                with self.service.connect() as conn:
                    row = conn.execute("""
                        SELECT last_observation FROM subscriptions WHERE active = 1
                    """).fetchone()
                if row and row["last_observation"] and json.loads(row["last_observation"])["version"] == 2:
                    break
                time.sleep(0.05)
            else:
                self.fail("server scheduler did not observe version 2")
            [alert] = client.get(path, headers=headers).json()["alerts"]
            self.assertEqual(alert["current_clp"], 75_000_000)
            time.sleep(0.6)
            self.assertEqual(client.get(path, headers=headers).json()["alerts"], [alert])


if __name__ == "__main__":
    unittest.main()
