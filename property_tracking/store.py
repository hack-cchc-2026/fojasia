"""Persistent subscription state and an independent server review loop."""

import logging
from datetime import timedelta
from threading import Event

import psycopg
from psycopg.types.json import Jsonb

from .source import Observation, Parcel, SourceUnavailable, ValuationSource

LOG = logging.getLogger(__name__)
NEXT_STEP = "Revisar el certificado de avalúo fiscal oficial."


class TrackingStore:
    def __init__(self, connect, *, interval: timedelta):
        if interval <= timedelta(0):
            raise ValueError("review_interval_must_be_positive")
        self.connect = connect
        self.interval = interval

    def properties(self, principal):
        with self.connect() as conn:
            return conn.execute(
                """SELECT t.id, t.commune, t.block, t.lot, t.active, t.latest,
                          t.last_review_at, t.last_review_status,
                          COALESCE((SELECT jsonb_agg(jsonb_build_object(
                              'version', a.version, 'previous', a.previous,
                              'current', a.current, 'created_at', a.created_at,
                              'next_step', %s::text) ORDER BY a.created_at DESC, a.version DESC)
                              FROM fojas.property_valuation_alert a WHERE a.tracking_id = t.id),
                              '[]'::jsonb) AS alerts
                   FROM fojas.property_tracking t
                   WHERE t.organization_id = %s AND t.actor_id = %s AND t.authorized
                   ORDER BY t.commune, t.block, t.lot""",
                (NEXT_STEP, principal.organization_id, principal.actor_id),
            ).fetchall()

    def set_active(self, principal, property_id, active):
        with self.connect() as conn:
            return conn.execute(
                """UPDATE fojas.property_tracking
                   SET active = %s, next_review_at = CASE
                       WHEN NOT %s THEN NULL
                       WHEN active THEN next_review_at
                       ELSE clock_timestamp() END
                   WHERE id = %s AND organization_id = %s AND actor_id = %s AND authorized
                   RETURNING active""",
                (active, active, property_id, principal.organization_id, principal.actor_id),
            ).fetchone()

    def review_due(self, source: ValuationSource):
        with self.connect() as conn:
            due = conn.execute(
                """SELECT id, commune, block, lot, latest, next_review_at
                   FROM fojas.property_tracking WHERE active AND authorized
                   AND next_review_at <= clock_timestamp() ORDER BY next_review_at, id LIMIT 50"""
            ).fetchall()

        for item in due:
            property_id = item["id"]
            parcel = Parcel(commune=item["commune"], block=item["block"], lot=item["lot"])
            previous = Observation.model_validate(item["latest"]) if item["latest"] else None
            try:
                observation = source.read(parcel, after_version=previous.version if previous else None)
                if observation.parcel != parcel or not observation.simulated:
                    raise SourceUnavailable("unexpected_observation_scope")
            except SourceUnavailable:
                observation = None

            with self.connect() as conn:
                # The source can be slow. Re-check live authorization and the scheduled
                # revision under lock before writing either the reference or the alert.
                current = conn.execute(
                    """SELECT id FROM fojas.property_tracking
                       WHERE id = %s AND active AND authorized AND next_review_at = %s FOR UPDATE""",
                    (property_id, item["next_review_at"]),
                ).fetchone()
                if current is None:
                    continue

                latest = item["latest"]
                status = "failed"
                if observation is not None:
                    status = "unchanged"
                    newer_reference = previous is None or (
                        observation.version != previous.version and observation.period >= previous.period
                    )
                    if newer_reference:
                        latest = observation.model_dump(mode="json")
                        if previous is None:
                            status = "baseline"
                        elif observation.amount_clp != previous.amount_clp:
                            status = "changed"
                            conn.execute(
                                """INSERT INTO fojas.property_valuation_alert
                                   (tracking_id, version, previous, current) VALUES (%s, %s, %s, %s)
                                   ON CONFLICT (tracking_id, version) DO NOTHING""",
                                (property_id, observation.version, Jsonb(item["latest"]), Jsonb(latest)),
                            )

                conn.execute(
                    """UPDATE fojas.property_tracking SET latest = %s, last_review_status = %s,
                              last_review_at = clock_timestamp(), next_review_at = clock_timestamp() + %s
                       WHERE id = %s""",
                    (Jsonb(latest) if latest is not None else None, status, self.interval, property_id),
                )


def run_scheduler(store: TrackingStore, source: ValuationSource, stop: Event):
    while not stop.is_set():
        try:
            store.review_due(source)
        except psycopg.Error:
            LOG.warning("property_tracking_database_unavailable")
        stop.wait(0.25)
