"""Institutional E2E operations. Server owns plan, calldata and Fuji write gates."""

from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4
import json
import os
import subprocess


class OpsError(Exception):
    def __init__(self, status, code):
        super().__init__(code)
        self.status = status
        self.code = code

GATEWAY = Path(__file__).resolve().parents[2] / "blockchain"
PLAN_PATH = Path(__file__).with_name("e2e_execution_manifest.json")
PLAN_HASH = "3b887b74990630017a7e784952202b5c0b77681b70df1d161b9736f657aa1527"
INTENT_TTL = timedelta(minutes=5)
MAX_TX_WEI = 10**16
MAX_AGGREGATE_WEI = 11 * 10**16
WRITE_ROLES = {"requester", "source", "receiver", "reviewer"}
STATES = (
    "LOCKED", "READY", "SIMULATING", "AWAITING_SIGNATURE", "SIGNATURE_REJECTED",
    "SUBMITTED", "PENDING", "CONFIRMED", "REVERTED", "UNCERTAIN",
)


def feature_enabled():
    return os.environ.get("FOJASIA_PARTICIPANT_OPS") == "1"


def canonical_plan_hash():
    plan = json.loads(PLAN_PATH.read_text())
    encoded = json.dumps(plan, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return sha256(encoded.encode()).hexdigest()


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


class OperationStore:
    def __init__(self):
        self.operations = {}
        self.intents = {}
        self.fees = 0

    def reset(self):
        self.operations = {}
        self.intents = {}
        self.fees = 0


STORE = OperationStore()


def _confirmed(operation_id):
    return STORE.operations.get(operation_id, {}).get("status") == "CONFIRMED"


def _uncertain_blocks():
    return any(item.get("status") in {"UNCERTAIN", "PENDING", "SUBMITTED"} for item in STORE.operations.values())


def operation_status(spec):
    current = STORE.operations.get(spec["id"], {})
    if current.get("status") in {"SUBMITTED", "PENDING", "CONFIRMED", "REVERTED", "UNCERTAIN"}:
        return current["status"]
    if _uncertain_blocks() and not current:
        return "LOCKED"
    if any(not _confirmed(dep) for dep in spec["dependsOn"]):
        return "LOCKED"
    if spec["custody"] == "institutional" or spec["role"] in {"verifier", "owner"}:
        return "LOCKED"
    return current.get("status") or "READY"


def catalog():
    if canonical_plan_hash() != PLAN_HASH:
        raise OpsError(503, "plan_hash_mismatch")
    payload = _run("catalog")
    observation = None
    try:
        observation = _run("observe")
    except OpsError:
        observation = {"status": "not_verifiable"}
    operations = []
    for spec in payload["operations"]:
        record = STORE.operations.get(spec["id"], {})
        operations.append({
            **spec,
            "status": operation_status(spec),
            "txHash": record.get("txHash"),
            "receipt": record.get("receipt"),
            "submitAllowed": submit_allowed() and spec["custody"] == "participant" and spec["role"] in WRITE_ROLES,
        })
    return {
        "enabled": True,
        "planHash": PLAN_HASH,
        "chainId": 43113,
        "network": payload["network"],
        "fujiWritesEnabled": False,
        "submitAllowed": submit_allowed(),
        "limits": payload["limits"],
        "ownerExcluded": True,
        "verifierReadOnly": True,
        "registrarCustody": "institutional",
        "operations": operations,
        "observation": observation,
        "note": "La wallet no sustituye la autenticación del servidor. El envío Fuji permanece bloqueado.",
    }


def identify(account):
    if not isinstance(account, str) or len(account) != 42 or not account.startswith("0x"):
        raise OpsError(422, "invalid_wallet")
    return _run("identify", {"account": account})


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


def create_intent(actor, operation_id, account, chain_id):
    if chain_id != 43113:
        raise OpsError(409, "wrong_chain")
    snapshot = catalog()
    spec = next((item for item in snapshot["operations"] if item["id"] == operation_id), None)
    if not spec:
        raise OpsError(404, "unknown_operation")
    if spec["status"] != "READY":
        raise OpsError(409, "operation_locked")
    identity = _require_participant(spec, {"account": account})
    STORE.operations[operation_id] = {"status": "SIMULATING"}
    simulated = _run("simulate", {"operationId": operation_id, "from": identity["account"]})
    if simulated["simulation"] != "ok":
        STORE.operations[operation_id] = {"status": "READY"}
        raise OpsError(409, "simulation_reverted")
    if not simulated["fee"]["withinBudget"]:
        STORE.operations[operation_id] = {"status": "READY"}
        raise OpsError(409, "fee_limit")
    if STORE.fees + int(simulated["fee"]["maxFeeWei"]) > MAX_AGGREGATE_WEI:
        STORE.operations[operation_id] = {"status": "READY"}
        raise OpsError(409, "aggregate_fee_limit")
    intent_id = str(uuid4())
    expires = datetime.now(timezone.utc) + INTENT_TTL
    intent = {
        "intentId": intent_id,
        "planHash": PLAN_HASH,
        "operationId": operation_id,
        "actor": str(actor.actor_id),
        "account": identity["account"],
        "chainId": 43113,
        "to": simulated["to"],
        "data": simulated["data"],
        "value": "0",
        "nonce": simulated["nonce"],
        "gasLimit": simulated["fee"]["gasLimit"],
        "maxFeeWei": simulated["fee"]["maxFeeWei"],
        "expiresAt": expires.isoformat(),
        "submitAllowed": submit_allowed(),
        "method": simulated["method"],
        "contract": simulated["contract"],
        "decoded": simulated["decoded"],
        "estimate": simulated["fee"]["estimate"],
    }
    STORE.intents[intent_id] = intent
    STORE.operations[operation_id] = {"status": "AWAITING_SIGNATURE", "intentId": intent_id}
    return intent


def revalidate(intent_id, account, chain_id):
    intent = STORE.intents.get(intent_id)
    if not intent:
        raise OpsError(404, "intent_not_found")
    if datetime.fromisoformat(intent["expiresAt"]) <= datetime.now(timezone.utc):
        raise OpsError(409, "intent_expired")
    if chain_id != 43113 or intent["chainId"] != 43113:
        raise OpsError(409, "wrong_chain")
    if account.lower() != intent["account"].lower():
        raise OpsError(409, "account_changed")
    simulated = _run("simulate", {"operationId": intent["operationId"], "from": intent["account"]})
    if simulated["to"].lower() != intent["to"].lower() or simulated["nonce"] != intent["nonce"]:
        raise OpsError(409, "intent_stale")
    if intent["operationId"] not in {"R4", "A4", "A6"} and simulated["data"].lower() != intent["data"].lower():
        raise OpsError(409, "intent_stale")
    if simulated["simulation"] != "ok" and intent["operationId"] not in {"R4", "A4"}:
        raise OpsError(409, "intent_stale")
    intent["submitAllowed"] = submit_allowed()
    return intent


def reject_signature(intent_id):
    intent = STORE.intents.get(intent_id)
    if not intent:
        raise OpsError(404, "intent_not_found")
    STORE.operations[intent["operationId"]] = {"status": "SIGNATURE_REJECTED", "intentId": intent_id}
    return {"status": "SIGNATURE_REJECTED", "operationId": intent["operationId"]}


def report_submission(intent_id, body):
    intent = STORE.intents.get(intent_id)
    if not intent:
        raise OpsError(404, "intent_not_found")
    if not submit_allowed():
        raise OpsError(403, "fuji_write_blocked")
    if body.get("to") and body["to"].lower() != intent["to"].lower():
        raise OpsError(409, "destination_tampered")
    if body.get("data") and body["data"].lower() != intent["data"].lower():
        raise OpsError(409, "calldata_tampered")
    tx_hash = body.get("txHash")
    if not isinstance(tx_hash, str) or len(tx_hash) != 66 or not tx_hash.startswith("0x"):
        raise OpsError(422, "invalid_tx_hash")
    STORE.operations[intent["operationId"]] = {
        "status": "SUBMITTED", "intentId": intent_id, "txHash": tx_hash,
        "from": intent["account"], "nonce": intent["nonce"], "to": intent["to"], "data": intent["data"],
    }
    return reconcile(intent["operationId"])


def reconcile(operation_id):
    record = STORE.operations.get(operation_id)
    if not record or not record.get("txHash"):
        raise OpsError(409, "nothing_to_reconcile")
    result = _run("reconcile", {
        "operationId": operation_id, "txHash": record["txHash"], "from": record["from"],
        "nonce": record["nonce"], "to": record["to"], "data": record["data"],
    })
    status = result["status"]
    if status not in STATES:
        status = "UNCERTAIN"
    record.update({"status": status, "receipt": result})
    if status == "CONFIRMED":
        STORE.fees += int(result.get("feeWei") or 0)
    STORE.operations[operation_id] = record
    return {"operationId": operation_id, "status": status, "receipt": result}


def observe():
    return _run("observe")
