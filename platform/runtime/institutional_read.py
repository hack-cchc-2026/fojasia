"""Read-only institutional contract snapshot. Does not sign or change the active profile."""

import json
from pathlib import Path
import subprocess

GATEWAY = Path(__file__).resolve().parents[2] / "blockchain"


def read_institutional(runner=subprocess.run):
    try:
        execution = runner(
            ["node", "src/observe-institutional.mjs"],
            cwd=GATEWAY, capture_output=True, timeout=20, check=False,
        )
        stdout = execution.stdout.decode() if isinstance(execution.stdout, bytes) else execution.stdout
        if execution.returncode == 0 and stdout:
            snapshot = json.loads(stdout)
            snapshot["classification"] = {
                "participants": "on-chain",
                "documents": "on-chain",
                "case": "on-chain" if snapshot["case"].get("confirmed") else "pending_registration",
                "handoff": "on-chain" if snapshot["handoff"].get("confirmed") else "pending_registration",
                "approval": "on-chain" if snapshot["approval"].get("confirmed") else "pending_registration",
                "manifest": "on-chain" if snapshot["manifest"].get("confirmed") else "pending_registration",
            }
            snapshot["note"] = "El expediente operativo FJ-0001 no está anclado como caso institucional."
            return snapshot
    except (OSError, subprocess.TimeoutExpired, ValueError):
        pass
    return {
        "status": "not_verifiable", "reason": "RPC_UNAVAILABLE", "source": "on-chain",
        "deploymentKind": "institutional",
    }
