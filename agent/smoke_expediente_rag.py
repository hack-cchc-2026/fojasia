"""Run the synthetic FIA-029 smoke in disposable PostgreSQL/pgvector on Lima."""

from hashlib import sha256
import json
from pathlib import Path
import platform
from secrets import token_urlsafe
from unittest.mock import patch

from fastapi.testclient import TestClient
import psycopg
from psycopg import sql

from fojasia_api.pre_fixture import Sandbox
from fojasia_rag import store as rag_store

from agent.expediente_rag import create_hack_app

PGVECTOR = "pgvector/pgvector:pg17@sha256:b513c48566e4777cd3370451400000c78eda6a08131d68f4c31d4a76f27bd8fd"
MODEL = sha256(b"FIA-029 synthetic vectors").hexdigest()[:40]


def main():
    if platform.system() != "Linux":
        raise SystemExit("Run this smoke in Linux Lima.")
    with patch("fojasia_api.pre_fixture.PG_IMAGE", PGVECTOR), Sandbox() as sandbox:
        client = TestClient(sandbox.app)
        headers = sandbox.headers()
        headers["Content-Type"] = "application/json"
        case_response = client.post("/v1/expedientes", headers=headers, json={"synthetic": True})
        assert case_response.status_code == 201, case_response.status_code
        case = case_response.json()
        scope = (case["organizationId"], case["id"])
        password = token_urlsafe(30)
        quote = "Caso de prueba: revisar certificado sintético."
        fingerprint = sha256(quote.encode()).hexdigest()
        vector = [1.0] + [0.0] * 383
        schema = Path(rag_store.__file__).resolve().parents[1] / "sql" / "pre_rag.sql"

        with sandbox.admin() as conn:
            conn.execute(schema.read_text())
            conn.execute(sql.SQL("CREATE ROLE rag_fixture LOGIN NOINHERIT NOBYPASSRLS PASSWORD {}")
                         .format(sql.Literal(password)))
            conn.execute("INSERT INTO pre_rag.principals VALUES ('rag_fixture', %s, %s)", scope)
            conn.execute("GRANT USAGE ON SCHEMA pre_rag TO rag_fixture")
            conn.execute("GRANT EXECUTE ON FUNCTION pre_rag.session_tenant(), pre_rag.session_case() TO rag_fixture")
            conn.execute("GRANT SELECT ON pre_rag.sources, pre_rag.chunks TO rag_fixture")
            conn.execute("""INSERT INTO pre_rag.sources VALUES (
                %s, %s, 'fixture-buin', %s, 'https://drive.google.com/file/d/fixture/view',
                'https://www.minvu.gob.cl/', 'pending', true, false,
                now() - interval '1 hour', now() + interval '1 hour', 'synthetic', %s)""",
                         (*scope, fingerprint, MODEL))
            conn.execute("""INSERT INTO pre_rag.chunks (
                tenant, case_id, source, version, ordinal, page, start_offset, end_offset,
                content, page_sha256, content_sha256, embedding
            ) VALUES (%s, %s, 'fixture-buin', %s, 0, 1, 0, %s, %s, %s, %s, %s::vector)""",
                         (*scope, fingerprint, len(quote), quote, fingerprint, fingerprint, json.dumps(vector)))

        def reader(tenant, case_id):
            assert (tenant, case_id) == scope
            return psycopg.connect(**(sandbox.admin_args | {
                "user": "rag_fixture", "password": password, "row_factory": psycopg.rows.tuple_row,
                "options": "-c statement_timeout=5000",
            }))

        def embed(question):
            return vector if question == "certificado" else [0.0, 1.0] + [0.0] * 382

        app = create_hack_app(sandbox.service, sandbox.identity, connect_reader=reader,
                              embed_question=embed, model_revision=MODEL)
        client = TestClient(app)
        path = f"/v1/expedientes/{case['id']}/evidence-query"
        request_headers = {"Authorization": headers["Authorization"]}
        supported = client.post(path, headers=request_headers, json={"question": "certificado"})
        assert supported.status_code == 200, supported.status_code
        result = supported.json()
        assert result["status"] == "review_required" and len(result["citations"]) == 1
        assert result["citations"][0]["version"] == fingerprint
        assert result["externalExecutionAllowed"] is False

        empty = client.post(path, headers=request_headers, json={"question": "astronomía"})
        assert empty.status_code == 200 and empty.json()["status"] == "abstained"
        assert empty.json()["citations"] == []

        out_of_scope = client.post(path, headers={"Authorization": "Bearer " + sandbox.tokens["other"]},
                                   json={"question": "certificado"})
        assert out_of_scope.status_code == 404

    print("FIA-029: PostgreSQL/pgvector, cita sintética, abstención y acceso denegado verificados.")


if __name__ == "__main__":
    main()
