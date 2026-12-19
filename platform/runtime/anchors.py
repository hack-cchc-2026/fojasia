"""Export only the approved CN-00 synthetic anchor requests for the local signer."""

import json
from uuid import uuid5

from .server import CASE, ORG, anchor_evidence, db, latest_document, latest_review


def make_request(evidence, event_id):
    key = uuid5(CASE, evidence["reference"])
    return {
        "schemaVersion": "1.0.0", "operationId": str(key), "idempotencyKey": str(key),
        "sourceEventId": str(event_id), "correlationId": str(key),
        "scope": {"organizationId": str(ORG), "expedienteId": str(CASE)}, "evidence": evidence,
    }


def requests():
    with db("cn00_api") as conn:
        review = latest_review(conn)
        doc = latest_document(conn)
        if not review or not doc or not review["manifest_sha256"]:
            raise SystemExit("El expediente debe tener recepción y revisión registradas.")
        snapshot = conn.execute(
            """SELECT d.decision,e.id FROM fojas.approval_request a
               JOIN fojas.approval_decision d ON d.approval_id=a.id
               JOIN fojas.workflow_event e ON e.document_version_id=a.document_version_id
               WHERE a.organization_id=%s AND a.expediente_id=%s AND a.id=%s
               AND a.document_version_id=%s AND e.event_type='document.received'""",
            (ORG, CASE, review["approval_id"], doc["id"]),
        ).fetchone()
        if not snapshot or snapshot["decision"] != "approve":
            raise SystemExit("Falta el vínculo con la aprobación y el documento original.")
    return [
        make_request(anchor_evidence("document_version", doc["id"], doc["sha256"], doc["version"]), snapshot["id"]),
        make_request(anchor_evidence("manifest", review["approval_id"], review["manifest_sha256"]), review["approval_id"]),
    ]


if __name__ == "__main__":
    print(json.dumps(requests(), indent=2))
