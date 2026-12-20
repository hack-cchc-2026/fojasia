"""Private HTTP entry point for institutional reads."""

import asyncio
from base64 import b64encode
import json
import os
from pathlib import Path
import secrets
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import Field, ValidationError

from .flows import CATALOG, LOOKUP_TIMEOUT_SECONDS, Form, Mode, Result, SiiCertificateForm, lookup


class Request(Form):
    mode: Mode = "fixture"
    fields: Annotated[dict[str, Any], Field(max_length=5)]


def lookup_token() -> bytes:
    token_file = os.environ.get("FOJASIA_LOOKUP_TOKEN_FILE")
    if token_file:
        return Path(token_file).read_bytes().strip()
    return os.environ.get("FOJASIA_LOOKUP_TOKEN", "").encode()


def create_app() -> FastAPI:
    token = lookup_token()
    enabled = frozenset(os.environ.get("FOJASIA_LOOKUP_LIVE", "").split())
    credentials = HTTPBearer(auto_error=False)
    slot = asyncio.Lock()
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_, error: RequestValidationError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": "invalid_request"})

    async def authenticate(
        auth: Annotated[HTTPAuthorizationCredentials | None, Depends(credentials)],
    ) -> None:
        if not token:
            raise HTTPException(503, "service_unconfigured")
        if auth is None or not secrets.compare_digest(auth.credentials.encode(), token):
            raise HTTPException(401, "unauthorized", headers={"WWW-Authenticate": "Bearer"})

    @app.post(
        "/v1/lookups/{institution}/{operation}",
        response_model=Result,
        dependencies=[Depends(authenticate)],
    )
    async def read(institution: str, operation: str, request: Request, response: Response) -> Result:
        key, form = validate(institution, operation, request)
        response.headers["Cache-Control"] = "no-store"
        async with slot:
            return await lookup(key, form, request.mode, sandbox_fixture=bool(enabled))

    def validate(institution, operation, request, *, model=None):
        key = (institution, operation)
        flow = CATALOG.get(key)
        if flow is None:
            raise HTTPException(404, "unknown_operation")
        if request.mode == "live" and f"{institution}/{operation}" not in enabled:
            raise HTTPException(403, "live_operation_disabled")
        try:
            form = (model or flow.model).model_validate(request.fields)
        except ValidationError:
            raise HTTPException(422, "invalid_fields") from None
        if slot.locked():
            raise HTTPException(503, "service_busy", headers={"Retry-After": "3"})
        return key, form

    @app.post("/v1/lookups/{institution}/{operation}/progress", dependencies=[Depends(authenticate)])
    async def read_progress(institution: str, operation: str, request: Request):
        key, form = validate(institution, operation, request)
        if CATALOG[key].preview is None:
            raise HTTPException(404, "progress_unsupported")
        return stream_lookup(key, form, request.mode)

    @app.post("/v1/lookups/tgr/contribution-debt/certificate-progress", dependencies=[Depends(authenticate)])
    async def read_certificate(request: Request):
        key, form = validate("tgr", "contribution-debt", request)
        return stream_lookup(key, form, request.mode, certificate=True)

    @app.post("/v1/lookups/sii/assessment/certificate-progress", dependencies=[Depends(authenticate)])
    async def read_assessment_certificate(request: Request):
        key, form = validate("sii", "assessment", request, model=SiiCertificateForm)
        return stream_lookup(key, form, request.mode, certificate=True)

    def stream_lookup(key, form, mode, *, certificate=False):
        events = asyncio.Queue(maxsize=4)

        async def emit(stage, preview):
            await events.put({"stage": stage, "preview": preview})

        async def run():
            documents = []
            result = await lookup(key, form, mode, sandbox_fixture=bool(enabled), progress=emit,
                                  receive_certificate=documents.append if certificate else None)
            event = {"result": result.model_dump(mode="json")}
            if result.status == "ok" and documents:
                event["certificate"] = b64encode(documents[0]).decode()
            await events.put(event)

        async def stream():
            if slot.locked():
                return
            async with slot:
                task = asyncio.create_task(run())
                try:
                    while True:
                        event = await asyncio.wait_for(events.get(), timeout=LOOKUP_TIMEOUT_SECONDS + 3)
                        yield json.dumps(event, separators=(",", ":")) + "\n"
                        if "result" in event:
                            break
                finally:
                    task.cancel()
                    await asyncio.gather(task, return_exceptions=True)

        return StreamingResponse(stream(), media_type="application/x-ndjson", headers={"Cache-Control": "no-store"})

    return app
