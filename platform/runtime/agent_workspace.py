"""Persist the case conversation and plan. Keep browser previews in memory."""

from datetime import datetime, timedelta, timezone
import re
from threading import Lock
from uuid import uuid4

from psycopg.types.json import Jsonb

from fojasia_api.app import ApiError

from .case_source_evidence import CBR_URL, SII_URL
from .tgr_evidence import OFFICIAL_URL as TGR_URL


TOOLS = {
    "tgr": {"title": "Consultar certificado de contribuciones", "institution": "TGR", "operation": "contribution-debt"},
    "sii": {"title": "Consultar avalúo fiscal", "institution": "SII", "operation": "assessment"},
    "cbr": {"title": "Consultar índice de propiedad", "institution": "CBR de Buin", "operation": "property-index"},
}
REVIEW_PORTALS = {"tgr": TGR_URL, "sii": SII_URL, "cbr": CBR_URL}
REVIEW_WINDOW = timedelta(minutes=15)
RESULT_STATUS = {"ok", "not_found", "manual_required", "source_unavailable", "layout_changed", "permission_required"}
PHASES = ("portal", "form", "waiting")
READ_INTENT = re.compile(r"\b(?:consult\w*|verific\w*|revis\w*|obt[eé]n\w*|busc\w*|solicit\w*|descarg\w*|saca\w*)\b", re.I)
SII = re.compile(r"\b(?:sii|aval[uú]o(?: fiscal)?)\b", re.I)
TGR = re.compile(r"\b(?:tgr|tesorer[ií]a|contribuciones)\b", re.I)
CBR = re.compile(r"\b(?:cbr(?: de buin)?|conservador de buin|[íi]ndice de propiedad)\b", re.I)
INFORMATIONAL = re.compile(r"^\W*(?:c[oó]mo|qu[eé] (?:es|acredita|significa|documentos)|est[aá] disponible|d[oó]nde)\b", re.I)
FOLLOWUP = re.compile(r"^\W*(?:y\s+(?:el|la)\s+|(?:el\s+)?certificado de contribuciones\b)", re.I)
ALL_READS = re.compile(r"\b(?:los tres tr[aá]mites|las tres consultas)\b", re.I)
CHANGE = re.compile(r"\b(?:en vez de|en lugar de|cambia(?:r)? el objetivo|solo quiero)\b", re.I)
SAVE = "UPDATE fojas.agent_workspace SET state=%s WHERE (organization_id,expediente_id,actor_ref)=(%s,%s,%s)"
READ = "SELECT state FROM fojas.agent_workspace WHERE (organization_id,expediente_id,actor_ref)=(%s,%s,%s)"
SET_ACTOR = "SELECT set_config('fojas.workspace_actor', %s, true)"


def now():
    return datetime.now(timezone.utc)


def tools_for(text):
    if INFORMATIONAL.search(text) or not (READ_INTENT.search(text) or FOLLOWUP.search(text)):
        return []
    # A change expressed as “consulta X en vez de Y” proposes only X.
    target = re.split(r"\b(?:en vez de|en lugar de)\b", text, maxsplit=1, flags=re.I)[0]
    if ALL_READS.search(target):
        return ["sii", "tgr", "cbr"]
    return [tool for tool, pattern in (("sii", SII), ("tgr", TGR), ("cbr", CBR)) if pattern.search(target)]


def new_state():
    return {"revision": 0, "planVersion": 0, "messages": [], "steps": [], "requests": []}


def add_message(state, kind, text, *, citations=()):
    state["messages"] = (state["messages"] + [{"id": str(uuid4()), "kind": kind, "text": text,
                                               "at": now().isoformat(), "citations": list(citations)}])[-30:]


def stale_step(state):
    return next((step for step in state["steps"] if step["status"] == "running"
                 and now() - datetime.fromisoformat(step["startedAt"]) > timedelta(seconds=75)), None)


def assisted_review(step, instant):
    if step["status"] != "manual_required":
        return None
    expires_at = datetime.fromisoformat(step["events"][-1]["at"]) + REVIEW_WINDOW
    return {
        "attemptId": step["attempt"], "expiresAt": expires_at.isoformat(), "expired": expires_at <= instant,
        "sourceUrl": REVIEW_PORTALS[step["tool"]], "responsible": "Cuenta que inició la lectura",
        "requirement": "Completa la verificación solicitada por la institución en su portal.",
        "nextStep": "Inicia una nueva consulta desde FojasIA." if expires_at <= instant
        else "Vuelve al plan y confirma la revisión para iniciar otra consulta.",
    }


class Workspace:
    def __init__(self, connect):
        self.connect = connect
        self.previews = {}
        self.preview_lock = Lock()
        self.certificates = {}

    def change(self, scope, apply):
        with self.connect() as connection:
            connection.execute(SET_ACTOR, (str(scope[2]),))
            connection.execute("""
                INSERT INTO fojas.agent_workspace (organization_id,expediente_id,actor_ref)
                VALUES (%s,%s,%s) ON CONFLICT DO NOTHING
            """, scope)
            row = connection.execute(READ + " FOR UPDATE", scope).fetchone()
            state = row["state"] or new_state()
            stale = stale_step(state)
            if stale:
                stale.update(status="source_unavailable", phase=None, result={"status": "source_unavailable"})
                self.event(stale, "source_unavailable")
            value = apply(state)
            state["revision"] = state.get("revision", 0) + 1
            connection.execute(SAVE, (Jsonb(state), *scope))
        return value

    def snapshot(self, scope):
        with self.connect() as connection:
            connection.execute(SET_ACTOR, (str(scope[2]),))
            row = connection.execute(READ, scope).fetchone()
        state = row["state"] if row else new_state()
        if stale_step(state):
            self.change(scope, lambda _: None)
            with self.connect() as connection:
                connection.execute(SET_ACTOR, (str(scope[2]),))
                state = connection.execute(READ, scope).fetchone()["state"]
        latest = max((step for step in state["steps"] if step.get("attempt")),
                     key=lambda step: step["startedAt"], default=None)
        active = latest if latest and latest["status"] == "running" else None
        with self.preview_lock:
            value = self.previews.get(latest["attempt"]) if latest else None
            frames = dict(value[1]) if value and value[0] > now() else {}
            instant = now()
            ready = {step.get("attempt") for step in state["steps"] if step["tool"] == "tgr"
                     and step["status"] == "ok" and self.certificates.get((scope, step.get("attempt")), (instant,))[0] > instant}
        for step in state["steps"]:
            if step.get("attempt") in ready:
                step["certificateReady"] = True
            if review := assisted_review(step, instant):
                step["review"] = review
        preview = frames.get(active["phase"]) if active else None
        return {key: state[key] for key in ("revision", "planVersion", "messages", "steps")} | {
            "preview": preview, "browserFrames": frames,
        }

    def submit(self, scope, request_id, text, informational, *, execute_mode=None):
        selected = tools_for(text)

        def update(state):
            if request_id in state["requests"]:
                return
            if execute_mode and selected and any(step["status"] == "running" for step in state["steps"]):
                raise ApiError(409, "workspace_step_running")
            add_message(state, "user", text)
            changed = False
            if selected:
                active = {step["tool"] for step in state["steps"] if step["status"] != "not_applicable"}
                if CHANGE.search(text):
                    if any(step["status"] == "running" and step["tool"] not in selected for step in state["steps"]):
                        raise ApiError(409, "workspace_step_running")
                    for step in state["steps"]:
                        if step["tool"] not in selected and step["status"] != "not_applicable":
                            step.update(previousStatus=step["status"], status="not_applicable")
                            changed = True
                for tool in selected:
                    if tool not in active:
                        previous = next((step for step in state["steps"] if step["tool"] == tool), None)
                        if previous:
                            previous["status"] = previous.pop("previousStatus")
                        else:
                            state["steps"].append({"id": str(uuid4()), "tool": tool, **TOOLS[tool], "status": "planned",
                                                   "phase": None, "result": None, "events": []})
                        changed = True
                if changed:
                    state["planVersion"] += 1
                pending = [step for tool in selected for step in state["steps"] if step["tool"] == tool
                           and step["status"] in {"planned", "permission_required", "source_unavailable", "layout_changed"}]
                if execute_mode:
                    add_message(state, "agent", "Inicio las lecturas solicitadas y mostraré su avance en el plan."
                                if pending else "El plan conserva el resultado o el próximo paso de esas consultas.")
                else:
                    add_message(state, "agent", "Revisa el plan y autoriza la lectura que quieres ejecutar.")
            else:
                add_message(state, "agent", informational["answer"], citations=informational["citations"])
            state["requests"] = (state["requests"] + [request_id])[-50:]
            if execute_mode and selected and pending:
                return self.begin(pending[0], execute_mode), [item["id"] for item in pending[1:]]

        return self.change(scope, update)

    def begin(self, step, mode):
        step.update(attempt=str(uuid4()), startedAt=now().isoformat(), mode=mode, status="running",
                    phase="starting", result=None)
        self.event(step, "starting")
        return step["tool"], step["attempt"]

    def step_action(self, scope, step_id, action, mode, request_id, *, review_attempt=None, can_review):
        def update(state):
            step = next((step for step in state["steps"] if step["id"] == step_id), None)
            if step is None:
                raise ApiError(404, "workspace_step_missing")
            if request_id in state["requests"]:
                return None
            if step["status"] == "running" and action == "execute" and review_attempt is None:
                return None
            renew_tgr = action == "execute" and step["tool"] == "tgr" and step["status"] == "ok"
            if not renew_tgr and step["status"] not in {"planned", "manual_required", "source_unavailable", "layout_changed", "not_found", "permission_required"}:
                raise ApiError(409, "workspace_step_unchanged")
            review = assisted_review(step, now())
            if review and review_attempt != review["attemptId"]:
                raise ApiError(409, "workspace_review_changed")
            if not review and (action == "confirm_review" or review_attempt is not None):
                raise ApiError(409, "workspace_review_changed")
            if action == "reject":
                step.update(status="rejected", phase=None)
                self.event(step, "rejected", attempt=review_attempt)
                state["requests"] = (state["requests"] + [request_id])[-50:]
                return None
            if review:
                if action == "confirm_review" and review["expired"]:
                    raise ApiError(409, "workspace_review_expired")
                if action == "execute" and not review["expired"]:
                    raise ApiError(409, "workspace_review_required")
                if not can_review(step["tool"]):
                    raise ApiError(403, "workspace_review_forbidden")
            if any(other["status"] == "running" for other in state["steps"]):
                raise ApiError(409, "workspace_step_running")
            if review:
                self.event(step, "review_expired" if review["expired"] else "review_confirmed", attempt=review_attempt)
            state["requests"] = (state["requests"] + [request_id])[-50:]
            return self.begin(step, mode)

        return self.change(scope, update)

    @staticmethod
    def event(step, stage, *, attempt=None):
        event = {"id": str(uuid4()), "stage": stage, "at": now().isoformat()}
        if attempt is not None:
            event["attemptId"] = attempt
        step["events"] = (step["events"] + [event])[-20:]

    def progress(self, scope, attempt, stage, preview):
        if stage not in PHASES:
            return
        with self.preview_lock:
            instant = now()
            self.previews = {key: value for key, value in self.previews.items() if value[0] > instant}
            if preview:
                _, frames = self.previews.get(attempt, (None, {}))
                self.previews[attempt] = (instant + timedelta(seconds=45), frames | {stage: preview})

        def update(state):
            for step in state["steps"]:
                if step.get("attempt") == attempt and step["status"] == "running":
                    step["phase"] = stage
                    self.event(step, stage)

        self.change(scope, update)

    def store_certificate(self, scope, attempt, parcel, document):
        with self.preview_lock:
            instant = now()
            self.certificates = {key: item for key, item in self.certificates.items() if item[0] > instant}
            if len(self.certificates) >= 8:
                del self.certificates[next(iter(self.certificates))]
            self.certificates[(scope, attempt)] = (instant + timedelta(minutes=5), parcel, document)

    def certificate(self, scope, step_id, parcel):
        step = next((item for item in self.snapshot(scope)["steps"] if item["id"] == step_id
                     and item["tool"] == "tgr" and item.get("certificateReady")), None)
        with self.preview_lock:
            entry = self.certificates.get((scope, step["attempt"])) if step else None
        if entry and entry[0] > now() and entry[1] == parcel:
            return entry[2]
        raise ApiError(404, "workspace_certificate_unavailable")

    def finish(self, scope, attempt, result, *, remaining=()):
        def update(state):
            for step in state["steps"]:
                if step.get("attempt") == attempt and step["status"] == "running":
                    status = result.get("status")
                    if status not in RESULT_STATUS:
                        status = "source_unavailable"
                    safe = {key: result[key] for key in (
                        "observedAt", "sourceUrl", "flowVersion", "amountClp", "period", "certificateAvailable",
                        "certificateEmailOffered", "nextAction", "evidenceVersion",
                    ) if key in result}
                    step.update(status=status, phase=None, result=safe | {"status": status})
                    self.event(step, status)
                    outcome = {
                        "ok": "Lectura confirmada. El resultado está en el panel de actividad.",
                        "manual_required": "El portal requiere una verificación humana. Puedes continuar en la fuente oficial.",
                        "permission_required": "Faltan los datos autorizados de este trámite en el expediente.",
                        "not_found": "La fuente informó que no encontró una coincidencia con los antecedentes consultados.",
                    }.get(status, "La fuente no entregó una respuesta que se pudiera confirmar.")
                    if step["tool"] == "tgr" and status == "ok":
                        outcome = {
                            "download_pdf": "FojasIA recibió una copia temporal. Puedes descargarla desde el panel central.",
                            "use_official_email": "El certificado está visible en TGR. Puedes pedir una copia por correo en el portal oficial.",
                            "view_official_certificate": "El certificado está visible en TGR. Abre el portal oficial para revisarlo.",
                        }.get(safe.get("nextAction"), outcome)
                    add_message(state, "agent", f"{step['institution']} · {outcome}")
                    for index, step_id in enumerate(remaining):
                        queued = next((item for item in state["steps"] if item["id"] == step_id
                                       and item["status"] in {"planned", "permission_required", "source_unavailable", "layout_changed"}), None)
                        if queued:
                            return self.begin(queued, step["mode"]), remaining[index + 1:]

        return self.change(scope, update)
