"""FIA-029: read-only RAG for an authorized expediente."""

from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import Depends, FastAPI
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field
from psycopg import Connection, Error as DatabaseError

from fojasia_api.app import ApiError, FixtureIdentity, Service, create_app
from fojasia_rag.core import MAX_QUERY_BYTES, Query, RetrievalError
from fojasia_rag.langchain_adapter import run_chain
from fojasia_rag.store import retrieve


class EvidenceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    question: str = Field(min_length=1, max_length=MAX_QUERY_BYTES)


class Citation(BaseModel):
    citationId: str
    source: str
    version: str
    officialUrl: str
    page: int | None
    observedAt: datetime | None = None
    sourceMode: Literal["live", "assisted"] | None = None
    sourceFlowVersion: str | None = None
    quote: str


class EvidenceResponse(BaseModel):
    expedienteId: UUID
    workflowVersion: int
    status: Literal["review_required", "abstained"]
    answer: str
    citations: list[Citation]
    framework: Literal["langchain-core"]
    generationMode: Literal["extractive_fallback_no_llm"]
    embeddingModelRevision: str
    humanReviewRequired: Literal[True]
    legalValidityVerified: Literal[False]
    externalExecutionAllowed: Literal[False]


def recover_evidence(case, question, *, connect_reader, embed_question, model_revision,
                     retrieve_evidence=retrieve):
    query = Query(case["organizationId"], case["id"], question)
    try:
        query.validate()
    except ValueError:
        raise ApiError(422, "invalid_question") from None

    def fetch(candidate):
        if candidate != query.text:
            raise RetrievalError("query_changed")
        vector = embed_question(candidate)
        with connect_reader(query.tenant, query.case) as connection:
            return retrieve_evidence(connection, query, vector, model_revision=model_revision)

    try:
        return run_chain(query.text, fetch)
    except (DatabaseError, OSError, ValueError, RuntimeError):
        raise ApiError(503, "evidence_unavailable") from None


def create_hack_app(
    service: Service,
    identity: FixtureIdentity,
    *,
    connect_reader: Callable[[str, str], AbstractContextManager[Connection]],
    embed_question: Callable[[str], list[float]],
    model_revision: str,
    retrieve_evidence: Callable = retrieve,
) -> FastAPI:
    """Compose the platform app with a server-configured, case-scoped reader."""
    app = create_app(service, identity)
    bearer = HTTPBearer(auto_error=False)

    @app.post("/v1/expedientes/{case_id}/evidence-query", response_model=EvidenceResponse)
    def query_evidence(
        case_id: UUID,
        body: EvidenceRequest,
        credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    ):
        principal = identity.authenticate(credentials.credentials if credentials else None)
        case = service.get_case(principal, case_id)
        result = recover_evidence(case, body.question, connect_reader=connect_reader,
                                  embed_question=embed_question, model_revision=model_revision,
                                  retrieve_evidence=retrieve_evidence)
        return EvidenceResponse(
            expedienteId=case_id,
            workflowVersion=case["workflowVersion"],
            embeddingModelRevision=model_revision,
            **result,
        )

    return app
