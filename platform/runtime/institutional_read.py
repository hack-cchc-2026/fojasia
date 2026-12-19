"""Read-only institutional contract snapshot. Does not sign or change the active profile."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
from threading import Lock
from time import monotonic

GATEWAY = Path(__file__).resolve().parents[2] / "blockchain"
BINDINGS = Path(__file__).with_name("institutional_bindings.json")
CACHE_TTL = 20
STALE_TTL = 120
_LOCK = Lock()
_CACHE = {}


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


def clear_institutional_cache():
    with _LOCK:
        _CACHE.clear()
