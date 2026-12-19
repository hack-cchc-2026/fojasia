"""HTTP surface and a server-owned scheduler for the HACK fixture."""

import asyncio
import logging
import sqlite3
from collections.abc import Callable
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, StrictBool

from .service import Account, FollowUp, PropertyKey


class Activity(BaseModel):
    model_config = ConfigDict(extra="forbid")
    active: StrictBool


def followup_routes(
    service: FollowUp, authenticate: Callable[..., Account], *, tick_seconds: float = 0.5,
) -> APIRouter:
    if tick_seconds <= 0:
        raise ValueError("scheduler tick must be positive")

    @asynccontextmanager
    async def lifespan(_app):
        stopped = asyncio.Event()

        async def schedule():
            while not stopped.is_set():
                try:
                    await asyncio.to_thread(service.review_due)
                except sqlite3.Error:
                    logging.getLogger(__name__).exception("Could not persist the simulated property review")
                try:
                    await asyncio.wait_for(stopped.wait(), timeout=tick_seconds)
                except TimeoutError:
                    continue

        worker = asyncio.create_task(schedule())
        try:
            yield
        finally:
            stopped.set()
            await worker

    router = APIRouter(prefix="/v1/property-follow-ups", lifespan=lifespan)

    @router.get("")
    def list_properties(response: Response, account: Annotated[Account, Depends(authenticate)]):
        response.headers["Cache-Control"] = "no-store"
        return service.property_view(account)

    @router.put("/{commune}/{block}/{parcel}", status_code=204)
    def set_active(
        commune: str,
        block: str,
        parcel: str,
        body: Activity,
        account: Annotated[Account, Depends(authenticate)],
    ):
        try:
            service.set_active(account, PropertyKey(commune, block, parcel), body.active)
        except LookupError:
            raise HTTPException(status_code=404, detail="property_not_found") from None

    return router
