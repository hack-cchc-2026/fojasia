"""Serve the synthetic CN-00 case using the platform's real API and the RAG reader."""

import asyncio
from base64 import b64encode
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
from threading import Event, Thread
from time import sleep
from typing import Literal
from uuid import UUID, uuid5

from fastapi import BackgroundTasks, Depends, Header, Request
from fastapi.responses import Response, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import psycopg
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from agent.expediente_rag import create_hack_app, recover_evidence
from fojasia_api.app import ApiError, FixtureIdentity, Service, canonical
from fojasia_api.approvals import ApprovalRequest, Workflow
from fojasia_api.policy import Principal, Role
from fojasia_api.storage import PrivateStore
from property_tracking.api import install_routes as install_tracking_routes
from property_tracking.source import SimulatedValuations
from property_tracking.store import TrackingStore, run_scheduler
from .agent_workspace import Workspace, asks_property_status, cbr_handoff, tools_for
from .browser_lookup import (MAX_CERTIFICATE_BYTES, AssessmentQuery, PublicParcelCache, assessment_with_progress, authorized_case_assessment,
                             authorized_cbr_record, authorized_parcel, authorized_tgr_parcel, cbr_with_progress,
                             fixture_assessment_progress, fixture_cbr_progress, fixture_lookup,
                             fixture_tgr_progress, live_assessment,
                             live_tgr_certificate, matches_assessment_parcel, matches_fixture_assessment,
                             public_parcel, tgr_with_progress)
from .case_agent import build_agent
from .case_source_evidence import Observation, register as record_source_observation, with_case_sources
from .deployments import load_catalog, verify_proof
from .institutional_read import load_binding, read_institutional, read_public_deployment
from .participant_ops import (
    OpsError, bind_wallet, catalog as institutional_catalog, create_intent, feature_enabled,
    identify as identify_wallet, ingest_registrar, issue_challenge, mark_uncertain,
    observe as observe_institutional_ops, prepare_registrar, reconcile as reconcile_operation,
    reject_signature, recover_submission, report_submission, revalidate as revalidate_intent,
    simulate_operation, authorize_registrar, execute_registrar,
)
from .public_rag import build_public_rag
from .rag_retrieval import retrieve_document
from .reception import reception_state
from .tgr_evidence import OFFICIAL_URL as TGR_URL, matches_uploaded_certificate, with_tgr_evidence
from .workflow_plan import check_execution_tool
from .workspace_access import TOKEN_PATTERN, WorkspaceAccess, WorkspaceIdentity

CASE = UUID("10000000-0000-4000-8000-000000000001")
ORG = UUID("10000000-0000-4000-8000-000000000002")
DOCUMENT_KEY = UUID("10000000-0000-4000-8000-000000000003")
ROLES = {
    Role.GESTOR: UUID("10000000-0000-4000-8000-000000000011"),
    Role.APROBADOR: UUID("10000000-0000-4000-8000-000000000012"),
    Role.PROFESIONAL: UUID("10000000-0000-4000-8000-000000000013"),
}
MODEL = hashlib.sha256(b"CN-00 synthetic lexical feature vector v1").hexdigest()[:40]
ROOT = Path(__file__).resolve().parents[1]
REVISION_FILE = Path(__file__).with_name("revision")
CATALOG = load_catalog()
FUJI_CONTRACT = CATALOG["historical"]["contractAddress"]
TRACKING_INTERVAL = timedelta(seconds=12)
QUOTE = "Certificado de prueba para CN-00. Revisar la inscripción y cotejar el rol de la propiedad antes de solicitar el antecedente."


def lexical_features(text):
    values = [0.0] * 384
    for token in set(re.findall(r"[^\W_]+", text.casefold())):
        slot = int.from_bytes(hashlib.sha256(token.encode()).digest()[:4]) % 384
        values[slot] += 1.0
    norm = math.sqrt(sum(value * value for value in values))
    return [value / norm for value in values] if norm else [1.0] + [0.0] * 383


def load_secret(name):
    return (Path(os.environ["FOJASIA_CONFIG"]) / name).read_text().strip()


def db(role, row_factory=dict_row):
    password = Path("/run/fojasia-postgres").read_text().strip() if role == "postgres" else load_secret(role)
    return psycopg.connect(
        host=os.environ.get("FOJASIA_DB_HOST", "db"),
        dbname="fojasia", user=role, password=password,
        row_factory=row_factory, connect_timeout=3,
        options="-c statement_timeout=5000",
    )


@contextmanager
def reader(tenant, case_id):
    if (tenant, case_id) != (str(ORG), str(CASE)):
        raise ApiError(404, "not_found")
    with db("cn00_reader", psycopg.rows.tuple_row) as connection:
        yield connection


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    observation: str = Field(min_length=1, max_length=240)


class Candidate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class WalletAccount(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    account: str = Field(pattern=r"^0x[0-9a-fA-F]{40}$")
    chainId: int


class IntentRequest(WalletAccount):
    operationId: str = Field(pattern=r"^[RA][1-7]$")


class IntentAction(WalletAccount):
    intentId: str = Field(min_length=36, max_length=36)


class SubmissionReport(IntentAction):
    txHash: str | None = Field(default=None, pattern=r"^0x[0-9a-fA-F]{64}$")
    to: str | None = Field(default=None, pattern=r"^0x[0-9a-fA-F]{40}$")
    data: str | None = Field(default=None, pattern=r"^0x[0-9a-fA-F]*$")


class RecoveryReport(IntentAction):
    txHash: str = Field(pattern=r"^0x[0-9a-fA-F]{64}$")


class WalletChallenge(WalletAccount):
    pass


class WalletBinding(WalletAccount):
    nonce: str = Field(min_length=36, max_length=36)
    signature: str = Field(pattern=r"^0x[0-9a-fA-F]+$")


class RegistrarPrepare(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    operationId: str = Field(pattern=r"^A[56]$")
    request: dict
    retry: bool = False


class RegistrarAuthorize(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    operationId: str = Field(pattern=r"^A[56]$")
    intentId: str = Field(min_length=36, max_length=36)
    request: dict


class RegistrarExecute(RegistrarAuthorize):
    authorizationId: str = Field(min_length=36, max_length=36)


class RegistrarReceipt(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    operationId: str = Field(pattern=r"^A[56]$")
    txHash: str = Field(pattern=r"^0x[0-9a-fA-F]{64}$")
    request: dict


class WorkspaceInvite(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    invite: str = Field(pattern=TOKEN_PATTERN)


class ConversationMessage(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    requestId: UUID
    text: str = Field(min_length=1, max_length=256)
    execute: bool = False


class PublicTgrQuery(AssessmentQuery):
    region: int = Field(ge=1, le=16)
    prepareOnly: bool = False


class PropertyDiagnosisQuery(AssessmentQuery):
    requestId: UUID = Field(strict=False)
    assistTgr: bool = False


class PublicQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)

    question: str = Field(min_length=1, max_length=256, pattern=r"^[^\x00]+$")
    parcel: AssessmentQuery | None = None


class ConversationStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["execute", "reject", "confirm_review"]
    requestId: UUID
    attemptId: UUID | None = None


def latest_document(conn):
    return conn.execute(
        """SELECT v.id, v.document_id, v.version, v.sha256, d.document_type
           FROM fojas.document_version v JOIN fojas.document d
           ON (d.organization_id,d.expediente_id,d.id)=(v.organization_id,v.expediente_id,v.document_id)
           WHERE v.organization_id=%s AND v.expediente_id=%s AND d.document_type='cn00_inscripcion'
           ORDER BY v.created_at DESC LIMIT 1""", (ORG, CASE),
    ).fetchone()


def latest_approval(conn, actor):
    request = conn.execute(
        """SELECT id FROM fojas.approval_request
           WHERE organization_id=%s AND expediente_id=%s
           ORDER BY created_at DESC,id DESC LIMIT 1""", (ORG, CASE),
    ).fetchone()
    return Workflow.receipt(Workflow.row(conn, actor, CASE, request["id"])) if request else None


def latest_review(conn):
    return conn.execute(
        """SELECT approval_id, received_at, observation, reviewed_at, manifest_sha256
           FROM fojas.cn00_review WHERE expediente_id=%s
           ORDER BY received_at DESC,approval_id DESC LIMIT 1""", (CASE,),
    ).fetchone()


def case_timeline(conn):
    rows = conn.execute(
        """SELECT e.id, e.event_type, e.new_state, e.occurred_at, e.actor_ref, e.causation_id,
                  e.payload_safe->'simulated' AS simulated, v.version AS document_version,
                  a.destination
           FROM fojas.workflow_event e
           LEFT JOIN fojas.document_version v ON (v.organization_id, v.expediente_id, v.id) =
                (e.organization_id, e.expediente_id, e.document_version_id)
           LEFT JOIN fojas.approval_request a ON (a.organization_id, a.expediente_id, a.event_id) =
                (e.organization_id, e.expediente_id,
                 CASE WHEN e.event_type='approval.decided' THEN e.causation_id ELSE e.id END)
           WHERE e.organization_id=%s AND e.expediente_id=%s
           ORDER BY e.occurred_at DESC,e.id DESC LIMIT 30""", (ORG, CASE),
    ).fetchall()
    roles_by_actor = {actor: role for role, actor in ROLES.items()}
    return [{"eventId": row["id"], "causeId": row["causation_id"], "kind": row["event_type"],
             "state": row["new_state"], "at": row["occurred_at"], "simulated": row["simulated"] is True,
             "role": roles_by_actor.get(row["actor_ref"], "sistema"), "documentVersion": row["document_version"],
             "destination": row["destination"]} for row in rows]


def manifest_bytes(approval, note):
    return canonical({
        "expediente": str(CASE), "approval": approval["approvalId"],
        "documentSha256": approval["dataSha256"], "observation": note, "synthetic": True,
    })


def check_approved(conn, actor):
    case = Service.access(conn, actor, CASE)
    approval = latest_approval(conn, actor)
    document = latest_document(conn)
    if (not approval or approval["status"] != "approved" or not document
            or approval["versionId"] != str(document["id"])
            or approval["resultingWorkflowVersion"] != case["workflow_version"]):
        raise ApiError(409, "approval_required")
    return approval


def anchor_evidence(kind, evidence_id, digest, version=1):
    return {"kind": kind, "reference": "ev-" + uuid5(CASE, f"{kind}:{evidence_id}").hex,
            "version": version, "sha256": digest, "synthetic": True}


def verify_anchor(expected, candidate):
    return verify_proof(expected, candidate, catalog=CATALOG)


async def public_lookup_events(cache, parcel, *, read_certificate=None):
    """Relay the private reader's three bounded stages to this request only."""
    loop = asyncio.get_running_loop()
    events = asyncio.Queue(maxsize=4)

    def emit(stage, preview):
        loop.call_soon_threadsafe(events.put_nowait, {"stage": stage, "preview": preview})

    async def run():
        try:
            result = await asyncio.to_thread(cache.lookup, parcel, emit, read_once=read_certificate)
        except ApiError:
            result = {"mode": "live", "status": "source_unavailable"}
        metadata = {key: value for key, value in result.items() if key != "certificate"}
        event = {"result": metadata}
        document = result.get("certificate")
        if (read_certificate is not None and result.get("mode") == "live" and result.get("status") == "ok"
                and isinstance(document, bytes) and 0 < len(document) <= MAX_CERTIFICATE_BYTES):
            event["certificate"] = b64encode(document).decode("ascii")
        await events.put(event)

    worker = asyncio.create_task(run())
    try:
        for _ in range(4):
            event = await asyncio.wait_for(events.get(), timeout=72)
            yield "data: " + json.dumps(event, separators=(",", ":")) + "\n\n"
            if "result" in event:
                break
    finally:
        worker.cancel()
        await asyncio.gather(worker, return_exceptions=True)


def create_demo_app():
    roles = {role: Principal(ORG, actor, frozenset({role})) for role, actor in ROLES.items()}
    principals = {load_secret(f"token-{role}"): principal for role, principal in roles.items()}
    if len(principals) != len(ROLES) or any(len(token) < 40 for token in principals):
        raise RuntimeError("Credenciales independientes requeridas")
    workspace = WorkspaceAccess()
    identity = WorkspaceIdentity(workspace, roles, FixtureIdentity(principals))
    store = PrivateStore(Path(os.environ["FOJASIA_ORIGINALS"]), bytes.fromhex(load_secret("original-key")))
    service = Service(lambda: db("cn00_api"), store)
    conversation = Workspace(service.connect)
    retrieve_case_evidence = with_tgr_evidence(with_case_sources(retrieve_document))
    app = create_hack_app(service, identity, connect_reader=reader, embed_question=lexical_features,
                          model_revision=MODEL, retrieve_evidence=retrieve_case_evidence)
    tracking = TrackingStore(service.connect, interval=TRACKING_INTERVAL)
    install_tracking_routes(app, identity, tracking, prefix="/v1/cn-00/mis-propiedades")
    application_lifespan = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(application):
        async with application_lifespan(application):
            stop = Event()
            worker = Thread(target=run_scheduler, args=(tracking, SimulatedValuations(), stop),
                            name="property-tracking")
            worker.start()
            try:
                yield
            finally:
                stop.set()
                await asyncio.to_thread(worker.join)

    app.router.lifespan_context = lifespan
    workflow = Workflow(service)
    bearer = HTTPBearer(auto_error=False)

    def principal(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        return identity.authenticate(credentials.credentials if credentials else None)

    browser_enabled = os.environ.get("FOJASIA_LOOKUP_FIXTURE") == "1"

    def browser_disabled():
        raise ApiError(503, "browser_lookup_unavailable")

    def recover(scope):
        return recover_evidence(scope, "certificado", connect_reader=reader,
                                embed_question=lexical_features, model_revision=MODEL,
                                retrieve_evidence=retrieve_document)

    read_source = fixture_lookup(Path("/run/lookup-fixture-token").read_text().strip()) if browser_enabled else browser_disabled
    def read_live_assessment(parcel, progress=None, *, certificate=False):
        if progress is not None and browser_enabled and not parcel:
            return fixture_assessment_progress(Path("/run/lookup-fixture-token").read_text().strip(), progress,
                                               certificate=certificate)
        try:
            token = load_secret("sii-assessment-token")
        except OSError:
            raise ApiError(503, "assessment_unavailable") from None
        if progress is not None:
            return assessment_with_progress(token, parcel, progress, certificate=certificate)
        return live_assessment(token, parcel)

    def read_live_tgr(parcel, progress=None, *, certificate=True):
        prepare_only = parcel.get("prepare_only", False)
        if progress is not None and browser_enabled and certificate:
            token = Path("/run/lookup-fixture-token").read_text().strip()
            return fixture_tgr_progress(token, progress, prepare_only=prepare_only)
        try:
            token = load_secret("sii-assessment-token")
        except OSError:
            raise ApiError(503, "tgr_unavailable") from None
        if progress is not None:
            return tgr_with_progress(token, parcel, progress, certificate=certificate and not prepare_only)
        return live_tgr_certificate(token, parcel)

    def read_live_cbr(record, progress):
        if browser_enabled:
            return fixture_cbr_progress(Path("/run/lookup-fixture-token").read_text().strip(), progress)
        try:
            token = load_secret("sii-assessment-token")
        except OSError:
            raise ApiError(503, "cbr_unavailable") from None
        return cbr_with_progress(token, record, progress)

    def tgr_parcel_for(case, actor):
        try:
            return authorized_tgr_parcel(load_secret("tgr-case-access.json"), case["organization_id"],
                                         case["id"], actor.actor_id)
        except (OSError, ValidationError):
            return None

    def assessment_parcel_for(case, actor):
        try:
            return authorized_case_assessment(load_secret("sii-case-access.json"), case["organization_id"],
                                              case["id"], actor.actor_id)
        except (OSError, ValidationError):
            return None

    def cbr_record_for(case, actor):
        try:
            return authorized_cbr_record(load_secret("cbr-case-access.json"), case["organization_id"],
                                         case["id"], actor.actor_id)
        except (OSError, ValidationError):
            return None

    source_grants = {"sii": assessment_parcel_for, "tgr": tgr_parcel_for, "cbr": cbr_record_for}

    run_agent = build_agent(recover, read_source, read_live_assessment, read_tgr=read_live_tgr, read_cbr=read_live_cbr)
    public_assessment = PublicParcelCache(
        lambda parcel, progress=None: run_agent("assessment", case={}, parcel=parcel, progress=progress)
    )

    def read_public_assessment_certificate(parcel, progress):
        return run_agent("assessment_certificate", case={}, parcel=parcel | {"view_only": True}, progress=progress)

    def read_public_tgr(parcel, progress=None):
        result = read_live_tgr(parcel, progress, certificate=False)
        return {field: result[field] for field in ("mode", "status", "sourceUrl", "observedAt", "certificateAvailable", "reviewReason")
                if field in result}

    public_tgr = PublicParcelCache(read_public_tgr, source_url=TGR_URL)
    public_rag = build_public_rag(lambda: db("cn00_api", psycopg.rows.tuple_row), lexical_features)

    def agent_scope(case):
        return {"organizationId": str(case["organization_id"]), "id": str(case["id"]),
                "workflowVersion": case["workflow_version"]}

    def proposal_for(case, document):
        return run_agent("proposal", case=agent_scope(case), document=document)

    @app.get("/v1/cn-00/status")
    def status():
        with db("cn00_api") as conn:
            if not conn.execute("SELECT id FROM fojas.expediente WHERE id=%s", (CASE,)).fetchone():
                raise ApiError(503, "application_unavailable")
        with reader(str(ORG), str(CASE)) as conn:
            if conn.execute("SELECT pre_rag.session_case()").fetchone() != (str(CASE),):
                raise ApiError(503, "evidence_unavailable")
        result = {"status": "ok", "database": "postgresql", "agent": "langchain-core",
                  "orchestration": "langgraph", "synthetic": True, "participantOps": feature_enabled()}
        if REVISION_FILE.is_file():
            result["revision"] = REVISION_FILE.read_text().strip()
        return result

    @app.post("/v1/cn-00/sesion")
    def open_workspace(invite: WorkspaceInvite, response: Response):
        token = workspace.redeem(invite.invite)
        if token is None:
            raise ApiError(401, "workspace_invite_invalid")
        response.headers["Cache-Control"] = "no-store"
        return {"token": token}

    @app.delete("/v1/cn-00/sesion", status_code=204, response_class=Response)
    def close_workspace(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        if credentials:
            workspace.revoke(credentials.credentials)
        return Response(status_code=204)

    @app.get("/v1/cn-00")
    def snapshot(actor: Principal = Depends(principal)):
        service.permission(actor, "case:read")
        with service.connect() as conn:
            case = service.access(conn, actor, CASE)
            document = latest_document(conn)
            approval = latest_approval(conn, actor)
            review = latest_review(conn)
            timeline = case_timeline(conn)
        return {
            "id": CASE, "reference": "FJ-0001", "workflowVersion": case["workflow_version"],
            "role": next(iter(actor.roles)), "synthetic": True, "document": document,
            "approval": approval, "review": review, "timeline": timeline, "browserLookup": browser_enabled,
            "tgrLookup": tgr_parcel_for(case, actor) is not None,
            "siiEvidenceLookup": assessment_parcel_for(case, actor) is not None,
            "conversationalWorkspace": True,
            "receptionStatus": reception_state(case, document, approval, review),
            "institutional": read_institutional(binding=load_binding("FJ-0001")),
            "checklist": [
                {"label": "Inscripción CBR de prueba", "status": "Disponible" if document else "Pendiente", "owner": "Gestor documental"},
                {"label": "Hipotecas y gravámenes", "status": "Pendiente de revisión", "owner": "Profesional revisor"},
                {"label": "Formulario SERVIU", "status": "Pendiente de datos", "owner": "Gestor documental"},
            ],
        }

    @app.get("/v1/cn-00/fuji-publico")
    def public_fuji(response: Response):
        response.headers["Cache-Control"] = "no-store"
        return read_public_deployment()

    @app.post("/v1/cn-00/inscripcion")
    def receive_inscription(actor: Principal = Depends(principal)):
        original = (ROOT / "public/copia-sintetica.pdf").read_bytes()
        receipt, _ = service.receive(actor, CASE, DOCUMENT_KEY, "cn00_inscripcion", original)
        return receipt

    @app.get("/v1/cn-00/propuesta")
    def read_proposal(actor: Principal = Depends(principal)):
        service.permission(actor, "case:read")
        with service.connect() as conn:
            case = service.access(conn, actor, CASE)
            document = latest_document(conn)
            approval = latest_approval(conn, actor)
        plan = proposal_for(case, document)
        if approval and approval["versionId"] == plan["versionId"]:
            plan["decision"] = {key: approval[key] for key in ("approvalId", "eventId", "status", "workflowVersion")}
        return plan

    @app.get("/v1/cn-00/propuesta/bloqueo")
    def read_tool_block(actor: Principal = Depends(principal)):
        case = service.get_case(actor, CASE)
        return check_execution_tool(case)

    @app.post("/v1/cn-00/fuentes/prueba")
    def preview_browser_lookup(actor: Principal = Depends(principal)):
        service.permission(actor, "case:read")
        with service.connect() as conn:
            case = service.access(conn, actor, CASE)
        return run_agent("source", case=agent_scope(case))

    def authorized_conversation(actor):
        service.permission(actor, "case:read")
        with service.connect() as conn:
            case = service.access(conn, actor, CASE)
        return case, (case["organization_id"], case["id"], actor.actor_id)

    def diagnosis_grant(case, actor, tool, requested):
        grant = source_grants[tool](case, actor)
        if requested is None:
            return grant
        if tool != "cbr":
            return grant if matches_assessment_parcel(grant, requested) else None
        assets = [asset for read in (assessment_parcel_for, tgr_parcel_for) if (asset := read(case, actor))]
        if (requested["commune"] in {"BUIN", "PAINE"} and assets
                and all(matches_assessment_parcel(asset, requested) for asset in assets)):
            return grant
        return None

    def read_conversation_step(actor, tool, attempt, scope, requested=None, *, assist_tgr=False):
        result = {"status": "source_unavailable"}
        tgr_handoff = {"status": "manual_required", "reviewReason": "open_portal", "sourceUrl": TGR_URL}

        def progress(stage, preview):
            conversation.progress(scope, attempt, stage, preview)

        try:
            case, _ = authorized_conversation(actor)
            if tool == "cbr" and requested and not browser_enabled:
                if source := cbr_handoff(requested["commune"]):
                    return {"status": "manual_required", "sourceUrl": source}
            parcel = {} if browser_enabled else diagnosis_grant(case, actor, tool, requested)
            if parcel is None:
                return tgr_handoff if assist_tgr else {"status": "permission_required"}
            if tool == "sii":
                result = assessment_for_case(case, actor, progress=progress, requested=requested, certificate=True)
            else:
                fields = parcel | {"prepare_only": True} if assist_tgr else parcel
                result = run_agent(tool, case=agent_scope(case), parcel=fields, progress=progress)
            document = result.pop("certificate", None)
            current, current_scope = authorized_conversation(actor)
            if current_scope != scope or (not browser_enabled and diagnosis_grant(current, actor, tool, requested) != parcel):
                return {"status": "permission_required"}
            if assist_tgr:
                return result if result.get("reviewReason") == "awaiting_search" else tgr_handoff
            if document and tool in ("sii", "tgr"):
                conversation.store_certificate(scope, attempt, parcel, document)
        except ApiError as error:
            if error.status in {401, 403, 404}:
                result = {"status": "permission_required"}
        except (OSError, psycopg.Error, ValueError, RuntimeError):
            pass
        return tgr_handoff if assist_tgr and result["status"] == "source_unavailable" else result

    def run_conversation_steps(actor, scope, scheduled, remaining=()):
        diagnosis = conversation.snapshot(scope)["diagnosis"]
        requested = diagnosis["parcel"] if diagnosis else None
        while scheduled:
            tool, attempt = scheduled
            result = read_conversation_step(actor, tool, attempt, scope, requested,
                                            assist_tgr=tool == "tgr" and bool(diagnosis and diagnosis.get("assistTgr")))
            following = conversation.finish(scope, attempt, result, remaining=remaining)
            if not following:
                break
            scheduled, remaining = following
            sleep(5)
            conversation.progress(scope, scheduled[1], "starting", None)

    @app.get("/v1/cn-00/conversacion")
    def get_conversation(response: Response, actor: Principal = Depends(principal)):
        _, scope = authorized_conversation(actor)
        response.headers["Cache-Control"] = "no-store"
        return conversation.snapshot(scope)

    @app.post("/v1/cn-00/conversacion")
    def send_conversation(body: ConversationMessage, background: BackgroundTasks,
                          response: Response, actor: Principal = Depends(principal)):
        case, scope = authorized_conversation(actor)
        info = None
        if not tools_for(body.text) and not asks_property_status(body.text):
            info = recover_evidence(agent_scope(case), body.text, connect_reader=reader,
                                    embed_question=lexical_features, model_revision=MODEL,
                                    retrieve_evidence=retrieve_case_evidence)
        execution = conversation.submit(scope, str(body.requestId), body.text, info,
                                        execute_mode=("fixture" if browser_enabled else "live") if body.execute else None)
        if execution:
            background.add_task(run_conversation_steps, actor, scope, *execution)
        response.headers["Cache-Control"] = "no-store"
        return conversation.snapshot(scope)

    @app.post("/v1/cn-00/conversacion/diagnostico")
    def diagnose_property(body: PropertyDiagnosisQuery, background: BackgroundTasks, response: Response,
                          actor: Principal = Depends(principal)):
        case, scope = authorized_conversation(actor)
        parcel = public_parcel(body)
        if parcel is None:
            raise ApiError(422, "invalid_assessment_role")
        allowed = matches_fixture_assessment(parcel) if browser_enabled else any(
            diagnosis_grant(case, actor, tool, parcel) for tool in ("sii", "tgr")
        )
        if not allowed:
            raise ApiError(403, "workspace_diagnosis_forbidden")
        execution = conversation.submit(scope, str(body.requestId), "Consulta los antecedentes iniciales", None,
                                        execute_mode="fixture" if browser_enabled else "live", diagnosis_parcel=parcel,
                                        assist_tgr=body.assistTgr)
        if execution:
            background.add_task(run_conversation_steps, actor, scope, *execution)
        response.headers["Cache-Control"] = "no-store"
        return conversation.snapshot(scope)

    @app.post("/v1/cn-00/conversacion/pasos/{step_id}")
    def update_conversation_step(step_id: UUID, body: ConversationStep, background: BackgroundTasks,
                                 response: Response, actor: Principal = Depends(principal)):
        case, scope = authorized_conversation(actor)
        diagnosis = conversation.snapshot(scope)["diagnosis"]
        requested = diagnosis["parcel"] if diagnosis else None
        scheduled = conversation.step_action(scope, str(step_id), body.action, "fixture" if browser_enabled else "live",
                                             str(body.requestId), review_attempt=str(body.attemptId) if body.attemptId else None,
                                             can_review=lambda tool: browser_enabled or diagnosis_grant(case, actor, tool, requested) is not None)
        if scheduled:
            background.add_task(run_conversation_steps, actor, scope, scheduled)
        response.headers["Cache-Control"] = "no-store"
        return conversation.snapshot(scope)

    @app.get("/v1/cn-00/conversacion/pasos/{step_id}/certificado")
    def download_workspace_certificate(step_id: UUID, actor: Principal = Depends(principal)):
        case, scope = authorized_conversation(actor)
        tool, document = conversation.certificate(scope, str(step_id),
                                                  lambda name: {} if browser_enabled else source_grants[name](case, actor))
        filename = "certificado-avaluo-fiscal.pdf" if tool == "sii" else "certificado-contribuciones.pdf"
        return Response(document, media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="{filename}"',
                                 "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})

    @app.post("/v1/cn-00/conversacion/pasos/{step_id}/certificado")
    async def attach_conversation_certificate(step_id: UUID, attempt_id: UUID, request: Request,
                                              background: BackgroundTasks, response: Response,
                                              actor: Principal = Depends(principal)):
        def authorized_attachment():
            case, scope = authorized_conversation(actor)
            diagnosis = conversation.snapshot(scope)["diagnosis"]
            requested = diagnosis["parcel"] if diagnosis and diagnosis["assistTgr"] else None
            parcel = diagnosis_grant(case, actor, "tgr", requested) if requested else None
            if parcel is None:
                raise ApiError(403, "tgr_parcel_forbidden")
            return scope, requested, parcel

        scope, requested, parcel = await asyncio.to_thread(authorized_attachment)
        if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/pdf":
            raise ApiError(415, "invalid_tgr_pdf")
        raw = bytearray()
        async for chunk in request.stream():
            if len(raw) + len(chunk) > MAX_CERTIFICATE_BYTES:
                raise ApiError(413, "tgr_pdf_too_large")
            raw.extend(chunk)
        document = bytes(raw)
        try:
            matches = await asyncio.to_thread(matches_uploaded_certificate, document, parcel)
        except ValueError:
            raise ApiError(422, "invalid_tgr_pdf") from None
        if not matches:
            raise ApiError(422, "tgr_pdf_parcel_unverified")
        if await asyncio.to_thread(authorized_attachment) != (scope, requested, parcel):
            raise ApiError(409, "workspace_review_changed")
        scheduled = await asyncio.to_thread(conversation.attach_tgr_certificate, scope, str(step_id), str(attempt_id),
                                            requested, parcel, document)
        if scheduled:
            background.add_task(run_conversation_steps, actor, scope, scheduled)
        response.headers["Cache-Control"] = "no-store"
        return await asyncio.to_thread(conversation.snapshot, scope)

    @app.post("/v1/cn-00/fuentes/tgr")
    def read_case_tgr(response: Response, actor: Principal = Depends(principal)):
        service.permission(actor, "case:read")
        with service.connect() as conn:
            case = service.access(conn, actor, CASE)
        parcel = tgr_parcel_for(case, actor)
        if parcel is None:
            raise ApiError(403, "tgr_parcel_forbidden")
        response.headers["Cache-Control"] = "no-store"
        return run_agent("tgr", case=agent_scope(case), parcel=parcel)

    def assessment_for_case(case, actor, progress=None, requested=None, *, certificate=False):
        task = "assessment_certificate" if certificate else "assessment"
        if progress is not None and browser_enabled:
            return run_agent(task, case=agent_scope(case), parcel={}, progress=progress)
        parcel = diagnosis_grant(case, actor, "sii", requested)
        if parcel is None:
            raise ApiError(403, "assessment_forbidden")
        result = run_agent(task, case=agent_scope(case), parcel=parcel, progress=progress)
        try:
            observed = Observation.from_assessment(result)
            with service.connect() as conn:
                current = service.access(conn, actor, CASE)
                if assessment_parcel_for(current, actor) != parcel:
                    raise ApiError(403, "assessment_forbidden")
                conn.row_factory = psycopg.rows.tuple_row
                version = record_source_observation(conn, current["organization_id"], current["id"], observed)
        except (psycopg.Error, ValueError, OverflowError):
            raise ApiError(503, "assessment_unavailable") from None
        return result | {"evidenceVersion": version}

    @app.post("/v1/cn-00/fuentes/sii")
    def read_case_assessment(response: Response, actor: Principal = Depends(principal)):
        case, _ = authorized_conversation(actor)
        response.headers["Cache-Control"] = "no-store"
        return assessment_for_case(case, actor)

    @app.post("/v1/cn-00/avaluo")
    def assess_property(query: AssessmentQuery, response: Response, actor: Principal = Depends(principal)):
        service.permission(actor, "case:read")
        with service.connect() as conn:
            case = service.access(conn, actor, CASE)
        try:
            parcel = authorized_parcel(load_secret("sii-assessment-access.json"), actor.actor_id, query)
        except (OSError, ValidationError):
            raise ApiError(503, "assessment_unavailable") from None
        if parcel is None:
            raise ApiError(403, "assessment_forbidden")
        response.headers["Cache-Control"] = "no-store"
        return run_agent("assessment", case=agent_scope(case), parcel=parcel)

    def respond_public_lookup(cache, parcel, response, accept, *, read_certificate=None):
        response.headers["Cache-Control"] = "no-store"
        if "text/event-stream" in {kind.strip() for kind in accept.split(",")}:
            return StreamingResponse(public_lookup_events(cache, parcel, read_certificate=read_certificate),
                                     media_type="text/event-stream", headers={"Cache-Control": "no-store"})
        return cache.lookup(parcel)

    @app.post("/v1/cn-00/avaluo-publico")
    def assess_public_property(query: AssessmentQuery, response: Response, accept: str = Header(default=""),
                               includeCertificate: bool = False):
        parcel = public_parcel(query)
        if parcel is None:
            raise ApiError(422, "assessment_role_format")
        return respond_public_lookup(public_assessment, parcel, response, accept,
                                     read_certificate=read_public_assessment_certificate if includeCertificate else None)

    @app.post("/v1/cn-00/contribuciones-publicas")
    def check_public_contributions(query: PublicTgrQuery, response: Response, accept: str = Header(default="")):
        parcel = public_parcel(query)
        if parcel is None:
            raise ApiError(422, "assessment_role_format")
        fields = parcel | {"region": query.region}
        if query.prepareOnly:
            fields["prepare_only"] = True
        return respond_public_lookup(public_tgr, fields, response, accept)

    @app.post("/v1/cn-00/orientacion-publica")
    def ask_public_guidance(body: PublicQuestion, response: Response):
        parcel = public_parcel(body.parcel) if body.parcel else None
        response.headers["Cache-Control"] = "no-store"
        try:
            return public_rag(body.question, parcel)
        except (psycopg.Error, ValueError, RuntimeError):
            raise ApiError(503, "public_guidance_unavailable") from None

    @app.post("/v1/cn-00/propuesta")
    def request_approval(idempotency_key: UUID = Header(), actor: Principal = Depends(principal)):
        service.permission(actor, "approval:request")
        with service.connect() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(314019040)")
            service.access(conn, actor, CASE)
            document = latest_document(conn)
            if not document:
                raise ApiError(409, "document_required")
            old = conn.execute(
                """SELECT a.id FROM fojas.approval_request a JOIN fojas.workflow_event e
                   ON e.id=a.event_id WHERE a.organization_id=%s AND a.expediente_id=%s
                   AND a.requested_by=%s AND e.correlation_id=%s""", (ORG, CASE, actor.actor_id, idempotency_key),
            ).fetchone()
            if old:
                return Workflow.receipt(Workflow.row(conn, actor, CASE, old["id"]))
            approval = latest_approval(conn, actor)
            if approval and approval["status"] == "approved":
                raise ApiError(409, "already_approved")
            if approval and approval["status"] == "pending" and datetime.fromisoformat(approval["expiresAt"]) > datetime.now(timezone.utc):
                raise ApiError(409, "approval_pending")
            case = service.access(conn, actor, CASE, upload=True)
            plan = proposal_for(case, document)
            if plan["status"] != "proposed":
                raise ApiError(409, plan["reason"])
            body = ApprovalRequest(
                synthetic=True, documentId=str(document["document_id"]), versionId=str(document["id"]),
                workflowVersion=case["workflow_version"], action="simulate_document_request",
                destination=plan["destination"], amountMinor=0, currency="TEST",
                expiresAt=(datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat(),
            )
            receipt, _ = workflow.request(actor, CASE, idempotency_key, body)
            return receipt

    @app.post("/v1/cn-00/recepcion")
    def record_receipt(actor: Principal = Depends(principal)):
        service.permission(actor, "document:upload")
        with service.connect() as conn:
            service.lock_case(conn, actor, CASE)
            approval = check_approved(conn, actor)
            conn.execute(
                """INSERT INTO fojas.cn00_review (approval_id, expediente_id)
                   VALUES (%s, %s) ON CONFLICT (approval_id) DO NOTHING""", (approval["approvalId"], CASE),
            )
        return {"received": True}

    @app.get("/v1/cn-00/recepcion/evidencia")
    def read_reception_evidence(actor: Principal = Depends(principal)):
        service.permission(actor, "case:read")
        with service.connect() as conn:
            case = service.access(conn, actor, CASE)
            document = latest_document(conn)
            approval = latest_approval(conn, actor)
            review = latest_review(conn)
        state = reception_state(case, document, approval, review)
        info = {"status": state, "verification": {"status": "not_verifiable"}}
        if state != "received":
            return info
        expected = anchor_evidence("document_version", document["id"], document["sha256"], document["version"])
        return info | {
            "document": {"id": document["document_id"], "versionId": document["id"],
                         "version": document["version"], "sha256": document["sha256"]},
            "receivedAt": review["received_at"],
            "verification": verify_anchor(expected, document["sha256"]),
        }

    @app.post("/v1/cn-00/revision")
    def review_case(body: Review, actor: Principal = Depends(principal)):
        if Role.PROFESIONAL not in actor.roles:
            raise ApiError(403, "forbidden")
        note = body.observation.strip()
        if not note:
            raise ApiError(422, "invalid_input")
        with service.connect() as conn:
            service.lock_case(conn, actor, CASE)
            approval = check_approved(conn, actor)
            digest = hashlib.sha256(manifest_bytes(approval, note)).hexdigest()
            updated = conn.execute(
                """UPDATE fojas.cn00_review SET observation=%s, manifest_sha256=%s, reviewed_at=now()
                   WHERE expediente_id=%s AND approval_id=%s AND reviewed_at IS NULL
                   RETURNING manifest_sha256""", (note, digest, CASE, approval["approvalId"]),
            ).fetchone()
            if not updated:
                current = latest_review(conn)
                if not current or current["manifest_sha256"] != digest:
                    raise ApiError(409, "review_not_available")
        return {"manifestSha256": digest}

    @app.get("/v1/cn-00/manifiesto")
    def download_manifest(actor: Principal = Depends(principal)):
        service.permission(actor, "case:read")
        with service.connect() as conn:
            service.access(conn, actor, CASE)
            review = latest_review(conn)
            if not review or not review["manifest_sha256"]:
                raise ApiError(404, "not_found")
            approval = Workflow.receipt(Workflow.row(conn, actor, CASE, review["approval_id"]))
        content = manifest_bytes(approval, review["observation"])
        if hashlib.sha256(content).hexdigest() != review["manifest_sha256"]:
            raise ApiError(503, "manifest_unavailable")
        return Response(content, media_type="application/json",
                        headers={"Content-Disposition": 'attachment; filename="manifiesto-fj-0001.json"'})

    @app.post("/v1/cn-00/verify")
    def verify_manifest(body: Candidate, actor: Principal = Depends(principal)):
        service.permission(actor, "case:read")
        with service.connect() as conn:
            service.access(conn, actor, CASE)
            review = latest_review(conn)
        if not review or not review["manifest_sha256"]:
            return {"status": "not_verifiable"}
        expected = anchor_evidence("manifest", review["approval_id"], review["manifest_sha256"])
        return verify_anchor(expected, body.sha256)

    def require_ops():
        if not feature_enabled():
            raise ApiError(404, "not_found")

    def require_reader(actor):
        require_ops()
        service.permission(actor, "case:read")

    def require_executor(actor):
        require_reader(actor)
        if not ({"approval:request", "approval:decide", "document:upload"} & set(actor.permissions)):
            raise ApiError(403, "institutional_execute_denied")

    def ops_call(operation):
        try:
            return operation()
        except OpsError as error:
            raise ApiError(error.status, error.code) from error

    @app.get("/v1/cn-00/institutional")
    def institutional_operations(actor: Principal = Depends(principal)):
        require_reader(actor)
        return ops_call(institutional_catalog)

    @app.post("/v1/cn-00/institutional/wallet")
    def institutional_wallet(body: WalletAccount, actor: Principal = Depends(principal)):
        require_reader(actor)
        if body.chainId != 43113:
            raise ApiError(409, "wrong_chain")
        return ops_call(lambda: identify_wallet(body.account))

    @app.post("/v1/cn-00/institutional/wallet/challenge")
    def institutional_challenge(body: WalletChallenge, actor: Principal = Depends(principal)):
        require_reader(actor)
        return ops_call(lambda: issue_challenge(actor, body.account, body.chainId))

    @app.post("/v1/cn-00/institutional/wallet/bind")
    def institutional_bind(body: WalletBinding, actor: Principal = Depends(principal)):
        require_reader(actor)
        return ops_call(lambda: bind_wallet(actor, body.account, body.chainId, body.nonce, body.signature))

    @app.post("/v1/cn-00/institutional/simulate")
    def institutional_simulate(body: IntentRequest, actor: Principal = Depends(principal)):
        require_reader(actor)
        return ops_call(lambda: simulate_operation(actor, body.operationId, body.account, body.chainId))

    @app.post("/v1/cn-00/institutional/intents")
    def institutional_intent(body: IntentRequest, actor: Principal = Depends(principal)):
        require_executor(actor)
        return ops_call(lambda: create_intent(actor, body.operationId, body.account, body.chainId))

    @app.post("/v1/cn-00/institutional/intents/revalidate")
    def institutional_revalidate(body: IntentAction, actor: Principal = Depends(principal)):
        require_executor(actor)
        return ops_call(lambda: revalidate_intent(actor, body.intentId, body.account, body.chainId))

    @app.post("/v1/cn-00/institutional/intents/reject")
    def institutional_reject(body: IntentAction, actor: Principal = Depends(principal)):
        require_executor(actor)
        return ops_call(lambda: reject_signature(actor, body.intentId, body.account, body.chainId))

    @app.post("/v1/cn-00/institutional/intents/report")
    def institutional_report(body: SubmissionReport, actor: Principal = Depends(principal)):
        require_executor(actor)
        return ops_call(lambda: report_submission(actor, body.intentId, body.model_dump()))

    @app.post("/v1/cn-00/institutional/intents/uncertain")
    def institutional_uncertain(body: IntentAction, actor: Principal = Depends(principal)):
        require_executor(actor)
        return ops_call(lambda: mark_uncertain(actor, body.intentId, body.account, body.chainId))

    @app.post("/v1/cn-00/institutional/intents/recover")
    def institutional_recover(body: RecoveryReport, actor: Principal = Depends(principal)):
        require_executor(actor)
        return ops_call(lambda: recover_submission(actor, body.intentId, body.account, body.chainId, body.txHash))

    @app.post("/v1/cn-00/institutional/reconcile")
    def institutional_reconcile(body: IntentRequest, actor: Principal = Depends(principal)):
        require_executor(actor)
        return ops_call(lambda: reconcile_operation(actor, body.operationId))

    @app.post("/v1/cn-00/institutional/registrar/prepare")
    def institutional_registrar_prepare(
        body: RegistrarPrepare, actor: Principal = Depends(principal),
        ingest: str | None = Header(default=None, alias="X-FojasIA-Registrar-Ingest"),
    ):
        require_executor(actor)
        return ops_call(lambda: prepare_registrar(ingest, body.operationId, body.request, body.retry))

    @app.post("/v1/cn-00/institutional/registrar/authorize")
    def institutional_registrar_authorize(
        body: RegistrarAuthorize, actor: Principal = Depends(principal),
        ingest: str | None = Header(default=None, alias="X-FojasIA-Registrar-Ingest"),
    ):
        require_executor(actor)
        return ops_call(lambda: authorize_registrar(ingest, body.operationId, body.intentId, body.request))

    @app.post("/v1/cn-00/institutional/registrar/execute")
    def institutional_registrar_execute(
        body: RegistrarExecute, actor: Principal = Depends(principal),
        ingest: str | None = Header(default=None, alias="X-FojasIA-Registrar-Ingest"),
    ):
        require_executor(actor)
        return ops_call(lambda: execute_registrar(
            ingest, body.operationId, body.intentId, body.authorizationId, body.request,
        ))

    @app.post("/v1/cn-00/institutional/registrar/receipt")
    def institutional_registrar_receipt(
        body: RegistrarReceipt, actor: Principal = Depends(principal),
        ingest: str | None = Header(default=None, alias="X-FojasIA-Registrar-Ingest"),
    ):
        require_executor(actor)
        return ops_call(lambda: ingest_registrar(ingest, body.operationId, body.request, body.txHash))

    @app.get("/v1/cn-00/institutional/observe")
    def institutional_observe(actor: Principal = Depends(principal)):
        require_reader(actor)
        return ops_call(observe_institutional_ops)

    return app
