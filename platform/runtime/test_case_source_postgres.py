"""Exercise CN-00 against disposable PostgreSQL using synthetic source responses."""

from datetime import datetime, timedelta, timezone
import json
from os import environ
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch
from uuid import UUID, uuid4

import psycopg
from fastapi.testclient import TestClient

from . import server
from .case_source_evidence import CBR_URL, SII_URL, Observation, register
from .tgr_evidence import TgrRead, register as register_tgr


@skipUnless(environ.get("FOJASIA_CASE_SOURCE_TEST") == "isolated", "Requires a disposable CN-00 database")
class CaseSourcePostgresTest(TestCase):
    def test_case_evidence_lifecycle_and_scope(self):
        organization, case = server.ORG, server.CASE
        instant = datetime(2026, 12, 19, 16, tzinfo=timezone.utc)
        grants = [{"organization_id": str(organization), "case_id": str(case),
                   "actor_id": str(server.ROLES[server.Role.GESTOR]),
                   "commune": "El Bosque", "block": 9001, "lot": 42}]
        base = {"mode": "live", "sourceUrl": SII_URL, "flowVersion": "2"}
        confirmed = base | {"status": "ok", "amountClp": 12_345_678, "observedAt": instant.isoformat()}
        failed = base | {"status": "source_unavailable", "observedAt": (instant + timedelta(minutes=1)).isoformat()}
        source = Mock(side_effect=[confirmed, confirmed, failed])
        load_config = server.load_secret

        def read_config(name):
            if name == "sii-case-access.json":
                return json.dumps(grants)
            if name == "sii-assessment-token":
                return "synthetic-private-reader-token"
            return load_config(name)

        gestor = {"Authorization": "Bearer " + load_config("token-gestor")}
        profesional = {"Authorization": "Bearer " + load_config("token-profesional")}
        endpoint = "/v1/cn-00/fuentes/sii"
        evidence_endpoint = f"/v1/expedientes/{case}/evidence-query"
        with patch.object(server, "load_secret", read_config), patch.object(server, "live_assessment", source):
            with TestClient(server.create_demo_app()) as client:
                self.assertTrue(client.get("/v1/cn-00", headers=gestor).json()["siiEvidenceLookup"])
                self.assertEqual(client.post(endpoint).status_code, 401)
                self.assertFalse(client.get("/v1/cn-00", headers=profesional).json()["siiEvidenceLookup"])
                self.assertEqual(client.post(endpoint, headers=profesional).status_code, 403)
                source.assert_not_called()

                question = {"question": "¿Cuál es el avalúo fiscal?"}
                result = client.post(evidence_endpoint, headers=profesional, json=question).json()
                self.assertEqual(result["status"], "abstained")
                first_response = client.post(endpoint, headers=gestor)
                replay_response = client.post(endpoint, headers=gestor)
                self.assertEqual(first_response.status_code, 200, first_response.text)
                self.assertEqual(replay_response.status_code, 200, replay_response.text)
                first, replay = first_response.json(), replay_response.json()
                self.assertEqual(first["evidenceVersion"], replay["evidenceVersion"])
                self.assertEqual(source.call_args.args[1], {"commune": "El Bosque", "block": 9001, "lot": 42})
                response = client.post(evidence_endpoint, headers=profesional, json=question).json()
                self.assertEqual(response["status"], "review_required")
                citation, = response["citations"]
                self.assertEqual(citation["version"], first["evidenceVersion"])
                self.assertEqual(citation["sourceFlowVersion"], "2")
                self.assertIn("$12.345.678 CLP", citation["quote"])

                self.assertEqual(client.post(endpoint, headers=gestor).json()["status"], "source_unavailable")
                self.assertEqual(client.post(evidence_endpoint, headers=profesional, json=question).json()["status"], "abstained")
                self.assertEqual(client.post(f"/v1/expedientes/{uuid4()}/evidence-query",
                                             headers=gestor, json=question).status_code, 404)

                document = client.post("/v1/cn-00/inscripcion", headers=gestor).json()
                assisted = Observation.from_assisted_cbr({"institution": "cbr_buin", "operation": "property-index",
                                                          "mode": "assisted", "source_url": CBR_URL,
                                                          "observed_at": instant.isoformat(), "status": "ok"})
                other_organization, other_case = uuid4(), uuid4()
                with server.db("postgres", psycopg.rows.tuple_row) as connection:
                    connection.execute("INSERT INTO fojas.organization (id) VALUES (%s)", (other_organization,))
                    connection.execute("INSERT INTO fojas.expediente (id,organization_id) VALUES (%s,%s)",
                                       (other_case, other_organization))
                    register(connection, other_organization, other_case, Observation.from_assessment(confirmed))
                    cbr_version = register(connection, organization, case, assisted,
                                           document=UUID(document["documentId"]), document_version=UUID(document["versionId"]))
                    register_tgr(connection, organization, case, TgrRead(instant, "2", "ok"))
                with server.db("cn00_api", psycopg.rows.tuple_row) as connection, self.assertRaises(psycopg.errors.InsufficientPrivilege):
                    register(connection, other_organization, other_case, Observation.from_assessment(failed))
                with server.reader(str(organization), str(case)) as connection:
                    rows = connection.execute("SELECT institution, status FROM fojas.case_source_evidence ORDER BY 1,2").fetchall()
                self.assertEqual(rows, [("cbr_buin", "ok"), ("sii", "ok"), ("sii", "source_unavailable")])

                response = client.post(evidence_endpoint, headers=profesional,
                                       json={"question": "¿Qué comprobó el índice del CBR de Buin?"}).json()
                self.assertEqual(response["citations"][0]["version"], cbr_version)
                self.assertEqual(response["citations"][0]["sourceMode"], "assisted")
                self.assertEqual(client.post(evidence_endpoint, headers=profesional,
                                             json={"question": "¿Cuánto debo en contribuciones TGR?"}).json()["status"], "abstained")
