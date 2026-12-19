"""Persistent E2E journal. Isolated from deployment, smoke and gateway stores."""

from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import sqlite3
import tempfile
from threading import RLock


ACTIVE = ("AWAITING_SIGNATURE", "SUBMITTED", "PENDING", "UNCERTAIN")
SCHEMA = """
CREATE TABLE IF NOT EXISTS operations (
  operation_id TEXT PRIMARY KEY,
  status TEXT NOT NULL,
  intent_id TEXT,
  actor TEXT,
  organization_id TEXT,
  scope TEXT,
  wallet TEXT,
  role TEXT,
  nonce INTEGER,
  chain_id INTEGER,
  destination TEXT,
  calldata TEXT,
  value TEXT,
  gas_limit INTEGER,
  gas_price TEXT,
  max_fee_wei TEXT,
  estimate TEXT,
  tx_hash TEXT,
  receipt TEXT,
  block_number INTEGER,
  block_hash TEXT,
  fee_wei TEXT,
  fee_recorded INTEGER NOT NULL DEFAULT 0,
  reserved_wei TEXT,
  signature_requested INTEGER NOT NULL DEFAULT 0,
  expires_at TEXT,
  created_at TEXT,
  updated_at TEXT,
  reconciled_at TEXT
);
CREATE TABLE IF NOT EXISTS intents (
  intent_id TEXT PRIMARY KEY,
  operation_id TEXT NOT NULL,
  actor TEXT NOT NULL,
  organization_id TEXT NOT NULL,
  scope TEXT NOT NULL,
  wallet TEXT NOT NULL,
  role TEXT NOT NULL,
  payload TEXT NOT NULL,
  status TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  signature_requested INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS challenges (
  nonce TEXT PRIMARY KEY,
  actor TEXT NOT NULL,
  organization_id TEXT NOT NULL,
  account TEXT NOT NULL,
  message TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  used INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS bindings (
  actor TEXT PRIMARY KEY,
  organization_id TEXT NOT NULL,
  account TEXT NOT NULL,
  role TEXT,
  expires_at TEXT NOT NULL,
  nonce TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS transitions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  operation_id TEXT NOT NULL,
  from_status TEXT,
  to_status TEXT NOT NULL,
  actor TEXT,
  at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS meta (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
"""


def journal_path():
    override = os.environ.get("FOJASIA_OPS_JOURNAL")
    if override:
        return Path(override)
    state = os.environ.get("FOJASIA_STATE")
    if state:
        return Path(state) / "e2e-ops" / "operations.sqlite"
    originals = os.environ.get("FOJASIA_ORIGINALS")
    if originals:
        return Path(originals).resolve().parent / "e2e-ops" / "operations.sqlite"
    return Path(tempfile.gettempdir()) / "fojasia-e2e-ops.sqlite"


def _now():
    return datetime.now(timezone.utc).isoformat()


class OpsJournal:
    def __init__(self, path=None):
        self.path = Path(path) if path else journal_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = RLock()
        self._connect()

    def _connect(self):
        self.db = sqlite3.connect(self.path, timeout=10, isolation_level=None, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(SCHEMA)
        if self.db.execute("SELECT value FROM meta WHERE key='spent_wei'").fetchone() is None:
            self.db.execute("INSERT INTO meta(key, value) VALUES ('spent_wei', '0')")
            self.db.execute("INSERT INTO meta(key, value) VALUES ('reserved_wei', '0')")

    def close(self):
        self.db.close()

    def reopen(self):
        self.close()
        self._connect()

    def reset(self):
        with self.transaction():
            for table in ("operations", "intents", "challenges", "bindings", "transitions"):
                self.db.execute(f"DELETE FROM {table}")
            self.db.execute("UPDATE meta SET value='0' WHERE key IN ('spent_wei', 'reserved_wei')")

    @contextmanager
    def transaction(self):
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield self.db
                self.db.execute("COMMIT")
            except Exception:
                self.db.execute("ROLLBACK")
                raise

    def spent_wei(self):
        return int(self.db.execute("SELECT value FROM meta WHERE key='spent_wei'").fetchone()["value"])

    def reserved_wei(self):
        return int(self.db.execute("SELECT value FROM meta WHERE key='reserved_wei'").fetchone()["value"])

    def set_budget(self, spent, reserved):
        self.db.execute("UPDATE meta SET value=? WHERE key='spent_wei'", (str(spent),))
        self.db.execute("UPDATE meta SET value=? WHERE key='reserved_wei'", (str(reserved),))

    def operation(self, operation_id):
        row = self.db.execute("SELECT * FROM operations WHERE operation_id=?", (operation_id,)).fetchone()
        return dict(row) if row else None

    def operations(self):
        return {row["operation_id"]: dict(row) for row in self.db.execute("SELECT * FROM operations")}

    def intent(self, intent_id):
        row = self.db.execute("SELECT * FROM intents WHERE intent_id=?", (intent_id,)).fetchone()
        if not row:
            return None
        payload = json.loads(row["payload"])
        payload.update({
            "intentId": row["intent_id"], "operationId": row["operation_id"], "actor": row["actor"],
            "organizationId": row["organization_id"], "scope": row["scope"], "account": row["wallet"],
            "role": row["role"], "status": row["status"], "expiresAt": row["expires_at"],
            "signatureRequested": bool(row["signature_requested"]),
            "chainId": payload.get("chainId", 43113),
        })
        return payload

    def save_operation(self, record):
        current = self.operation(record["operation_id"])
        now = _now()
        fields = {
            "operation_id": record["operation_id"],
            "status": record["status"],
            "intent_id": record.get("intent_id"),
            "actor": record.get("actor"),
            "organization_id": record.get("organization_id"),
            "scope": record.get("scope"),
            "wallet": record.get("wallet"),
            "role": record.get("role"),
            "nonce": record.get("nonce"),
            "chain_id": record.get("chain_id"),
            "destination": record.get("destination"),
            "calldata": record.get("calldata"),
            "value": record.get("value", "0"),
            "gas_limit": record.get("gas_limit"),
            "gas_price": record.get("gas_price"),
            "max_fee_wei": record.get("max_fee_wei"),
            "estimate": record.get("estimate"),
            "tx_hash": record.get("tx_hash"),
            "receipt": json.dumps(record["receipt"]) if isinstance(record.get("receipt"), dict) else record.get("receipt"),
            "block_number": record.get("block_number"),
            "block_hash": record.get("block_hash"),
            "fee_wei": record.get("fee_wei"),
            "fee_recorded": int(record.get("fee_recorded") or 0),
            "reserved_wei": record.get("reserved_wei"),
            "signature_requested": int(record.get("signature_requested") or 0),
            "expires_at": record.get("expires_at"),
            "created_at": (current or {}).get("created_at") or now,
            "updated_at": now,
            "reconciled_at": record.get("reconciled_at"),
        }
        columns = ", ".join(fields)
        placeholders = ", ".join("?" for _ in fields)
        updates = ", ".join(f"{key}=excluded.{key}" for key in fields if key != "operation_id")
        self.db.execute(
            f"INSERT INTO operations ({columns}) VALUES ({placeholders}) ON CONFLICT(operation_id) DO UPDATE SET {updates}",
            tuple(fields.values()),
        )
        if not current or current["status"] != record["status"]:
            self.db.execute(
                "INSERT INTO transitions(operation_id, from_status, to_status, actor, at) VALUES (?,?,?,?,?)",
                (record["operation_id"], None if not current else current["status"], record["status"], record.get("actor"), now),
            )

    def save_intent(self, intent):
        self.db.execute(
            """INSERT INTO intents(intent_id, operation_id, actor, organization_id, scope, wallet, role, payload, status, expires_at, signature_requested, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(intent_id) DO UPDATE SET payload=excluded.payload, status=excluded.status,
               signature_requested=excluded.signature_requested, expires_at=excluded.expires_at""",
            (
                intent["intentId"], intent["operationId"], intent["actor"], intent["organizationId"], intent["scope"],
                intent["account"], intent["role"], json.dumps(intent), intent.get("status", "AWAITING_SIGNATURE"),
                intent["expiresAt"], int(intent.get("signatureRequested") or 0), _now(),
            ),
        )

    def active_intent(self, operation_id):
        row = self.db.execute(
            "SELECT intent_id FROM intents WHERE operation_id=? AND status='AWAITING_SIGNATURE'",
            (operation_id,),
        ).fetchone()
        return self.intent(row["intent_id"]) if row else None

    def save_challenge(self, challenge):
        self.db.execute(
            "INSERT INTO challenges(nonce, actor, organization_id, account, message, expires_at, used) VALUES (?,?,?,?,?,?,0)",
            (challenge["nonce"], challenge["actor"], challenge["organizationId"], challenge["account"],
             challenge["message"], challenge["expiresAt"]),
        )

    def challenge(self, nonce):
        row = self.db.execute("SELECT * FROM challenges WHERE nonce=?", (nonce,)).fetchone()
        return dict(row) if row else None

    def consume_challenge(self, nonce):
        self.db.execute("UPDATE challenges SET used=1 WHERE nonce=?", (nonce,))

    def save_binding(self, binding):
        self.db.execute(
            """INSERT INTO bindings(actor, organization_id, account, role, expires_at, nonce)
               VALUES (?,?,?,?,?,?)
               ON CONFLICT(actor) DO UPDATE SET organization_id=excluded.organization_id, account=excluded.account,
               role=excluded.role, expires_at=excluded.expires_at, nonce=excluded.nonce""",
            (binding["actor"], binding["organizationId"], binding["account"], binding.get("role"),
             binding["expiresAt"], binding["nonce"]),
        )

    def binding(self, actor):
        row = self.db.execute("SELECT * FROM bindings WHERE actor=?", (actor,)).fetchone()
        return dict(row) if row else None


JOURNAL = OpsJournal()
