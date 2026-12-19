"""Run the original #112 questions against the installed retriever in a disposable DB."""
import argparse
import csv
from dataclasses import replace
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
from time import perf_counter

import psycopg
from pypdf import PdfReader

from fojasia_ingest.core import chunks
from fojasia_rag.assets import MODEL, checked
from fojasia_rag.core import Query, RetrievalError
from fojasia_rag.embedding import E5Onnx
from fojasia_rag.langchain_adapter import run_chain
from legal_candidate import PASSAGES, fragment, plan, review_context
from legal_profile import citation, retrieve_approved
from runtime.rag_retrieval import retrieve_document

SCOPE = ("legal-bank-test", "original-ten")
REVISION = MODEL["revision"]
ROOT = Path("/run/benchmark")
CACHE = Path("/run/dataset")
MANIFEST = ROOT / "legal-sources.json"


class CatalogText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.excluded = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"head", "script", "style"}:
            self.excluded += 1

    def handle_endtag(self, tag):
        if tag in {"head", "script", "style"}:
            self.excluded -= 1

    def handle_data(self, data):
        if not self.excluded and data.strip():
            self.parts.append(" ".join(data.split()))


def source_chunks(source, curated=None):
    path = checked(CACHE / source["file"], source["sha256"], source["bytes"])
    if source["file"].endswith(".html"):
        parser = CatalogText()
        parser.feed(path.read_bytes().decode(source["encoding"]))
        texts = [(1, "\n\n".join(parser.parts))]
    else:
        pdf = PdfReader(path, strict=True)
        texts = [(page, pdf.pages[page - 1].extract_text()) for page in source["pages"]]
    fragments = []
    for page, raw in texts:
        body = raw.replace("\r\n", "\n").replace("\r", "\n")
        page_hash = hashlib.sha256(body.encode()).hexdigest()
        fragments.extend((page, page_hash, part) for part in chunks(body))
        for topic, passage in PASSAGES.items():
            if curated is not None and (passage.source, passage.page) == (source["id"], page):
                pinned = fragment(body, page_hash, passage)
                curated[topic] = pinned[2]["sha256"]
                fragments.append(pinned)
    return fragments


def index(admin, copies, lock, provider, bank, review):
    approvals = {row["id_fuente"]: row for row in csv.DictReader(review.decode("utf-8-sig").splitlines())}
    required = {source for case in bank for source in case["sourceIds"]}
    assert required == {source["id"] for source in lock["sources"]}
    assert all(approvals[key]["decision"] == "ACEPTADO" for key in required)
    updated = admin.execute(
        "UPDATE pre_rag.principals SET tenant=%s,case_id=%s WHERE role_name='cn00_reader'", SCOPE
    )
    assert updated.rowcount == 1
    source_counts = {}
    for source in lock["sources"]:
        known_hash = approvals[source["id"]]["sha256"]
        assert not known_hash or known_hash == source["sha256"]
        fragments = copies[source["id"]]
        admin.execute(
            """INSERT INTO pre_rag.sources(tenant,case_id,source,version,drive_url,official_url,
                legal_review,valid_from,valid_until,parser_version,model_revision)
                VALUES (%s,%s,%s,%s,%s,%s,'validated',statement_timestamp()-interval '1 day',
                statement_timestamp()+interval '1 day',%s,%s)""",
            (*SCOPE, source["id"], source["sha256"], source.get("driveUrl") or "",
             source["officialUrl"], "legal-review-pages-v1", REVISION),
        )
        sequence = 0
        for offset in range(0, len(fragments), 2):
            batch = fragments[offset:offset + 2]
            vectors = provider.encode([fragment["text"] for _, _, fragment in batch])
            for (page, page_hash, fragment), vector in zip(batch, vectors, strict=True):
                admin.execute(
                    "INSERT INTO pre_rag.chunks VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::vector,DEFAULT)",
                    (*SCOPE, source["id"], source["sha256"], sequence, page, fragment["start"],
                     fragment["end"], fragment["text"], page_hash, fragment["sha256"], json.dumps(vector)),
                )
                sequence += 1
        source_counts[source["id"]] = sequence
    admin.execute("ANALYZE pre_rag.sources")
    admin.execute("ANALYZE pre_rag.chunks")
    pg, pgvector = admin.execute(
        "SELECT current_setting('server_version'), extversion FROM pg_extension WHERE extname='vector'"
    ).fetchone()
    return {"postgresql": pg, "pgvector": pgvector, "sourceChunks": source_counts}


def verify_citation_controls(sources, copies, fragments):
    linked = next(source for source in sources.values() if source.get("driveUrl"))
    archived = next(source for source in sources.values() if not source.get("driveUrl"))
    query = Query(*SCOPE, "Verificar cita", purpose="legal_assertion")
    for source in (linked, archived):
        page, page_hash, part = copies[source["id"]][0]
        row = (*SCOPE, source["id"], source["sha256"], source.get("driveUrl", ""), source["officialUrl"],
               page, page_hash, part["start"], part["end"], part["text"], part["sha256"],
               "validated", REVISION, 1, 1, 0.01)
        result = citation(query, row, sources, fragments, REVISION)
        assert result["officialUrl"] == source["officialUrl"]
        assert result.get("driveUrl") == source.get("driveUrl")
        tampered = {
            0: "other-tenant", 1: "other-case", 2: "unapproved-source", 3: "0" * 64,
            4: "https://drive.google.com/file/d/other/view", 5: "https://www.bcn.cl/other",
            6: 10000, 7: "0" * 64, 8: part["start"] + 1,
            10: "texto sustituido", 11: "0" * 64, 12: "pending", 13: "0" * 40,
        }
        for index, value in tampered.items():
            mutated = list(row)
            mutated[index] = value
            try:
                citation(query, mutated, sources, fragments, REVISION)
            except RetrievalError:
                continue
            raise AssertionError(f"Tampered citation was accepted at field {index}")
    return len(tampered) * 2


def evaluate(reader, bank, provider, fetch, *, include_evidence=False):
    reports = []
    for entry in bank:
        query = Query(*SCOPE, entry["query"], purpose="legal_assertion", top_k=5)
        started = perf_counter()
        embedding, = provider.encode([query.text], query=True)
        record = {"id": entry["id"], "expectedSources": entry["sourceIds"],
                  "expectedOutcome": entry.get("expectedOutcome", "review_required")}
        try:
            retrieval = fetch(reader, query, embedding)
            result = run_chain(query.text, lambda _: retrieval)
        except RetrievalError as exc:
            assert re.fullmatch("[a-z_]+", str(exc))
            record.update({"status": "error", "code": str(exc), "citations": []})
        else:
            assert result["externalExecutionAllowed"] is False and result["legalValidityVerified"] is False
            record.update({"status": result["status"], "answer": result["answer"],
                           "generationMode": result["generationMode"], "citations": [
                               {key: cite[key] for key in ("source", "version", "page", "chunkSha256")}
                               for cite in result["citations"]]})
            if include_evidence:
                record["inferenceInput"] = {
                    "question": query.text,
                    "evidence": [{key: cite[key] for key in ("citationId", "quote")} for cite in result["citations"]],
                }
                if "grounded" in retrieval:
                    for item, cite in zip(record["inferenceInput"]["evidence"], result["citations"], strict=True):
                        item.update(label=cite["label"], source=cite["source"])
                    record["inferenceInput"]["grounded"] = True
                    record["decisionReason"] = retrieval["grounded"]
                    if retrieval["grounded"]:
                        record["inferenceInput"]["abstentionReason"] = retrieval["grounded"]
                        record["reviewInstruction"] = retrieval.get("reviewInstruction")
                        record["reviewReferences"] = [
                            {key: cite[key] for key in ("source", "version", "page", "chunkSha256")}
                            for cite in retrieval.get("reviewReferences", [])
                        ]
        record["latencyMs"] = round((perf_counter() - started) * 1000, 3)
        reports.append(record)
    try:
        query = Query(SCOPE[0], "other-case", bank[0]["query"], purpose="legal_assertion")
        embedding, = provider.encode([query.text], query=True)
        fetch(reader, query, embedding)
    except RetrievalError as exc:
        assert str(exc) == "unprivileged_scoped_reader_required"
    else:
        raise AssertionError("Unscoped access")
    return reports


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", choices=("cn00", "approved", "candidate"), default="approved")
    parser.add_argument("--include-evidence", action="store_true")
    parser.add_argument("--environment", choices=("lima", "hetzner"), default="lima")
    options = parser.parse_args()
    manifest = MANIFEST.read_bytes()
    lock = json.loads(manifest)
    bank_bytes = (ROOT / "drive-legal-bank.json").read_bytes()
    review = (ROOT / "drive-legal-review-2026-12-11.csv").read_bytes()
    assert hashlib.sha256(bank_bytes).hexdigest() == lock["bankSha256"]
    assert hashlib.sha256(review).hexdigest() == lock["reviewSha256"]
    bank = json.loads(bank_bytes)["cases"]
    assert [entry["id"] for entry in bank] == [f"RAG-{index:02}" for index in range(1, 11)]
    for entry in bank[-2:]:
        entry["expectedOutcome"] = "abstained"
    if options.profile == "candidate":
        bank += json.loads((ROOT / "rephrased.json").read_text())
    config = Path(os.environ["FOJASIA_CONFIG"])
    dsn = {"host": "db", "dbname": "fojasia", "connect_timeout": 3}
    provider = E5Onnx(CACHE)
    sources = {source["id"]: source for source in lock["sources"]}
    curated = {} if options.profile == "candidate" else None
    copies = {key: source_chunks(source, curated) for key, source in sources.items()}
    if curated is not None:
        assert set(curated) == set(PASSAGES)
    fragments = {
        key: {(page, page_hash, part["start"], part["end"], part["sha256"]) for page, page_hash, part in parts}
        for key, parts in copies.items()
    }
    controls = 0
    if options.profile != "cn00":
        controls = verify_citation_controls(sources, copies, fragments)
        def fetch(connection, query, embedding):
            if curated is None:
                return retrieve_approved(connection, query, embedding, model=REVISION, sources=sources, fragments=fragments)

            def passages_for(topics):
                found = []
                for topic in topics:
                    passage = PASSAGES[topic]
                    result = retrieve_approved(
                        connection, replace(query, source=passage.source, top_k=1), embedding,
                        model=REVISION, sources=sources, fragments=fragments, passage=curated[topic],
                    )
                    if result["citations"]:
                        found.append(result["citations"][0] | {"label": passage.label})
                return found

            passages, reason = plan(query.text)
            if reason:
                context_topics, instruction = review_context(query.text, reason)
                return {"citations": [], "externalExecutionAllowed": False, "grounded": reason,
                        "reviewInstruction": instruction, "reviewReferences": passages_for(context_topics)}
            candidates = passages_for(passages)
            if len(candidates) != len(passages):
                return {"citations": [], "externalExecutionAllowed": False, "grounded": "missing_approved_passage"}
            return {"citations": candidates, "externalExecutionAllowed": False, "grounded": None}
    else:
        def fetch(connection, query, embedding):
            return retrieve_document(connection, query, embedding, model_revision=REVISION)
    admin_password = Path("/run/fojasia-postgres").read_text().strip()
    with psycopg.connect(**dsn, user="postgres", password=admin_password) as admin:
        metrics = index(admin, copies, lock, provider, bank, review)
    with psycopg.connect(**dsn, user="cn00_reader", password=(config / "cn00_reader").read_text().strip()) as reader:
        reports = evaluate(reader, bank, provider, fetch, include_evidence=options.include_evidence)
        if options.profile == "candidate" and options.environment == "hetzner":
            fiscal = next(entry["query"] for entry in bank if entry["id"] == "RAG-04")
            with psycopg.connect(**dsn, user="postgres", password=admin_password, autocommit=True) as admin:
                for case_id, source in (("MISSING-SII", "INST-04"), ("MISSING-REGISTRY", "LEG-01")):
                    update = "UPDATE pre_rag.sources SET revoked=%s WHERE tenant=%s AND case_id=%s AND source=%s"
                    revoked = admin.execute(update, (True, *SCOPE, source))
                    assert revoked.rowcount == 1
                    try:
                        withheld = [{"id": case_id, "query": fiscal, "sourceIds": [], "expectedOutcome": "abstained"}]
                        reports.extend(evaluate(reader, withheld, provider, fetch, include_evidence=options.include_evidence))
                    finally:
                        restored = admin.execute(update, (False, *SCOPE, source))
                        assert restored.rowcount == 1
    print(json.dumps({"environment": f"disposable {options.environment}", "profile": options.profile, "modelRevision": REVISION,
                      "lockSha256": hashlib.sha256(manifest).hexdigest(), **metrics,
                      "distinctScopeDenied": True, "tamperedCitationsDenied": controls, "attempted": len(reports),
                      "results": reports}, ensure_ascii=False))


if __name__ == "__main__":
    main()
