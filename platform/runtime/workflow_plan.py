"""Prepare the one CN-00 handoff with the scoped FIA-030/035 fallback."""

from dataclasses import asdict
from datetime import datetime, timezone
import json

from .fojasia_agent.guards import Evidence, review_output
from .fojasia_agent.proposals import Catalog, Channel, Context, State, digest


DESTINATION = "synthetic:cn00-cbr"
CATALOG = Catalog([{
    "institution": "cbr-buin", "jurisdiction": "buin",
    "document_type": "dominio-sintetico", "channel": "mock",
    "version": 1, "validation": "validated",
    "validated_at": "2026-12-18T00:00:00+00:00", "valid_until": "2027-01-01T00:00:00+00:00",
    "provenance_ref": "fixture:cn00-cbr", "synthetic": True,
}])


def prepare_plan(case, document, result=None, *, now=None):
    plan = {
        "workflowVersion": case["workflowVersion"], "destination": DESTINATION,
        "mode": "mock", "synthetic": True, "externalExecutionAllowed": False,
        "status": "paused", "reason": "document_required", "responsible": "gestor",
        "action": "register_inscription", "citation": None,
        "versionId": str(document["id"]) if document else None,
    }
    if not document:
        return plan

    context = Context(case["organizationId"], case["id"], "cbr-buin", "buin", "dominio-sintetico", Channel.MOCK)
    source = result["citations"][0] if result["status"] == "review_required" and result["citations"] else None
    evidence = ()
    citations = []
    if source:
        evidence = (Evidence.fixture(context, "urn:fojasia:synthetic:cn00", source["version"], source["quote"]),)
        citations.append({"sourceRef": evidence[0].source_ref, "version": evidence[0].version,
                          "sha256": evidence[0].sha256, "quote": source["quote"][:512]})
    recommended = json.dumps({"recommendation": "propose" if source else "review",
                              "contextDigest": digest(asdict(context)), "confidence": 0, "citations": citations})
    review = review_output(recommended, context=context, catalog=CATALOG, evidence=evidence,
                           at=(now or datetime.now(timezone.utc)).isoformat())
    if review.proposal and review.proposal.state == State.PROPOSED:
        return plan | {"status": "proposed", "reason": "approval_required", "action": "request_approval",
                       "citation": {field: source[field] for field in ("source", "version", "page", "quote")}}
    return plan | {"reason": "insufficient_evidence" if not source else "proposal_unavailable",
                   "action": "review_sources", "responsible": "profesional"}
