"""Workspace round trip with disposable PostgreSQL and the fixture reader."""

from os import environ
from unittest import TestCase, skipUnless
from uuid import uuid4

from fastapi.testclient import TestClient

from . import server


@skipUnless(environ.get("FOJASIA_AGENT_WORKSPACE_TEST") == "isolated", "Requires disposable CN-00 and fixture reader")
class WorkspacePostgresTest(TestCase):
    def test_workspace_plan_preview_events_persistence_and_isolation(self):
        self.assertEqual(environ.get("FOJASIA_LOOKUP_FIXTURE"), "1")
        route = "/v1/cn-00/conversacion"
        gestor = {"Authorization": "Bearer " + server.load_secret("token-gestor")}
        profesional = {"Authorization": "Bearer " + server.load_secret("token-profesional")}
        with TestClient(server.create_demo_app()) as client:
            def send(text, *, request_id=None):
                response = client.post(route, headers=gestor, json={"text": text, "requestId": request_id or str(uuid4())})
                self.assertEqual(response.status_code, 200, response.text)
                return response.json()

            def act(step, action, request_id=None):
                response = client.post(f"{route}/pasos/{step['id']}", headers=gestor,
                                       json={"action": action, "requestId": request_id or str(uuid4())})
                self.assertEqual(response.status_code, 200, response.text)
                return response.json()

            self.assertEqual(client.get(route).status_code, 401)
            self.assertEqual(send("¿Qué documentos hay en este expediente?")["steps"], [])
            request_id = str(uuid4())
            first = send("Consulta el certificado de TGR", request_id=request_id)
            step, = first["steps"]
            self.assertEqual((first["planVersion"], step["tool"], step["status"]), (1, "tgr", "planned"))
            replay = send("Consulta el certificado de TGR", request_id=request_id)
            self.assertEqual(replay["messages"], first["messages"])
            outsider = client.get(route, headers=profesional).json()
            self.assertEqual(outsider["steps"], [])
            no_step = client.post(f"{route}/pasos/{step['id']}", headers=profesional,
                                  json={"action": "execute", "requestId": str(uuid4())})
            self.assertEqual(no_step.status_code, 404)

            execution_id = str(uuid4())
            started = act(step, "execute", execution_id)
            self.assertEqual(started["steps"][0]["status"], "running")
            finished, = client.get(route, headers=gestor).json()["steps"]
            self.assertEqual(finished["status"], "ok", finished)
            self.assertEqual(finished["mode"], "fixture")
            self.assertEqual([event["stage"] for event in finished["events"]], ["starting", "portal", "form", "waiting", "ok"])
            self.assertTrue(finished["result"]["certificateAvailable"])
            self.assertEqual(act(step, "execute", execution_id)["steps"][0]["events"], finished["events"])
            search = send("Consulta también el avalúo fiscal")
            self.assertEqual(search["planVersion"], 2)
            self.assertEqual([item["tool"] for item in search["steps"]], ["tgr", "sii"])
            self.assertEqual(search["steps"][0]["result"], finished["result"])
            sii_run = act(search["steps"][1], "execute")
            self.assertEqual(sii_run["steps"][1]["status"], "running")
            assessed = client.get(route, headers=gestor).json()["steps"][1]
            self.assertEqual((assessed["institution"], assessed["mode"], assessed["status"]), ("SII", "fixture", "ok"))
            self.assertEqual([event["stage"] for event in assessed["events"]], ["starting", "portal", "form", "waiting", "ok"])
            self.assertEqual(assessed["result"]["amountClp"], 12_345_678)
            self.assertNotIn("evidenceVersion", assessed["result"])
            reviewer = client.post(route, headers=profesional, json={"text": "Consulta el avalúo fiscal",
                                                                     "requestId": str(uuid4())}).json()["steps"][0]
            denied = client.post(f"{route}/pasos/{reviewer['id']}", headers=profesional,
                                 json={"action": "reject", "requestId": str(uuid4())}).json()["steps"][0]
            self.assertEqual(denied["status"], "rejected")
            changed = send("Consulta el certificado TGR en vez de revisar el avalúo fiscal")
            self.assertEqual(changed["planVersion"], 3)
            self.assertEqual(changed["steps"][1]["status"], "not_applicable")
            self.assertEqual(changed["steps"][0]["result"], finished["result"])

        with TestClient(server.create_demo_app()) as client:
            response = client.get(route, headers=gestor).json()
            self.assertEqual(response["steps"], changed["steps"])
            self.assertIsNone(response["preview"])
        with server.db("cn00_api") as connection:
            self.assertEqual(connection.execute("SELECT count(*) AS total FROM fojas.agent_workspace").fetchone()["total"], 0)
