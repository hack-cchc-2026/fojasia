"""Compare retrieval on public, version-locked fixtures in a disposable database."""
from dataclasses import replace
import json
import os
from pathlib import Path
from statistics import mean, median
from time import perf_counter

import psycopg

from fojasia_rag.assets import MODEL
from fojasia_rag.core import Query, RetrievalError
from fojasia_rag.dataset import index
from fojasia_rag.embedding import E5Onnx
from fojasia_rag.store import retrieve
from runtime.rag_retrieval import retrieve_document

TENANT, CASE = "dataset-benchmark", "case-a"
REVISION = MODEL["revision"]
OLD_VERSION = "0" * 64
REQUEST = "minvu-5-1-solicitud-cip"
REQUEST_TEXT = "¿Dónde encuentro el formulario para pedir el CIP?"
HOLDOUT = (
    (REQUEST_TEXT, REQUEST),
    ("Necesito presentar una solicitud de certificado de informaciones previas", REQUEST),
    ("Quiero ver un modelo de un CIP ya emitido", "minvu-5-2-modelo-cip"),
)


def report(value):
    print(json.dumps(value, ensure_ascii=False), flush=True)


def load_fixture(admin, lock, cache, provider):
    cursor = admin.execute(
        "UPDATE pre_rag.principals SET tenant=%s,case_id=%s WHERE role_name='cn00_reader'",
        (TENANT, CASE),
    )
    assert cursor.rowcount == 1
    extraction = index(admin, lock, cache, provider, tenant=TENANT, case=CASE)
    # Same source and content in other scopes and in a superseded version.
    admin.execute(
        """INSERT INTO pre_rag.sources
        SELECT fixtures.tenant,fixtures.case_id,s.source,coalesce(fixtures.version,s.version),
            s.drive_url,s.official_url,s.legal_review,fixtures.version IS NULL,s.revoked,
            s.valid_from,s.valid_until,s.parser_version,s.model_revision
        FROM pre_rag.sources s CROSS JOIN
          (VALUES (%s,%s,%s),(%s,'case-b',NULL),('other-tenant',%s,NULL))
            AS fixtures(tenant,case_id,version)
        WHERE s.tenant=%s AND s.case_id=%s AND s.source=%s""",
        (TENANT, CASE, OLD_VERSION, TENANT, CASE, TENANT, CASE, REQUEST),
    )
    admin.execute(
        """INSERT INTO pre_rag.chunks (tenant,case_id,source,version,ordinal,page,start_offset,
            end_offset,content,page_sha256,content_sha256,embedding)
        SELECT s.tenant,s.case_id,c.source,s.version,c.ordinal,c.page,c.start_offset,
            c.end_offset,c.content,c.page_sha256,c.content_sha256,c.embedding
        FROM pre_rag.chunks c JOIN pre_rag.sources s ON s.source=c.source
        WHERE c.tenant=%s AND c.case_id=%s AND c.source=%s AND c.version<>%s
          AND (s.tenant,s.case_id,s.version)<>(c.tenant,c.case_id,c.version)""",
        (TENANT, CASE, REQUEST, OLD_VERSION),
    )
    admin.execute("ANALYZE pre_rag.sources")
    admin.execute("ANALYZE pre_rag.chunks")
    pg, vector = admin.execute(
        "SELECT current_setting('server_version'), extversion FROM pg_extension WHERE extname='vector'"
    ).fetchone()
    report({
        "postgresql": pg, "pgvector": vector, "modelRevision": REVISION,
        "documents": len(extraction), "chunks": sum(item["chunks"] for item in extraction),
        "pagesWithoutText": {item["source"]: len(item["pagesWithoutText"])
                             for item in extraction if item["pagesWithoutText"]},
    })


def collect(reader, cases):
    methods = {"baseline": retrieve, "candidate": retrieve_document}
    results = {key: [fetch(reader, query, vector, model_revision=REVISION)
                     for query, vector in cases] for key, fetch in methods.items()}
    elapsed = {key: [] for key in methods}
    for iteration in range(12):
        order = list(methods.items())
        if iteration % 2:
            order.reverse()
        for query, vector in cases:
            for key, fetch in order:
                started = perf_counter()
                fetch(reader, query, vector, model_revision=REVISION)
                elapsed[key].append((perf_counter() - started) * 1000)
    return results, elapsed


def scores(results, queries, elapsed):
    ranks = []
    abstentions = []
    for result, entry in zip(results, queries):
        if entry["expectedSource"]:
            sources = [citation["source"] for citation in result["citations"]]
            ranks.append(sources.index(entry["expectedSource"]) + 1
                         if entry["expectedSource"] in sources else 0)
        elif result["status"] == "abstained":
            abstentions.append(entry["id"])
    times = sorted(elapsed)
    return {
        "hitsAt3": sum(rank > 0 for rank in ranks),
        "relevantQueries": len(ranks),
        "mrrAt3": round(mean(1 / rank if rank else 0 for rank in ranks), 3),
        "abstentions": abstentions,
        "p50Ms": round(median(times), 3),
        "p95Ms": round(times[(95 * len(times) + 99) // 100 - 1], 3),
    }


def verify_controls(reader, query, vector):
    def fetch(search):
        return retrieve_document(reader, search, vector, model_revision=REVISION)

    assert fetch(replace(query, purpose="legal_assertion"))["status"] == "abstained"
    assert fetch(replace(query, source="missing-source"))["status"] == "abstained"
    assert fetch(replace(query, source="minvu-ddu-520"))["status"] == "abstained"
    assert fetch(replace(query, source=REQUEST)) == fetch(query)
    ambiguous = replace(query, text="¿Cuál es la diferencia entre la solicitud y el modelo del CIP?")
    assert fetch(ambiguous) == retrieve(reader, ambiguous, vector, model_revision=REVISION)
    assert fetch(replace(query, source="minvu-5-2-modelo-cip")) == retrieve(
        reader, replace(query, source="minvu-5-2-modelo-cip"), vector, model_revision=REVISION
    )
    for wrong_scope in (replace(query, case="case-b"), replace(query, tenant="other-tenant")):
        try:
            fetch(wrong_scope)
        except RetrievalError as exc:
            assert str(exc) == "unprivileged_scoped_reader_required"
        else:
            raise AssertionError("Accepted a different case or tenant")
    assert reader.execute(
        "SELECT DISTINCT tenant,case_id FROM pre_rag.chunks"
    ).fetchall() == [(TENANT, CASE)]
    reader.rollback()


def main():
    root, cache = Path("/run/benchmark"), Path("/run/dataset")
    lock = json.loads((root / "drive-corpus.lock.json").read_text())
    queries = json.loads((root / "drive-queries.json").read_text())["queries"]
    config = Path(os.environ["FOJASIA_CONFIG"])
    dsn = {"host": "db", "dbname": "fojasia", "connect_timeout": 3}
    provider = E5Onnx(cache)
    with psycopg.connect(**dsn, user="postgres", password=Path("/run/fojasia-postgres").read_text().strip()) as admin:
        load_fixture(admin, lock, cache, provider)
    cases = [
        (Query(TENANT, CASE, entry["text"], purpose=entry["purpose"], source=entry.get("source")),
         provider.encode([entry["text"]], query=True)[0])
        for entry in queries
    ]
    holdout = [(Query(TENANT, CASE, question), provider.encode([question], query=True)[0])
               for question, _ in HOLDOUT]
    with psycopg.connect(**dsn, user="cn00_reader", password=(config / "cn00_reader").read_text().strip()) as reader:
        results, elapsed = collect(reader, cases)
        candidate = results["candidate"]
        baseline = results["baseline"]
        for key, values in results.items():
            report({"method": key, **scores(values, queries, elapsed[key])})
        expected_versions = {source["id"]: source["sha256"] for source in lock["sources"]}
        for index_, (entry, result) in enumerate(zip(queries, candidate)):
            assert result["status"] == entry["expectedStatus"], entry["id"]
            assert result["legalValidityVerified"] is False and result["humanReviewRequired"] is True
            assert all(c["version"] == expected_versions[c["source"]] and c["legalReview"] == "pending"
                       and c["page"] >= 1 and c["quote"] for c in result["citations"])
            if entry["id"] == "Q02":
                assert result["citations"][0]["source"] == REQUEST
            else:
                assert result == baseline[index_], entry["id"]
        for (query, vector), (_, source) in zip(holdout, HOLDOUT):
            result = retrieve_document(reader, query, vector, model_revision=REVISION)
            assert result["citations"][0]["source"] == source
        verify_controls(reader, *holdout[0])
        report({"holdoutPassed": len(holdout), "citationAndIsolationChecks": "passed"})


if __name__ == "__main__":
    main()
