"""Initialize the dedicated synthetic CN-00 database and its restricted roles."""

from hashlib import sha256
import json
from pathlib import Path
from uuid import uuid5

from psycopg import sql

from .server import CASE, MODEL, ORG, QUOTE, ROLES, db, lexical_features, load_secret
from fojasia_api.policy import Role
from property_tracking.source import DEMO_PARCEL

MIGRATIONS = Path("/opt/components/platform/database/migrations")
RAG_SCHEMA = Path("/opt/components/rag/sql/pre_rag.sql")
TRACKING_SCHEMA = Path(__file__).resolve().parents[2] / "property_tracking/schema.sql"
TGR_EVIDENCE_SCHEMA = Path(__file__).with_name("tgr_evidence.sql")


def initialize():
    with db("postgres", None) as conn:
        for relation, migration in (
            ("fojas.expediente", MIGRATIONS / "001_document_model.up.sql"),
            ("fojas.expediente_access", MIGRATIONS / "002_pre_api.up.sql"),
            ("fojas.approval_request", MIGRATIONS / "003_pre_approvals.up.sql"),
            ("pre_rag.principals", RAG_SCHEMA),
            ("fojas.property_tracking", TRACKING_SCHEMA),
        ):
            if conn.execute("SELECT to_regclass(%s)", (relation,)).fetchone()[0] is None:
                conn.execute(migration.read_text())

        conn.execute("""
            CREATE TABLE IF NOT EXISTS fojas.cn00_review (
                approval_id uuid PRIMARY KEY REFERENCES fojas.approval_request(id),
                expediente_id uuid NOT NULL REFERENCES fojas.expediente(id),
                received_at timestamptz NOT NULL DEFAULT now(),
                observation text,
                reviewed_at timestamptz,
                manifest_sha256 text CHECK (manifest_sha256 ~ '^[a-f0-9]{64}$')
            )
        """)
        for role in ("cn00_api", "cn00_reader"):
            if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (role,)).fetchone():
                conn.execute(sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS")
                             .format(sql.Identifier(role)))
            conn.execute(sql.SQL("ALTER ROLE {} PASSWORD {}").format(sql.Identifier(role), sql.Literal(load_secret(role))))
        conn.execute("""
            GRANT USAGE ON SCHEMA fojas TO cn00_api;
            GRANT SELECT,INSERT ON fojas.document,fojas.document_version,fojas.workflow_event,
                fojas.api_request,fojas.approval_request,fojas.approval_decision,fojas.cn00_review TO cn00_api;
            GRANT SELECT ON fojas.expediente,fojas.expediente_access TO cn00_api;
            GRANT UPDATE (workflow_version) ON fojas.expediente TO cn00_api;
            GRANT UPDATE (status) ON fojas.document TO cn00_api;
            GRANT UPDATE (observation, reviewed_at, manifest_sha256) ON fojas.cn00_review TO cn00_api;
            GRANT SELECT ON fojas.property_tracking TO cn00_api;
            GRANT UPDATE (active,next_review_at,latest,last_review_at,last_review_status)
                ON fojas.property_tracking TO cn00_api;
            GRANT SELECT,INSERT ON fojas.property_valuation_alert TO cn00_api;
            GRANT USAGE ON SCHEMA pre_rag TO cn00_reader;
            GRANT EXECUTE ON FUNCTION pre_rag.session_tenant(), pre_rag.session_case() TO cn00_reader;
            GRANT SELECT ON pre_rag.sources,pre_rag.chunks TO cn00_reader
        """)
        conn.execute(TGR_EVIDENCE_SCHEMA.read_text())
        conn.execute(Path(__file__).with_name("case_source_evidence.sql").read_text())
        conn.execute(Path(__file__).with_name("agent_workspace.sql").read_text())
        conn.execute("INSERT INTO fojas.organization (id) VALUES (%s) ON CONFLICT DO NOTHING", (ORG,))
        conn.execute("INSERT INTO fojas.expediente(id,organization_id) VALUES (%s,%s) ON CONFLICT DO NOTHING", (CASE, ORG))
        for role, actor in ROLES.items():
            conn.execute(
                """INSERT INTO fojas.expediente_access (organization_id,expediente_id,actor_ref,can_upload,can_approve)
                   VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
                (ORG, CASE, actor, role == Role.GESTOR, role == Role.APROBADOR),
            )
            conn.execute(
                """INSERT INTO fojas.property_tracking (id,organization_id,actor_id,commune,block,lot,authorized)
                   VALUES (%s,%s,%s,%s,%s,%s,true) ON CONFLICT (organization_id,actor_id,commune,block,lot) DO NOTHING""",
                (uuid5(CASE, str(actor)), ORG, actor, DEMO_PARCEL.commune, DEMO_PARCEL.block, DEMO_PARCEL.lot),
            )
        for role in ("cn00_reader", "cn00_api"):
            conn.execute("INSERT INTO pre_rag.principals VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                         (role, str(ORG), str(CASE)))
        digest = sha256(QUOTE.encode()).hexdigest()
        conn.execute(
            """INSERT INTO pre_rag.sources VALUES
               (%s,%s,'cn00-inscripcion',%s,'https://drive.google.com/file/d/cn00-fixture/view',
                'https://www.minvu.gob.cl/','pending',true,false,'2026-12-18','2027-01-01','synthetic',%s)
                ON CONFLICT DO NOTHING""", (str(ORG), str(CASE), digest, MODEL),
        )
        conn.execute(
            """INSERT INTO pre_rag.chunks (tenant,case_id,source,version,ordinal,page,start_offset,end_offset,
                   content,page_sha256,content_sha256,embedding)
               VALUES (%s,%s,'cn00-inscripcion',%s,0,1,0,%s,%s,%s,%s,%s::vector)
               ON CONFLICT DO NOTHING""",
            (str(ORG), str(CASE), digest, len(QUOTE), QUOTE, digest, digest, json.dumps(lexical_features(QUOTE))),
        )


if __name__ == "__main__":
    initialize()
