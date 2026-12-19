"""Deterministic property reviews and a durable, account-scoped demo inbox."""

import json
import sqlite3
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from time import time
from typing import Protocol


@dataclass(frozen=True)
class PropertyKey:
    commune: str
    block: str
    parcel: str


@dataclass(frozen=True)
class Account:
    tenant: str
    actor: str


BUIN = PropertyKey("buin-demo", "9000", "001")
DEMO_PROPERTIES = {BUIN: "Buin"}
SOURCE = "demo-fiscal-assessment"
NEXT_STEP = "Revisa el certificado de avalúo fiscal del período si necesitas confirmar el cambio."


@dataclass(frozen=True)
class Observation:
    property_key: PropertyKey
    assessment_clp: int
    period: str
    version: int
    consulted_at: str
    source: str = SOURCE
    source_mode: str = "simulated"


class SourceUnavailable(Exception):
    """The read failed and left the previous observation intact."""


class AssessmentSource(Protocol):
    def lookup(
        self,
        key: PropertyKey,
        *,
        started_at: float,
        sample_at: float,
        consulted_at: float,
    ) -> Observation: ...


def utc_timestamp(value: float) -> str:
    return datetime.fromtimestamp(value, UTC).isoformat()


@dataclass(frozen=True)
class SimulatedAssessments:
    change_after: float

    def lookup(self, key, *, started_at, sample_at, consulted_at):
        if key not in DEMO_PROPERTIES:
            raise SourceUnavailable
        if sample_at < started_at + self.change_after:
            amount, period, version = 70_000_000, "2026-H1", 1
        else:
            amount, period, version = 75_000_000, "2026-H2", 2
        return Observation(key, amount, period, version, utc_timestamp(consulted_at))


class FollowUp:
    def __init__(
        self,
        database: Path,
        source: AssessmentSource,
        grants: Mapping[Account, frozenset[PropertyKey]],
        *,
        interval: float,
        clock: Callable[[], float] = time,
    ):
        if interval <= 0:
            raise ValueError("interval must be positive")
        self.database = database
        self.source = source
        self.grants = grants
        self.interval = interval
        self.clock = clock
        with self.connect() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS subscriptions (
                    id INTEGER PRIMARY KEY,
                    tenant TEXT NOT NULL, actor TEXT NOT NULL,
                    commune TEXT NOT NULL, block TEXT NOT NULL, parcel TEXT NOT NULL,
                    active INTEGER NOT NULL, started_at REAL NOT NULL,
                    sample_at REAL NOT NULL, run_after REAL NOT NULL,
                    last_observation TEXT, last_error TEXT,
                    UNIQUE (tenant, actor, commune, block, parcel)
                );
                CREATE INDEX IF NOT EXISTS subscriptions_due
                    ON subscriptions(active, run_after);
                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY,
                    subscription INTEGER NOT NULL REFERENCES subscriptions(id),
                    source TEXT NOT NULL, version INTEGER NOT NULL,
                    payload TEXT NOT NULL,
                    UNIQUE (subscription, source, version)
                );
            """)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.database, timeout=5)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            with conn:
                yield conn
        finally:
            conn.close()

    def permits(self, account: Account, key: PropertyKey) -> bool:
        return key in self.grants.get(account, ())

    def set_active(self, account: Account, key: PropertyKey, active: bool) -> None:
        if not self.permits(account, key):
            raise LookupError(key)
        params = (account.tenant, account.actor, key.commune, key.block, key.parcel)
        with self.connect() as conn:
            if not active:
                conn.execute("""
                    UPDATE subscriptions SET active = 0
                    WHERE (tenant, actor, commune, block, parcel) = (?, ?, ?, ?, ?)
                """, params)
                return
            now = self.clock()
            conn.execute("""
                INSERT INTO subscriptions
                    (tenant, actor, commune, block, parcel, active, started_at, sample_at, run_after)
                VALUES (?, ?, ?, ?, ?, 1, ?, ?, ?)
                ON CONFLICT (tenant, actor, commune, block, parcel)
                DO UPDATE SET active = 1, run_after = excluded.run_after
                WHERE subscriptions.active = 0
            """, (*params, now, now, now))

    def property_view(self, account: Account) -> dict:
        rows, alerts = [], []
        with self.connect() as conn:
            conn.execute("BEGIN")
            keys = sorted(
                self.grants.get(account, ()),
                key=lambda item: (item.commune, item.block, item.parcel),
            )
            for key in keys:
                sub = conn.execute("""
                    SELECT id, active, last_observation, last_error FROM subscriptions
                    WHERE (tenant, actor, commune, block, parcel) = (?, ?, ?, ?, ?)
                """, (account.tenant, account.actor, key.commune, key.block, key.parcel)).fetchone()
                latest = json.loads(sub["last_observation"]) if sub and sub["last_observation"] else None
                rows.append({
                    **asdict(key),
                    "commune_name": DEMO_PROPERTIES[key],
                    "active": bool(sub and sub["active"]),
                    "last_observation": latest,
                    "last_error": sub["last_error"] if sub else None,
                })
                if sub:
                    alerts.extend(
                        {"id": row["id"], **json.loads(row["payload"])}
                        for row in conn.execute(
                            "SELECT id, payload FROM alerts WHERE subscription = ?", (sub["id"],)
                        )
                    )
        return {"properties": rows, "alerts": sorted(alerts, key=lambda alert: alert["id"], reverse=True)}

    def review_due(self) -> None:
        """Claim and commit local fixture reads under one short write transaction."""
        now = self.clock()
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            due = conn.execute("""
                SELECT * FROM subscriptions WHERE active = 1 AND run_after <= ?
                ORDER BY run_after, id LIMIT 25
            """, (now,)).fetchall()
            for sub in due:
                key = PropertyKey(sub["commune"], sub["block"], sub["parcel"])
                if not self.permits(Account(sub["tenant"], sub["actor"]), key):
                    conn.execute("UPDATE subscriptions SET active = 0 WHERE id = ?", (sub["id"],))
                    continue
                self.review(conn, sub, key, now)

    def review(self, conn, sub, key, now):
        try:
            data = self.source.lookup(
                key, started_at=sub["started_at"], sample_at=sub["sample_at"], consulted_at=now,
            )
            if (
                data.property_key != key or data.source != SOURCE or data.source_mode != "simulated"
                or type(data.assessment_clp) is not int or data.assessment_clp < 0
                or type(data.version) is not int or data.version < 1
            ):
                raise SourceUnavailable
        except SourceUnavailable:
            conn.execute("""
                UPDATE subscriptions SET last_error = 'source_unavailable', run_after = ? WHERE id = ?
            """, (now + self.interval, sub["id"]))
            return

        previous = json.loads(sub["last_observation"]) if sub["last_observation"] else None
        latest = sub["last_observation"]
        if previous is None or data.version >= previous["version"]:
            if previous and data.version == previous["version"]:
                new_value = (data.assessment_clp, data.period)
                old_value = (previous["assessment_clp"], previous["period"])
                if new_value != old_value:
                    conn.execute("""
                        UPDATE subscriptions SET last_error = 'invalid_source_version',
                            run_after = ? WHERE id = ?
                    """, (now + self.interval, sub["id"]))
                    return
            elif previous and data.assessment_clp != previous["assessment_clp"]:
                alert = {
                    **asdict(key),
                    "commune_name": DEMO_PROPERTIES[key],
                    "previous_clp": previous["assessment_clp"],
                    "current_clp": data.assessment_clp,
                    "previous_period": previous["period"],
                    "current_period": data.period,
                    "consulted_at": data.consulted_at,
                    "source": data.source,
                    "source_mode": data.source_mode,
                    "source_version": data.version,
                    "next_step": NEXT_STEP,
                }
                conn.execute("""
                    INSERT INTO alerts (subscription, source, version, payload) VALUES (?, ?, ?, ?)
                    ON CONFLICT (subscription, source, version) DO NOTHING
                """, (sub["id"], data.source, data.version, json.dumps(alert)))
            latest = json.dumps(asdict(data))

        next_run = now + self.interval
        conn.execute("""
            UPDATE subscriptions
            SET last_observation = ?, last_error = NULL, sample_at = ?, run_after = ? WHERE id = ?
        """, (latest, next_run, next_run, sub["id"]))
