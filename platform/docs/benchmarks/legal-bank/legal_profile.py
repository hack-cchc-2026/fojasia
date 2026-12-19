"""Scoped, read-only citation profile for the isolated legal-bank evaluation."""

import hashlib
import json

from fojasia_rag.core import RetrievalError, digest, vector
from fojasia_rag.store import SQL, lexical_query


def citation(query, row, sources, fragments, model, *, full_excerpt=False):
    tenant, case, source_id, version, drive, official, page, page_hash, start, end, content, chunk_hash, review, revision, _, _, _ = row
    if (tenant, case) != (query.tenant, query.case) or (query.source and query.source != source_id):
        raise RetrievalError("citation_out_of_scope")
    source = sources.get(source_id)
    if (not source or review != "validated" or revision != model or version != source["sha256"]
            or official != source["officialUrl"] or drive != source.get("driveUrl", "")
            or page not in source["pages"]):
        raise RetrievalError("citation_not_in_approved_manifest")
    expected = (page, page_hash, start, end, chunk_hash)
    if (expected not in fragments[source_id] or not content.strip() or len(content) != end - start
            or hashlib.sha256(content.encode()).hexdigest() != chunk_hash):
        raise RetrievalError("invalid_retrieved_fragment")
    evidence = {
        "source": source_id, "version": version, "officialUrl": official, "page": page,
        "pageSha256": page_hash, "start": start, "end": end, "chunkSha256": chunk_hash,
        "legalReview": review, "modelRevision": revision, "quote": content if full_excerpt else content[:240],
    }
    if drive:
        evidence["driveUrl"] = drive
    evidence["citationId"] = digest({
        "tenant": tenant, "case": case, "question": query.text, "purpose": query.purpose, "evidence": evidence,
    })
    return evidence


VERSION_FILTER = " AND (%(source)s::text IS NULL OR c.source=%(source)s)"
PASSAGE_SQL = SQL.replace(VERSION_FILTER, VERSION_FILTER + " AND c.content_sha256=%(passage)s", 1)
PASSAGE_SQL = PASSAGE_SQL.replace(" FROM eligible WHERE embedding <=> %(vector)s::vector <= 0.25", " FROM eligible", 1)


def retrieve_approved(connection, query, embedding, *, model, sources, fragments, passage=None):
    query.validate()
    if query.purpose != "legal_assertion":
        raise RetrievalError("legal_evaluation_purpose_required")
    params = {
        "tenant": query.tenant, "case": query.case, "source": query.source,
        "purpose": query.purpose, "model": model, "vector": json.dumps(vector(embedding)),
        "lexical": lexical_query(query.text), "limit": query.top_k, "passage": passage,
    }
    with connection.transaction():
        connection.execute("SET TRANSACTION READ ONLY")
        scope = connection.execute(
            "SELECT pre_rag.session_tenant(), pre_rag.session_case(), NOT (rolsuper OR rolbypassrls)"
            " FROM pg_catalog.pg_roles WHERE rolname=session_user"
        ).fetchone()
        if scope != (query.tenant, query.case, True):
            raise RetrievalError("unprivileged_scoped_reader_required")
        rows = connection.execute(PASSAGE_SQL if passage else SQL, params).fetchall()
    return {
        "citations": [citation(query, row, sources, fragments, model, full_excerpt=bool(passage)) for row in rows],
        "externalExecutionAllowed": False,
    }
