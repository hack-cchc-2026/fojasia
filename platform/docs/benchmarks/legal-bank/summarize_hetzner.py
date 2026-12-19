"""Export only benchmark metrics. Do not export model answers or corpus text."""
import json
from pathlib import Path
from statistics import median
import sys

root = Path(sys.argv[1])
report = json.loads((root / "benchmark/result.json").read_text())
lock = json.loads((root / "benchmark/hetzner-assets.json").read_text())
assert report["environment"] == "disposable hetzner"
assert report["attempted"] == 10 and report["tamperedCitationsDenied"] == 26 and report["distinctScopeDenied"]
assert report["localModel"] == {"model": lock["model"], "image": lock["image"]}
statuses = {"review_required", "abstained", "error"}
cases = []
for number, case in enumerate(report["results"], 1):
    assert case["id"] == f"RAG-{number:02d}"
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
        "fallbackCompleteSources": expected <= fallback if number <= 8 else None,
        "model": status,
        "modelCompleteSources": expected <= actual if number <= 8 else None,
        "modelDistinctCitedSources": len(actual),
        "retrievalMs": case["latencyMs"],
        "modelMs": case.get("generationLatencyMs"),
    })

before, after = (json.loads((root / f"status-{phase}.json").read_text()) for phase in ("before", "after"))
assert before["status"] == after["status"] == "ok" and before["revision"] == after["revision"]
model_times = [case["modelMs"] for case in cases if case["modelMs"] is not None]
print(json.dumps({
    "host": "fojasia-mvp-app-01", "model": "Qwen2.5-1.5B-Instruct Q4_K_M",
    "runtimeRevision": after["revision"], "bankLockSha256": report["lockSha256"],
    "documents": len(report["sourceChunks"]), "fragments": sum(report["sourceChunks"].values()),
    "changedCitationsDenied": report["tamperedCitationsDenied"], "otherCaseDenied": report["distinctScopeDenied"],
    "validModelOutputs": sum(case["model"] != "error" for case in cases),
    "completePositiveModelCases": sum(bool(case["modelCompleteSources"]) for case in cases[:8]),
    "completePositiveFallbackCases": sum(bool(case["fallbackCompleteSources"]) for case in cases[:8]),
    "modelNegativeAbstentions": sum(case["model"] == "abstained" for case in cases[8:]),
    "fallbackNegativeAbstentions": sum(case["fallback"] == "abstained" for case in cases[8:]),
    "medianRetrievalMs": round(median(case["retrievalMs"] for case in cases), 3),
    "medianModelMs": round(median(model_times), 3) if model_times else None,
    "publicHealthyBeforeAndAfter": True, "publicModelPort": False, "cases": cases,
}, indent=2))
