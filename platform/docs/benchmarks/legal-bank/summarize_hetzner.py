"""Export only benchmark metrics. Do not export model answers or corpus text."""
import json
from pathlib import Path
import re
from statistics import median
import sys
from unicodedata import normalize

root = Path(sys.argv[1])
report = json.loads((root / "benchmark/result.json").read_text())
lock = json.loads((root / "benchmark/hetzner-assets.json").read_text())
assert report["environment"] == "disposable hetzner"
candidate = report["profile"] == "candidate"
original_ids = [f"RAG-{i:02d}" for i in range(1, 11)]
rephrased_ids = [f"REF-{i:02d}" for i in range(1, 12)] if candidate else []
withheld_ids = ["MISSING-SII", "MISSING-REGISTRY"] if candidate else []
assert [case["id"] for case in report["results"]] == original_ids + rephrased_ids + withheld_ids
assert report["attempted"] == len(report["results"])
assert report["tamperedCitationsDenied"] == 26 and report["distinctScopeDenied"]
assert report["localModel"] == {"model": lock["model"], "image": lock["image"]}
# These benchmark-only signals never enter routing, the prompt, or the output guard.
SIGNALS = {
    "RAG-01": (r"escritura publica", r"inmuebl|bienes raices"),
    "RAG-02": (r"inscrip", r"conservador|registro"),
    "RAG-03": (r"dominio vigente", r"gravamen|hipoteca", r"prohibici"),
    "RAG-04": (r"avaluo|fiscal", r"no (?:acredita|demuestra|prueba)", r"inscrip|registro"),
    "RAG-05": (r"zona|normas urban", r"numero|rol", r"afectac|utilidad publica"),
    "RAG-06": (r"permiso", r"excepc|except|salvo"),
    "RAG-07": (r"hash|huella|integridad", r"escritura|solemnidad", r"inscrip", r"firma"),
    "RAG-08": (r"vialidad", r"municipal|serviu", r"limita|solo|no\s+(?:descarta|demuestra|acredita|cubre)"),
}
for case_id, original_id in {
    "REF-01": "RAG-02", "REF-02": "RAG-03", "REF-03": "RAG-08",
    "REF-07": "RAG-04", "REF-08": "RAG-04", "REF-09": "RAG-06", "REF-10": "RAG-07",
}.items():
    SIGNALS[case_id] = SIGNALS[original_id]


def missing_signals(case_id, answer):
    folded = "".join(ch for ch in normalize("NFKD", answer.casefold()) if not 0x300 <= ord(ch) <= 0x36f)
    return sum(not re.search(pattern, folded) for pattern in SIGNALS.get(case_id, ()))


statuses = {"review_required", "abstained", "error"}
cases = []
for case in report["results"]:
    positive = case["expectedOutcome"] == "review_required"
    generated = case.get("generation", {})
    expected = set(case["expectedSources"])
    actual = {cite["source"] for cite in generated.get("citations", [])}
    fallback = {cite["source"] for cite in case["citations"]}
    fallback_status = case["fallback"].get("status", "error")
    status = generated.get("status", "error")
    assert status in statuses and fallback_status in statuses
    cases.append({
        "id": case["id"],
        "fallback": fallback_status,
        "fallbackCompleteSources": expected <= fallback if positive else None,
        "model": status,
        "modelCompleteSources": expected <= actual if positive else None,
        "expectedOutcome": case["expectedOutcome"],
        "sourceCoverage": "complete" if positive and expected <= fallback else "incomplete" if positive else "none_expected",
        "claimsWithVerbatimExcerpt": case.get("verifiedClaims", 0),
        "missingContentSignals": missing_signals(case["id"], generated.get("answer", "")) if positive and candidate else None,
        "serverAbstention": case.get("serverAbstention", False),
        "sourceCompletionAttempted": case.get("sourceCompletionAttempted", False),
        "decisionReason": case.get("decisionReason"),
        "reviewInstructionPresent": bool(case.get("reviewInstruction")),
        "reviewReferenceSources": sorted({ref["source"] for ref in case.get("reviewReferences", [])}),
        "generationError": case.get("generationError"),
        "modelDistinctCitedSources": len(actual),
        "responseOrigin": case.get("responseOrigin", "model"),
        "retrievalMs": case["latencyMs"],
        "modelMs": case.get("generationLatencyMs"),
    })

before, after = (json.loads((root / f"status-{phase}.json").read_text()) for phase in ("before", "after"))
assert before["status"] == after["status"] == "ok" and before["revision"] == after["revision"]
original, rephrased = cases[:10], cases[10:10 + len(rephrased_ids)]
withheld = cases[10 + len(rephrased_ids):]
fiscal_ids = {"RAG-04", "REF-07", "REF-08"} if candidate else set()
fiscal = [case for case in cases if case["id"] in fiscal_ids]
model_times = [case["modelMs"] for case in cases if case["modelMs"] is not None and case["responseOrigin"] == "model"]
if sys.argv[2:] == ["--private-review"]:
    # Keep just the guarded drafts and associated evidence for the ten original cases.
    review_cases = [{key: record[key] for key in (
        "id", "question", "expectedOutcome", "generation", "responseOrigin", "decisionReason",
        "reviewInstruction", "reviewReferences", "generationError",
    ) if key in record} for record in report["results"][:10]]
    with (root / "legal-review.json").open("x", encoding="utf-8") as stream:
        json.dump({"bankLockSha256": report["lockSha256"], "cases": review_cases}, stream, ensure_ascii=False, indent=2)
print(json.dumps({
    "host": "fojasia-mvp-app-01", "model": "Qwen2.5-1.5B-Instruct Q4_K_M",
    "runtimeRevision": after["revision"], "bankLockSha256": report["lockSha256"],
    "documents": len(report["sourceChunks"]), "fragments": sum(report["sourceChunks"].values()),
    "changedCitationsDenied": report["tamperedCitationsDenied"], "otherCaseDenied": report["distinctScopeDenied"],
    "profile": report["profile"],
    "originalModelCalls": sum(case["responseOrigin"] == "model" for case in original),
    "validModelOutputs": sum(case["model"] != "error" and case["responseOrigin"] == "model" for case in original),
    "validPipelineOutputs": sum(case["model"] != "error" for case in original),
    "rephrasedPassed": sum(case["model"] == case["expectedOutcome"] and case["modelCompleteSources"] is not False for case in rephrased),
    "rephrasedTotal": len(rephrased),
    "rephrasedPositiveResponsesWithAllSignals": sum(
        case["modelCompleteSources"] is True and case["missingContentSignals"] == 0 for case in rephrased
    ),
    "rephrasedPositiveCases": sum(case["expectedOutcome"] == "review_required" for case in rephrased),
    "fiscalRegistryPasses": sum(
        case["responseOrigin"] == "fiscal_registry_comparison" and case["modelCompleteSources"]
        and case["claimsWithVerbatimExcerpt"] == 2 and case["missingContentSignals"] == 0 for case in fiscal
    ),
    "fiscalRegistryCases": len(fiscal),
    "missingSourceAbstentions": sum(
        case["model"] == "abstained" and case["decisionReason"] == "missing_approved_passage"
        and case["modelDistinctCitedSources"] == 0 for case in withheld
    ),
    "missingSourceCases": len(withheld),
    "positiveResponsesWithAllSignals": sum(
        case["modelCompleteSources"] and case["missingContentSignals"] == 0 for case in original[:8]
    ) if candidate else None,
    "completePositiveResponseCases": sum(bool(case["modelCompleteSources"]) for case in original[:8]),
    "completePositiveFallbackCases": sum(bool(case["fallbackCompleteSources"]) for case in original[:8]),
    "modelNegativeAbstentions": sum(case["model"] == "abstained" for case in original[8:]),
    "fallbackNegativeAbstentions": sum(case["fallback"] == "abstained" for case in original[8:]),
    "medianRetrievalMs": round(median(case["retrievalMs"] for case in cases), 3),
    "medianModelMs": round(median(model_times), 3) if model_times else None,
    "publicHealthyBeforeAndAfter": True, "publicModelPort": False, "cases": cases,
}, indent=2))
