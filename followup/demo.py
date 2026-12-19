"""Start the local, synthetic FIA-052 demo."""

import argparse
from collections.abc import Callable
from hmac import compare_digest
from pathlib import Path
from secrets import token_urlsafe
from typing import Annotated

import uvicorn
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .api import followup_routes
from .service import BUIN, Account, FollowUp, SimulatedAssessments


DEMO_ACCOUNT = Account("hack", "demo-viewer")


def create_demo(database: Path, token: str, *, interval: float = 3) -> FastAPI:
    if not token:
        raise ValueError("demo token is required")
    service = FollowUp(
        database, SimulatedAssessments(interval), {DEMO_ACCOUNT: frozenset({BUIN})},
        interval=interval,
    )
    bearer = HTTPBearer(auto_error=False)
    expected_token = token.encode("utf-8")

    def authenticate(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
        if not credentials or not compare_digest(credentials.credentials.encode("utf-8"), expected_token):
            raise HTTPException(401, detail="unauthenticated", headers={"WWW-Authenticate": "Bearer"})
        return DEMO_ACCOUNT

    app = FastAPI(title="FojasIA · Seguimiento simulado")
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
    app.include_router(followup_routes(service, authenticate))
    return app


def main(
    configure: Callable[[FastAPI], None] | None = None, *, page: str | None = None,
) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--interval", type=float, default=3)
    args = parser.parse_args()
    token = token_urlsafe()
    app = create_demo(args.database, token, interval=args.interval)
    if configure:
        configure(app)
    if page:
        print(f"Demo local: http://127.0.0.1:{args.port}{page}#demo_token={token}", flush=True)
    else:
        print(f"Token de la demo local: {token}", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
