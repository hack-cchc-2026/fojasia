"""Constrained client for the private institutional assessment service."""

from datetime import datetime
from http.client import HTTPConnection, HTTPException
import json
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, TypeAdapter

_FIXTURE = {"commune": "El Bosque", "block": 9001, "lot": 42}
_SOURCE_URL = "https://www2.sii.cl/vicana/Menu/ConsultarAntecedentesSC"
_Commune = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=80,
                                             pattern=r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ .'-]+$")]


class AssessmentQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    commune: _Commune
    role: str = Field(pattern=r"^(?:[0-9]{2,12}|[0-9]{1,6}-[0-9]{1,6})$")


class AssessmentGrant(BaseModel):
    model_config = ConfigDict(extra="forbid")
    actor_id: UUID
    commune: _Commune
    block: int = Field(strict=True, gt=0, le=999_999)
    lot: int = Field(strict=True, gt=0, le=999_999)


def authorized_parcel(grants_json: str, actor_id: UUID, query: AssessmentQuery):
    declared = TypeAdapter(list[AssessmentGrant]).validate_json(grants_json)
    candidates = set()
    for grant in declared:
        if actor_id != grant.actor_id or query.commune.casefold() != grant.commune.casefold():
            continue
        role = query.role
        if "-" in role:
            role = "-".join(str(int(part)) for part in role.split("-"))
        if role in (f"{grant.block}-{grant.lot}", f"{grant.block}{grant.lot}"):
            candidates.add((grant.commune, grant.block, grant.lot))
    if len(candidates) != 1:
        return None
    commune, block, lot = candidates.pop()
    return {"commune": commune, "block": block, "lot": lot}


def _connect():
    return HTTPConnection("lookup", port=8080, timeout=15)


def _read_assessment(token: str, mode: str, fields: dict, connect):
    base = {"source": "Portal ficticio SII" if mode == "fixture" else "Servicio de Impuestos Internos", "mode": mode}
    if mode == "live":
        base["sourceUrl"] = _SOURCE_URL
    connection = connect()
    try:
        request = json.dumps({"mode": mode, "fields": fields})
        connection.request("POST", "/v1/lookups/sii/assessment", request, {
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
        })
        response = connection.getresponse()
        if response.status != 200:
            return base | {"status": "source_unavailable"}
        payload = response.read(4097)
        result = json.loads(payload) if len(payload) <= 4096 else None
        if not isinstance(result, dict) or (
            result.get("mode"), result.get("institution"), result.get("operation")
        ) != (mode, "sii", "assessment"):
            return base | {"status": "source_unavailable"}
        status = result.get("status")
        if mode == "live" and type(result.get("observed_at")) is str:
            instant = datetime.fromisoformat(result["observed_at"])
            if instant.tzinfo is not None:
                base["observedAt"] = instant.isoformat()
        if status in ("not_found", "manual_required", "layout_changed"):
            return base | {"status": status}
        amount, observed = result.get("amount_clp"), result.get("observed_at")
        if status == "ok" and type(amount) is int and amount > 0 and type(observed) is str:
            instant = datetime.fromisoformat(observed)
            if instant.tzinfo is not None:
                return base | {"status": "ok", "amountClp": amount, "observedAt": instant.isoformat()}
    except (HTTPException, OSError, ValueError):
        pass
    finally:
        connection.close()
    return base | {"status": "source_unavailable"}


def fixture_lookup(token: str, *, connect=_connect):
    def read():
        return _read_assessment(token, "fixture", _FIXTURE, connect)

    return read


def _connect_live():
    return HTTPConnection("fojasia-institutional-lookup-1", port=8080, timeout=45)


def live_assessment(token: str, fields: dict, *, connect=_connect_live):
    return _read_assessment(token, "live", fields, connect)
