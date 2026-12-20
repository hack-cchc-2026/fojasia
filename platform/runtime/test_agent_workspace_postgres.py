"""Workspace round trip with disposable PostgreSQL and the fixture reader."""

from dataclasses import replace
from datetime import datetime, timedelta
from io import BytesIO
import json
from os import environ
from pathlib import Path
from unittest import TestCase, skipUnless
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from . import agent_workspace, browser_lookup, public_rag, server


def tgr_attachment(role):
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({
            NameObject("/F1"): DictionaryObject({
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }),
        }),
    })
    stream = DecodedStreamObject()
    stream.set_data(f"BT /F1 12 Tf 20 700 Td (Certificado de Deuda Tesoreria ROL PAINE {role}) Tj ET".encode())
    page.replace_contents(stream)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


@skipUnless(environ.get("FOJASIA_AGENT_WORKSPACE_TEST") == "isolated", "Requires disposable CN-00 and fixture reader")
class WorkspacePostgresTest(TestCase):
    def test_assisted_tgr_accepts_matching_pdf_and_resumes_cbr_once(self):
        route = "/v1/cn-00/conversacion"
        headers = {"Authorization": "Bearer " + server.load_secret("token-aprobador")}
        outsider = {"Authorization": "Bearer " + server.load_secret("token-profesional")}
        parcel = {"commune": "PAINE", "block": 9001, "lot": 42}
        assessment = {
            "status": "ok", "mode": "live", "sourceUrl": agent_workspace.REVIEW_PORTALS["sii"],
            "amountClp": 12_345_678, "flowVersion": "3", "observedAt": "2026-12-19T19:00:00+00:00",
        }
        load_secret = server.load_secret

        def config(name):
            if name == "sii-assessment-token":
                return "isolated-test"
            if name == "tgr-case-access.json":
                grant = parcel | {"region": 13, "organization_id": str(server.ORG), "case_id": str(server.CASE),
                                  "actor_id": str(server.ROLES[server.Role.APROBADOR])}
                return json.dumps([grant])
            if name.endswith("-case-access.json"):
                return "[]"
            return load_secret(name)

        with patch.dict(environ, {"FOJASIA_LOOKUP_FIXTURE": "0"}), patch.object(
            server, "load_secret", side_effect=config
        ), patch.object(server, "authorized_case_assessment", return_value=parcel), patch.object(
            server, "authorized_cbr_record", return_value={"foja": 1, "number": 2, "year": 2020}
        ), patch.object(server, "assessment_with_progress", return_value=assessment), patch.object(
            server, "tgr_with_progress", return_value={"status": "manual_required", "reviewReason": "awaiting_search"}
        ) as tgr, patch.object(server, "cbr_with_progress", return_value={"status": "ok"}) as cbr, TestClient(
            server.create_demo_app()
        ) as client:
            started = client.post(route + "/diagnostico", headers=headers, json={
                "role": "9001-42", "commune": "Paine", "assistTgr": True, "requestId": str(uuid4()),
            })
            self.assertEqual(started.status_code, 200, started.text)
            paused = client.get(route, headers=headers).json()["steps"][1]
            path = f"{route}/pasos/{paused['id']}/certificado"
            query = path + f"?attempt_id={paused['attempt']}"
            pdf = tgr_attachment("104-09001-042")
            upload_headers = headers | {"Content-Type": "application/pdf"}
            self.assertEqual(client.post(query, content=pdf).status_code, 401)
            self.assertEqual(client.post(query, headers=outsider | {"Content-Type": "application/pdf"}, content=pdf).status_code, 403)
            self.assertEqual(client.post(query, headers=upload_headers, content=b"not a PDF").status_code, 422)
            self.assertEqual(client.post(query, headers=upload_headers,
                                         content=pdf + b" " * browser_lookup.MAX_CERTIFICATE_BYTES).status_code, 413)
            self.assertEqual(client.post(query, headers=upload_headers, content=tgr_attachment("104-09001-043")).status_code, 422)
            self.assertEqual(client.post(path + f"?attempt_id={uuid4()}", headers=upload_headers, content=pdf).status_code, 409)
            cbr.assert_not_called()
            uploaded = client.post(query, headers=upload_headers, content=pdf)
            self.assertEqual(uploaded.status_code, 200, uploaded.text)
            complete = client.get(route, headers=headers).json()
            self.assertEqual([step["status"] for step in complete["steps"]], ["ok", "ok", "ok"])
            self.assertEqual(complete["steps"][1]["result"]["documentOrigin"], "user_upload")
            self.assertTrue(complete["steps"][1]["certificateReady"])
            self.assertEqual(client.get(path, headers=headers).content, pdf)
            self.assertEqual(client.get(path, headers=outsider).status_code, 404)
            self.assertEqual(client.post(query, headers=upload_headers, content=pdf).status_code, 200)
            tgr.assert_called_once()
            cbr.assert_called_once()

    def test_requested_reads_run_in_order_and_certificate_stays_in_the_actor_session(self):
        route = "/v1/cn-00/conversacion"
        headers = {"Authorization": "Bearer " + server.load_secret("token-aprobador")}
        outsider = {"Authorization": "Bearer " + server.load_secret("token-profesional")}
        body = {"text": "Consulta los antecedentes iniciales", "requestId": str(uuid4()), "execute": True}
        with TestClient(server.create_demo_app()) as client:
            with patch.object(browser_lookup, "_CBR_FIXTURE", browser_lookup._CBR_FIXTURE | {"year": 2022}):
                response = client.post(route, json=body, headers=headers)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual([item["status"] for item in response.json()["steps"]], ["running", "planned", "planned"])
            complete = client.get(route, headers=headers).json()
            self.assertEqual([(step["tool"], step["status"]) for step in complete["steps"]],
                             [("sii", "ok"), ("tgr", "ok"), ("cbr", "manual_required")])
            summary = complete["messages"][-1]["initialAssessment"]
            self.assertEqual([item["tool"] for item in summary], ["sii", "tgr", "cbr"])
            self.assertTrue(all(item["mode"] == "fixture" for item in summary))
            self.assertIn("12.345.678 CLP", summary[0]["detail"])
            self.assertIn("certificado", summary[1]["detail"].lower())
            self.assertIn("revisión asistida", summary[2]["detail"])
            with patch.object(server, "recover_evidence", side_effect=AssertionError("Uses workspace observations")):
                follow_up = client.post(route, headers=headers, json={
                    "text": "¿Cuál es el estado de esta propiedad?", "requestId": str(uuid4()), "execute": True,
                })
            self.assertEqual(follow_up.status_code, 200, follow_up.text)
            self.assertEqual(follow_up.json()["messages"][-1]["initialAssessment"], summary)
            self.assertEqual(follow_up.json()["steps"], complete["steps"])
            outside = client.get(route, headers=outsider).json()
            self.assertEqual(outside["messages"], [])
            self.assertEqual(outside["browserJourneys"], {})
            sii, tgr, cbr = complete["steps"]
            for prior, following in ((sii, tgr), (tgr, cbr)):
                self.assertEqual(following["events"][0]["stage"], "between_sources")
                self.assertEqual(following["events"][1]["stage"], "starting")
                elapsed = (datetime.fromisoformat(following["events"][1]["at"])
                           - datetime.fromisoformat(prior["events"][-1]["at"]))
                self.assertGreaterEqual(elapsed.total_seconds(), 5)
            self.assertEqual(set(complete["browserJourneys"]), {step["attempt"] for step in (sii, tgr, cbr)})
            self.assertTrue(sii["certificateReady"])
            assessment_path = f"{route}/pasos/{sii['id']}/certificado"
            assessment = client.get(assessment_path, headers=headers)
            self.assertEqual(assessment.status_code, 200)
            self.assertEqual(assessment.headers["cache-control"], "no-store")
            self.assertIn("certificado-avaluo-fiscal.pdf", assessment.headers["content-disposition"])
            self.assertTrue(assessment.content.startswith(b"%PDF-"))
            self.assertEqual(client.get(assessment_path, headers=outsider).status_code, 404)
            self.assertEqual(client.get(assessment_path).status_code, 401)
            self.assertTrue(tgr["certificateReady"])
            self.assertEqual(tgr["result"]["nextAction"], "download_pdf")
            path = f"{route}/pasos/{tgr['id']}/certificado"
            result = client.get(path, headers=headers)
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.headers["cache-control"], "no-store")
            self.assertEqual(result.headers["content-type"], "application/pdf")
            self.assertTrue(result.content.startswith(b"%PDF-"))
            self.assertNotIn("JVBERi0", json.dumps(complete))
            self.assertIn("recibió una copia temporal", json.dumps(complete, ensure_ascii=False))
            self.assertEqual(client.get(path, headers=outsider).status_code, 404)
            self.assertEqual(client.get(path).status_code, 401)
            replay = client.post(route, json=body, headers=headers).json()
            self.assertEqual(replay["steps"], complete["steps"])

            with patch.object(browser_lookup, "_FIXTURE", browser_lookup._FIXTURE | {"lot": 44}):
                renewed = client.post(f"{route}/pasos/{tgr['id']}", headers=headers,
                                      json={"action": "execute", "requestId": str(uuid4())})
            self.assertEqual(renewed.status_code, 200, renewed.text)
            email = client.get(route, headers=headers).json()["steps"][1]
            self.assertEqual(email["result"]["nextAction"], "use_official_email")
            self.assertNotIn("certificateReady", email)
            self.assertEqual(client.get(path, headers=headers).status_code, 404)

    def test_public_rag_retrieves_guides_and_abstains_outside_its_scope(self):
        route = "/v1/cn-00/orientacion-publica"
        template = public_rag.CATALOG[0]
        trap = replace(template, guide=replace(template.guide, citationId="draft",
                                                terms="chocolate torta dominio"))
        drafts = (replace(trap, review="candidate"),
                  replace(trap, version=2, scope="case"),
                  replace(trap, version=3, current=False))
        with patch.object(public_rag, "CATALOG", (*public_rag.CATALOG, *drafts)), TestClient(
            server.create_demo_app()
        ) as client:
            def ask(text, **context):
                response = client.post(route, json={"question": text, **context})
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.headers["cache-control"], "no-store")
                return response.json()

            for text in ("¿Puedo comprar esta propiedad?", "¿Conviene hacer una oferta por este inmueble?"):
                result = ask(text, parcel={"role": "123-45", "commune": "Comuna de prueba"})
                self.assertEqual(result["status"], "review_required")
                self.assertEqual(result["framework"], "langchain-core")
                self.assertFalse(result["legalValidityVerified"])
                self.assertFalse(result["externalExecutionAllowed"])
                self.assertIn("123-45 de COMUNA DE PRUEBA", result["answer"])
                self.assertEqual([item["citationId"] for item in result["citations"]],
                                 ["dominio-vigente", "gravamenes-prohibiciones", "contribuciones-tgr", "alcance-avaluo"])
                self.assertTrue(all(item["officialUrl"].startswith("https://") and item["action"]
                                    for item in result["citations"]))
                self.assertTrue(all(item["sourceVersion"] == 1 and item["passage"] == "resumen"
                                    for item in result["citations"]))

            focused = ask("¿Cómo se verifican las hipotecas y prohibiciones?")
            self.assertEqual([item["citationId"] for item in focused["citations"]], ["gravamenes-prohibiciones"])
            missing = ask("¿Cómo se prepara una torta de chocolate?")
            self.assertEqual((missing["status"], missing["citations"]), ("abstained", []))
            for forbidden in ({"caseId": str(server.CASE)}, {"domain": "CN-02"}, {"review": "candidate"}):
                self.assertEqual(client.post(route, json={"question": "dominio", **forbidden}).status_code, 422)
            self.assertEqual(client.get("/v1/cn-00/conversacion").status_code, 401)

    def test_typed_diagnosis_pauses_tgr_while_the_sii_pdf_is_available(self):
        route = "/v1/cn-00/conversacion"
        headers = {"Authorization": "Bearer " + server.load_secret("token-aprobador")}
        body = {"role": "9001-42", "commune": "El Bosque", "requestId": str(uuid4()), "assistTgr": True}
        with TestClient(server.create_demo_app()) as client:
            response = client.post(f"{route}/diagnostico", headers=headers, json=body)
            self.assertEqual(response.status_code, 200, response.text)
            paused = client.get(route, headers=headers).json()
            sii, tgr, cbr = paused["steps"]
            self.assertEqual([step["status"] for step in paused["steps"]], ["ok", "manual_required", "planned"])
            self.assertEqual(tgr["result"]["reviewReason"], "awaiting_search")
            self.assertNotIn("waiting", [event["stage"] for event in tgr["events"]])
            self.assertFalse(tgr.get("certificateReady", False))
            self.assertTrue(sii["certificateReady"])
            pdf = client.get(f"{route}/pasos/{sii['id']}/certificado", headers=headers)
            self.assertEqual(pdf.headers["content-type"], "application/pdf")
            self.assertTrue(pdf.content.startswith(b"%PDF-"))
            cbr_path = f"{route}/pasos/{cbr['id']}"
            self.assertEqual(client.post(cbr_path, headers=headers, json={
                "action": "execute", "requestId": str(uuid4()),
            }).status_code, 409)
            with patch.object(server, "fixture_tgr_progress", side_effect=AssertionError("TGR must not rerun")):
                confirmed = client.post(f"{route}/pasos/{tgr['id']}", headers=headers, json={
                    "action": "confirm_review", "attemptId": tgr["attempt"], "requestId": str(uuid4()),
                })
            self.assertEqual(confirmed.status_code, 200, confirmed.text)
            sii_done, tgr_done, cbr_done = client.get(route, headers=headers).json()["steps"]
            self.assertTrue(sii_done["certificateReady"])
            self.assertEqual(tgr_done["attempt"], tgr["attempt"])
            self.assertEqual(tgr_done["result"]["reviewReason"], "search_confirmed")
            self.assertNotIn("review", tgr_done)
            self.assertFalse(tgr_done.get("certificateReady", False))
            self.assertEqual(cbr_done["status"], "ok")

    def test_typed_diagnosis_uses_only_grants_for_the_submitted_parcel(self):
        route = "/v1/cn-00/conversacion"
        headers = {"Authorization": "Bearer " + server.load_secret("token-aprobador")}
        load_secret = server.load_secret

        def config(name):
            if name == "sii-assessment-token":
                return "fixture-reader-token"
            return "[]" if name.endswith("-case-access.json") else load_secret(name)

        parcel = {"commune": "PAINE", "block": 9001, "lot": 42}
        reader = {
            "status": "ok", "mode": "live", "sourceUrl": agent_workspace.REVIEW_PORTALS["sii"],
            "amountClp": 12_345_678, "flowVersion": "2", "observedAt": "2026-12-19T19:00:00+00:00",
        }
        with patch.dict(environ, {"FOJASIA_LOOKUP_FIXTURE": "0"}), patch.object(
            server, "load_secret", side_effect=config
        ), patch.object(server, "authorized_case_assessment", return_value=parcel), patch.object(
            server, "authorized_tgr_parcel", return_value=parcel | {"region": 13, "lot": 43}
        ), patch.object(server, "authorized_cbr_record", return_value={"foja": 9001, "number": 42, "year": 2021}), patch.object(
            server, "assessment_with_progress", return_value=reader
        ) as assessments, patch.object(server, "tgr_with_progress") as tgr, patch.object(
            server, "cbr_with_progress"
        ) as cbr, TestClient(server.create_demo_app()) as client:
            body = {"role": "9001-42", "commune": "Paine", "requestId": str(uuid4())}
            self.assertEqual(client.post(f"{route}/diagnostico", json=body).status_code, 401)
            wrong = client.post(f"{route}/diagnostico", headers=headers, json=body | {"role": "9001-99"})
            self.assertEqual(wrong.status_code, 403)
            assessments.assert_not_called()
            response = client.post(f"{route}/diagnostico", headers=headers, json=body)
            self.assertEqual(response.status_code, 200, response.text)
            status = client.get(route, headers=headers).json()["diagnosis"]
            self.assertEqual(status["parcel"], parcel)
            self.assertEqual([(item["tool"], item["status"]) for item in status["checks"]],
                             [("sii", "ok"), ("tgr", "permission_required"), ("cbr", "permission_required")])
            self.assertEqual(client.post(f"{route}/diagnostico", headers=headers, json=body).status_code, 200)
            self.assertEqual(assessments.call_args.args[1], parcel)
            assessments.assert_called_once()
            tgr.assert_not_called()
            cbr.assert_not_called()

    def test_santiago_diagnosis_offers_the_registry_handoff(self):
        route = "/v1/cn-00/conversacion"
        headers = {"Authorization": "Bearer " + server.load_secret("token-aprobador")}
        load_secret = server.load_secret
        parcel = {"commune": "PROVIDENCIA", "block": 9001, "lot": 42}
        reader = {
            "status": "ok", "mode": "live", "sourceUrl": agent_workspace.REVIEW_PORTALS["sii"],
            "amountClp": 123, "flowVersion": "2", "observedAt": "2026-12-19T19:00:00+00:00",
        }
        with patch.dict(environ, {"FOJASIA_LOOKUP_FIXTURE": "0"}), patch.object(
            server, "authorized_case_assessment", return_value=parcel
        ), patch.object(server, "assessment_with_progress", return_value=reader), patch.object(
            server, "record_source_observation", return_value=1
        ), patch.object(server, "cbr_with_progress") as buin, TestClient(server.create_demo_app()) as client:
            body = {"role": "9001-42", "commune": "Providencia", "requestId": str(uuid4())}
            def config(name):
                if name == "sii-assessment-token":
                    return "fixture-reader-token"
                return "[]" if name.endswith("-case-access.json") else load_secret(name)

            with patch.object(server, "load_secret", side_effect=config):
                response = client.post(f"{route}/diagnostico", headers=headers, json=body)
            self.assertEqual(response.status_code, 200, response.text)
            state = client.get(route, headers=headers).json()
            step = next(item for item in state["steps"] if item["tool"] == "cbr")
            self.assertEqual(step["institution"], "CBR de Santiago")
            self.assertEqual(step["status"], "manual_required")
            self.assertEqual(step["result"]["sourceUrl"], agent_workspace.SANTIAGO_CBR_URL)
            self.assertNotIn("review", step)
            buin.assert_not_called()

    def test_public_tgr_stream_reuses_the_submitted_parcel_and_limits_its_output(self):
        path = "/v1/cn-00/contribuciones-publicas"
        query = {"region": 13, "commune": "Paine", "role": "137-902"}
        fixture_token = Path("/run/lookup-fixture-token").read_text().strip()
        load_secret = server.load_secret

        def read_config(name):
            return fixture_token if name == "sii-assessment-token" else load_secret(name)

        def replay_reader(token, parcel, progress, *, certificate):
            self.assertEqual(token, fixture_token)
            self.assertEqual(parcel, {"region": 13, "commune": "PAINE", "block": 137, "lot": 902})
            self.assertFalse(certificate)
            fixture = server.fixture_tgr_progress(token, progress)
            return fixture | {"mode": "live", "amountClp": 123, "propertyOwner": "fixture"}

        with patch.object(server, "load_secret", side_effect=read_config), patch.object(
            server, "tgr_with_progress", side_effect=replay_reader
        ) as read, TestClient(server.create_demo_app()) as client:
            headers = {"Accept": "text/event-stream"}
            self.assertEqual(client.post(path, headers=headers, json=query | {"region": 17}).status_code, 422)
            self.assertEqual(client.post(path, headers=headers, json=query | {"role": "137902"}).status_code, 422)
            stream = client.post(path, headers=headers, json=query)
            self.assertEqual(stream.status_code, 200)
            self.assertEqual(stream.headers["cache-control"], "no-store")
            events = [json.loads(line.removeprefix("data: ")) for line in stream.text.splitlines() if line]
            self.assertEqual([event["stage"] for event in events[:-1]], ["portal", "form", "waiting"])
            self.assertTrue(all(event["preview"] for event in events[:2]))
            result = events[-1]["result"]
            self.assertEqual(result["status"], "ok")
            self.assertTrue(result["certificateAvailable"])
            self.assertEqual(set(result), {"mode", "status", "sourceUrl", "observedAt", "certificateAvailable"})
            replay = client.post(path, headers=headers, json=query)
            self.assertEqual(json.loads(replay.text.removeprefix("data: "))["result"], result)
            read.assert_called_once()

    def test_public_assessment_stream_preserves_cache_and_uses_only_the_requested_parcel(self):
        route = "/v1/cn-00/avaluo-publico"
        query = {"commune": "Comuna de prueba", "role": "123-45"}
        fixture_token = Path("/run/lookup-fixture-token").read_text().strip()
        load_secret = server.load_secret

        def read_config(name):
            return fixture_token if name == "sii-assessment-token" else load_secret(name)

        def replay_reader(token, parcel, progress, *, certificate=False):
            self.assertFalse(certificate)
            self.assertEqual(parcel, {"commune": "COMUNA DE PRUEBA", "block": 123, "lot": 45})
            fixture = server.fixture_assessment_progress(token, progress)
            return fixture | {"mode": "live"}

        with patch.object(server, "load_secret", read_config), patch.object(
            server, "assessment_with_progress", side_effect=replay_reader
        ) as source, TestClient(server.create_demo_app()) as client:
            stream = client.post(route, headers={"Accept": "text/event-stream"}, json=query)
            self.assertEqual(stream.status_code, 200)
            self.assertEqual(stream.headers["cache-control"], "no-store")
            self.assertTrue(stream.headers["content-type"].startswith("text/event-stream"))
            events = [json.loads(line.removeprefix("data: ")) for line in stream.text.splitlines() if line]
            self.assertEqual([event["stage"] for event in events[:-1]], ["portal", "form", "waiting"])
            self.assertTrue(all(event["preview"] for event in events[:2]))
            self.assertIsNone(events[2]["preview"])
            self.assertEqual(events[-1]["result"]["amountClp"], 12_345_678)
            self.assertNotIn("certificate", events[-1]["result"])
            self.assertEqual(client.post(route, json=query).json(), events[-1]["result"])
            cached = client.post(route, headers={"Accept": "text/event-stream"}, json=query)
            self.assertEqual(cached.text, "data: " + json.dumps(events[-1], separators=(",", ":")) + "\n\n")
            source.assert_called_once()

    def test_public_assessment_certificate_is_in_the_requested_stream_only(self):
        route = "/v1/cn-00/avaluo-publico"
        query = {"commune": "El Bosque", "role": "9001-42"}
        fields = {"commune": "EL BOSQUE", "block": 9001, "lot": 42}
        token = Path("/run/lookup-fixture-token").read_text().strip()
        load_secret = server.load_secret

        def config(name):
            return token if name == "sii-assessment-token" else load_secret(name)

        def replay_reader(secret, parcel, progress, *, certificate=False):
            self.assertTrue(certificate)
            self.assertEqual(parcel, fields | {"view_only": True})
            result = browser_lookup.assessment_with_progress(
                secret, parcel, progress, mode="fixture", connect=browser_lookup._connect, certificate=True,
            )
            return result | {"mode": "live"}

        reading = {"mode": "live", "status": "ok", "amountClp": 12_345_678}
        with patch.object(server, "load_secret", config), patch.object(
            server, "assessment_with_progress", side_effect=replay_reader
        ) as source, patch.object(server, "live_assessment", return_value=reading), TestClient(
            server.create_demo_app()
        ) as client:
            self.assertEqual(client.post(route, json=query).json(), reading)
            with_pdf = client.post(route + "?includeCertificate=true", json=query,
                                   headers={"Accept": "text/event-stream"})
            self.assertEqual(with_pdf.status_code, 200)
            self.assertEqual(with_pdf.headers["cache-control"], "no-store")
            pdf_event = json.loads(with_pdf.text.strip().splitlines()[-1].removeprefix("data: "))
            self.assertEqual(pdf_event["result"]["amountClp"], 12_345_678)
            self.assertTrue(pdf_event["certificate"].startswith("JVBERi0"))
            self.assertNotIn("certificate", pdf_event["result"])
            self.assertEqual(client.post(route + "?includeCertificate=true", json=query).json(), reading)
            self.assertEqual(client.post(route, json=query).json(), reading)
            source.assert_called_once()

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
            completed = client.get(route, headers=gestor).json()
            finished, = completed["steps"]
            self.assertEqual(finished["status"], "ok", finished)
            self.assertEqual(finished["mode"], "fixture")
            self.assertEqual([event["stage"] for event in finished["events"]], ["starting", "portal", "form", "waiting", "ok"])
            self.assertTrue(finished["result"]["certificateAvailable"])
            self.assertEqual(set(completed["browserFrames"]), {"portal", "form"})
            self.assertNotEqual(completed["browserFrames"]["portal"], completed["browserFrames"]["form"])
            self.assertEqual(client.get(route, headers=profesional).json()["browserFrames"], {})
            self.assertEqual(act(step, "execute", execution_id)["steps"][0]["events"], finished["events"])
            search = send("Consulta también el avalúo fiscal")
            self.assertEqual(search["planVersion"], 2)
            self.assertEqual([item["tool"] for item in search["steps"]], ["tgr", "sii"])
            self.assertEqual(search["steps"][0]["result"], finished["result"])
            sii_run = act(search["steps"][1], "execute")
            self.assertEqual(sii_run["steps"][1]["status"], "running")
            sii_done = client.get(route, headers=gestor).json()
            assessed = sii_done["steps"][1]
            self.assertEqual((assessed["institution"], assessed["mode"], assessed["status"]), ("SII", "fixture", "ok"))
            self.assertEqual([event["stage"] for event in assessed["events"]], ["starting", "portal", "form", "waiting", "ok"])
            self.assertEqual(assessed["result"]["amountClp"], 12_345_678)
            self.assertNotIn("evidenceVersion", assessed["result"])
            self.assertEqual(set(sii_done["browserFrames"]), {"portal", "form"})
            self.assertNotEqual(sii_done["browserFrames"], completed["browserFrames"])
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
            self.assertTrue(changed["steps"][0]["certificateReady"])
            self.assertEqual(response["steps"], [
                {key: value for key, value in item.items() if key != "certificateReady"}
                for item in changed["steps"]
            ])
            self.assertEqual(client.get(f"{route}/pasos/{step['id']}/certificado", headers=gestor).status_code, 404)
            self.assertIsNone(response["preview"])
            self.assertEqual(response["browserFrames"], {})
        with server.db("cn00_api") as connection:
            self.assertEqual(connection.execute("SELECT count(*) AS total FROM fojas.agent_workspace").fetchone()["total"], 0)

    def test_workspace_review_requires_the_current_attempt_and_preserves_history(self):
        route = "/v1/cn-00/conversacion"
        owner = {"Authorization": "Bearer " + server.load_secret("token-profesional")}
        outsider = {"Authorization": "Bearer " + server.load_secret("token-gestor")}
        challenged_record = browser_lookup._CBR_FIXTURE | {"year": 2022}
        with patch.object(browser_lookup, "_CBR_FIXTURE", challenged_record), TestClient(
            server.create_demo_app()
        ) as client:
            execution = client.post(route, headers=owner, json={
                "text": "Consulta el índice del CBR", "requestId": str(uuid4()), "execute": True,
            })
            self.assertEqual(execution.status_code, 200, execution.text)
            step_id = next(item["id"] for item in execution.json()["steps"] if item["tool"] == "cbr")
            action_route = f"{route}/pasos/{step_id}"

            def current():
                return next(step for step in client.get(route, headers=owner).json()["steps"] if step["id"] == step_id)

            def act(action, attempt=None, *, headers=owner, request_id=None, through=client, **extra):
                payload = {"action": action, "requestId": request_id or str(uuid4()), **extra}
                if attempt is not None:
                    payload["attemptId"] = attempt
                return through.post(action_route, headers=headers, json=payload)

            paused = current()
            self.assertEqual((paused["status"], paused["mode"]), ("manual_required", "fixture"), paused)
            review = paused["review"]
            old_attempt = review["attemptId"]
            expiry = datetime.fromisoformat(review["expiresAt"])
            self.assertEqual(expiry - datetime.fromisoformat(paused["events"][-1]["at"]), timedelta(minutes=15))
            self.assertEqual(review["sourceUrl"], agent_workspace.REVIEW_PORTALS["cbr"])
            self.assertFalse(review["expired"])
            self.assertEqual(current()["review"], review)
            self.assertEqual(act("confirm_review", old_attempt, headers={}).status_code, 401)
            self.assertEqual(act("confirm_review", old_attempt, headers=outsider).status_code, 404)
            for invalid in (None, str(uuid4())):
                self.assertEqual(act("confirm_review", invalid).status_code, 409)
            self.assertEqual(act("execute", old_attempt).status_code, 409)
            self.assertEqual(act("reject", str(uuid4())).status_code, 409)
            self.assertEqual(act("confirm_review", old_attempt, password="fixture").status_code, 422)
            self.assertEqual(current()["attempt"], old_attempt)

            with patch.dict(environ, {"FOJASIA_LOOKUP_FIXTURE": "0"}), patch.object(
                server, "authorized_cbr_record", return_value=None
            ), TestClient(server.create_demo_app()) as live:
                self.assertEqual(act("confirm_review", old_attempt, through=live).status_code, 403)

            request_id = str(uuid4())
            confirmed = act("confirm_review", old_attempt, request_id=request_id)
            self.assertEqual(confirmed.status_code, 200, confirmed.text)
            paused_again = current()
            self.assertEqual(paused_again["status"], "manual_required")
            second_attempt = paused_again["review"]["attemptId"]
            self.assertNotEqual(old_attempt, second_attempt)
            self.assertEqual(act("confirm_review", old_attempt, request_id=request_id).status_code, 200)
            self.assertEqual(act("confirm_review", old_attempt).status_code, 409)
            self.assertEqual(current()["events"], paused_again["events"])

            second_expiry = datetime.fromisoformat(paused_again["review"]["expiresAt"])
            with patch.object(agent_workspace, "now", return_value=second_expiry):
                self.assertTrue(current()["review"]["expired"])
                self.assertEqual(act("confirm_review", second_attempt).status_code, 409)
                fresh = act("execute", second_attempt)
                self.assertEqual(fresh.status_code, 200, fresh.text)
                fresh_attempt = current()["review"]["attemptId"]
                self.assertNotEqual(fresh_attempt, second_attempt)
                self.assertEqual(act("reject", fresh_attempt).status_code, 200)
                discarded = current()
                self.assertEqual(discarded["status"], "rejected")
                self.assertNotIn("review", discarded)
                self.assertEqual([(event["stage"], event["attemptId"]) for event in discarded["events"]
                                  if "attemptId" in event],
                                 [("review_confirmed", old_attempt), ("review_expired", second_attempt),
                                  ("rejected", fresh_attempt)])
                self.assertEqual(act("confirm_review", fresh_attempt).status_code, 409)
