from contextlib import contextmanager, nullcontext
from hashlib import sha256
from unittest import TestCase
from uuid import uuid4

from fastapi.testclient import TestClient
from fojasia_api.app import FixtureIdentity, Service
from fojasia_api.policy import Principal, Role
from fojasia_rag.store import SQL

from agent.expediente_rag import create_hack_app


class Rows:
    def __init__(self, rows):
        self.rows = rows

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows


class ExpedienteRagTests(TestCase):
    def setUp(self):
        self.organization = uuid4()
        self.case = uuid4()
        self.owner = Principal(self.organization, uuid4(), frozenset({Role.GESTOR}))
        self.other = Principal(uuid4(), uuid4(), self.owner.roles)
        self.identity = FixtureIdentity({"owner": self.owner, "other": self.other})
        self.path = f"/v1/expedientes/{self.case}/evidence-query"
        self.model = "a" * 40
        self.reader_scope = (str(self.organization), str(self.case))
        self.calls = []
        self.quote = "Expediente de ejemplo: revisar el certificado sintético."
        self.rows = [(
            *self.reader_scope, "fixture-buin", "b" * 64,
            "https://drive.google.com/file/d/fixture/view", "https://www.minvu.gob.cl/",
            1, "c" * 64, 0, len(self.quote), self.quote, sha256(self.quote.encode()).hexdigest(),
            "pending", self.model, 1, 1, 0.03,
        )]
        app = create_hack_app(
            Service(lambda: nullcontext(self), None), self.identity,
            connect_reader=self.connect_reader, embed_question=self.embed, model_revision=self.model,
        )
        self.client = TestClient(app)

    def execute(self, sql, args=None):
        if "FROM fojas.expediente e JOIN fojas.expediente_access" in sql:
            if args != (self.organization, self.case, self.owner.actor_id):
                return Rows([])
            return Rows([{"id": self.case, "organization_id": self.organization,
                          "status": "created", "workflow_version": 2}])
        if "FROM fojas.document d" in sql:
            return Rows([])
        self.fail(f"Consulta inesperada de plataforma: {sql}")

    def embed(self, question):
        self.calls.append(("embed", question))
        return [1.0] + [0.0] * 383

    @contextmanager
    def connect_reader(self, tenant, case):
        self.calls.append(("connect", tenant, case))
        fixture = self

        class Reader:
            def transaction(self):
                return nullcontext()

            def execute(self, sql, args=None):
                if sql == "SET TRANSACTION READ ONLY":
                    return Rows([])
                if "pg_catalog.pg_roles" in sql:
                    return Rows([(False, False)])
                if "pre_rag.session_tenant()" in sql:
                    return Rows([fixture.reader_scope])
                fixture.assertEqual(sql, SQL)
                fixture.assertEqual((args["tenant"], args["case"]), (tenant, case))
                fixture.assertEqual(args["model"], fixture.model)
                return Rows(fixture.rows)

        yield Reader()

    def ask(self, actor="owner", question="¿Qué certificado debo revisar?"):
        headers = {"Authorization": f"Bearer {actor}"} if actor else {}
        return self.client.post(self.path, headers=headers, json={"question": question})

    def test_authorized_case_returns_versioned_citation_for_review(self):
        response = self.ask()
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertEqual(result["expedienteId"], str(self.case))
        self.assertEqual(result["workflowVersion"], 2)
        self.assertEqual(result["embeddingModelRevision"], self.model)
        self.assertEqual(result["status"], "review_required")
        self.assertEqual(result["framework"], "langchain-core")
        self.assertEqual(result["generationMode"], "extractive_fallback_no_llm")
        self.assertIs(result["externalExecutionAllowed"], False)
        self.assertIs(result["legalValidityVerified"], False)
        self.assertIs(result["humanReviewRequired"], True)
        self.assertEqual(len(result["citations"]), 1)
        citation = result["citations"][0]
        self.assertEqual(citation["quote"], self.quote)
        self.assertEqual(citation["version"], "b" * 64)
        self.assertEqual(citation["officialUrl"], "https://www.minvu.gob.cl/")
        self.assertNotIn("driveUrl", citation)
        self.assertEqual(self.calls[-1], ("connect", *self.reader_scope))

    def test_empty_result_abstains(self):
        self.rows = []
        response = self.ask()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "abstained")
        self.assertEqual(response.json()["citations"], [])
        self.assertIs(response.json()["humanReviewRequired"], True)

    def test_unauthorized_requests_do_not_reach_rag(self):
        self.assertEqual(self.ask(None).status_code, 401)
        self.assertEqual(self.ask("other").status_code, 404)
        self.assertEqual(self.calls, [])

    def test_input_cannot_supply_scope_and_utf8_limit_precedes_embedding(self):
        response = self.client.post(self.path, headers={"Authorization": "Bearer owner"},
                                    json={"question": "consulta", "tenant": str(self.other.organization_id)})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.ask(question="á" * 513).status_code, 422)
        self.assertEqual(self.ask(question=" ").status_code, 422)
        self.assertEqual(self.calls, [])

    def test_wrong_database_scope_returns_sanitized_error(self):
        self.reader_scope = (str(self.other.organization_id), str(self.case))
        response = self.ask()
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["code"], "evidence_unavailable")
        self.assertNotIn(self.quote, response.text)
