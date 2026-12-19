"""Test helper for mocked evidence HTTP. Not part of the production runtime."""

import json
import re
from pathlib import Path
import sys

PLATFORM = Path(__file__).resolve().parents[1]
if str(PLATFORM) not in sys.path:
    sys.path.insert(0, str(PLATFORM))

from runtime.deployments import verify_proof

SHA256 = re.compile(r"^[0-9a-f]{64}$")
READ_ROLES = frozenset({"gestor", "aprobador", "profesional"})


class HttpError(Exception):
    def __init__(self, status, code):
        super().__init__(code)
        self.status = status
        self.code = code


def authenticate(authorization, principals):
    if not authorization or not authorization.startswith("Bearer "):
        raise HttpError(401, "invalid_credential")
    token = authorization[7:].strip()
    actor = principals.get(token)
    if not actor:
        raise HttpError(401, "invalid_credential")
    return actor


def require_case_read(actor):
    if actor.get("role") not in READ_ROLES or actor.get("case") != "FJ-0001":
        raise HttpError(403, "forbidden")
    return actor


def parse_verify_body(raw):
    try:
        body = json.loads(raw or b"{}")
    except json.JSONDecodeError as error:
        raise HttpError(422, "invalid_input") from error
    if not isinstance(body, dict) or set(body) != {"sha256"} or not SHA256.fullmatch(str(body.get("sha256", ""))):
        raise HttpError(422, "invalid_input")
    return body["sha256"]


def read_evidence(actor, expected, proofs_dir, runner=None):
    require_case_read(actor)
    kwargs = {"proofs_dir": proofs_dir}
    if runner:
        kwargs["runner"] = runner
    return {
        "status": "received",
        "document": {"version": expected["version"], "sha256": expected["sha256"]},
        "verification": verify_proof(expected, expected["sha256"], **kwargs),
        "fixture": "fia-080-http-test",
    }


def verify_candidate(actor, expected, candidate, proofs_dir, runner=None):
    require_case_read(actor)
    kwargs = {"proofs_dir": proofs_dir}
    if runner:
        kwargs["runner"] = runner
    return verify_proof(expected, candidate, **kwargs)
