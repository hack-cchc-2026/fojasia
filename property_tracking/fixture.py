"""Reuse the platform's disposable PostgreSQL and synthetic identities."""

from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

from fojasia_api.pre_fixture import Sandbox

from .api import install_routes
from .source import DEMO_PARCEL
from .store import TrackingStore


def seed_property(conn, principal):
    property_id = uuid4()
    conn.execute(
        """INSERT INTO fojas.property_tracking (id, organization_id, actor_id, commune, block, lot, authorized)
           VALUES (%s, %s, %s, %s, %s, %s, true)""",
        (property_id, principal.organization_id, principal.actor_id,
         DEMO_PARCEL.commune, DEMO_PARCEL.block, DEMO_PARCEL.lot),
    )
    return property_id


@contextmanager
def tracking_fixture(*, interval: timedelta):
    with Sandbox() as sandbox:
        with sandbox.admin() as conn:
            conn.execute(Path(__file__).with_name("schema.sql").read_text())
            conn.execute("GRANT SELECT ON fojas.property_tracking TO fojas_pre_api")
            conn.execute("""GRANT UPDATE (active, next_review_at, latest, last_review_at, last_review_status)
                            ON fojas.property_tracking TO fojas_pre_api""")
            conn.execute("GRANT SELECT, INSERT ON fojas.property_valuation_alert TO fojas_pre_api")
            property_id = seed_property(conn, sandbox.owner)

        store = TrackingStore(sandbox.connect, interval=interval)
        install_routes(sandbox.app, sandbox.identity, store)
        yield sandbox, store, property_id
