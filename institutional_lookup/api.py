"""Private HTTP entry point for institutional reads."""

import asyncio
import os
from pathlib import Path
import secrets
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import Field, ValidationError

from .flows import CATALOG, Form, Mode, Result, lookup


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
        key = (institution, operation)
        flow = CATALOG.get(key)
        if flow is None:
            raise HTTPException(404, "unknown_operation")
        if request.mode == "live" and f"{institution}/{operation}" not in enabled:
            raise HTTPException(403, "live_operation_disabled")
        try:
            form = flow.model.model_validate(request.fields)
        except ValidationError:
            raise HTTPException(422, "invalid_fields") from None
        if slot.locked():
            raise HTTPException(503, "service_busy", headers={"Retry-After": "3"})
        response.headers["Cache-Control"] = "no-store"
        async with slot:
            return await lookup(key, form, request.mode, sandbox_fixture=bool(enabled))

    return app
