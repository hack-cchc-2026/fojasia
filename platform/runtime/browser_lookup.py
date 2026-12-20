"""Constrained client for the private institutional lookup service."""

from contextlib import closing
from base64 import b64decode
from datetime import datetime
from http.client import HTTPConnection, HTTPException
import json
from threading import Lock
from time import monotonic
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, TypeAdapter

from .case_source_evidence import FLOW_VERSION, PERIOD, SII_URL
from .tgr_evidence import OFFICIAL_URL, OPERATION, TgrRead

_FIXTURE = {"commune": "El Bosque", "block": 9001, "lot": 42}
_CBR_FIXTURE = {"foja": 9001, "number": 42, "year": 2021}
CBR_URL = "https://www.cbrbuin.cl/solicitudes/indices/indices_propiedad.php"
# Allow the reader's bounded 65-second browser session to return its result.
LOOKUP_HTTP_TIMEOUT = 70
MAX_CERTIFICATE_BYTES = 512 * 1024
_Commune = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=80,
                                             pattern=r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ .'-]+$")]


class AssessmentQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    commune: _Commune
    role: str = Field(pattern=r"^(?:[0-9]{2,12}|[0-9]{1,6}-[0-9]{1,6})$")


class AssessmentParcel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    commune: _Commune
    block: int = Field(strict=True, gt=0, le=999_999)
    lot: int = Field(strict=True, gt=0, le=999_999)


class AssessmentGrant(AssessmentParcel):
    actor_id: UUID


class AssessmentCertificateUse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    institution: Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=160)]
    reason: Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=300)]


class CaseAssessmentGrant(AssessmentGrant):
    organization_id: UUID
    case_id: UUID
    certificate_use: AssessmentCertificateUse | None = None


class TgrGrant(CaseAssessmentGrant):
    region: int = Field(strict=True, ge=1, le=16)


class CbrGrant(BaseModel):
    model_config = ConfigDict(extra="forbid")
    organization_id: UUID
    case_id: UUID
    actor_id: UUID
    foja: int = Field(strict=True, gt=0, le=999_999)
    number: int = Field(strict=True, gt=0, le=999_999)
    year: int = Field(strict=True, ge=1857, le=2100)


def find_case_grant(grants, organization_id: UUID, case_id: UUID, actor_id: UUID):
    scope = (organization_id, case_id, actor_id)
    matches = [grant for grant in grants if (grant.organization_id, grant.case_id, grant.actor_id) == scope]
    return matches[0] if len(matches) == 1 else None


def authorized_case_assessment(grants_json: str, organization_id: UUID, case_id: UUID, actor_id: UUID):
    grants = TypeAdapter(list[CaseAssessmentGrant]).validate_json(grants_json)
    grant = find_case_grant(grants, organization_id, case_id, actor_id)
    if grant is None:
        return None
    return grant.model_dump(include={"commune", "block", "lot", "certificate_use"}, exclude_none=True)


def authorized_tgr_parcel(grants_json: str, organization_id: UUID, case_id: UUID, actor_id: UUID):
    grants = TypeAdapter(list[TgrGrant]).validate_json(grants_json)
    grant = find_case_grant(grants, organization_id, case_id, actor_id)
    return grant.model_dump(include={"region", "commune", "block", "lot"}) if grant else None


def authorized_cbr_record(grants_json: str, organization_id: UUID, case_id: UUID, actor_id: UUID):
    grants = TypeAdapter(list[CbrGrant]).validate_json(grants_json)
    grant = find_case_grant(grants, organization_id, case_id, actor_id)
    return grant.model_dump(include={"foja", "number", "year"}) if grant else None


def matching_parcel(parcels, query: AssessmentQuery):
    role = query.role
    if "-" in role:
        role = "-".join(str(int(part)) for part in role.split("-"))
    candidates = {(parcel.commune, parcel.block, parcel.lot) for parcel in parcels
                  if query.commune.casefold() == parcel.commune.casefold()
                  and role in (f"{parcel.block}-{parcel.lot}", f"{parcel.block}{parcel.lot}")}
    if len(candidates) != 1:
        return None
    commune, block, lot = candidates.pop()
    return {"commune": commune, "block": block, "lot": lot}


def authorized_parcel(grants_json: str, actor_id: UUID, query: AssessmentQuery):
    grants = TypeAdapter(list[AssessmentGrant]).validate_json(grants_json)
    return matching_parcel((grant for grant in grants if grant.actor_id == actor_id), query)


def public_parcel(query: AssessmentQuery):
    block, separator, lot = query.role.partition("-")
    # Without a separator a public lookup cannot disambiguate manzana and predio.
    if not separator or not int(block) or not int(lot):
        return None
    commune = " ".join(query.commune.upper().split())
    if commune == "MOSTAZAL":
        commune = "SAN FRANCISCO DE MOSTAZAL"
    return {"commune": commune, "block": int(block), "lot": int(lot)}


def matches_assessment_parcel(granted, requested):
    if granted is None:
        return False
    query = AssessmentQuery(commune=granted["commune"], role=f"{granted['block']}-{granted['lot']}")
    return public_parcel(query) == requested


def matches_fixture_assessment(requested):
    return matches_assessment_parcel(_FIXTURE, requested)


class PublicParcelCache:
    def __init__(self, read, *, source_url=SII_URL, clock=monotonic):
        self.read = read
        self.clock = clock
        self.source_url = source_url
        self.slot = Lock()
        self.entries = {}

    def lookup(self, parcel, progress=None, *, read_once=None):
        if not self.slot.acquire(blocking=False):
            return {"mode": "live", "status": "busy", "sourceUrl": self.source_url}
        try:
            if read_once is not None:
                return read_once(parcel, progress)
            now = self.clock()
            self.entries = {key: value for key, value in self.entries.items() if value[0] > now}
            key = (parcel.get("region"), parcel["commune"], parcel["block"], parcel["lot"], parcel.get("prepare_only", False))
            if key in self.entries:
                return self.entries[key][1]
            result = self.read(parcel, progress) if progress is not None else self.read(parcel)
            ttl = 120 if result["status"] in ("ok", "not_found") else 15
            self.entries[key] = (self.clock() + ttl, result)
            return result
        finally:
            self.slot.release()


def _connect():
    return HTTPConnection("lookup", port=8080, timeout=LOOKUP_HTTP_TIMEOUT)


def assessment_base(mode):
    base = {"source": "Portal ficticio SII" if mode == "fixture" else "Servicio de Impuestos Internos", "mode": mode}
    return base | {"sourceUrl": SII_URL} if mode == "live" else base


def parse_assessment(result, mode):
    base = assessment_base(mode)
    if not isinstance(result, dict) or (
        result.get("mode"), result.get("institution"), result.get("operation")
    ) != (mode, "sii", "assessment"):
        return base | {"status": "source_unavailable"}
    status = result.get("status")
    observed = result.get("observed_at")
    if mode == "live":
        flow = result.get("flow_version")
        if (result.get("source_url") != SII_URL or type(flow) is not str or not FLOW_VERSION.fullmatch(flow)
                or type(observed) is not str):
            return base | {"status": "source_unavailable"}
        instant = datetime.fromisoformat(observed)
        if instant.tzinfo is None:
            return base | {"status": "source_unavailable"}
        base = base | {"flowVersion": flow, "observedAt": instant.isoformat()}
    if status in ("not_found", "manual_required", "layout_changed", "source_unavailable"):
        return base | {"status": status}
    amount, period = result.get("amount_clp"), result.get("period")
    if (status == "ok" and type(amount) is int and 0 <= amount < 2**63 and type(observed) is str
            and (period is None or (type(period) is str and PERIOD.fullmatch(period)))):
        instant = datetime.fromisoformat(observed)
        if instant.tzinfo is not None:
            output = base | {"status": "ok", "amountClp": amount, "observedAt": instant.isoformat()}
            return output | {"period": period} if mode == "live" else output
    return base | {"status": "source_unavailable"}


def _read_assessment(token: str, mode: str, fields: dict, connect):
    parcel = {key: value for key, value in fields.items() if key != "certificate_use"}
    base = assessment_base(mode)
    connection = connect()
    try:
        request = json.dumps({"mode": mode, "fields": parcel})
        connection.request("POST", "/v1/lookups/sii/assessment", request, {
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
        })
        response = connection.getresponse()
        if response.status != 200:
            return base | {"status": "source_unavailable"}
        payload = response.read(4097)
        result = json.loads(payload) if len(payload) <= 4096 else None
        return parse_assessment(result, mode)
    except (HTTPException, OSError, ValueError, OverflowError):
        pass
    finally:
        connection.close()
    return base | {"status": "source_unavailable"}


def fixture_lookup(token: str, *, connect=_connect):
    def read():
        return _read_assessment(token, "fixture", _FIXTURE, connect)

    return read


def _connect_live():
    return HTTPConnection("fojasia-institutional-lookup-1", port=8080, timeout=LOOKUP_HTTP_TIMEOUT)


def live_assessment(token: str, fields: dict, *, connect=_connect_live):
    return _read_assessment(token, "live", fields, connect)


def parse_tgr_certificate(result: dict, mode="live"):
    validation = result | {"mode": "live"} if mode == "fixture" and result.get("mode") == mode else result
    if result.get("mode") != mode:
        raise ValueError("invalid_tgr_result_mode")
    observed = TgrRead.from_receipt({
        "institution": validation.get("institution"),
        "operation": validation.get("operation"),
        "mode": validation.get("mode"),
        "status": validation.get("status"),
        "source_url": validation.get("source_url"),
        "observed_at": validation.get("observed_at"),
        "flow_version": validation.get("flow_version"),
        "amount_present": validation.get("amount_clp") is not None,
        "period_present": validation.get("period") is not None,
        "certificate_available": validation.get("certificate_available"),
    })
    email_offered = result.get("certificate_email_offered")
    if email_offered is not None and (type(email_offered) is not bool or observed.status != "ok"):
        raise ValueError("invalid_tgr_delivery")
    output = {"mode": mode, "sourceUrl": OFFICIAL_URL, "status": observed.status,
              "observedAt": observed.observed_at.isoformat(), "flowVersion": observed.flow_version,
              "certificateAvailable": result.get("certificate_available"),
              "certificateEmailOffered": email_offered is True}
    reason = result.get("review_reason")
    if observed.status == "manual_required" and reason in ("access_verification", "request_denied", "awaiting_search"):
        output["reviewReason"] = reason
    return output


def live_tgr_certificate(token: str, parcel: dict, *, connect=_connect_live):
    base = {"mode": "live", "sourceUrl": OFFICIAL_URL}
    unavailable = base | {"status": "source_unavailable", "certificateAvailable": None}
    try:
        with closing(connect()) as connection:
            request = json.dumps({"mode": "live", "fields": parcel}).encode()
            connection.request("POST", f"/v1/lookups/tgr/{OPERATION}", request, {
                "Authorization": "Bearer " + token,
                "Content-Type": "application/json",
            })
            response = connection.getresponse()
            if response.status != 200:
                return unavailable
            payload = response.read(4097)
        result = json.loads(payload) if len(payload) <= 4096 else None
        if not isinstance(result, dict):
            return unavailable
        return parse_tgr_certificate(result)
    except (HTTPException, OSError, ValueError, OverflowError):
        return unavailable


def _lookup_with_progress(operation, token, parcel, progress, *, mode, connect, parse_result, unavailable,
                          certificate=False, assisted_if_disabled=False):
    try:
        with closing(connect()) as connection:
            request = json.dumps({"mode": mode, "fields": parcel}).encode()
            endpoint = "certificate-progress" if certificate else "progress"
            connection.request("POST", f"/v1/lookups/{operation}/{endpoint}", request, {
                "Authorization": "Bearer " + token,
                "Content-Type": "application/json",
            })
            response = connection.getresponse()
            if response.status == 404 or (response.status == 422 and parcel.get("view_only") is True):
                return None
            if response.status == 403 and assisted_if_disabled:
                detail = json.loads(response.read(4096))
                if detail == {"detail": "live_operation_disabled"}:
                    return unavailable | {"status": "manual_required"}
            if response.status != 200 or "application/x-ndjson" not in (response.getheader("Content-Type") or ""):
                return unavailable
            stages = ("portal", "form", "waiting")
            seen = -1
            for _ in range(4):
                line = response.readline(710_000 if certificate else 70_000)
                if not line.endswith(b"\n"):
                    break
                event = json.loads(line)
                if not isinstance(event, dict):
                    break
                if set(event) <= {"result", "certificate"} and isinstance(event.get("result"), dict):
                    outcome = parse_result(event["result"], mode)
                    encoded = event.get("certificate")
                    if (certificate and outcome.get("status") == "ok"
                            and (operation == "sii/assessment" or outcome.get("certificateAvailable") is True)
                            and type(encoded) is str and len(encoded) <= 700_000):
                        try:
                            content = b64decode(encoded, validate=True)
                        except ValueError:
                            content = b""
                        if (len(content) <= MAX_CERTIFICATE_BYTES and content.startswith(b"%PDF-")
                                and content.rstrip().endswith(b"%%EOF")):
                            outcome["certificate"] = content
                    return outcome
                if set(event) != {"stage", "preview"} or event["stage"] not in stages:
                    break
                position = stages.index(event["stage"])
                if position <= seen:
                    break
                seen = position
                preview = event["preview"]
                if (type(preview) is not str or len(preview) > 65_536
                        or not b64decode(preview, validate=True).startswith(b"\x89PNG\r\n\x1a\n")):
                    preview = None
                progress(event["stage"], preview)
    except (HTTPException, OSError, ValueError, OverflowError):
        pass
    return unavailable


def tgr_with_progress(token, parcel, progress, *, mode="live", connect=_connect_live, certificate=False):
    unavailable = {"mode": mode, "sourceUrl": OFFICIAL_URL, "status": "source_unavailable", "certificateAvailable": None}
    result = _lookup_with_progress(f"tgr/{OPERATION}", token, parcel, progress, mode=mode, connect=connect,
                                   parse_result=parse_tgr_certificate, unavailable=unavailable, certificate=certificate)
    if result is None and certificate:
        return tgr_with_progress(token, parcel, progress, mode=mode, connect=connect)
    return result or unavailable


def cbr_with_progress(token, record, progress, *, mode="live", connect=_connect_live):
    unavailable = {"mode": mode, "status": "source_unavailable", "sourceUrl": CBR_URL}

    def parse_cbr(result, mode):
        if (result.get("mode"), result.get("institution"), result.get("operation"), result.get("source_url")) != (
            mode, "cbr-buin", "property-index", CBR_URL,
        ):
            return unavailable
        status = result.get("status")
        if status not in {"ok", "not_found", "manual_required", "layout_changed", "source_unavailable"}:
            return unavailable
        timestamp = result.get("observed_at")
        if type(timestamp) is not str:
            return unavailable
        observed = datetime.fromisoformat(timestamp)
        flow = result.get("flow_version")
        if observed.tzinfo is None or type(flow) is not str or not FLOW_VERSION.fullmatch(flow):
            return unavailable
        return {"mode": mode, "status": status, "sourceUrl": CBR_URL,
                "observedAt": observed.isoformat(), "flowVersion": flow}

    result = _lookup_with_progress("cbr-buin/property-index", token, record, progress, mode=mode, connect=connect,
                                   parse_result=parse_cbr, unavailable=unavailable, assisted_if_disabled=True)
    return result if result is not None else unavailable | {"status": "manual_required"}


def assessment_with_progress(token, parcel, progress, *, mode="live", connect=_connect_live, certificate=False):
    if not certificate:
        parcel = {key: value for key, value in parcel.items() if key not in {"certificate_use", "view_only"}}
    result = _lookup_with_progress("sii/assessment", token, parcel, progress, mode=mode, connect=connect,
                                   parse_result=parse_assessment,
                                   unavailable=assessment_base(mode) | {"status": "source_unavailable"},
                                   certificate=certificate)
    if result is None and certificate:
        return assessment_with_progress(token, parcel, progress, mode=mode, connect=connect)
    # A reader from the previous release rejects the new route before launching Playwright.
    return _read_assessment(token, mode, parcel, connect) if result is None else result


def fixture_tgr_progress(token, progress, *, connect=_connect, prepare_only=False):
    parcel = _FIXTURE | {"region": 13}
    if prepare_only:
        parcel["prepare_only"] = True
    return tgr_with_progress(token, parcel, progress, mode="fixture", connect=connect, certificate=True)


def fixture_cbr_progress(token, progress, *, connect=_connect):
    return cbr_with_progress(token, _CBR_FIXTURE, progress, mode="fixture", connect=connect)


def fixture_assessment_progress(token, progress, *, connect=_connect, certificate=False):
    return assessment_with_progress(token, _FIXTURE, progress, mode="fixture", connect=connect, certificate=certificate)
