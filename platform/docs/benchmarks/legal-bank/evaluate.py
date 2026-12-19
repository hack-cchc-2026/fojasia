"""Run the original #112 questions against the installed retriever in a disposable DB."""
import csv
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


def source_chunks(source):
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
        fragments.extend((page, page_hash, fragment) for fragment in chunks(body))
    return fragments


def index(admin, lock, provider, bank, review):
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
        fragments = source_chunks(source)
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


def evaluate(reader, bank, provider, lock):
    versions = {source["id"]: source["sha256"] for source in lock["sources"]}
    reports = []
    for entry in bank:
        query = Query(*SCOPE, entry["query"], purpose="legal_assertion", top_k=5)
        started = perf_counter()
        vector, = provider.encode([query.text], query=True)
        record = {"id": entry["id"], "expectedSources": entry["sourceIds"]}
        try:
            result = run_chain(query.text, lambda _: retrieve_document(reader, query, vector, model_revision=REVISION))
        except RetrievalError as exc:
            assert re.fullmatch("[a-z_]+", str(exc))
            record.update({"status": "error", "code": str(exc), "citations": []})
        else:
            assert result["externalExecutionAllowed"] is False and result["legalValidityVerified"] is False
            record.update({"status": result["status"], "answer": result["answer"],
                           "generationMode": result["generationMode"], "citations": [
                               {key: cite[key] for key in ("source", "version", "page", "chunkSha256")}
                               for cite in result["citations"]]})
            assert all(cite["version"] == versions[cite["source"]] for cite in result["citations"])
        record["latencyMs"] = round((perf_counter() - started) * 1000, 3)
        reports.append(record)
    try:
        query = Query(SCOPE[0], "other-case", bank[0]["query"], purpose="legal_assertion")
        vector, = provider.encode([query.text], query=True)
        retrieve_document(reader, query, vector, model_revision=REVISION)
    except RetrievalError as exc:
        assert str(exc) == "unprivileged_scoped_reader_required"
    else:
        raise AssertionError("Unscoped access")
    return reports


def main():
    manifest = MANIFEST.read_bytes()
    lock = json.loads(manifest)
    bank_bytes = (ROOT / "drive-legal-bank.json").read_bytes()
    review = (ROOT / "drive-legal-review-2026-12-11.csv").read_bytes()
    assert hashlib.sha256(bank_bytes).hexdigest() == lock["bankSha256"]
    assert hashlib.sha256(review).hexdigest() == lock["reviewSha256"]
    bank = json.loads(bank_bytes)["cases"]
    assert [entry["id"] for entry in bank] == [f"RAG-{index:02}" for index in range(1, 11)]
    config = Path(os.environ["FOJASIA_CONFIG"])
    dsn = {"host": "db", "dbname": "fojasia", "connect_timeout": 3}
    provider = E5Onnx(CACHE)
    with psycopg.connect(**dsn, user="postgres", password=Path("/run/fojasia-postgres").read_text().strip()) as admin:
        metrics = index(admin, lock, provider, bank, review)
    with psycopg.connect(**dsn, user="cn00_reader", password=(config / "cn00_reader").read_text().strip()) as reader:
        reports = evaluate(reader, bank, provider, lock)
    print(json.dumps({"environment": "disposable Lima", "modelRevision": REVISION,
                      "lockSha256": hashlib.sha256(manifest).hexdigest(), **metrics,
                      "distinctScopeDenied": True, "attempted": len(reports),
                      "results": reports}, ensure_ascii=False))


if __name__ == "__main__":
    main()
