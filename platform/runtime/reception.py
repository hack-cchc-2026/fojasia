"""Resolve the exact document version associated with a CN-00 reception."""


def reception_state(case, document, approval, review):
    if not approval or approval["status"] != "approved":
        return "approval_required"
    if (not document or approval["documentId"] != str(document["document_id"])
            or approval["versionId"] != str(document["id"])
            or approval["dataSha256"] != document["sha256"]
            or approval["resultingWorkflowVersion"] != case["workflow_version"]):
        return "scope_changed"
    if not review:
        return "pending_reception"
    if str(review["approval_id"]) != approval["approvalId"]:
        return "scope_changed"
    return "received"
