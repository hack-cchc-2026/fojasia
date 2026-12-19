"""Institutional E2E operations. Server owns plan, calldata and Fuji write gates."""

from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4
import json
import os
import re
import subprocess

from .ops_journal import ACTIVE, JOURNAL, JournalError, OpsJournal


class OpsError(Exception):
    def __init__(self, status, code):
        super().__init__(code)
        self.status = status
        self.code = code


GATEWAY = Path(__file__).resolve().parents[2] / "blockchain"
PLAN_PATH = Path(__file__).with_name("e2e_execution_manifest.json")
PLAN_HASH = "3b887b74990630017a7e784952202b5c0b77681b70df1d161b9736f657aa1527"
DEPLOYMENT_ID = "df7306cd-020d-4e30-8161-09f74ec16ddb"
SCOPE = "FJ-0001-E2E"
INTENT_TTL = timedelta(minutes=5)
CHALLENGE_TTL = timedelta(minutes=5)
BINDING_TTL = timedelta(minutes=15)
MAX_TX_WEI = 10**16
MAX_AGGREGATE_WEI = 11 * 10**16
WRITE_ROLES = {"requester", "source", "receiver", "reviewer"}
EXECUTE_PERMISSIONS = {"approval:request", "approval:decide", "document:upload"}
ROLE_PERMISSIONS = {
    "gestor": {"case:create", "case:read", "document:upload", "approval:request"},
    "aprobador": {"case:read", "approval:decide"},
    "profesional": {"case:read"},
    "administrador": set(),
}
STATES = (
    "LOCKED", "READY", "AWAITING_SIGNATURE", "SIGNATURE_REJECTED",
    "SUBMITTED", "PENDING", "CONFIRMED", "REVERTED", "UNCERTAIN", "NOT_VERIFIABLE",
)
DOMAIN = "fojasia.institutional.ops"
TX_HASH = re.compile(r"^0x[0-9a-fA-F]{64}$")
REGISTRAR_ORG = "10000000-0000-4000-8000-000000000002"


def feature_enabled():
    return os.environ.get("FOJASIA_PARTICIPANT_OPS") == "1"


def canonical_plan_hash():
    plan = json.loads(PLAN_PATH.read_text())
    encoded = json.dumps(plan, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return sha256(encoded.encode()).hexdigest()


def load_plan():
    if canonical_plan_hash() != PLAN_HASH:
        raise OpsError(503, "plan_hash_mismatch")
    return json.loads(PLAN_PATH.read_text())


def _loopback_fixture():
    path = os.environ.get("FOJASIA_OPS_FIXTURE")
    if not path:
        return False
    fixture = json.loads(Path(path).read_text())
    host = urlparse(fixture["profiles"]["profiles"]["fuji-fojasia-institutional"]["rpcUrl"]).hostname
    return host in {"127.0.0.1", "::1"}


def fuji_writes_enabled():
    return False


def anvil_writes_enabled():
    return os.environ.get("FOJASIA_ANVIL_WRITES") == "1" and _loopback_fixture()


def submit_allowed():
    return (not fuji_writes_enabled()) and anvil_writes_enabled()


def _run(command, payload=None):
    env = os.environ.copy()
    execution = subprocess.run(
        ["node", "src/participant-ops.mjs", command],
        cwd=GATEWAY, input=json.dumps(payload or {}).encode(),
        capture_output=True, timeout=25, check=False, env=env,
    )
    stdout = execution.stdout.decode() if isinstance(execution.stdout, bytes) else execution.stdout
    try:
        result = json.loads(stdout)
    except json.JSONDecodeError as error:
        raise OpsError(503, "ops_unavailable") from error
    if execution.returncode != 0 or result.get("error"):
        raise OpsError(409, result.get("error", "ops_unavailable").lower())
    return result


def journal():
    global JOURNAL
    if JOURNAL is None:
        try:
            JOURNAL = OpsJournal()
        except JournalError as error:
            raise OpsError(503, error.code) from error
    return JOURNAL


def open_journal(path=None):
    global JOURNAL
    if JOURNAL is not None:
        JOURNAL.close()
    try:
        JOURNAL = OpsJournal(path)
    except JournalError as error:
        raise OpsError(503, error.code) from error
    return JOURNAL


def reset_journal(path=None):
    open_journal(path)
    JOURNAL.reset()
    return JOURNAL


class OperationStore:
    """Compatibility facade over the persistent journal."""

    def reset(self):
        journal().reset()

    @property
    def operations(self):
        return _OperationMap()

    @property
    def intents(self):
        return _IntentMap()

    @property
    def fees(self):
        return journal().spent_wei()


class _OperationMap(dict):
    def _load(self):
        records = {}
        for key, row in journal().operations().items():
            receipt = json.loads(row["receipt"]) if row.get("receipt") else None
            records[key] = {
                "status": row["status"], "intentId": row.get("intent_id"), "txHash": row.get("tx_hash"),
                "from": row.get("wallet"), "nonce": row.get("nonce"), "to": row.get("destination"),
                "data": row.get("calldata"), "receipt": receipt,
            }
        return records

    def __getitem__(self, key):
        return self._load()[key]

    def get(self, key, default=None):
        return self._load().get(key, default)

    def __setitem__(self, operation_id, record):
        journal().save_operation({
            "operation_id": operation_id, "status": record.get("status", "READY"),
            "intent_id": record.get("intentId"), "tx_hash": record.get("txHash"),
            "wallet": record.get("from"), "nonce": record.get("nonce"),
            "destination": record.get("to"), "calldata": record.get("data"),
            "receipt": record.get("receipt"), "chain_id": 43113, "value": "0",
            "actor": record.get("actor"),
        })


class _IntentMap(dict):
    def __setitem__(self, intent_id, intent):
        payload = dict(intent)
        payload.setdefault("intentId", intent_id)
        payload.setdefault("actor", "test-actor")
        payload.setdefault("organizationId", "10000000-0000-4000-8000-000000000002")
        payload.setdefault("scope", SCOPE)
        payload.setdefault("account", payload.get("account") or "0x" + "11" * 20)
        payload.setdefault("role", "requester")
        payload.setdefault("expiresAt", (datetime.now(timezone.utc) + INTENT_TTL).isoformat())
        payload.setdefault("status", "AWAITING_SIGNATURE")
        payload.setdefault("chainId", 43113)
        payload.setdefault("planHash", PLAN_HASH)
        payload.setdefault("deploymentId", DEPLOYMENT_ID)
        journal().save_intent(payload)
        journal().save_operation({
            "operation_id": payload["operationId"], "status": "AWAITING_SIGNATURE",
            "intent_id": intent_id, "actor": payload["actor"], "wallet": payload["account"],
            "destination": payload.get("to"), "calldata": payload.get("data"),
            "nonce": payload.get("nonce"), "chain_id": 43113, "value": "0",
        })

    def get(self, intent_id, default=None):
        return journal().intent(intent_id) or default


STORE = OperationStore()


def _now():
    return datetime.now(timezone.utc)


def _parse_time(value):
    return datetime.fromisoformat(value)


def valid_tx_hash(tx_hash):
    return isinstance(tx_hash, str) and bool(TX_HASH.fullmatch(tx_hash))


def _explicit_zero(value):
    if value in {0, "0", "0x0", "0x00"}:
        return True
    try:
        text = str(value)
        return int(text, 16 if text.startswith(("0x", "0X")) else 10) == 0
    except (TypeError, ValueError):
        return False


def _required_observed(observed, key):
    if not isinstance(observed, dict) or key not in observed or observed[key] in {None, ""}:
        raise OpsError(409, "tx_incomplete")
    return observed[key]


def assert_observed_transaction(tx_hash, observed, expected):
    if not valid_tx_hash(tx_hash):
        raise OpsError(422, "invalid_tx_hash")
    returned = _required_observed(observed, "hash")
    if not valid_tx_hash(returned) or returned.lower() != tx_hash.lower():
        raise OpsError(409, "tx_hash_mismatch")
    chain_id = _required_observed(observed, "chainId")
    if int(chain_id) != 43113:
        raise OpsError(409, "wrong_chain")
    network = observed.get("network") or observed.get("rpcProfileId")
    if network not in {None, "", "fuji-c-chain", "fuji-fojasia-institutional", "anvil"}:
        raise OpsError(409, "wrong_network")
    sender = _required_observed(observed, "from")
    nonce = _required_observed(observed, "nonce")
    destination = _required_observed(observed, "to")
    calldata = observed["data"] if "data" in observed else observed.get("input")
    if calldata in {None, ""}:
        raise OpsError(409, "tx_incomplete")
    value = _required_observed(observed, "value")
    if str(sender).lower() != str(expected["from"]).lower():
        raise OpsError(409, "tx_mismatch")
    if int(nonce) != int(expected["nonce"]):
        raise OpsError(409, "tx_mismatch")
    if str(destination).lower() != str(expected["to"]).lower():
        raise OpsError(409, "tx_mismatch")
    if str(calldata).lower() != str(expected["data"]).lower():
        raise OpsError(409, "tx_mismatch")
    if not _explicit_zero(value):
        raise OpsError(409, "tx_mismatch")
    return observed


def _intent_snapshot(intent, record):
    return {
        "intentId": intent["intentId"],
        "account": intent["account"],
        "nonce": intent["nonce"],
        "to": intent["to"],
        "data": intent["data"],
        "planHash": intent.get("planHash"),
        "deploymentId": intent.get("deploymentId"),
        "reserved": record.get("reserved_wei"),
        "txHash": record.get("tx_hash"),
    }


def _revalidate_intent_snapshot(intent_id, snapshot):
    current = journal().intent(intent_id)
    if not current:
        raise OpsError(409, "intent_stale")
    if (
        current["intentId"] != snapshot["intentId"]
        or current["account"].lower() != snapshot["account"].lower()
        or int(current["nonce"]) != int(snapshot["nonce"])
        or current["to"].lower() != snapshot["to"].lower()
        or current["data"].lower() != snapshot["data"].lower()
        or current.get("planHash") != snapshot["planHash"]
        or current.get("deploymentId") != snapshot["deploymentId"]
    ):
        raise OpsError(409, "intent_stale")
    return current


def _require_ingest_token(token):
    expected = os.environ.get("FOJASIA_REGISTRAR_INGEST")
    if not expected or token != expected:
        raise OpsError(403, "registrar_ingest_denied")


def _hash_owner(tx_hash, operation_id):
    owner = journal().operation_by_hash(tx_hash)
    if owner and owner["operation_id"] != operation_id:
        raise OpsError(409, "duplicate_tx_hash")
    return owner


def actor_context(actor):
    actor_id = str(getattr(actor, "actor_id", actor))
    organization = str(getattr(actor, "organization_id", "10000000-0000-4000-8000-000000000002"))
    roles = {str(role) for role in getattr(actor, "roles", [])}
    permissions = set(getattr(actor, "permissions", []) or [])
    if not permissions:
        for role in roles:
            permissions.update(ROLE_PERMISSIONS.get(role, set()))
    return {
        "actor": actor_id,
        "organizationId": organization,
        "roles": roles,
        "permissions": permissions,
        "canRead": "case:read" in permissions,
        "canExecute": bool(permissions & EXECUTE_PERMISSIONS),
    }


def require_read(actor):
    context = actor_context(actor)
    if not context["canRead"]:
        raise OpsError(403, "institutional_read_denied")
    return context


def require_execute(actor):
    context = require_read(actor)
    if not context["canExecute"]:
        raise OpsError(403, "institutional_execute_denied")
    return context


def require_reconcile(actor, record):
    """Institutional reconcile policy.

    Readers cannot reconcile. Executors may reconcile only inside their
    organization. The owning actor may reconcile any of their operations.
    Another executor in the same organization may reconcile only after the
    operation left the unsigned intent stage, so recovery stays institutional
    without letting a second actor mutate someone else's unsigned intent.
    """
    context = require_execute(actor)
    if not record:
        raise OpsError(409, "nothing_to_reconcile")
    if record.get("organization_id") and record["organization_id"] != context["organizationId"]:
        raise OpsError(403, "intent_scope_mismatch")
    if record.get("actor") and record["actor"] != context["actor"]:
        if record["status"] not in {"SUBMITTED", "PENDING", "UNCERTAIN", "NOT_VERIFIABLE", "CONFIRMED", "REVERTED"}:
            raise OpsError(403, "intent_owner_mismatch")
    return context


def _assert_transition(record, intent, context, expected_statuses):
    if not record:
        raise OpsError(409, "operation_locked")
    if record.get("intent_id") != intent["intentId"]:
        raise OpsError(409, "intent_stale")
    if record["status"] not in expected_statuses:
        raise OpsError(409, "confirmed_immutable" if record["status"] == "CONFIRMED" else "operation_locked")
    if record.get("actor") and record["actor"] != context["actor"]:
        raise OpsError(403, "intent_owner_mismatch")
    if record.get("organization_id") and record["organization_id"] != context["organizationId"]:
        raise OpsError(403, "intent_scope_mismatch")
    if record.get("wallet") and record["wallet"].lower() != intent["account"].lower():
        raise OpsError(409, "account_changed")
    if intent.get("planHash") != PLAN_HASH or intent.get("deploymentId") != DEPLOYMENT_ID:
        raise OpsError(409, "plan_hash_mismatch")
    if intent.get("status") not in {"AWAITING_SIGNATURE", "UNCERTAIN", "SUBMITTED", "PENDING"}:
        raise OpsError(409, "intent_stale")


def _confirmed(operation_id):
    record = journal().operation(operation_id)
    return bool(record and record["status"] == "CONFIRMED")


def _blocking():
    return any(item["status"] in {"UNCERTAIN", "PENDING", "SUBMITTED", "NOT_VERIFIABLE"} for item in journal().operations().values())


def _release_reservation(record):
    reserved = int(record.get("reserved_wei") or 0)
    if reserved:
        journal().set_budget(journal().spent_wei(), max(0, journal().reserved_wei() - reserved))
        record["reserved_wei"] = "0"


def expire_stale():
    now = _now()
    with journal().transaction():
        for operation_id, record in journal().operations().items():
            if record["status"] == "UNCERTAIN":
                continue
            if record["status"] != "AWAITING_SIGNATURE" or not record.get("expires_at"):
                continue
            if _parse_time(record["expires_at"]) > now:
                continue
            intent = journal().intent(record["intent_id"]) if record.get("intent_id") else None
            requested = bool(record.get("signature_requested") or (intent and intent.get("signatureRequested")))
            if requested:
                record["status"] = "UNCERTAIN"
                journal().save_operation(record)
                if intent:
                    intent["status"] = "UNCERTAIN"
                    journal().save_intent(intent)
            else:
                _release_reservation(record)
                record["status"] = "READY"
                record["intent_id"] = None
                journal().save_operation(record)
                reservation = journal().reservation(operation_id)
                if reservation and not int(reservation.get("signature_requested") or 0):
                    reservation["status"] = "EXPIRED"
                    reservation["reserved_wei"] = "0"
                    journal().save_reservation(reservation)
                if intent:
                    intent["status"] = "EXPIRED"
                    journal().save_intent(intent)


def operation_status(spec):
    expire_stale()
    current = journal().operation(spec["id"]) or {}
    if current.get("status") in {"SUBMITTED", "PENDING", "CONFIRMED", "REVERTED", "UNCERTAIN", "NOT_VERIFIABLE", "AWAITING_SIGNATURE"}:
        return current["status"]
    if _blocking() and current.get("status") not in {"CONFIRMED"}:
        return "LOCKED"
    if any(not _confirmed(dep) for dep in spec["dependsOn"]):
        return "LOCKED"
    if spec["custody"] == "institutional" or spec["role"] in {"verifier", "owner"}:
        return "LOCKED"
    return current.get("status") or "READY"


def catalog():
    plan = load_plan()
    payload = _run("catalog")
    observation = None
    try:
        observation = _run("observe")
    except OpsError:
        observation = {"status": "not_verifiable"}
    operations = []
    for spec in payload["operations"]:
        record = journal().operation(spec["id"]) or {}
        receipt = json.loads(record["receipt"]) if record.get("receipt") else None
        operations.append({
            **spec,
            "status": operation_status(spec),
            "txHash": record.get("tx_hash"),
            "intentId": record.get("intent_id"),
            "receipt": receipt,
            "submitAllowed": submit_allowed() and spec["custody"] == "participant" and spec["role"] in WRITE_ROLES,
        })
    return {
        "enabled": True,
        "planHash": PLAN_HASH,
        "deploymentId": plan["deploymentId"],
        "chainId": 43113,
        "network": payload["network"],
        "fujiWritesEnabled": False,
        "submitAllowed": submit_allowed(),
        "limits": payload["limits"],
        "ownerExcluded": True,
        "verifierReadOnly": True,
        "registrarCustody": "institutional",
        "spentFeeWei": str(journal().spent_wei()),
        "reservedFeeWei": str(journal().reserved_wei()),
        "operations": operations,
        "observation": observation,
        "note": "La wallet no sustituye la autenticación del servidor. El envío Fuji permanece bloqueado.",
    }


def identify(account):
    if not isinstance(account, str) or len(account) != 42 or not account.startswith("0x"):
        raise OpsError(422, "invalid_wallet")
    return _run("identify", {"account": account})


def _challenge_message(context, account, nonce, expires_at):
    return "\n".join([
        "FojasIA institutional wallet binding",
        f"domain: {DOMAIN}",
        f"actor: {context['actor']}",
        f"organization: {context['organizationId']}",
        f"scope: {SCOPE}",
        f"account: {account}",
        "chainId: 43113",
        f"nonce: {nonce}",
        f"expiresAt: {expires_at}",
    ])


def issue_challenge(actor, account, chain_id):
    context = require_read(actor)
    if chain_id != 43113:
        raise OpsError(409, "wrong_chain")
    identity = identify(account)
    nonce = str(uuid4())
    expires = (_now() + CHALLENGE_TTL).isoformat()
    message = _challenge_message(context, identity["account"], nonce, expires)
    with journal().transaction():
        journal().save_challenge({
            "nonce": nonce, "actor": context["actor"], "organizationId": context["organizationId"],
            "account": identity["account"], "message": message, "expiresAt": expires,
        })
    return {
        "nonce": nonce, "message": message, "expiresAt": expires, "domain": DOMAIN,
        "account": identity["account"], "role": identity.get("role"), "reason": identity.get("reason"),
    }


def bind_wallet(actor, account, chain_id, nonce, signature):
    context = require_read(actor)
    if chain_id != 43113:
        raise OpsError(409, "wrong_chain")
    if not isinstance(signature, str) or not signature.startswith("0x"):
        raise OpsError(422, "invalid_signature")
    with journal().transaction():
        challenge = journal().challenge(nonce)
        if not challenge:
            raise OpsError(409, "challenge_unknown")
        if challenge["used"]:
            raise OpsError(409, "challenge_replayed")
        if _parse_time(challenge["expires_at"]) <= _now():
            raise OpsError(409, "challenge_expired")
        if challenge["actor"] != context["actor"] or challenge["organization_id"] != context["organizationId"]:
            raise OpsError(403, "challenge_actor_mismatch")
        if challenge["account"].lower() != account.lower():
            raise OpsError(409, "account_changed")
        recovered = _run("verify-message", {"message": challenge["message"], "signature": signature})
        if recovered["account"].lower() != account.lower():
            raise OpsError(403, "wallet_control_unproven")
        identity = identify(account)
        journal().consume_challenge(nonce)
        expires = (_now() + BINDING_TTL).isoformat()
        journal().save_binding({
            "actor": context["actor"], "organizationId": context["organizationId"],
            "account": identity["account"], "role": identity.get("role"),
            "expiresAt": expires, "nonce": nonce,
        })
    return {
        "bound": True, "account": identity["account"], "role": identity.get("role"),
        "reason": identity.get("reason"), "expiresAt": expires, "writable": identity.get("writable"),
    }


def _require_binding(context, account):
    binding = journal().binding(context["actor"])
    if not binding or _parse_time(binding["expires_at"]) <= _now():
        raise OpsError(403, "wallet_unbound")
    if binding["organization_id"] != context["organizationId"]:
        raise OpsError(403, "organization_mismatch")
    if binding["account"].lower() != account.lower():
        raise OpsError(409, "account_changed")
    return binding


def _require_participant(spec, wallet):
    identity = identify(wallet["account"])
    if identity.get("reason") == "OWNER_EXCLUDED":
        raise OpsError(403, "owner_excluded")
    if identity.get("reason") == "VERIFIER_READ_ONLY":
        raise OpsError(403, "verifier_read_only")
    if identity.get("reason") == "REGISTRAR_CUSTODY" or spec["custody"] == "institutional":
        raise OpsError(403, "registrar_custody")
    if identity.get("role") != spec["role"] or not identity.get("enabled"):
        raise OpsError(403, "wallet_role_mismatch")
    return identity


def _spec(operation_id):
    snapshot = catalog()
    spec = next((item for item in snapshot["operations"] if item["id"] == operation_id), None)
    if not spec:
        raise OpsError(404, "unknown_operation")
    return spec


def _assert_quote(simulated):
    fee = simulated.get("fee") or {}
    if fee.get("estimate") in {None, ""}:
        raise OpsError(409, "estimate_unavailable")
    if int(fee["estimate"]) > int(fee["gasLimit"]):
        raise OpsError(409, "gas_limit")
    if not fee.get("withinBudget") or int(fee["maxFeeWei"]) > MAX_TX_WEI:
        raise OpsError(409, "fee_limit")
    if simulated.get("simulation") != "ok":
        raise OpsError(409, "simulation_reverted")
    if int(simulated.get("noncePending", simulated["nonce"])) != int(simulated.get("nonceLatest", simulated["nonce"])):
        raise OpsError(409, "nonce_pending_mismatch")


def simulate_operation(actor, operation_id, account, chain_id):
    context = require_read(actor)
    if chain_id != 43113:
        raise OpsError(409, "wrong_chain")
    spec = _spec(operation_id)
    if spec["custody"] != "participant":
        raise OpsError(403, "registrar_custody")
    identity = _require_participant(spec, {"account": account})
    simulated = _run("simulate", {"operationId": operation_id, "from": identity["account"]})
    _assert_quote(simulated)
    return {
        **simulated,
        "readOnly": True,
        "actor": context["actor"],
        "submitAllowed": False,
        "status": spec["status"],
    }


def create_intent(actor, operation_id, account, chain_id):
    context = require_execute(actor)
    if chain_id != 43113:
        raise OpsError(409, "wrong_chain")
    expire_stale()
    spec = _spec(operation_id)
    if spec["status"] != "READY":
        raise OpsError(409, "operation_locked")
    _require_binding(context, account)
    identity = _require_participant(spec, {"account": account})
    simulated = _run("simulate", {"operationId": operation_id, "from": identity["account"]})
    _assert_quote(simulated)
    reserved = int(simulated["fee"]["maxFeeWei"])
    intent_id = str(uuid4())
    expires = (_now() + INTENT_TTL).isoformat()
    intent = {
        "intentId": intent_id,
        "planHash": PLAN_HASH,
        "deploymentId": DEPLOYMENT_ID,
        "operationId": operation_id,
        "actor": context["actor"],
        "organizationId": context["organizationId"],
        "scope": SCOPE,
        "account": identity["account"],
        "role": identity["role"],
        "chainId": 43113,
        "to": simulated["to"],
        "data": simulated["data"],
        "value": "0",
        "nonce": simulated["nonce"],
        "nonceLatest": simulated.get("nonceLatest", simulated["nonce"]),
        "noncePending": simulated.get("noncePending", simulated["nonce"]),
        "gasLimit": simulated["fee"]["gasLimit"],
        "gasPrice": simulated["fee"]["gasPrice"],
        "maxFeeWei": simulated["fee"]["maxFeeWei"],
        "expiresAt": expires,
        "submitAllowed": submit_allowed(),
        "method": simulated["method"],
        "contract": simulated["contract"],
        "codeHash": simulated.get("codeHash"),
        "decoded": simulated["decoded"],
        "estimate": simulated["fee"]["estimate"],
        "status": "AWAITING_SIGNATURE",
        "signatureRequested": False,
        "walletTx": {
            "from": identity["account"],
            "to": simulated["to"],
            "data": simulated["data"],
            "value": "0x0",
            "chainId": "0xa869",
            "nonce": hex(int(simulated["nonce"])),
            "gas": hex(int(simulated["fee"]["gasLimit"])),
            "gasPrice": hex(int(simulated["fee"]["gasPrice"])),
        },
    }
    with journal().transaction():
        current = journal().operation(operation_id)
        if current and current["status"] in ACTIVE:
            raise OpsError(409, "operation_locked")
        if journal().active_intent(operation_id):
            raise OpsError(409, "intent_conflict")
        if journal().spent_wei() + journal().reserved_wei() + reserved > MAX_AGGREGATE_WEI:
            raise OpsError(409, "aggregate_fee_limit")
        journal().set_budget(journal().spent_wei(), journal().reserved_wei() + reserved)
        journal().save_intent(intent)
        journal().save_operation({
            "operation_id": operation_id, "status": "AWAITING_SIGNATURE", "intent_id": intent_id,
            "actor": context["actor"], "organization_id": context["organizationId"], "scope": SCOPE,
            "wallet": identity["account"], "role": identity["role"], "nonce": simulated["nonce"],
            "chain_id": 43113, "destination": simulated["to"], "calldata": simulated["data"], "value": "0",
            "gas_limit": simulated["fee"]["gasLimit"], "gas_price": simulated["fee"]["gasPrice"],
            "max_fee_wei": simulated["fee"]["maxFeeWei"], "estimate": simulated["fee"]["estimate"],
            "reserved_wei": str(reserved), "expires_at": expires, "signature_requested": 0,
        })
    return intent


def _owned_intent(actor, intent_id, account, chain_id, execute=True):
    context = require_execute(actor) if execute else require_read(actor)
    expire_stale()
    intent = journal().intent(intent_id)
    if not intent:
        raise OpsError(404, "intent_not_found")
    if intent["actor"] != context["actor"]:
        raise OpsError(403, "intent_owner_mismatch")
    if intent["organizationId"] != context["organizationId"] or intent["scope"] != SCOPE:
        raise OpsError(403, "intent_scope_mismatch")
    if chain_id != 43113 or intent["chainId"] != 43113:
        raise OpsError(409, "wrong_chain")
    if account.lower() != intent["account"].lower():
        raise OpsError(409, "account_changed")
    _require_binding(context, account)
    return context, intent


def revalidate(actor, intent_id, account, chain_id):
    context, intent = _owned_intent(actor, intent_id, account, chain_id)
    if _parse_time(intent["expiresAt"]) <= _now():
        raise OpsError(409, "intent_expired")
    if intent["planHash"] != PLAN_HASH or canonical_plan_hash() != PLAN_HASH:
        raise OpsError(409, "plan_hash_mismatch")
    if intent.get("status") != "AWAITING_SIGNATURE":
        raise OpsError(409, "intent_stale")
    spec = _spec(intent["operationId"])
    if spec["status"] not in {"AWAITING_SIGNATURE", "READY"}:
        raise OpsError(409, "operation_locked")
    identity = _require_participant(spec, {"account": account})
    if identity["role"] != intent["role"]:
        raise OpsError(409, "wallet_role_mismatch")
    checked = _run("revalidate", {
        "operationId": intent["operationId"], "from": intent["account"], "to": intent["to"],
        "data": intent["data"], "nonce": intent["nonce"], "gasLimit": intent["gasLimit"],
        "codeHash": intent.get("codeHash"),
    })
    _assert_quote(checked)
    if checked["to"].lower() != intent["to"].lower() or int(checked["nonce"]) != int(intent["nonce"]):
        raise OpsError(409, "intent_stale")
    if checked["data"].lower() != intent["data"].lower():
        raise OpsError(409, "intent_stale")
    new_reserved = int(checked["fee"]["maxFeeWei"])
    if new_reserved > MAX_TX_WEI:
        raise OpsError(409, "fee_limit")
    allowed = submit_allowed()
    intent["submitAllowed"] = allowed
    intent["gasPrice"] = checked["fee"]["gasPrice"]
    intent["maxFeeWei"] = checked["fee"]["maxFeeWei"]
    intent["estimate"] = checked["fee"]["estimate"]
    intent["signatureRequested"] = bool(allowed)
    intent["walletTx"] = {
        "from": intent["account"], "to": intent["to"], "data": intent["data"], "value": "0x0",
        "chainId": "0xa869", "nonce": hex(int(intent["nonce"])), "gas": hex(int(intent["gasLimit"])),
        "gasPrice": hex(int(checked["fee"]["gasPrice"])),
    }
    with journal().transaction():
        current_intent = journal().intent(intent_id)
        record = journal().operation(intent["operationId"])
        _assert_transition(record, current_intent, context, {"AWAITING_SIGNATURE"})
        if _parse_time(current_intent["expiresAt"]) <= _now():
            raise OpsError(409, "intent_expired")
        old_reserved = int(record.get("reserved_wei") or 0)
        delta = new_reserved - old_reserved
        spent = journal().spent_wei()
        reserved = journal().reserved_wei()
        if spent + reserved + max(delta, 0) > MAX_AGGREGATE_WEI or spent + reserved + delta > MAX_AGGREGATE_WEI:
            raise OpsError(409, "aggregate_fee_limit")
        journal().set_budget(spent, reserved + delta)
        intent["signatureRequested"] = bool(allowed)
        journal().save_intent(intent)
        record["signature_requested"] = 1 if allowed else 0
        record["gas_price"] = checked["fee"]["gasPrice"]
        record["max_fee_wei"] = checked["fee"]["maxFeeWei"]
        record["reserved_wei"] = str(new_reserved)
        journal().save_operation(record)
    return intent


def reject_signature(actor, intent_id, account, chain_id):
    context, intent = _owned_intent(actor, intent_id, account, chain_id)
    with journal().transaction():
        current_intent = journal().intent(intent_id)
        record = journal().operation(intent["operationId"])
        if record and record["status"] == "CONFIRMED":
            raise OpsError(409, "confirmed_immutable")
        if record and record.get("tx_hash"):
            raise OpsError(409, "already_submitted")
        _assert_transition(record, current_intent, context, {"AWAITING_SIGNATURE"})
        _release_reservation(record)
        record["status"] = "SIGNATURE_REJECTED"
        journal().save_operation(record)
        current_intent["status"] = "SIGNATURE_REJECTED"
        journal().save_intent(current_intent)
    return {"status": "SIGNATURE_REJECTED", "operationId": intent["operationId"]}


def mark_uncertain(actor, intent_id, account, chain_id, reason="submission_uncertain"):
    context, intent = _owned_intent(actor, intent_id, account, chain_id)
    with journal().transaction():
        current_intent = journal().intent(intent_id)
        record = journal().operation(intent["operationId"]) or {}
        if record.get("status") == "CONFIRMED":
            raise OpsError(409, "confirmed_immutable")
        _assert_transition(record, current_intent, context, {"AWAITING_SIGNATURE", "SUBMITTED", "PENDING", "UNCERTAIN"})
        record.update({
            "operation_id": intent["operationId"], "status": "UNCERTAIN", "intent_id": intent_id,
            "actor": intent["actor"], "organization_id": intent["organizationId"], "scope": SCOPE,
            "wallet": intent["account"], "nonce": intent["nonce"],
            "destination": intent["to"], "calldata": intent["data"], "chain_id": 43113, "value": "0",
            "signature_requested": 1, "reserved_wei": record.get("reserved_wei"),
        })
        journal().save_operation(record)
        current_intent["status"] = "UNCERTAIN"
        current_intent["signatureRequested"] = True
        journal().save_intent(current_intent)
    return {
        "status": "UNCERTAIN", "operationId": intent["operationId"], "reason": reason,
        "note": "La operación quedó incierta. Conciliar antes de cualquier otra acción. No repetir el envío.",
    }


def report_submission(actor, intent_id, body):
    account = body.get("account")
    chain_id = body.get("chainId")
    context, intent = _owned_intent(actor, intent_id, account, chain_id)
    spec = _spec(intent["operationId"])
    if spec["custody"] == "institutional":
        raise OpsError(403, "registrar_custody")
    if not submit_allowed():
        raise OpsError(403, "fuji_write_blocked")
    record = journal().operation(intent["operationId"]) or {}
    if record.get("status") == "CONFIRMED":
        if body.get("txHash") and record.get("tx_hash") and body["txHash"].lower() != record["tx_hash"].lower():
            raise OpsError(409, "confirmed_immutable")
        if record.get("intent_id") and record.get("intent_id") != intent_id:
            raise OpsError(409, "intent_stale")
        return {"operationId": intent["operationId"], "status": "CONFIRMED", "receipt": json.loads(record["receipt"]) if record.get("receipt") else None}
    if body.get("to") and body["to"].lower() != intent["to"].lower():
        raise OpsError(409, "destination_tampered")
    if body.get("data") and body["data"].lower() != intent["data"].lower():
        raise OpsError(409, "calldata_tampered")
    tx_hash = body.get("txHash")
    if not valid_tx_hash(tx_hash):
        return mark_uncertain(actor, intent_id, account, chain_id, "missing_tx_hash")
    with journal().transaction():
        current_intent = journal().intent(intent_id)
        record = journal().operation(intent["operationId"]) or {}
        if record.get("status") == "CONFIRMED":
            if record.get("tx_hash") and tx_hash.lower() != record["tx_hash"].lower():
                raise OpsError(409, "confirmed_immutable")
            stored = json.loads(record["receipt"]) if record.get("receipt") else None
            return {"operationId": intent["operationId"], "status": "CONFIRMED", "receipt": stored}
        _assert_transition(record, current_intent, context, {"AWAITING_SIGNATURE", "SUBMITTED", "PENDING", "UNCERTAIN"})
        if record.get("tx_hash") and record["tx_hash"].lower() != tx_hash.lower() and record["status"] in {"SUBMITTED", "PENDING", "UNCERTAIN"}:
            raise OpsError(409, "tx_hash_conflict")
        _hash_owner(tx_hash, intent["operationId"])
        snapshot = _intent_snapshot(current_intent, record)
        if record.get("status") not in {"SUBMITTED", "PENDING", "UNCERTAIN"}:
            record.update({
                "operation_id": intent["operationId"], "status": "UNCERTAIN", "intent_id": intent_id,
                "actor": intent["actor"], "organization_id": intent["organizationId"], "scope": SCOPE,
                "wallet": intent["account"], "role": intent["role"], "nonce": intent["nonce"],
                "chain_id": 43113, "destination": intent["to"], "calldata": intent["data"], "value": "0",
                "signature_requested": 1, "gas_limit": intent["gasLimit"],
                "gas_price": intent.get("gasPrice"), "max_fee_wei": intent.get("maxFeeWei"),
                "reserved_wei": record.get("reserved_wei"),
            })
            journal().save_operation(record)
            current_intent["status"] = "UNCERTAIN"
            current_intent["signatureRequested"] = True
            journal().save_intent(current_intent)
    try:
        observed = _run("tx", {"txHash": tx_hash})
    except OpsError:
        return {
            "status": "UNCERTAIN", "operationId": intent["operationId"], "reason": "tx_not_found",
            "note": "La operación sigue incierta. No retransmitir. Conservar la reserva hasta conciliar.",
        }
    assert_observed_transaction(tx_hash, observed, {
        "from": snapshot["account"], "nonce": snapshot["nonce"],
        "to": snapshot["to"], "data": snapshot["data"],
    })
    with journal().transaction():
        current_intent = _revalidate_intent_snapshot(intent_id, snapshot)
        record = journal().operation(intent["operationId"]) or {}
        if record.get("status") == "CONFIRMED":
            if record.get("tx_hash") and record["tx_hash"].lower() != tx_hash.lower():
                raise OpsError(409, "confirmed_immutable")
            stored = json.loads(record["receipt"]) if record.get("receipt") else None
            return {"operationId": intent["operationId"], "status": "CONFIRMED", "receipt": stored}
        _assert_transition(record, current_intent, context, {"UNCERTAIN", "SUBMITTED", "PENDING", "AWAITING_SIGNATURE"})
        if record.get("tx_hash") and record["tx_hash"].lower() != tx_hash.lower():
            raise OpsError(409, "tx_hash_conflict")
        _hash_owner(tx_hash, intent["operationId"])
        journal().save_operation({
            **record,
            "operation_id": intent["operationId"], "status": "SUBMITTED", "intent_id": intent_id,
            "actor": intent["actor"], "organization_id": intent["organizationId"], "scope": SCOPE,
            "wallet": intent["account"], "role": intent["role"], "nonce": intent["nonce"],
            "chain_id": 43113, "destination": intent["to"], "calldata": intent["data"], "value": "0",
            "tx_hash": tx_hash, "signature_requested": 1, "gas_limit": intent["gasLimit"],
            "gas_price": intent.get("gasPrice"), "max_fee_wei": intent.get("maxFeeWei"),
            "reserved_wei": record.get("reserved_wei") or snapshot["reserved"],
        })
        current_intent["status"] = "SUBMITTED"
        journal().save_intent(current_intent)
    return reconcile(actor, intent["operationId"])


def _account_mined_fee(record, result, status):
    tx_hash = (result.get("txHash") or record.get("tx_hash") or "")
    fee_raw = result.get("feeWei")
    mined = status in {"CONFIRMED", "REVERTED"} or (fee_raw not in {None, ""} and result.get("blockNumber") is not None)
    if not mined or not tx_hash:
        return
    fee = int(fee_raw or 0)
    inserted = journal().record_fee(tx_hash.lower(), record["operation_id"], record.get("intent_id"), fee, status)
    reserved = int(record.get("reserved_wei") or 0)
    if inserted:
        journal().set_budget(journal().spent_wei() + fee, max(0, journal().reserved_wei() - reserved))
        record["fee_recorded"] = 1
        record["reserved_wei"] = "0"
        record["fee_wei"] = str(fee)
    elif reserved:
        journal().set_budget(journal().spent_wei(), max(0, journal().reserved_wei() - reserved))
        record["reserved_wei"] = "0"
        record["fee_recorded"] = 1


def _apply_reconcile(operation_id, result, actor_id=None):
    record = journal().operation(operation_id)
    if not record:
        raise OpsError(409, "nothing_to_reconcile")
    if record["status"] == "CONFIRMED":
        stored = json.loads(record["receipt"]) if record.get("receipt") else {}
        if result.get("txHash") and record.get("tx_hash") and result["txHash"].lower() != record["tx_hash"].lower():
            raise OpsError(409, "confirmed_immutable")
        return {"operationId": operation_id, "status": "CONFIRMED", "receipt": stored}
    status = result["status"] if result.get("status") in STATES else "UNCERTAIN"
    with journal().transaction():
        record = journal().operation(operation_id)
        if record["status"] == "CONFIRMED":
            stored = json.loads(record["receipt"]) if record.get("receipt") else {}
            return {"operationId": operation_id, "status": "CONFIRMED", "receipt": stored}
        if record["status"] == "CONFIRMED":
            stored = json.loads(record["receipt"]) if record.get("receipt") else {}
            return {"operationId": operation_id, "status": "CONFIRMED", "receipt": stored}
        if status != "CONFIRMED" and record["status"] == "CONFIRMED":
            raise OpsError(409, "confirmed_immutable")
        record["status"] = status
        record["receipt"] = result
        record["block_number"] = result.get("blockNumber")
        record["block_hash"] = result.get("blockHash")
        record["fee_wei"] = result.get("feeWei")
        record["reconciled_at"] = _now().isoformat()
        if result.get("txHash"):
            if record.get("tx_hash") and record["tx_hash"].lower() != str(result["txHash"]).lower() and record["status"] == "CONFIRMED":
                raise OpsError(409, "confirmed_immutable")
            record["tx_hash"] = result["txHash"]
        if actor_id:
            record["actor"] = record.get("actor") or actor_id
        _account_mined_fee(record, result, status)
        journal().save_operation(record)
        if record.get("intent_id"):
            intent = journal().intent(record["intent_id"])
            if intent:
                intent["status"] = status
                journal().save_intent(intent)
    return {"operationId": operation_id, "status": status, "receipt": result}


def reconcile(actor, operation_id):
    record = journal().operation(operation_id)
    context = require_reconcile(actor, record)
    if not record.get("tx_hash"):
        raise OpsError(409, "nothing_to_reconcile")
    if record["status"] == "CONFIRMED":
        stored = json.loads(record["receipt"]) if record.get("receipt") else {}
        return {"operationId": operation_id, "status": "CONFIRMED", "receipt": stored}
    result = _run("reconcile", {
        "operationId": operation_id, "txHash": record["tx_hash"], "from": record["wallet"],
        "nonce": record["nonce"], "to": record["destination"], "data": record["calldata"],
        "gasLimit": record.get("gas_limit"), "gasPrice": record.get("gas_price"),
        "maxFeeWei": record.get("max_fee_wei"),
    })
    return _apply_reconcile(operation_id, result, context["actor"])


def recover_submission(actor, intent_id, account, chain_id, tx_hash):
    context, intent = _owned_intent(actor, intent_id, account, chain_id)
    if not valid_tx_hash(tx_hash):
        raise OpsError(422, "invalid_tx_hash")
    with journal().transaction():
        current_intent = journal().intent(intent_id)
        record = journal().operation(intent["operationId"]) or {}
        if record.get("status") == "CONFIRMED":
            if record.get("tx_hash") and record["tx_hash"].lower() != tx_hash.lower():
                raise OpsError(409, "confirmed_immutable")
            stored = json.loads(record["receipt"]) if record.get("receipt") else None
            return {"operationId": intent["operationId"], "status": "CONFIRMED", "receipt": stored}
        if record.get("status") not in {"UNCERTAIN", "SUBMITTED", "PENDING", "AWAITING_SIGNATURE"}:
            raise OpsError(409, "operation_locked")
        if record.get("status") == "AWAITING_SIGNATURE" and not (
            record.get("signature_requested") or current_intent.get("signatureRequested")
        ):
            raise OpsError(409, "recovery_not_applicable")
        _assert_transition(record, current_intent, context, {"UNCERTAIN", "SUBMITTED", "PENDING", "AWAITING_SIGNATURE"})
        if record.get("tx_hash") and record["tx_hash"].lower() != tx_hash.lower():
            raise OpsError(409, "tx_hash_conflict")
        _hash_owner(tx_hash, intent["operationId"])
        snapshot = {
            "intentId": current_intent["intentId"],
            "status": current_intent.get("status"),
            "account": current_intent["account"],
            "nonce": current_intent["nonce"],
            "to": current_intent["to"],
            "data": current_intent["data"],
            "planHash": current_intent.get("planHash"),
            "deploymentId": current_intent.get("deploymentId"),
            "reserved": record.get("reserved_wei"),
            "operationStatus": record.get("status"),
            "txHash": record.get("tx_hash"),
        }
        if record.get("status") != "UNCERTAIN":
            record.update({
                "operation_id": intent["operationId"], "status": "UNCERTAIN", "intent_id": intent_id,
                "actor": intent["actor"], "organization_id": intent["organizationId"], "scope": SCOPE,
                "wallet": intent["account"], "role": intent["role"], "nonce": intent["nonce"],
                "chain_id": 43113, "destination": intent["to"], "calldata": intent["data"], "value": "0",
                "signature_requested": 1, "gas_limit": intent["gasLimit"],
                "gas_price": intent.get("gasPrice"), "max_fee_wei": intent.get("maxFeeWei"),
                "reserved_wei": record.get("reserved_wei"),
            })
            journal().save_operation(record)
            current_intent["status"] = "UNCERTAIN"
            current_intent["signatureRequested"] = True
            journal().save_intent(current_intent)
    try:
        observed = _run("tx", {"txHash": tx_hash})
    except OpsError:
        return {
            "status": "UNCERTAIN", "operationId": intent["operationId"], "reason": "tx_not_found",
            "note": "La operación sigue incierta. No retransmitir. Conservar la reserva hasta conciliar.",
        }
    expected = {
        "from": snapshot["account"], "nonce": snapshot["nonce"],
        "to": snapshot["to"], "data": snapshot["data"],
    }
    assert_observed_transaction(tx_hash, observed, expected)
    with journal().transaction():
        current_intent = _revalidate_intent_snapshot(intent_id, snapshot)
        record = journal().operation(intent["operationId"]) or {}
        if record.get("status") == "CONFIRMED":
            if record.get("tx_hash") and record["tx_hash"].lower() != tx_hash.lower():
                raise OpsError(409, "confirmed_immutable")
            stored = json.loads(record["receipt"]) if record.get("receipt") else None
            return {"operationId": intent["operationId"], "status": "CONFIRMED", "receipt": stored}
        _assert_transition(record, current_intent, context, {"UNCERTAIN", "SUBMITTED", "PENDING", "AWAITING_SIGNATURE"})
        if record.get("tx_hash") and record["tx_hash"].lower() != tx_hash.lower():
            raise OpsError(409, "tx_hash_conflict")
        _hash_owner(tx_hash, intent["operationId"])
        journal().save_operation({
            **record,
            "operation_id": intent["operationId"], "status": "UNCERTAIN", "intent_id": intent_id,
            "actor": intent["actor"], "organization_id": intent["organizationId"], "scope": SCOPE,
            "wallet": intent["account"], "role": intent["role"], "nonce": intent["nonce"],
            "chain_id": 43113, "destination": intent["to"], "calldata": intent["data"], "value": "0",
            "tx_hash": tx_hash, "signature_requested": 1, "gas_limit": intent["gasLimit"],
            "gas_price": intent.get("gasPrice"), "max_fee_wei": intent.get("maxFeeWei"),
            "reserved_wei": record.get("reserved_wei") or snapshot["reserved"],
        })
        current_intent["status"] = "UNCERTAIN"
        journal().save_intent(current_intent)
    return reconcile(actor, intent["operationId"])


def _request_matches(operation_id, request):
    plan = load_plan()
    expected = plan["registrarRequests"][operation_id]
    for key in ("schemaVersion", "operationId", "idempotencyKey", "sourceEventId", "correlationId"):
        if request.get(key) != expected[key]:
            raise OpsError(409, "registrar_request_mismatch")
    if request.get("scope") != expected["scope"]:
        raise OpsError(409, "registrar_request_mismatch")
    evidence = request.get("evidence") or {}
    wanted = expected["evidence"]
    if evidence.get("kind") != wanted["kind"] or evidence.get("reference") != wanted["reference"] or evidence.get("version") != wanted["version"]:
        raise OpsError(409, "registrar_request_mismatch")
    if operation_id == "A5" and evidence.get("sha256") != wanted["sha256"]:
        raise OpsError(409, "registrar_digest_mismatch")
    if operation_id == "A6":
        digest = _run("manifest-digest")["digest"]
        if evidence.get("sha256") != digest:
            raise OpsError(409, "registrar_digest_mismatch")
    return expected


def _reservation_payload(reservation, record=None):
    record = record or journal().operation(reservation["operation_id"]) or {}
    return {
        "operationId": reservation["operation_id"],
        "intentId": reservation["intent_id"],
        "requestId": reservation["request_id"],
        "idempotencyKey": reservation["idempotency_key"],
        "deploymentId": reservation["deployment_id"],
        "planHash": reservation["plan_hash"],
        "registrar": reservation["registrar"],
        "nonce": reservation["nonce"],
        "to": reservation["destination"],
        "data": reservation["calldata"],
        "reservedWei": reservation["reserved_wei"],
        "expiresAt": reservation.get("expires_at"),
        "environment": reservation.get("environment"),
        "status": record.get("status") or reservation["status"],
        "fujiWritesEnabled": False,
        "submitAllowed": False,
        "note": "La preparación reserva presupuesto. No autoriza escrituras en Fuji.",
    }


def _journal_environment():
    return journal().identity().get("environment")


def _active_reservation(operation_id, request=None):
    reservation = journal().reservation(operation_id)
    if not reservation:
        raise OpsError(409, "reservation_required")
    if reservation.get("status") in {"EXPIRED", "REVERTED", "CONSUMED", "CONFIRMED"}:
        raise OpsError(409, "reservation_unusable")
    if reservation.get("expires_at") and _parse_time(reservation["expires_at"]) <= _now():
        raise OpsError(409, "reservation_expired")
    if int(reservation.get("reserved_wei") or 0) <= 0:
        raise OpsError(409, "zero_reservation")
    if reservation.get("deployment_id") != DEPLOYMENT_ID or reservation.get("plan_hash") != PLAN_HASH:
        raise OpsError(409, "plan_hash_mismatch")
    if reservation.get("environment") and reservation["environment"] != _journal_environment():
        raise OpsError(409, "journal_environment_mismatch")
    if request is not None:
        expected = _request_matches(operation_id, request)
        if reservation["request_id"] != expected["operationId"] or reservation["idempotency_key"] != expected["idempotencyKey"]:
            raise OpsError(409, "registrar_request_mismatch")
    record = journal().operation(operation_id) or {}
    if record.get("status") in {"REVERTED", "CONFIRMED"}:
        raise OpsError(409, "reservation_unusable")
    if int(record.get("reserved_wei") or 0) != int(reservation["reserved_wei"]):
        raise OpsError(409, "reservation_inconsistent")
    return reservation, record


def _simulate_registrar(operation_id, registrar):
    simulated = _run("simulate", {"operationId": operation_id, "from": registrar})
    _assert_quote(simulated)
    if simulated.get("to") in {None, ""} or simulated.get("data") in {None, ""}:
        raise OpsError(409, "simulation_reverted")
    if int(simulated.get("noncePending", simulated["nonce"])) != int(simulated.get("nonceLatest", simulated["nonce"])):
        raise OpsError(409, "nonce_pending_mismatch")
    return simulated


def prepare_registrar(token, operation_id, request, retry=False):
    _require_ingest_token(token)
    if operation_id not in {"A5", "A6"}:
        raise OpsError(404, "unknown_operation")
    spec = _spec(operation_id)
    if spec["status"] == "CONFIRMED":
        record = journal().operation(operation_id) or {}
        stored = json.loads(record["receipt"]) if record.get("receipt") else {}
        return {"operationId": operation_id, "status": "CONFIRMED", "receipt": stored, "submitAllowed": False}
    if any(not _confirmed(dep) for dep in spec["dependsOn"]):
        raise OpsError(409, "operation_locked")
    expected = _request_matches(operation_id, request)
    existing = journal().reservation(operation_id)
    record = journal().operation(operation_id)
    if record and record["status"] == "CONFIRMED":
        stored = json.loads(record["receipt"]) if record.get("receipt") else {}
        return {"operationId": operation_id, "status": "CONFIRMED", "receipt": stored, "submitAllowed": False}
    if record and record["status"] == "REVERTED" and not retry:
        raise OpsError(409, "retry_required")
    if existing and existing.get("status") not in {"EXPIRED", "REVERTED", "CONSUMED"}:
        if (
            existing["request_id"] != expected["operationId"]
            or existing["idempotency_key"] != expected["idempotencyKey"]
            or existing["deployment_id"] != DEPLOYMENT_ID
            or existing["plan_hash"] != PLAN_HASH
        ):
            raise OpsError(409, "registrar_request_mismatch")
        if existing.get("expires_at") and _parse_time(existing["expires_at"]) <= _now() and not int(existing.get("signature_requested") or 0):
            raise OpsError(409, "reservation_expired")
        return _reservation_payload(existing, record)
    if record and record["status"] in ACTIVE:
        raise OpsError(409, "operation_locked")
    prepared = _run("prepare", {"operationId": operation_id})
    simulated = _simulate_registrar(operation_id, prepared["from"])
    reserved = int(simulated["fee"]["maxFeeWei"])
    if reserved <= 0:
        raise OpsError(409, "zero_reservation")
    if reserved > MAX_TX_WEI:
        raise OpsError(409, "fee_limit")
    nonce = int(simulated["nonce"])
    intent_id = str(uuid4())
    expires = (_now() + INTENT_TTL).isoformat()
    reservation = {
        "operation_id": operation_id,
        "intent_id": intent_id,
        "request_id": expected["operationId"],
        "idempotency_key": expected["idempotencyKey"],
        "deployment_id": DEPLOYMENT_ID,
        "plan_hash": PLAN_HASH,
        "registrar": prepared["from"],
        "nonce": nonce,
        "destination": simulated["to"],
        "calldata": simulated["data"],
        "reserved_wei": str(reserved),
        "status": "AWAITING_SIGNATURE",
        "expires_at": expires,
        "gas_limit": simulated["fee"]["gasLimit"],
        "gas_price": simulated["fee"]["gasPrice"],
        "max_fee_wei": simulated["fee"]["maxFeeWei"],
        "estimate": simulated["fee"]["estimate"],
        "environment": _journal_environment(),
        "nonce_latest": simulated.get("nonceLatest", nonce),
        "nonce_pending": simulated.get("noncePending", nonce),
        "signature_requested": 0,
        "authorization_consumed": 0,
    }
    with journal().transaction():
        current = journal().operation(operation_id)
        current_reservation = journal().reservation(operation_id)
        if current and current["status"] == "CONFIRMED":
            stored = json.loads(current["receipt"]) if current.get("receipt") else {}
            return {"operationId": operation_id, "status": "CONFIRMED", "receipt": stored, "submitAllowed": False}
        if current and current["status"] == "REVERTED" and not retry:
            raise OpsError(409, "retry_required")
        if current_reservation and current_reservation.get("status") not in {"EXPIRED", "REVERTED", "CONSUMED"}:
            return _reservation_payload(current_reservation, current)
        if current and current["status"] in ACTIVE:
            raise OpsError(409, "operation_locked")
        if journal().active_intent(operation_id):
            raise OpsError(409, "intent_conflict")
        if journal().spent_wei() + journal().reserved_wei() + reserved > MAX_AGGREGATE_WEI:
            raise OpsError(409, "aggregate_fee_limit")
        journal().set_budget(journal().spent_wei(), journal().reserved_wei() + reserved)
        journal().save_reservation(reservation)
        journal().save_intent({
            "intentId": intent_id, "operationId": operation_id, "actor": "registrar-ingest",
            "organizationId": REGISTRAR_ORG, "scope": SCOPE, "account": prepared["from"],
            "role": "registrar", "status": "AWAITING_SIGNATURE",
            "expiresAt": expires, "signatureRequested": False,
            "planHash": PLAN_HASH, "deploymentId": DEPLOYMENT_ID, "chainId": 43113,
            "to": simulated["to"], "data": simulated["data"], "nonce": nonce,
            "requestId": expected["operationId"], "idempotencyKey": expected["idempotencyKey"],
        })
        journal().save_operation({
            "operation_id": operation_id, "status": "AWAITING_SIGNATURE", "intent_id": intent_id,
            "actor": "registrar-ingest", "organization_id": REGISTRAR_ORG, "scope": SCOPE,
            "wallet": prepared["from"], "role": "registrar", "nonce": nonce, "chain_id": 43113,
            "destination": simulated["to"], "calldata": simulated["data"], "value": "0",
            "gas_limit": simulated["fee"]["gasLimit"], "gas_price": simulated["fee"]["gasPrice"],
            "max_fee_wei": simulated["fee"]["maxFeeWei"], "estimate": simulated["fee"]["estimate"],
            "reserved_wei": str(reserved), "signature_requested": 0, "expires_at": expires,
        })
    return _reservation_payload(reservation)


def revalidate_registrar(token, operation_id, intent_id, request):
    _require_ingest_token(token)
    reservation, record = _active_reservation(operation_id, request)
    if reservation["intent_id"] != intent_id:
        raise OpsError(409, "intent_stale")
    simulated = _simulate_registrar(operation_id, reservation["registrar"])
    if int(simulated["nonce"]) != int(reservation["nonce"]):
        raise OpsError(409, "nonce_changed")
    if simulated["to"].lower() != reservation["destination"].lower() or simulated["data"].lower() != reservation["calldata"].lower():
        raise OpsError(409, "intent_stale")
    new_reserved = int(simulated["fee"]["maxFeeWei"])
    if new_reserved > MAX_TX_WEI:
        raise OpsError(409, "fee_limit")
    with journal().transaction():
        current_reservation, current = _active_reservation(operation_id, request)
        if current_reservation["intent_id"] != intent_id:
            raise OpsError(409, "intent_stale")
        old_reserved = int(current.get("reserved_wei") or 0)
        delta = new_reserved - old_reserved
        spent = journal().spent_wei()
        reserved = journal().reserved_wei()
        if spent + reserved + max(delta, 0) > MAX_AGGREGATE_WEI:
            raise OpsError(409, "aggregate_fee_limit")
        journal().set_budget(spent, reserved + delta)
        current_reservation.update({
            "reserved_wei": str(new_reserved),
            "gas_limit": simulated["fee"]["gasLimit"],
            "gas_price": simulated["fee"]["gasPrice"],
            "max_fee_wei": simulated["fee"]["maxFeeWei"],
            "estimate": simulated["fee"]["estimate"],
            "nonce_latest": simulated.get("nonceLatest", simulated["nonce"]),
            "nonce_pending": simulated.get("noncePending", simulated["nonce"]),
        })
        journal().save_reservation(current_reservation)
        current["reserved_wei"] = str(new_reserved)
        current["gas_limit"] = simulated["fee"]["gasLimit"]
        current["gas_price"] = simulated["fee"]["gasPrice"]
        current["max_fee_wei"] = simulated["fee"]["maxFeeWei"]
        current["estimate"] = simulated["fee"]["estimate"]
        journal().save_operation(current)
    return _reservation_payload(journal().reservation(operation_id))


def authorize_registrar(token, operation_id, intent_id, request):
    checked = revalidate_registrar(token, operation_id, intent_id, request)
    authorization_id = str(uuid4())
    with journal().transaction():
        reservation, record = _active_reservation(operation_id, request)
        if reservation["intent_id"] != intent_id:
            raise OpsError(409, "intent_stale")
        if reservation.get("authorization_id") and not int(reservation.get("authorization_consumed") or 0):
            return {
                **_reservation_payload(reservation, record),
                "authorizationId": reservation["authorization_id"],
                "signatureAuthorized": True,
                "submitAllowed": False,
            }
        if int(reservation.get("authorization_consumed") or 0):
            raise OpsError(409, "authorization_consumed")
        journal().save_authorization(authorization_id, operation_id, intent_id)
        reservation["authorization_id"] = authorization_id
        reservation["signature_requested"] = 1
        reservation["status"] = "AUTHORIZED"
        journal().save_reservation(reservation)
        record["signature_requested"] = 1
        journal().save_operation(record)
        intent = journal().intent(intent_id)
        if intent:
            intent["signatureRequested"] = True
            journal().save_intent(intent)
    return {
        **checked,
        "authorizationId": authorization_id,
        "signatureAuthorized": True,
        "submitAllowed": False,
        "note": "La autorización de ejecución no habilita escrituras Fuji.",
    }


def _invoke_registrar_signer(operation_id, request):
    fixture = os.environ.get("FOJASIA_OPS_FIXTURE")
    if fuji_writes_enabled() or not anvil_writes_enabled() or not fixture:
        raise OpsError(403, "fuji_write_blocked")
    request_file = Path(fixture).with_name(f"{operation_id}-authorized-request.json")
    request_file.write_text(json.dumps(request))
    execution = subprocess.run(
        ["node", "scripts/anvil-gateway-register.mjs", fixture, str(request_file)],
        cwd=GATEWAY, capture_output=True, text=True, timeout=40, check=False,
    )
    if execution.returncode != 0:
        raise OpsError(409, "registrar_sign_failed")
    payload = json.loads(execution.stdout)
    if not valid_tx_hash(payload.get("txHash")):
        raise OpsError(409, "invalid_tx_hash")
    return payload


def execute_registrar(token, operation_id, intent_id, authorization_id, request):
    _require_ingest_token(token)
    if operation_id not in {"A5", "A6"}:
        raise OpsError(404, "unknown_operation")
    if not authorization_id:
        raise OpsError(409, "authorization_required")
    stored = journal().authorization(authorization_id)
    if stored and int(stored["consumed"]):
        raise OpsError(409, "authorization_consumed")
    reservation, record = _active_reservation(operation_id, request)
    if reservation["intent_id"] != intent_id:
        raise OpsError(409, "intent_stale")
    if reservation.get("authorization_id") != authorization_id:
        raise OpsError(409, "authorization_required")
    spec = _spec(operation_id)
    if any(not _confirmed(dep) for dep in spec["dependsOn"]):
        raise OpsError(409, "operation_locked")
    if int(record.get("chain_id") or 0) != 43113 or not _explicit_zero(record.get("value")):
        raise OpsError(409, "tx_mismatch")
    revalidate_registrar(token, operation_id, intent_id, request)
    if fuji_writes_enabled() or _journal_environment() != "anvil" or not anvil_writes_enabled():
        raise OpsError(403, "fuji_write_blocked")
    with journal().transaction():
        reservation, record = _active_reservation(operation_id, request)
        if reservation["intent_id"] != intent_id:
            raise OpsError(409, "intent_stale")
        stored = journal().authorization(authorization_id)
        if not stored or stored["operation_id"] != operation_id or stored["intent_id"] != intent_id:
            raise OpsError(409, "authorization_required")
        if int(stored["consumed"]) or int(reservation.get("authorization_consumed") or 0):
            raise OpsError(409, "authorization_consumed")
        if reservation.get("authorization_id") != authorization_id:
            raise OpsError(409, "authorization_required")
        if reservation.get("environment") != "anvil" or int(reservation["nonce"]) < 0:
            raise OpsError(409, "reservation_unusable")
        if int(reservation.get("max_fee_wei") or reservation["reserved_wei"]) > MAX_TX_WEI:
            raise OpsError(409, "fee_limit")
        if journal().spent_wei() + journal().reserved_wei() > MAX_AGGREGATE_WEI:
            raise OpsError(409, "aggregate_fee_limit")
        if not journal().consume_authorization(authorization_id):
            raise OpsError(409, "authorization_consumed")
        reservation["authorization_consumed"] = 1
        reservation["status"] = "CONSUMED"
        journal().save_reservation(reservation)
        record["signature_requested"] = 1
        journal().save_operation(record)
    return _invoke_registrar_signer(operation_id, request)


def ingest_registrar(token, operation_id, request, tx_hash):
    _require_ingest_token(token)
    if operation_id not in {"A5", "A6"}:
        raise OpsError(404, "unknown_operation")
    spec = _spec(operation_id)
    if any(not _confirmed(dep) for dep in spec["dependsOn"]):
        raise OpsError(409, "operation_locked")
    expected = _request_matches(operation_id, request)
    if not valid_tx_hash(tx_hash):
        raise OpsError(422, "invalid_tx_hash")
    record = journal().operation(operation_id)
    if record and record["status"] == "CONFIRMED":
        if record.get("tx_hash") and record["tx_hash"].lower() != tx_hash.lower():
            raise OpsError(409, "confirmed_immutable")
        stored = json.loads(record["receipt"]) if record.get("receipt") else {}
        return {"operationId": operation_id, "status": "CONFIRMED", "receipt": stored}
    reservation = journal().reservation(operation_id)
    if not reservation:
        raise OpsError(409, "reservation_required")
    if reservation.get("status") in {"EXPIRED"}:
        raise OpsError(409, "reservation_unusable")
    if (
        reservation["request_id"] != expected["operationId"]
        or reservation["idempotency_key"] != expected["idempotencyKey"]
        or reservation["deployment_id"] != DEPLOYMENT_ID
        or reservation["plan_hash"] != PLAN_HASH
    ):
        raise OpsError(409, "registrar_request_mismatch")
    if int(reservation["reserved_wei"] or 0) <= 0 and not (record and record.get("tx_hash")):
        raise OpsError(409, "zero_reservation")
    if record and record.get("tx_hash") and record["tx_hash"].lower() != tx_hash.lower():
        raise OpsError(409, "tx_hash_conflict")
    _hash_owner(tx_hash, operation_id)
    try:
        observed = _run("tx", {"txHash": tx_hash})
    except OpsError:
        with journal().transaction():
            current = journal().operation(operation_id) or {}
            if current.get("status") == "CONFIRMED":
                stored = json.loads(current["receipt"]) if current.get("receipt") else {}
                return {"operationId": operation_id, "status": "CONFIRMED", "receipt": stored}
            current.update({
                "operation_id": operation_id, "status": "UNCERTAIN",
                "reserved_wei": current.get("reserved_wei") or reservation["reserved_wei"],
                "wallet": reservation["registrar"], "nonce": reservation["nonce"],
                "destination": reservation["destination"], "calldata": reservation["calldata"],
                "role": "registrar", "actor": "registrar-ingest", "organization_id": REGISTRAR_ORG,
                "scope": SCOPE, "chain_id": 43113, "value": "0",
            })
            journal().save_operation(current)
        return {
            "status": "UNCERTAIN", "operationId": operation_id, "reason": "tx_not_found",
            "note": "La operación sigue incierta. No retransmitir. Conservar la reserva hasta conciliar.",
        }
    snapshot = {
        "intentId": reservation["intent_id"],
        "registrar": reservation["registrar"],
        "nonce": reservation["nonce"],
        "to": reservation["destination"],
        "data": reservation["calldata"],
        "requestId": reservation["request_id"],
        "idempotencyKey": reservation["idempotency_key"],
    }
    assert_observed_transaction(tx_hash, observed, {
        "from": snapshot["registrar"], "nonce": snapshot["nonce"],
        "to": snapshot["to"], "data": snapshot["data"],
    })
    with journal().transaction():
        current = journal().operation(operation_id) or {}
        current_reservation = journal().reservation(operation_id)
        if current.get("status") == "CONFIRMED":
            if current.get("tx_hash") and current["tx_hash"].lower() != tx_hash.lower():
                raise OpsError(409, "confirmed_immutable")
            stored = json.loads(current["receipt"]) if current.get("receipt") else {}
            return {"operationId": operation_id, "status": "CONFIRMED", "receipt": stored}
        if (
            not current_reservation
            or current_reservation["intent_id"] != snapshot["intentId"]
            or current_reservation["registrar"].lower() != snapshot["registrar"].lower()
            or int(current_reservation["nonce"]) != int(snapshot["nonce"])
            or current_reservation["destination"].lower() != snapshot["to"].lower()
            or current_reservation["calldata"].lower() != snapshot["data"].lower()
            or current_reservation["request_id"] != snapshot["requestId"]
            or current_reservation["idempotency_key"] != snapshot["idempotencyKey"]
        ):
            raise OpsError(409, "intent_stale")
        if current.get("tx_hash") and current["tx_hash"].lower() != tx_hash.lower():
            raise OpsError(409, "tx_hash_conflict")
        _hash_owner(tx_hash, operation_id)
        current.update({
            "operation_id": operation_id, "status": "SUBMITTED", "intent_id": reservation["intent_id"],
            "actor": "registrar-ingest", "organization_id": REGISTRAR_ORG, "scope": SCOPE,
            "wallet": reservation["registrar"], "role": "registrar", "nonce": reservation["nonce"],
            "chain_id": 43113, "destination": reservation["destination"],
            "calldata": reservation["calldata"], "value": "0", "tx_hash": tx_hash,
            "reserved_wei": current.get("reserved_wei") or reservation["reserved_wei"],
            "signature_requested": 1,
        })
        journal().save_operation(current)
        intent = journal().intent(reservation["intent_id"])
        if intent:
            intent["status"] = "SUBMITTED"
            journal().save_intent(intent)
        current_reservation["status"] = "SUBMITTED"
        journal().save_reservation(current_reservation)
    result = _run("reconcile", {
        "operationId": operation_id, "txHash": tx_hash, "from": reservation["registrar"],
        "nonce": reservation["nonce"], "to": reservation["destination"], "data": reservation["calldata"],
        "gasLimit": (record or {}).get("gas_limit"),
        "maxFeeWei": (record or {}).get("max_fee_wei"),
    })
    applied = _apply_reconcile(operation_id, result, "registrar-ingest")
    reservation = journal().reservation(operation_id)
    if reservation:
        if applied["status"] == "CONFIRMED" and reservation.get("status") == "CONFIRMED":
            return applied
        reservation["status"] = applied["status"]
        if applied["status"] in {"CONFIRMED", "REVERTED"}:
            reservation["reserved_wei"] = "0"
        journal().save_reservation(reservation)
    return applied


def observe():
    return _run("observe")
