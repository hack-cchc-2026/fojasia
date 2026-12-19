"""Versioned SII and assisted CBR observations for the authorized CN-00 case."""

from argparse import ArgumentParser
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import re
import sys
from uuid import UUID

from .tgr_evidence import STATUSES, scoped_evidence

SII_URL = "https://www2.sii.cl/vicana/Menu/ConsultarAntecedentesSC"
CBR_URL = "https://www.cbrbuin.cl/solicitudes/indices/indices_propiedad.php"
SII_QUESTION = re.compile(r"\b(?:sii|servicio de impuestos internos|aval[uú]o fiscal)\b", re.I)
SII_OTHER_ASSERTION = re.compile(r"\b(?:dominio|propietari\w*|due[ñn]\w*|valor comercial|valor de mercado|deuda|grav[aá]men\w*)\b", re.I)
CBR_QUESTION = re.compile(r"\b(?:cbr(?: de)? buin|conservador de bienes ra[ií]ces de buin|[íi]ndice de propiedad)\b", re.I)
CBR_INDEX_QUESTION = re.compile(r"\b(?:[íi]ndice|coinciden\w*|encontr\w*|resultado de la consulta)\b", re.I)
CBR_OTHER_ASSERTION = re.compile(r"\b(?:grav[aá]men\w*|hipotec\w*|prohibici\w*|due[ñn]\w*|propietari\w*)\b", re.I)
FLOW_VERSION = re.compile(r"[0-9]{1,3}(?:\.[0-9]{1,3}){0,2}")
PERIOD = re.compile(r"[0-9A-Za-zÁÉÍÓÚÜÑáéíóúüñ .°º/-]{1,40}")

INSERT = """
INSERT INTO fojas.case_source_evidence
    (organization_id, expediente_id, institution, observed_at, flow_version, status,
     version, amount_clp, period, document_id, document_version_id)
VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
ON CONFLICT (organization_id, expediente_id, institution, observed_at) DO NOTHING
RETURNING version
"""
AT_INSTANT = """
SELECT version FROM fojas.case_source_evidence
WHERE organization_id=%s AND expediente_id=%s AND institution=%s AND observed_at=%s
"""
LATEST = """
SELECT observed_at, flow_version, status, version, amount_clp, period
FROM fojas.case_source_evidence
WHERE organization_id=%s AND expediente_id=%s AND institution=%s
ORDER BY observed_at DESC LIMIT 1
"""


def source_time(value):
    if type(value) is not str:
        raise ValueError("invalid_source_time")
    instant = datetime.fromisoformat(value)
    if instant.tzinfo is None:
        raise ValueError("invalid_source_time")
    return instant.astimezone(timezone.utc)


@dataclass(frozen=True)
class Observation:
    institution: str
    observed_at: datetime
    flow_version: str | None
    status: str
    amount_clp: int | None = None
    period: str | None = None

    @classmethod
    def from_assessment(cls, result):
        if (result.get("mode"), result.get("sourceUrl")) != ("live", SII_URL):
            raise ValueError("invalid_assessment_evidence")
        status = result.get("status")
        flow = result.get("flowVersion")
        if status == "source_unavailable" and flow is None and result.get("observedAt") is None:
            return cls("sii", datetime.now(timezone.utc), None, status)
        if type(status) is not str or status not in STATUSES or type(flow) is not str or not FLOW_VERSION.fullmatch(flow):
            raise ValueError("invalid_assessment_evidence")
        amount, period = result.get("amountClp"), result.get("period")
        if status == "ok":
            if type(amount) is not int or not 0 <= amount < 2**63:
                raise ValueError("invalid_assessment_amount")
            if period is not None and (type(period) is not str or not PERIOD.fullmatch(period)):
                raise ValueError("invalid_assessment_period")
        elif amount is not None or period is not None:
            raise ValueError("unexpected_assessment_amount")
        return cls("sii", source_time(result.get("observedAt")), flow, status, amount, period)

    @classmethod
    def from_assisted_cbr(cls, receipt):
        fields = {"institution", "operation", "mode", "source_url", "observed_at", "status"}
        if not isinstance(receipt, dict) or set(receipt) != fields:
            raise ValueError("invalid_cbr_receipt")
        if (receipt["institution"], receipt["operation"], receipt["mode"], receipt["source_url"]) != (
            "cbr_buin", "property-index", "assisted", CBR_URL,
        ):
            raise ValueError("invalid_cbr_receipt")
        status = receipt["status"]
        if type(status) is not str or status not in {"ok", "not_found", "manual_required", "source_unavailable"}:
            raise ValueError("invalid_cbr_receipt")
        return cls("cbr_buin", source_time(receipt["observed_at"]), "1", status)


def register(connection, organization, case, observation, *, document=None, document_version=None):
    scope = (organization, case, observation.institution, observation.observed_at)
    provenance = ("assessment", "live", SII_URL) if observation.institution == "sii" else ("property-index", "assisted", CBR_URL)
    value = (observation.institution, *provenance, observation.observed_at.isoformat(), observation.flow_version,
             observation.status, observation.amount_clp, observation.period, str(document), str(document_version))
    version = sha256(json.dumps(value, separators=(",", ":")).encode()).hexdigest()
    with connection.transaction():
        inserted = connection.execute(INSERT, scope + (
            observation.flow_version, observation.status, version, observation.amount_clp, observation.period,
            document, document_version,
        )).fetchone()
        if not inserted and connection.execute(AT_INSTANT, scope).fetchone() != (version,):
            raise ValueError("conflicting_source_observation")
    return version


def with_case_sources(retrieve):
    def find(connection, query, embedding, *, model_revision):
        text = query.text
        if CBR_QUESTION.search(text):
            institution = "cbr_buin"
        elif SII_QUESTION.search(text):
            institution = "sii"
        else:
            return retrieve(connection, query, embedding, model_revision=model_revision)

        row = scoped_evidence(connection, query, LATEST, institution)
        result = {"citations": [], "externalExecutionAllowed": False}
        if not row or row[2] != "ok":
            return result

        observed_at, flow_version, _, version, amount, period = row
        if institution == "sii":
            if SII_OTHER_ASSERTION.search(text):
                return result
            source, url, mode = "Servicio de Impuestos Internos (SII)", SII_URL, "live"
            amount_clp = f"{amount:,}".replace(",", ".")
            fiscal_period = f"Período informado por el SII: {period}." if period else "El listado no informó el período fiscal."
            quote = f"El SII informó un avalúo fiscal de ${amount_clp} CLP. {fiscal_period}"
        else:
            if not CBR_INDEX_QUESTION.search(text) or CBR_OTHER_ASSERTION.search(text):
                return result
            source, url, mode = "CBR de Buin", CBR_URL, "assisted"
            quote = ("Una consulta asistida al índice de propiedad del CBR de Buin registró una coincidencia "
                     "para la versión documental asociada. El examen del dominio y las cargas requiere sus propios antecedentes.")

        result["citations"].append({
            "citationId": sha256(f"{query.tenant}/{query.case}/{version}".encode()).hexdigest(),
            "source": source, "version": version, "officialUrl": url, "page": None,
            "observedAt": observed_at.isoformat(), "sourceMode": mode, "sourceFlowVersion": flow_version, "quote": quote,
        })
        return result

    return find


def main():
    from psycopg import Error, rows

    from .server import db

    parser = ArgumentParser(description="Vincular un resultado asistido del CBR de Buin a una versión autorizada.")
    for name in ("organization_id", "case_id", "document_id", "document_version_id"):
        parser.add_argument(name, type=UUID)
    args = parser.parse_args()
    raw = sys.stdin.buffer.read(8193)
    if len(raw) > 8192:
        raise SystemExit("El recibo supera el tamaño permitido.")
    try:
        observation = Observation.from_assisted_cbr(json.loads(raw))
        with db("postgres", rows.tuple_row) as connection:
            version = register(connection, args.organization_id, args.case_id, observation,
                               document=args.document_id, document_version=args.document_version_id)
    except (Error, OSError, ValueError, OverflowError):
        raise SystemExit("No se registró la observación. Comprueba el recibo y la versión autorizada.") from None
    print(json.dumps({"status": observation.status, "version": version}))


if __name__ == "__main__":
    main()
