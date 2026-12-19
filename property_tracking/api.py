"""Add the authenticated property endpoints to the FojasIA application."""

from uuid import UUID

from fastapi import Depends, FastAPI
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, StrictBool

from fojasia_api.app import ApiError, FixtureIdentity, Service

from .store import TrackingStore


class TrackingSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    active: StrictBool


def install_routes(app: FastAPI, identity: FixtureIdentity, store: TrackingStore, *, prefix="/v1/mis-propiedades"):
    bearer = HTTPBearer(auto_error=False)

    def principal(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        actor = identity.authenticate(credentials.credentials if credentials else None)
        Service.permission(actor, "case:read")
        return actor

    @app.get(prefix)
    def list_properties(actor=Depends(principal)):
        return {"properties": store.properties(actor)}

    @app.put(prefix + "/{property_id}/seguimiento", response_model=TrackingSettings)
    def set_tracking(property_id: UUID, settings: TrackingSettings, actor=Depends(principal)):
        result = store.set_active(actor, property_id, settings.active)
        if result is None:
            raise ApiError(404, "not_found")
        return result
