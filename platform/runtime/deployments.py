"""Trusted DocumentRegistry catalog loaded from published blockchain descriptors."""

from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess

GATEWAY = Path(__file__).resolve().parents[2] / "blockchain"
PROFILES = GATEWAY / "config" / "profiles.json"
INSTITUTIONAL_DIR = GATEWAY / "deployments" / "fuji-c-chain" / "fojasia-institutional"
DEPLOYMENT = INSTITUTIONAL_DIR / "deployment.json"
DOCUMENT_REGISTRY = INSTITUTIONAL_DIR / "document-registry.json"
ARTIFACT = GATEWAY / "artifacts" / "DocumentRegistry.json"
HISTORICAL_PROFILE = "fuji-c-chain"
INSTITUTIONAL_PROFILE = "fuji-fojasia-institutional"
DESTINATION_FIELDS = (
    "deploymentId", "chainId", "contractAddress", "contractVersion",
    "abiVersion", "codeHash", "rpcProfileId",
)
CATALOG_FIELDS = DESTINATION_FIELDS


class OriginError(ValueError):
    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


def _read(path):
    return json.loads(path.read_text())


def _address(value):
    if not isinstance(value, str) or len(value) != 42 or not value.startswith("0x"):
        raise OriginError("ORIGIN_UNKNOWN")
    try:
        int(value[2:], 16)
    except ValueError as error:
        raise OriginError("ORIGIN_UNKNOWN") from error
    return value.lower()


def load_catalog():
    profiles = _read(PROFILES)
    deployment = _read(DEPLOYMENT)
    institutional = _read(DOCUMENT_REGISTRY)
    artifact = _read(ARTIFACT)
    if profiles.get("activeProfile") != HISTORICAL_PROFILE:
        raise OriginError("ACTIVE_PROFILE_CHANGED")
    historical_meta = deployment["historicalDocumentRegistry"]
    destination = institutional["destination"]
    historical_profile = profiles["profiles"][HISTORICAL_PROFILE]
    institutional_profile = profiles["profiles"][INSTITUTIONAL_PROFILE]
    if (historical_profile["chainId"] != 43113 or institutional_profile["chainId"] != 43113
            or deployment["chainId"] != 43113 or destination["chainId"] != 43113):
        raise OriginError("ORIGIN_UNKNOWN")
    if (destination["contractAddress"] != deployment["contracts"]["DocumentRegistry"]["address"]
            or destination["codeHash"] != historical_meta["codeHash"]
            or destination["contractVersion"] != artifact["contractVersion"]
            or destination["rpcProfileId"] != INSTITUTIONAL_PROFILE
            or destination["deploymentId"] != deployment["deploymentId"]
            or institutional.get("activated") is not False):
        raise OriginError("ORIGIN_UNKNOWN")
    historical = {
        "id": "historical",
        "chainId": historical_profile["chainId"],
        "contractAddress": historical_meta["address"],
        "contractVersion": historical_meta["contractVersion"],
        "abiVersion": destination["abiVersion"],
        "codeHash": historical_meta["codeHash"],
        "rpcProfileId": HISTORICAL_PROFILE,
        "environment": deployment["environment"],
        "registrar": historical_meta["registrar"],
    }
    current = {
        "id": "institutional",
        "deploymentId": destination["deploymentId"],
        "chainId": destination["chainId"],
        "contractAddress": destination["contractAddress"],
        "contractVersion": destination["contractVersion"],
        "abiVersion": destination["abiVersion"],
        "codeHash": destination["codeHash"],
        "rpcProfileId": destination["rpcProfileId"],
        "environment": deployment["environment"],
        "registrar": institutional["registrar"],
    }
    if _address(historical["contractAddress"]) == _address(current["contractAddress"]):
        raise OriginError("ORIGIN_UNKNOWN")
    return {
        "activeProfile": profiles["activeProfile"],
        "historical": historical,
        "institutional": current,
        "byAddress": {
            _address(historical["contractAddress"]): historical,
            _address(current["contractAddress"]): current,
        },
    }


def resolve_origin(destination, catalog=None):
    catalog = catalog or load_catalog()
    if not isinstance(destination, dict):
        raise OriginError("ORIGIN_UNKNOWN")
    if any(key in destination for key in ("rpcUrl", "rpc", "url")):
        raise OriginError("ORIGIN_UNKNOWN")
    try:
        entry = catalog["byAddress"][_address(destination.get("contractAddress"))]
    except (OriginError, KeyError, TypeError) as error:
        raise OriginError("ORIGIN_UNKNOWN") from error
    if destination.get("chainId") != entry["chainId"]:
        raise OriginError("ORIGIN_UNKNOWN")
    for field in ("contractVersion", "abiVersion", "codeHash", "rpcProfileId"):
        if field in destination and destination[field] != entry[field]:
            raise OriginError("ORIGIN_UNKNOWN")
    if entry["id"] == "institutional":
        if destination.get("deploymentId") != entry["deploymentId"]:
            raise OriginError("ORIGIN_UNKNOWN")
        missing = [field for field in DESTINATION_FIELDS if field not in destination]
        if missing:
            raise OriginError("ORIGIN_UNKNOWN")
    elif "deploymentId" in destination:
        if not isinstance(destination["deploymentId"], str) or not destination["deploymentId"]:
            raise OriginError("ORIGIN_UNKNOWN")
    elif any(field not in destination for field in ("chainId", "contractAddress")):
        raise OriginError("ORIGIN_INCOMPLETE")
    return entry


def descriptor_fingerprint():
    digest = sha256()
    for path in (PROFILES, DEPLOYMENT, DOCUMENT_REGISTRY, ARTIFACT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def verify_proof(expected, candidate, proofs_dir=None, runner=subprocess.run, catalog=None):
    catalog = catalog or load_catalog()
    proof_path = Path(proofs_dir or os.environ["FOJASIA_PROOFS"]) / f"{expected['reference']}.json"
    try:
        proof = json.loads(proof_path.read_text())
        if proof["evidence"] != expected:
            return {"status": "not_verifiable", "reason": "EVIDENCE_MISMATCH"}
        origin = resolve_origin(proof["destination"], catalog)
        if not proof["destination"].get("deploymentId"):
            return {"status": "not_verifiable", "reason": "ORIGIN_INCOMPLETE"}
        execution = runner(
            ["node", "src/cli.mjs", "verify", "--evidence", str(proof_path), "--sha256", candidate],
            cwd=GATEWAY, capture_output=True, timeout=18, check=False,
        )
        stdout = execution.stdout.decode() if isinstance(execution.stdout, bytes) else execution.stdout
        if execution.returncode in (0, 2, 3) and stdout:
            result = json.loads(stdout)
            if result.get("status") in {"match", "mismatch", "not_verifiable"}:
                if result.get("contractAddress") and result["contractAddress"].lower() != origin["contractAddress"].lower():
                    return {"status": "not_verifiable", "reason": "ORIGIN_UNKNOWN"}
                result["environment"] = origin["environment"]
                result["rpcProfileId"] = origin["rpcProfileId"]
                result["documentVersion"] = expected["version"]
                result["deploymentKind"] = origin["id"]
                if origin.get("deploymentId"):
                    result["deploymentId"] = origin["deploymentId"]
                elif proof["destination"].get("deploymentId"):
                    result["deploymentId"] = proof["destination"]["deploymentId"]
                return result
        if execution.returncode == 1:
            return {"status": "not_verifiable", "reason": "ORIGIN_UNKNOWN"}
    except OriginError as error:
        return {"status": "not_verifiable", "reason": error.reason}
    except FileNotFoundError:
        return {"status": "not_verifiable", "reason": "EVIDENCE_UNREGISTERED"}
    except subprocess.TimeoutExpired:
        return {"status": "not_verifiable", "reason": "RPC_TIMEOUT"}
    except (OSError, ValueError, KeyError):
        return {"status": "not_verifiable", "reason": "RPC_UNAVAILABLE"}
    return {"status": "not_verifiable", "reason": "RPC_UNAVAILABLE"}
