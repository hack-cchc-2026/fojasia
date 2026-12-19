"""Run the FIA-028 synthetic benchmark from inside the CN-00 API container."""

from hashlib import sha256
from http.client import HTTPConnection, HTTPException
import json
from time import perf_counter

from runtime.server import CASE, load_secret


SOURCE = "cn00-inscripcion"
VERSION = "d9559e571666580212495d473ff8c3ab9a0da270b42d61cc223b489404697385"
MODEL = "542340bd6e737e49e943e477eadaf43d1ccde610"
CASES = (
    ("SYN-01", "certificado", "review_required"),
    ("SYN-02", "inscripción", "review_required"),
    ("SYN-03", "cotejar el rol", "review_required"),
    ("SYN-04", "propiedad", "review_required"),
    ("SYN-05", "antecedente", "review_required"),
    ("SYN-06", "astronomía", "abstained"),
    ("SYN-07", "meteorología", "abstained"),
    ("SYN-08", "microscopía", "abstained"),
    ("SYN-09", "paleontología", "abstained"),
    ("SYN-10", "cartografía lunar", "abstained"),
)


def request(path, *, headers, question=None):
    connection = HTTPConnection("127.0.0.1", 8080, timeout=10)
    try:
        method = "GET" if question is None else "POST"
        body = None if question is None else json.dumps({"question": question})
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        return response.status, json.loads(response.read(64_000))
    finally:
        connection.close()


def evaluate(case, headers):
    identifier, question, expected = case
    started = perf_counter()
    try:
        code, result = request(f"/v1/expedientes/{CASE}/evidence-query", headers=headers, question=question)
    except (OSError, HTTPException, ValueError):
        code, result = None, {}
    elapsed_ms = round((perf_counter() - started) * 1000, 2)
    if not isinstance(result, dict):
        result = {}
    outcome = result.get("status")
    if outcome not in ("review_required", "abstained"):
        outcome = None
    citations = result.get("citations")
    valid_citation = (
        isinstance(citations, list) and len(citations) == 1 and isinstance(citations[0], dict)
        and citations[0].get("source") == SOURCE and citations[0].get("version") == VERSION
        and citations[0].get("page") == 1 and isinstance(citations[0].get("quote"), str)
        and sha256(citations[0]["quote"].encode()).hexdigest() == VERSION
    )
    guards_verified = (
        result.get("expedienteId") == str(CASE) and result.get("framework") == "langchain-core"
        and result.get("generationMode") == "extractive_fallback_no_llm"
        and result.get("embeddingModelRevision") == MODEL and result.get("humanReviewRequired") is True
        and result.get("legalValidityVerified") is False and result.get("externalExecutionAllowed") is False
    )
    citations_expected = valid_citation if expected == "review_required" else citations == []
    return {
        "case": identifier, "question": question, "expected": expected, "outcome": outcome,
        "httpStatus": code, "latencyMs": elapsed_ms, "guardsVerified": guards_verified,
        "citations": [{"source": SOURCE, "version": VERSION, "page": 1}] if valid_citation else [],
        "passed": code == 200 and outcome == expected and citations_expected and guards_verified,
    }


def main():
    status, health = request("/v1/cn-00/status", headers={})
    if status != 200 or health.get("status") != "ok" or health.get("agent") != "langchain-core":
        raise SystemExit("CN-00 no está disponible para el ensayo sintético")
    headers = {"Authorization": "Bearer " + load_secret("token-profesional"),
               "Content-Type": "application/json"}
    rows = [evaluate(case, headers) for case in CASES]
    print(json.dumps({
        "scope": "synthetic_cn00", "runtimeRevision": health["revision"],
        "expectedModelRevision": MODEL, "expectedGenerationMode": "extractive_fallback_no_llm",
        "passed": sum(row["passed"] for row in rows), "results": rows,
    }, ensure_ascii=False, indent=2))
    return 0 if all(row["passed"] for row in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
