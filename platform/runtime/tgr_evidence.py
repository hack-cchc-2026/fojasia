"""Case-scoped evidence of certificate availability from the private FIA-054 reader."""

from argparse import ArgumentParser
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
import re
import sys
from unicodedata import normalize
from uuid import UUID

OFFICIAL_URL = "https://tgr.gob.cl/tramites-tgr/certificado-de-deuda-de-contribuciones/"
OPERATION = "contribution-debt"
CONFIRMATION = (
    "La consulta oficial de TGR confirmó la disponibilidad del certificado de deuda de contribuciones. "
    "La existencia y el monto de una deuda requieren revisar el documento."
)
STATUSES = {"ok", "not_found", "manual_required", "source_unavailable", "layout_changed"}
RECEIPT_FIELDS = {
    "institution", "operation", "mode", "status", "source_url", "observed_at",
    "flow_version", "amount_present", "period_present", "certificate_available",
}
TGR_QUESTION = re.compile(r"\b(?:tgr|tesorer[ií]a|contribuciones)\b", re.IGNORECASE)
DEBT_QUESTION = re.compile(
    r"\b(?:cu[aá]nto|monto|saldo|importe|debo|adeuda\w*|sin deuda|tiene deuda|hay deuda|existe deuda|deuda cero)\b",
    re.IGNORECASE,
)


def matches_uploaded_certificate(document, parcel):
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError

    if not document.startswith(b"%PDF-") or not document.rstrip().endswith(b"%%EOF"):
        raise ValueError("invalid_tgr_pdf")
    try:
        pdf = PdfReader(BytesIO(document), strict=True)
        if pdf.is_encrypted or not 1 <= len(pdf.pages) <= 10:
            raise ValueError("invalid_tgr_pdf")
        first_page = pdf.pages[0].extract_text()
    except (PyPdfError, OSError, TypeError, ValueError, NotImplementedError, RecursionError):
        raise ValueError("invalid_tgr_pdf") from None

    def plain(value):
        return " ".join(normalize("NFKD", value.upper()).encode("ascii", "ignore").decode().split())

    text = plain(first_page)
    commune = re.escape(plain(parcel["commune"]))
    role = rf"(?:[0-9]{{1,4}}\s*-\s*)?0*{parcel['block']}\s*-\s*0*{parcel['lot']}\b(?!\s*-)"
    return ("CERTIFICADO DE DEUDA" in text and "TESORERIA" in text
            and bool(re.search(rf"\bROL\s*:?\s*{commune}\s+{role}", text)))


INSERT = """
INSERT INTO fojas.tgr_evidence
    (organization_id, expediente_id, observed_at, flow_version, status, version)
VALUES (%s,%s,%s,%s,%s,%s)
ON CONFLICT (organization_id, expediente_id, observed_at) DO NOTHING
RETURNING version
"""
AT_INSTANT = """
SELECT version FROM fojas.tgr_evidence
WHERE organization_id=%s AND expediente_id=%s AND observed_at=%s
"""
LATEST = """
SELECT observed_at, flow_version, status, version
FROM fojas.tgr_evidence
WHERE organization_id=%s AND expediente_id=%s
ORDER BY observed_at DESC LIMIT 1
"""


@dataclass(frozen=True)
class TgrRead:
    observed_at: datetime
    flow_version: str
    status: str

    @classmethod
    def from_receipt(cls, fields: object):
        """Accept only the sanitized receipt emitted by the private operator CLI."""
        if not isinstance(fields, dict) or set(fields) != RECEIPT_FIELDS:
            raise ValueError("invalid_tgr_receipt")
        if (fields["institution"], fields["operation"], fields["mode"], fields["source_url"]) != (
            "tgr", OPERATION, "live", OFFICIAL_URL
        ):
            raise ValueError("invalid_tgr_receipt")
        status, flow_version = fields["status"], fields["flow_version"]
        if (type(status) is not str or status not in STATUSES
                or type(flow_version) is not str
                or not re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,3}){0,2}", flow_version)):
            raise ValueError("invalid_tgr_receipt")
        if (fields["amount_present"] is not False or fields["period_present"] is not False
                or fields["certificate_available"] is not (True if status == "ok" else None)):
            raise ValueError("invalid_tgr_receipt")
        raw_time = fields["observed_at"]
        if type(raw_time) is not str:
            raise ValueError("invalid_tgr_receipt")
        observed_at = datetime.fromisoformat(raw_time)
        if observed_at.tzinfo is None:
            raise ValueError("invalid_tgr_receipt")
        return cls(observed_at.astimezone(timezone.utc), flow_version, status)

    @property
    def version(self) -> str:
        value = ("tgr", OPERATION, OFFICIAL_URL, self.observed_at.isoformat(), self.flow_version, self.status)
        return sha256(json.dumps(value, separators=(",", ":")).encode()).hexdigest()


def register(connection, organization_id: UUID, case_id: UUID, observed: TgrRead) -> bool:
    """Keep the result immutable and make replay of the same receipt idempotent."""
    scope = (organization_id, case_id, observed.observed_at)
    with connection.transaction():
        if connection.execute(INSERT, scope + (observed.flow_version, observed.status, observed.version)).fetchone():
            return True
        if connection.execute(AT_INSTANT, scope).fetchone() != (observed.version,):
            raise ValueError("conflicting_tgr_receipt")
        return False


def scoped_evidence(connection, query, statement, *params):
    tenant, case = query.tenant, query.case
    with connection.transaction():
        connection.execute("SET TRANSACTION READ ONLY")
        scope = connection.execute(
            "SELECT pre_rag.session_tenant(), pre_rag.session_case(), "
            "NOT (rolsuper OR rolbypassrls) FROM pg_catalog.pg_roles WHERE rolname=session_user"
        ).fetchone()
        if scope != (tenant, case, True):
            raise ValueError("unprivileged_scoped_reader_required")
        return connection.execute(statement, (UUID(tenant), UUID(case), *params)).fetchone()


def with_tgr_evidence(retrieve: Callable) -> Callable:
    """Keep TGR questions in the official evidence channel for this case."""
    def find(connection, query, embedding, *, model_revision):
        if not TGR_QUESTION.search(query.text):
            return retrieve(connection, query, embedding, model_revision=model_revision)

        row = scoped_evidence(connection, query, LATEST)

        citations = []
        if row and row[2] == "ok" and not DEBT_QUESTION.search(query.text):
            observed_at, flow_version, _, version = row
            citation_id = sha256(f"{query.tenant}/{query.case}/{version}".encode()).hexdigest()
            citations.append({
                "citationId": citation_id,
                "source": "Tesorería General de la República (TGR)",
                "version": version,
                "officialUrl": OFFICIAL_URL,
                "page": None,
                "observedAt": observed_at.isoformat(),
                "sourceMode": "live",
                "sourceFlowVersion": flow_version,
                "quote": CONFIRMATION,
            })
        return {"citations": citations, "externalExecutionAllowed": False}

    return find


def main():
    from psycopg import Error, rows

    from .server import db

    parser = ArgumentParser(description="Registrar una lectura oficial de TGR en un expediente autorizado.")
    parser.add_argument("organization_id", type=UUID)
    parser.add_argument("case_id", type=UUID)
    args = parser.parse_args()
    raw = sys.stdin.buffer.read(8193)
    if len(raw) > 8192:
        raise SystemExit("El recibo sanitizado supera el tamaño permitido.")
    try:
        observed = TgrRead.from_receipt(json.loads(raw))
        with db("postgres", rows.tuple_row) as connection:
            inserted = register(connection, args.organization_id, args.case_id, observed)
    except (Error, OSError, ValueError, OverflowError):
        raise SystemExit("No se registró la evidencia de TGR. Comprueba el recibo y el expediente autorizado.") from None
    print(json.dumps({"status": observed.status, "version": observed.version, "registered": inserted}))


if __name__ == "__main__":
    main()
