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
assert report["attempted"] == (16 if candidate else 10)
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
for number, original_id in enumerate(("RAG-02", "RAG-03", "RAG-08"), 1):
    SIGNALS[f"REF-{number:02d}"] = SIGNALS[original_id]


def missing_signals(case_id, answer):
    folded = "".join(ch for ch in normalize("NFKD", answer.casefold()) if not 0x300 <= ord(ch) <= 0x36f)
    return sum(not re.search(pattern, folded) for pattern in SIGNALS.get(case_id, ()))


statuses = {"review_required", "abstained", "error"}
cases = []
for number, case in enumerate(report["results"], 1):
    assert case["id"] == (f"RAG-{number:02d}" if number <= 10 else f"REF-{number - 10:02d}")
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
        "generationError": case.get("generationError"),
        "modelDistinctCitedSources": len(actual),
        "retrievalMs": case["latencyMs"],
        "modelMs": case.get("generationLatencyMs"),
    })

before, after = (json.loads((root / f"status-{phase}.json").read_text()) for phase in ("before", "after"))
assert before["status"] == after["status"] == "ok" and before["revision"] == after["revision"]
original, rephrased = cases[:10], cases[10:]
model_times = [case["modelMs"] for case in cases if case["modelMs"] is not None and not case["serverAbstention"]]
print(json.dumps({
    "host": "fojasia-mvp-app-01", "model": "Qwen2.5-1.5B-Instruct Q4_K_M",
    "runtimeRevision": after["revision"], "bankLockSha256": report["lockSha256"],
    "documents": len(report["sourceChunks"]), "fragments": sum(report["sourceChunks"].values()),
    "changedCitationsDenied": report["tamperedCitationsDenied"], "otherCaseDenied": report["distinctScopeDenied"],
    "profile": report["profile"],
    "originalModelCalls": sum(not case["serverAbstention"] for case in original),
    "validModelOutputs": sum(case["model"] != "error" and not case["serverAbstention"] for case in original),
    "validPipelineOutputs": sum(case["model"] != "error" for case in original),
    "rephrasedPassed": sum(case["model"] == case["expectedOutcome"] and case["modelCompleteSources"] is not False for case in rephrased),
    "rephrasedTotal": len(rephrased),
    "positiveModelCasesWithAllSignals": sum(
        case["modelCompleteSources"] and case["missingContentSignals"] == 0 for case in original[:8]
    ) if candidate else None,
    "completePositiveModelCases": sum(bool(case["modelCompleteSources"]) for case in original[:8]),
    "completePositiveFallbackCases": sum(bool(case["fallbackCompleteSources"]) for case in original[:8]),
    "modelNegativeAbstentions": sum(case["model"] == "abstained" for case in original[8:]),
    "fallbackNegativeAbstentions": sum(case["fallback"] == "abstained" for case in original[8:]),
    "medianRetrievalMs": round(median(case["retrievalMs"] for case in cases), 3),
    "medianModelMs": round(median(model_times), 3) if model_times else None,
    "publicHealthyBeforeAndAfter": True, "publicModelPort": False, "cases": cases,
}, indent=2))
