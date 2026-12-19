"""Persistent E2E journal. Isolated from deployment, smoke and gateway stores."""

from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from threading import RLock
from urllib.parse import urlparse
import json
import os
import sqlite3
import stat
import tempfile


ACTIVE = ("AWAITING_SIGNATURE", "SUBMITTED", "PENDING", "UNCERTAIN")
SCHEMA_VERSION = "r4.2"
PLAN_HASH = "3b887b74990630017a7e784952202b5c0b77681b70df1d161b9736f657aa1527"
FUJI_DEPLOYMENT_ID = "df7306cd-020d-4e30-8161-09f74ec16ddb"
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
CREATE TABLE IF NOT EXISTS fees (
  tx_hash TEXT PRIMARY KEY,
  operation_id TEXT NOT NULL,
  intent_id TEXT,
  attempt INTEGER NOT NULL,
  fee_wei TEXT NOT NULL,
  status TEXT NOT NULL,
  recorded_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS meta (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS registrar_reservations (
  operation_id TEXT PRIMARY KEY,
  intent_id TEXT NOT NULL,
  request_id TEXT NOT NULL,
  idempotency_key TEXT NOT NULL,
  deployment_id TEXT NOT NULL,
  plan_hash TEXT NOT NULL,
  registrar TEXT NOT NULL,
  nonce INTEGER NOT NULL,
  destination TEXT NOT NULL,
  calldata TEXT NOT NULL,
  reserved_wei TEXT NOT NULL,
  status TEXT NOT NULL,
  created_at TEXT NOT NULL,
  expires_at TEXT,
  gas_limit INTEGER,
  gas_price TEXT,
  max_fee_wei TEXT,
  estimate TEXT,
  environment TEXT,
  nonce_latest INTEGER,
  nonce_pending INTEGER,
  signature_requested INTEGER NOT NULL DEFAULT 0,
  authorization_id TEXT,
  authorization_consumed INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS registrar_authorizations (
  authorization_id TEXT PRIMARY KEY,
  operation_id TEXT NOT NULL,
  intent_id TEXT NOT NULL,
  consumed INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  consumed_at TEXT
);
"""


class JournalError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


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


def current_identity():
    fixture = os.environ.get("FOJASIA_OPS_FIXTURE")
    if fixture:
        payload = json.loads(Path(fixture).read_text())
        rpc = payload["profiles"]["profiles"]["fuji-fojasia-institutional"]["rpcUrl"]
        host = urlparse(rpc).hostname
        if host not in {"127.0.0.1", "::1"}:
            raise JournalError("journal_environment_mismatch")
        deployment = payload["deployment"]
        identity = sha256(json.dumps(deployment, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        return {
            "schema_version": SCHEMA_VERSION,
            "deployment_id": deployment.get("deploymentId") or "anvil-fia-080-r4-ops",
            "plan_hash": PLAN_HASH,
            "chain_id": "43113",
            "environment": "anvil",
            "deployment_identity": identity,
        }
    descriptor = Path(__file__).resolve().parents[2] / "blockchain/deployments/fuji-c-chain/fojasia-institutional/deployment.json"
    identity = sha256(descriptor.read_bytes()).hexdigest()
    return {
        "schema_version": SCHEMA_VERSION,
        "deployment_id": FUJI_DEPLOYMENT_ID,
        "plan_hash": PLAN_HASH,
        "chain_id": "43113",
        "environment": "fuji",
        "deployment_identity": identity,
    }


def _assert_safe_path(path):
    if path.is_symlink() or path.parent.is_symlink():
        raise JournalError("journal_path_unsafe")
    resolved = path.resolve()
    if ".." in path.parts:
        raise JournalError("journal_path_unsafe")
    parent = resolved.parent
    parent.mkdir(parents=True, exist_ok=True)
    mode = parent.stat().st_mode
    if mode & stat.S_IWOTH and not mode & stat.S_ISVTX:
        raise JournalError("journal_permissions")
    if resolved.exists():
        if resolved.is_symlink() or not resolved.is_file():
            raise JournalError("journal_path_unsafe")
        file_mode = resolved.stat().st_mode
        if file_mode & stat.S_IWOTH:
            raise JournalError("journal_permissions")


class OpsJournal:
    def __init__(self, path=None):
        self.path = Path(path) if path else journal_path()
        _assert_safe_path(self.path)
        self.lock = RLock()
        self._connect()
        self._bind_identity()
        self._harden()

    def _connect(self):
        self.db = sqlite3.connect(self.path, timeout=10, isolation_level=None, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(SCHEMA)
        self._ensure_reservation_columns()
        if self.db.execute("SELECT value FROM meta WHERE key='spent_wei'").fetchone() is None:
            self.db.execute("INSERT INTO meta(key, value) VALUES ('spent_wei', '0')")
            self.db.execute("INSERT INTO meta(key, value) VALUES ('reserved_wei', '0')")

    def _harden(self):
        parent = self.path.parent.resolve()
        system_tmp = Path(tempfile.gettempdir()).resolve()
        if parent not in {Path("/tmp").resolve(), system_tmp}:
            os.chmod(parent, 0o700)
        if self.path.exists():
            os.chmod(self.path, 0o600)

    def _bind_identity(self):
        expected = current_identity()
        stored = {row["key"]: row["value"] for row in self.db.execute("SELECT key, value FROM meta")}
        identity_keys = tuple(expected)
        populated = self.db.execute("SELECT COUNT(*) AS n FROM operations").fetchone()["n"]
        populated += self.db.execute("SELECT COUNT(*) AS n FROM intents").fetchone()["n"]
        if any(key in stored for key in identity_keys):
            for key, value in expected.items():
                if stored.get(key) != value:
                    raise JournalError("journal_identity_mismatch")
            return
        if populated:
            raise JournalError("journal_identity_mismatch")
        for key, value in expected.items():
            self.db.execute("INSERT INTO meta(key, value) VALUES (?, ?)", (key, value))

    def identity(self):
        with self.lock:
            return {row["key"]: row["value"] for row in self.db.execute("SELECT key, value FROM meta")}

    def close(self):
        self.db.close()

    def reopen(self):
        self.close()
        self._connect()
        self._bind_identity()

    def reset(self):
        with self.transaction():
            for table in (
                "operations", "intents", "challenges", "bindings", "transitions", "fees",
                "registrar_reservations", "registrar_authorizations",
            ):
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
        with self.lock:
            return int(self.db.execute("SELECT value FROM meta WHERE key='spent_wei'").fetchone()["value"])

    def reserved_wei(self):
        with self.lock:
            return int(self.db.execute("SELECT value FROM meta WHERE key='reserved_wei'").fetchone()["value"])

    def set_budget(self, spent, reserved):
        with self.lock:
            self.db.execute("UPDATE meta SET value=? WHERE key='spent_wei'", (str(spent),))
            self.db.execute("UPDATE meta SET value=? WHERE key='reserved_wei'", (str(reserved),))

    def fee(self, tx_hash):
        with self.lock:
            row = self.db.execute("SELECT * FROM fees WHERE tx_hash=?", (tx_hash,)).fetchone()
            return dict(row) if row else None

    def record_fee(self, tx_hash, operation_id, intent_id, fee_wei, status):
        with self.lock:
            existing = self.db.execute("SELECT * FROM fees WHERE tx_hash=?", (tx_hash,)).fetchone()
            if existing:
                return False
            attempt = self.db.execute(
                "SELECT COUNT(*) AS n FROM fees WHERE operation_id=?", (operation_id,),
            ).fetchone()["n"] + 1
            self.db.execute(
                "INSERT INTO fees(tx_hash, operation_id, intent_id, attempt, fee_wei, status, recorded_at) VALUES (?,?,?,?,?,?,?)",
                (tx_hash, operation_id, intent_id, attempt, str(fee_wei), status, _now()),
            )
            return True

    def operation(self, operation_id):
        with self.lock:
            row = self.db.execute("SELECT * FROM operations WHERE operation_id=?", (operation_id,)).fetchone()
            return dict(row) if row else None

    def operation_by_hash(self, tx_hash):
        with self.lock:
            row = self.db.execute(
                "SELECT * FROM operations WHERE lower(tx_hash)=?",
                (str(tx_hash).lower(),),
            ).fetchone()
            return dict(row) if row else None

    def reservation(self, operation_id):
        with self.lock:
            row = self.db.execute(
                "SELECT * FROM registrar_reservations WHERE operation_id=?",
                (operation_id,),
            ).fetchone()
            return dict(row) if row else None

    def _ensure_reservation_columns(self):
        existing = {row["name"] for row in self.db.execute("PRAGMA table_info(registrar_reservations)")}
        extras = {
            "expires_at": "TEXT",
            "gas_limit": "INTEGER",
            "gas_price": "TEXT",
            "max_fee_wei": "TEXT",
            "estimate": "TEXT",
            "environment": "TEXT",
            "nonce_latest": "INTEGER",
            "nonce_pending": "INTEGER",
            "signature_requested": "INTEGER NOT NULL DEFAULT 0",
            "authorization_id": "TEXT",
            "authorization_consumed": "INTEGER NOT NULL DEFAULT 0",
        }
        for name, definition in extras.items():
            if name not in existing:
                self.db.execute(f"ALTER TABLE registrar_reservations ADD COLUMN {name} {definition}")

    def save_reservation(self, record):
        with self.lock:
            self.db.execute(
                """INSERT INTO registrar_reservations(
                     operation_id, intent_id, request_id, idempotency_key, deployment_id, plan_hash,
                     registrar, nonce, destination, calldata, reserved_wei, status, created_at,
                     expires_at, gas_limit, gas_price, max_fee_wei, estimate, environment,
                     nonce_latest, nonce_pending, signature_requested, authorization_id,
                     authorization_consumed
                   ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(operation_id) DO UPDATE SET
                     intent_id=excluded.intent_id, request_id=excluded.request_id,
                     idempotency_key=excluded.idempotency_key, deployment_id=excluded.deployment_id,
                     plan_hash=excluded.plan_hash, registrar=excluded.registrar, nonce=excluded.nonce,
                     destination=excluded.destination, calldata=excluded.calldata,
                     reserved_wei=excluded.reserved_wei, status=excluded.status,
                     expires_at=excluded.expires_at, gas_limit=excluded.gas_limit,
                     gas_price=excluded.gas_price, max_fee_wei=excluded.max_fee_wei,
                     estimate=excluded.estimate, environment=excluded.environment,
                     nonce_latest=excluded.nonce_latest, nonce_pending=excluded.nonce_pending,
                     signature_requested=excluded.signature_requested,
                     authorization_id=excluded.authorization_id,
                     authorization_consumed=excluded.authorization_consumed""",
                (
                    record["operation_id"], record["intent_id"], record["request_id"],
                    record["idempotency_key"], record["deployment_id"], record["plan_hash"],
                    record["registrar"], record["nonce"], record["destination"], record["calldata"],
                    record["reserved_wei"], record["status"], record.get("created_at") or _now(),
                    record.get("expires_at"), record.get("gas_limit"), record.get("gas_price"),
                    record.get("max_fee_wei"), record.get("estimate"), record.get("environment"),
                    record.get("nonce_latest"), record.get("nonce_pending"),
                    int(record.get("signature_requested") or 0), record.get("authorization_id"),
                    int(record.get("authorization_consumed") or 0),
                ),
            )

    def save_authorization(self, authorization_id, operation_id, intent_id):
        with self.lock:
            self.db.execute(
                """INSERT INTO registrar_authorizations(
                     authorization_id, operation_id, intent_id, consumed, created_at
                   ) VALUES (?,?,?,?,?)""",
                (authorization_id, operation_id, intent_id, 0, _now()),
            )

    def authorization(self, authorization_id):
        with self.lock:
            row = self.db.execute(
                "SELECT * FROM registrar_authorizations WHERE authorization_id=?",
                (authorization_id,),
            ).fetchone()
            return dict(row) if row else None

    def consume_authorization(self, authorization_id):
        with self.lock:
            row = self.db.execute(
                "SELECT * FROM registrar_authorizations WHERE authorization_id=?",
                (authorization_id,),
            ).fetchone()
            if not row or int(row["consumed"]):
                return False
            self.db.execute(
                "UPDATE registrar_authorizations SET consumed=1, consumed_at=? WHERE authorization_id=? AND consumed=0",
                (_now(), authorization_id),
            )
            return True

    def operations(self):
        with self.lock:
            return {row["operation_id"]: dict(row) for row in self.db.execute("SELECT * FROM operations")}

    def intent(self, intent_id):
        with self.lock:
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
        with self.lock:
            return self._save_operation(record)

    def _save_operation(self, record):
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
        with self.lock:
            self._save_intent(intent)

    def _save_intent(self, intent):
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
        with self.lock:
            row = self.db.execute(
                "SELECT intent_id FROM intents WHERE operation_id=? AND status='AWAITING_SIGNATURE'",
                (operation_id,),
            ).fetchone()
            return self.intent(row["intent_id"]) if row else None

    def save_challenge(self, challenge):
        with self.lock:
            self.db.execute(
            "INSERT INTO challenges(nonce, actor, organization_id, account, message, expires_at, used) VALUES (?,?,?,?,?,?,0)",
                (challenge["nonce"], challenge["actor"], challenge["organizationId"], challenge["account"],
                 challenge["message"], challenge["expiresAt"]),
            )

    def challenge(self, nonce):
        with self.lock:
            row = self.db.execute("SELECT * FROM challenges WHERE nonce=?", (nonce,)).fetchone()
            return dict(row) if row else None

    def consume_challenge(self, nonce):
        with self.lock:
            self.db.execute("UPDATE challenges SET used=1 WHERE nonce=?", (nonce,))

    def save_binding(self, binding):
        with self.lock:
            self.db.execute(
            """INSERT INTO bindings(actor, organization_id, account, role, expires_at, nonce)
               VALUES (?,?,?,?,?,?)
               ON CONFLICT(actor) DO UPDATE SET organization_id=excluded.organization_id, account=excluded.account,
               role=excluded.role, expires_at=excluded.expires_at, nonce=excluded.nonce""",
                (binding["actor"], binding["organizationId"], binding["account"], binding.get("role"),
                 binding["expiresAt"], binding["nonce"]),
            )

    def binding(self, actor):
        with self.lock:
            row = self.db.execute("SELECT * FROM bindings WHERE actor=?", (actor,)).fetchone()
            return dict(row) if row else None


def open_checked_journal(path=None):
    try:
        return OpsJournal(path)
    except JournalError:
        raise


JOURNAL = None


def ensure_journal():
    global JOURNAL
    if JOURNAL is None:
        JOURNAL = open_checked_journal()
    return JOURNAL
