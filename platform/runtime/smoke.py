"""Exercise the integrated HTTP API against the synthetic CN-00 case."""

import json
import hashlib
from os import environ
import sys
import time
import unittest
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

from .server import CASE, load_secret
from .test_institutional import AdapterTests

BASE = environ.get("FOJASIA_SMOKE_URL", "http://127.0.0.1:8080").rstrip("/")
FLOW = "/v1/cn-00"


def request(path, role=None, body=None, *, method="GET", key=None, status=200, pdf=False):
    headers = {"Accept": "application/json"}
    if role:
        headers["Authorization"] = "Bearer " + load_secret("token-" + role)
    if body is not None:
        headers["Content-Type"] = "application/json"
    if key:
        headers["Idempotency-Key"] = str(key)
    data = None if body is None else json.dumps(body).encode()
    try:
        with urlopen(Request(BASE + path, data=data, headers=headers, method=method), timeout=20) as response:
            if response.status != status:
                raise AssertionError((path, response.status, status))
            return response.read() if pdf else json.load(response)
    except HTTPError as error:
        if error.code != status:
            raise AssertionError((path, error.code, status)) from None
        return json.load(error)


def main():
    adapter_checks = unittest.defaultTestLoader.loadTestsFromTestCase(AdapterTests)
    if not unittest.TextTestRunner().run(adapter_checks).wasSuccessful():
        raise AssertionError("El ensayo aislado del adaptador institucional falló")
    manager = "gestor"
    approver = "aprobador"
    reviewer = "profesional"
    if "--wait" in sys.argv:
        for _ in range(30):
            try:
                if request(FLOW + "/status")["status"] == "ok":
                    break
            except (AssertionError, URLError):
                pass
            time.sleep(1)
        else:
            raise AssertionError("La API de prueba no está lista")
    health = request(FLOW + "/status")
    assert health["status"] == "ok" and health["orchestration"] == "langgraph"
    request(FLOW, status=401)
    request(FLOW + "/fuentes/prueba", method="POST", status=401)
    request(FLOW + "/inscripcion", reviewer, method="POST", status=403)
    original = request(FLOW + "/inscripcion", manager, method="POST")
    assert original == request(FLOW + "/inscripcion", manager, method="POST")
    snapshot = request(FLOW, manager)
    assert snapshot["document"]["id"] == original["versionId"]
    if snapshot["browserLookup"]:
        observed = request(FLOW + "/fuentes/prueba", manager, method="POST")
        assert (observed["status"], observed["mode"], observed["amountClp"]) == ("ok", "fixture", 12_345_678)
    else:
        request(FLOW + "/fuentes/prueba", manager, method="POST", status=503)
    request(FLOW + "/propuesta", status=401)
    plan = request(FLOW + "/propuesta", manager)
    assert plan["versionId"] == original["versionId"] and not plan["externalExecutionAllowed"]
    assert plan["citation"]["page"] == 1 and plan["action"] == "request_approval"
    request(FLOW + "/propuesta/bloqueo", status=401)
    blocked = request(FLOW + "/propuesta/bloqueo", manager)
    assert blocked == {"status": "blocked", "reason": "tool_not_allowed",
                       "nextStep": "request_human_approval", "externalExecutionAllowed": False}
    assert request(FLOW, manager) == snapshot
    if not snapshot["approval"] or snapshot["approval"]["status"] != "approved":
        request(FLOW + "/recepcion", manager, method="POST", status=409)
        assert request(FLOW + "/recepcion/evidencia", manager)["status"] == "approval_required"
        key = uuid4()
        proposal = request(FLOW + "/propuesta", manager, method="POST", key=key)
        assert proposal == request(FLOW + "/propuesta", manager, method="POST", key=key)
        decision = f"/v1/expedientes/{CASE}/approvals/{proposal['approvalId']}/decisions"
        body = {"synthetic": True, "decision": "reject", "scopeSha256": proposal["scopeSha256"]}
        request(decision, manager, body, method="POST", key=uuid4(), status=403)
        rejected = request(decision, approver, body, method="POST", key=uuid4())
        assert rejected["status"] == "rejected"
        timeline = request(FLOW, manager)["timeline"]
        event = next(item for item in timeline if item["eventId"] == rejected["eventId"])
        assert event["kind"] == "approval.decided" and event["state"] == "rejected"
        assert event["causeId"] == proposal["eventId"] and event["documentVersion"] == original["version"]
        assert event["destination"] == proposal["destination"] and event["simulated"] and event["role"] == approver
        request(FLOW + "/recepcion", manager, method="POST", status=409)
        proposal = request(FLOW + "/propuesta", manager, method="POST", key=uuid4())
        decision = f"/v1/expedientes/{CASE}/approvals/{proposal['approvalId']}/decisions"
        body = {"synthetic": True, "decision": "approve", "scopeSha256": proposal["scopeSha256"]}
        approved = request(decision, approver, body, method="POST", key=uuid4())
        assert approved["status"] == "approved" and not approved["externalExecutionAllowed"]
        stored = request(FLOW + "/propuesta", approver)["decision"]
        assert stored["approvalId"] == approved["approvalId"] and stored["eventId"] == approved["eventId"]
    assert request(FLOW + "/recepcion", manager, method="POST")["received"]
    request(FLOW + "/recepcion/evidencia", status=401)
    reception = request(FLOW + "/recepcion/evidencia", reviewer)
    assert reception["status"] == "received" and reception["document"]["versionId"] == original["versionId"]
    expected_receipt = "match" if "--fuji" in sys.argv else "not_verifiable"
    assert reception["verification"]["status"] == expected_receipt
    path = f"/v1/expedientes/{CASE}/documents/{original['documentId']}/versions/{original['version']}/content"
    assert request(path, manager, pdf=True).startswith(b"%PDF-1.4\n% FOJASIA-SYNTHETIC\n")
    path = f"/v1/expedientes/{CASE}/evidence-query"
    result = request(path, reviewer, {"question": "certificado"}, method="POST")
    assert result["citations"] and result["status"] == "review_required"
    assert request(path, reviewer, {"question": "astronomía"}, method="POST")["status"] == "abstained"
    request(FLOW + "/revision", manager, {"observation": "Revisión fuera del rol"}, method="POST", status=403)
    manifest = request(FLOW + "/revision", reviewer, {"observation": "Comparé la inscripción y registré el antecedente sintético."}, method="POST")
    reviewed = request(FLOW, reviewer)
    assert reviewed["review"]["manifest_sha256"] == manifest["manifestSha256"]
    assert any(event["role"] == "aprobador" for event in reviewed["timeline"])
    request(FLOW + "/manifiesto", status=401)
    original_manifest = request(FLOW + "/manifiesto", reviewer, pdf=True)
    assert hashlib.sha256(original_manifest).hexdigest() == manifest["manifestSha256"]
    verification = request(FLOW + "/verify", reviewer, {"sha256": manifest["manifestSha256"]}, method="POST")
    if "--fuji" in sys.argv:
        assert verification["status"] == "match" and verification["chainId"] == 43113
        altered = "2" * 64
        assert request(FLOW + "/verify", reviewer, {"sha256": altered}, method="POST")["status"] == "mismatch"
    else:
        assert verification["status"] == "not_verifiable"
    print("CN-00: autenticación, persistencia, rechazo sin efectos, aprobación, original, citas, abstención, revisión y verificación comprobados.")


if __name__ == "__main__":
    main()
