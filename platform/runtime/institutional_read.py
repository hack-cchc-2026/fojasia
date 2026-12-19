"""Read-only institutional contract snapshot. Does not sign or change the active profile."""

from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess
from threading import Lock
from time import monotonic

GATEWAY = Path(__file__).resolve().parents[2] / "blockchain"
BINDINGS = Path(__file__).with_name("institutional_bindings.json")
CACHE_TTL = 20
STALE_TTL = 120
_LOCK = Lock()
_CACHE = {}
_PUBLIC_LOCK = Lock()


def load_binding(reference="FJ-0001"):
    payload = json.loads(BINDINGS.read_text())
    binding = payload.get("bindings", {}).get(reference)
    if not binding:
        return None
    if not binding.get("caseId") or not binding.get("handoffId"):
        return None
    return {"caseId": binding["caseId"], "handoffId": binding["handoffId"], "reference": reference}


def _command(binding):
    command = ["node", "src/observe-institutional.mjs"]
    if binding:
        command.extend(["--case-id", binding["caseId"], "--handoff-id", binding["handoffId"]])
    return command


def _classify(snapshot, binding):
    unbound = binding is None
    smoke = (snapshot.get("documents") or {}).get("smoke") or {}
    snapshot["classification"] = {
        "participants": "on-chain",
        "infrastructure": "on-chain" if smoke.get("confirmed") else "not_verifiable",
        "case": "unbound" if unbound else ("on-chain" if snapshot["case"].get("confirmed") else "pending_registration"),
        "handoff": "unbound" if unbound else ("on-chain" if snapshot["handoff"].get("confirmed") else "pending_registration"),
        "approval": "unbound" if unbound else ("on-chain" if snapshot["approval"].get("confirmed") else "pending_registration"),
        "manifest": "unbound" if unbound else ("on-chain" if snapshot["manifest"].get("confirmed") else "pending_registration"),
        "documents": "unbound" if unbound else (
            "on-chain" if snapshot.get("documents", {}).get("expediente", {}).get("confirmed") else "pending_registration"
        ),
    }
    snapshot["note"] = (
        "El expediente operativo FJ-0001 no está anclado como caso institucional."
        if unbound else "Lectura institucional del expediente vinculado por el servidor."
    )
    snapshot["binding"] = "unbound" if unbound else "bound"
    return snapshot


def _unavailable(reason="RPC_UNAVAILABLE"):
    return {
        "status": "not_verifiable", "reason": reason, "source": "on-chain",
        "deploymentKind": "institutional", "freshness": "not_verifiable",
        "binding": "unbound",
        "note": "El expediente operativo FJ-0001 no está anclado como caso institucional.",
    }


def read_institutional(runner=subprocess.run, binding=None, cache=True, now=monotonic):
    key = "unbound" if not binding else f"{binding['caseId']}:{binding['handoffId']}"
    current = now()
    if cache:
        with _LOCK:
            cached = _CACHE.get(key)
            if cached and current - cached["stored"] <= CACHE_TTL:
                snapshot = deepcopy(cached["snapshot"])
                snapshot["freshness"] = "current"
                return snapshot
    try:
        execution = runner(
            _command(binding), cwd=GATEWAY, capture_output=True, timeout=20, check=False,
        )
        stdout = execution.stdout.decode() if isinstance(execution.stdout, bytes) else execution.stdout
        raw_stderr = getattr(execution, "stderr", "") or ""
        stderr = raw_stderr.decode() if isinstance(raw_stderr, bytes) else raw_stderr
        if execution.returncode == 0 and stdout:
            snapshot = _classify(json.loads(stdout), binding)
            snapshot["freshness"] = "current"
            if cache:
                with _LOCK:
                    _CACHE[key] = {"stored": now(), "snapshot": deepcopy(snapshot)}
            return snapshot
        if stderr:
            error = json.loads(stderr)
            reason = error.get("code") or "RPC_UNAVAILABLE"
            if reason in {"DEPLOYMENT_MISMATCH", "CONTRACT_CODE_MISMATCH", "BINDING_MISMATCH", "SMOKE_MISMATCH", "OBSERVATION_BLOCK_CHANGED"}:
                return _unavailable(reason)
    except (OSError, subprocess.TimeoutExpired, ValueError, json.JSONDecodeError):
        pass
    if cache:
        with _LOCK:
            cached = _CACHE.get(key)
            if cached and current - cached["stored"] <= STALE_TTL:
                snapshot = deepcopy(cached["snapshot"])
                snapshot["freshness"] = "stale"
                return snapshot
    return _unavailable("RPC_TIMEOUT" if cache else "RPC_UNAVAILABLE")


def public_deployment(snapshot):
    """Expose public deployment receipts, never fields from a case binding."""
    if snapshot.get("status") != "observed" or snapshot.get("chainId") != 43113:
        return {"status": "not_verifiable", "reason": snapshot.get("reason", "RPC_UNAVAILABLE")}
    smoke = (snapshot.get("documents") or {}).get("smoke") or {}
    tx_hash = smoke.get("txHash", "")
    confirmed = (smoke.get("confirmed") is True and smoke.get("purpose") == "infrastructure"
                 and isinstance(tx_hash, str) and re.fullmatch(r"0x[0-9a-fA-F]{64}", tx_hash))
    contracts = {name: data["address"] for name, data in (snapshot.get("contracts") or {}).items()
                 if name in {"ParticipantRegistry", "HandoffRegistry", "DocumentRegistry", "CaseRegistry",
                             "ApprovalRegistry", "ManifestRegistry"}
                 and re.fullmatch(r"0x[0-9a-fA-F]{40}", data.get("address") or "")}
    return {
        "status": "observed", "chainId": 43113, "freshness": snapshot.get("freshness"),
        "blockNumber": snapshot.get("blockNumber"), "observedAt": snapshot.get("observedAt"),
        "contracts": contracts,
        "verification": {"status": "match", "txHash": tx_hash, "version": smoke.get("version")}
        if confirmed else {"status": "not_verifiable"},
    }


def read_public_deployment():
    if not _PUBLIC_LOCK.acquire(blocking=False):
        return {"status": "busy"}
    try:
        return public_deployment(read_institutional())
    finally:
        _PUBLIC_LOCK.release()


def clear_institutional_cache():
    with _LOCK:
        _CACHE.clear()
