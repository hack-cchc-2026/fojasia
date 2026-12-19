"""Apply the existing LangChain output guard to the offline candidate runs."""

import json
from pathlib import Path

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
    generated = model["results"][record["id"]]
    record["generationLatencyMs"] = generated["latencyMs"]
    record["verifiedClaims"] = generated.get("verifiedClaims", 0)
    record["serverAbstention"] = generated.get("serverAbstention", False)
    if "error" in generated:
        record["generationError"] = generated["error"]
        continue
    evidence = [part | citation for part, citation in zip(request["evidence"], original_citations, strict=True)]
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
            {key: part[key] for key in ("source", "version", "page", "chunkSha256")}
            for part in result["citations"]
        ]
        assert result["humanReviewRequired"] and not result["externalExecutionAllowed"]
report["localModel"] = {"image": model["image"], "model": model["model"]}
print(json.dumps(report, ensure_ascii=False))
