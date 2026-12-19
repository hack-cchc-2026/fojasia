from concurrent.futures import ThreadPoolExecutor
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from threading import Barrier, Event, Thread
from time import monotonic, sleep
from unittest import TestCase

from fastapi.testclient import TestClient

from .fixture import seed_property, tracking_fixture
from .source import DEMO_PARCEL, Observation, SimulatedValuations, SourceUnavailable
from .store import run_scheduler


@dataclass
class Source:
    read: Callable[..., Observation]


class TrackingTests(TestCase):
    @classmethod
    def setUpClass(cls):
        setup = tracking_fixture(interval=timedelta(seconds=2))
        cls.sandbox, cls.store, _ = setup.__enter__()
        cls.addClassCleanup(setup.__exit__, None, None, None)

    def setUp(self):
        with self.sandbox.admin() as conn:
            conn.execute("DELETE FROM fojas.property_valuation_alert")
            conn.execute("DELETE FROM fojas.property_tracking")
            self.property_id = seed_property(conn, self.sandbox.owner)
        self.path = f"/v1/mis-propiedades/{self.property_id}/seguimiento"
        self.client = TestClient(self.sandbox.app)
        self.addCleanup(self.client.close)
        self.source = SimulatedValuations()

    def headers(self, actor="owner"):
        return {"Authorization": "Bearer " + self.sandbox.tokens[actor]}

    def active(self, enabled=True):
        response = self.client.put(self.path, json={"active": enabled}, headers=self.headers())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"active": enabled})

    def listing(self, actor="owner"):
        response = self.client.get("/v1/mis-propiedades", headers=self.headers(actor))
        self.assertEqual(response.status_code, 200)
        return response.json()["properties"]

    def make_due(self):
        with self.sandbox.admin() as conn:
            conn.execute("UPDATE fojas.property_tracking SET next_review_at = now() WHERE id = %s", (self.property_id,))

    def read_once(self, source=None):
        self.make_due()
        self.store.review_due(source or self.source)

    def grant_state(self, *, authorized):
        with self.sandbox.admin() as conn:
            conn.execute("UPDATE fojas.property_tracking SET authorized = %s WHERE id = %s",
                         (authorized, self.property_id))

    def test_source_contract(self):
        first = self.source.read(DEMO_PARCEL, after_version=None)
        second = self.source.read(DEMO_PARCEL, after_version=first.version)
        self.assertEqual((first.amount_clp, second.amount_clp), (70_000_000, 75_000_000))
        self.assertNotEqual(first.period, second.period)
        self.assertTrue(second.simulated)
        self.assertIsNotNone(second.observed_at.utcoffset())
        with self.assertRaises(SourceUnavailable):
            self.source.read(DEMO_PARCEL.model_copy(update={"lot": 99}), after_version=None)

    def test_worker_runs_with_no_client_and_replay_keeps_single_alert(self):
        self.active()
        deadline = monotonic() + 8
        stop = Event()
        worker = Thread(target=run_scheduler, args=(self.store, self.source, stop))
        worker.start()
        try:
            # The API client is closed. Inspect storage from the test harness only.
            self.client.close()
            observed = set()
            while monotonic() < deadline and "changed" not in observed:
                with self.sandbox.admin() as conn:
                    row = conn.execute(
                        """SELECT last_review_status, latest,
                                  (SELECT count(*) FROM fojas.property_valuation_alert) AS alert_count
                           FROM fojas.property_tracking WHERE id = %s""", (self.property_id,),
                    ).fetchone()
                status = row["last_review_status"]
                if status == "baseline":
                    self.assertEqual(row["latest"]["amount_clp"], 70_000_000)
                    self.assertEqual(row["alert_count"], 0)
                if status == "changed":
                    self.assertEqual(row["alert_count"], 1)
                observed.add(status)
                sleep(0.05)
            self.assertTrue({"baseline", "changed"}.issubset(observed), observed)
        finally:
            stop.set()
            worker.join(timeout=5)
        self.client = TestClient(self.sandbox.app)
        self.addCleanup(self.client.close)
        self.active()  # Retrying activation preserves reference and cadence.
        self.read_once()
        result, = self.listing()
        alert, = result["alerts"]
        self.assertEqual(result["last_review_status"], "unchanged")
        self.assertEqual(alert["previous"]["amount_clp"], 70_000_000)
        self.assertEqual(alert["current"]["amount_clp"], 75_000_000)

    def test_unchanged_amount_with_new_period_does_not_alert(self):
        self.active()
        self.read_once()
        same_amount = self.source.read(DEMO_PARCEL, after_version=None).model_copy(
            update={"version": "new-same-value", "period": date(2026, 8, 1)},
        )
        self.read_once(Source(lambda *_args, **_params: same_amount))
        result, = self.listing()
        self.assertEqual(result["last_review_status"], "unchanged")
        self.assertEqual(result["latest"]["period"], "2026-08-01")
        self.assertEqual(result["alerts"], [])

    def test_failed_read_preserves_reference_and_retries(self):
        def fail(*_args, **_params):
            raise SourceUnavailable("synthetic_failure")

        self.active()
        self.read_once()
        baseline = self.listing()[0]["latest"]
        self.read_once(Source(fail))
        result, = self.listing()
        self.assertEqual(result["last_review_status"], "failed")
        self.assertIsNotNone(result["last_review_at"])
        self.assertEqual(result["latest"], baseline)
        self.assertEqual(result["alerts"], [])
        self.read_once()
        self.assertEqual(len(self.listing()[0]["alerts"]), 1)

    def test_reads_and_writes_are_scoped_to_the_authorized_actor(self):
        self.assertEqual(self.client.get("/v1/mis-propiedades").status_code, 401)
        self.assertEqual(self.client.get("/v1/mis-propiedades", headers=self.headers("empty")).status_code, 403)
        for other in ("stranger", "other"):
            self.assertEqual(self.listing(other), [])
            self.assertEqual(self.client.put(self.path, json={"active": True}, headers=self.headers(other)).status_code, 404)
        self.active()
        self.active(False)
        self.store.review_due(Source(lambda *_args, **_params: self.fail("inactive property queried")))
        self.assertIsNone(self.listing()[0]["latest"])

    def test_revocation_during_read_prevents_publication(self):
        self.active()
        self.read_once()

        def revoke(parcel, *, after_version):
            self.grant_state(authorized=False)
            return self.source.read(parcel, after_version=after_version)

        self.read_once(Source(revoke))
        self.assertEqual(self.listing(), [])
        with self.sandbox.admin() as conn:
            count = conn.execute("SELECT count(*) AS n FROM fojas.property_valuation_alert").fetchone()
            self.assertEqual(count["n"], 0)

    def test_parallel_reviews_publish_once(self):
        self.active()
        self.read_once()
        self.make_due()
        barrier = Barrier(2, timeout=5)

        def read(parcel, *, after_version):
            barrier.wait()
            return self.source.read(parcel, after_version=after_version)

        with ThreadPoolExecutor(2) as pool:
            jobs = [pool.submit(self.store.review_due, Source(read)) for _ in range(2)]
            for job in jobs:
                job.result(timeout=8)
        self.assertEqual(len(self.listing()[0]["alerts"]), 1)
