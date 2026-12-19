"""Apply the existing LangChain output guard to the offline candidate runs."""

import json
from pathlib import Path
from unicodedata import normalize

from fojasia_rag.langchain_adapter import run_chain


root = Path("/run/benchmark")
report = json.loads((root / "retrieval.json").read_text())
model = json.loads((root / "inference.json").read_text())
for record in report["results"]:
    original_citations = record["citations"]
    request = record.pop("inferenceInput", None)
    record["fallback"] = {key: record.pop(key) for key in ("status", "answer", "generationMode") if key in record}
    if request is None:
        continue
    record["question"] = request["question"]
    generated = model["results"][record["id"]]
    record["generationLatencyMs"] = generated["latencyMs"]
    record["responseOrigin"] = generated.get("responseOrigin", "model")
    if generated.get("decisionReason"):
        record["decisionReason"] = generated["decisionReason"]
    record["verifiedClaims"] = generated.get("verifiedClaims", 0)
    record["serverAbstention"] = generated.get("serverAbstention", False)
    record["sourceCompletionAttempted"] = generated.get("sourceCompletionAttempted", False)
    if "error" in generated:
        record["generationError"] = generated["error"]
        continue
    evidence = [part | citation for part, citation in zip(request["evidence"], original_citations, strict=True)]
    excerpts = {part["citationId"]: " ".join(normalize("NFC", part["quote"]).split()) for part in evidence}
    claim_evidence = generated.get("claimEvidence", [])
    if any(claim["excerpt"] not in excerpts.get(claim["citationId"], "") for claim in claim_evidence):
        record["generationError"] = "generation_failed_excerpt_guard"
        record["verifiedClaims"] = 0
        continue
    try:
        result = run_chain(
            request["question"], lambda _: {"citations": evidence, "externalExecutionAllowed": False},
            generator=lambda _: generated["raw"],
        )
    except ValueError:
        record["generationError"] = "generation_failed_output_guard"
    else:
        record["generation"] = {key: result[key] for key in ("status", "answer", "generationMode")}
        record["generation"]["citations"] = [
            {key: part[key] for key in ("citationId", "source", "version", "page", "chunkSha256")}
            for part in result["citations"]
        ]
        assert result["humanReviewRequired"] and not result["externalExecutionAllowed"]
        record["generation"]["claimEvidence"] = claim_evidence
report["localModel"] = {"image": model["image"], "model": model["model"]}
print(json.dumps(report, ensure_ascii=False))
