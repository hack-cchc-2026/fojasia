"""Real FastAPI coverage for FIA-080-R4.1 institutional routes.

Set FOJASIA_FASTAPI_URL and FOJASIA_CONFIG. These tests use the live API
process. They do not write to Fuji.
"""

from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import json
import os
import unittest

BASE = os.environ.get("FOJASIA_FASTAPI_URL", "").rstrip("/")
CONFIG = Path(os.environ["FOJASIA_CONFIG"]) if os.environ.get("FOJASIA_CONFIG") else None
REQUESTER = "0x14099E209BA3De3bCf7D22E87F87314513ae0a86"


def token(role):
    return (CONFIG / f"token-{role}").read_text().strip()


def request(path, role=None, body=None, method="GET", status=None, extra=None):
    headers = {"Accept": "application/json"}
    if role:
        headers["Authorization"] = "Bearer " + token(role)
    if extra:
        headers.update(extra)
    data = None if body is None else json.dumps(body).encode()
    if data is not None:
        headers["Content-Type"] = "application/json"
    try:
        with urlopen(Request(BASE + path, data=data, headers=headers, method=method), timeout=30) as response:
            payload = json.load(response)
            if status is not None and response.status != status:
                raise AssertionError((path, response.status, status, payload))
            return response.status, payload
    except HTTPError as error:
        try:
            payload = json.load(error)
        finally:
            error.close()
        if status is not None and error.code != status:
            raise AssertionError((path, error.code, status, payload))
        return error.code, payload


@unittest.skipUnless(BASE and CONFIG and CONFIG.is_dir(), "real FastAPI environment unavailable")
class FastApiParticipantOpsTests(unittest.TestCase):
    def test_feature_flag_or_catalog_is_authenticated(self):
        status, payload = request("/v1/cn-00/status")
        self.assertEqual(status, 200)
        if not payload.get("participantOps"):
            self.assertEqual(request("/v1/cn-00/institutional", "gestor")[0], 404)
            self.skipTest("FOJASIA_PARTICIPANT_OPS is off")
        catalog = request("/v1/cn-00/institutional", "profesional", status=200)[1]
        self.assertEqual(catalog["planHash"], "3b887b74990630017a7e784952202b5c0b77681b70df1d161b9736f657aa1527")
        self.assertFalse(catalog["fujiWritesEnabled"])
        self.assertTrue(catalog["verifierReadOnly"])

    def test_t21_reader_cannot_create_intent(self):
        status, payload = request("/v1/cn-00/status")
        if not payload.get("participantOps"):
            self.skipTest("FOJASIA_PARTICIPANT_OPS is off")
        code, body = request("/v1/cn-00/institutional/intents", "profesional", {
            "operationId": "R1", "account": REQUESTER, "chainId": 43113,
        }, "POST")
        self.assertEqual(code, 403)
        self.assertEqual(body["code"], "institutional_execute_denied")

    def test_t23_intent_requires_wallet_binding(self):
        status, payload = request("/v1/cn-00/status")
        if not payload.get("participantOps"):
            self.skipTest("FOJASIA_PARTICIPANT_OPS is off")
        code, body = request("/v1/cn-00/institutional/intents", "gestor", {
            "operationId": "R1", "account": REQUESTER, "chainId": 43113,
        }, "POST")
        self.assertEqual(code, 403)
        self.assertEqual(body["code"], "wallet_unbound")

    def test_t39_simulate_is_read_only_and_fuji_report_is_blocked(self):
        status, payload = request("/v1/cn-00/status")
        if not payload.get("participantOps"):
            self.skipTest("FOJASIA_PARTICIPANT_OPS is off")
        challenge = request("/v1/cn-00/institutional/wallet/challenge", "gestor", {
            "account": REQUESTER, "chainId": 43113,
        }, "POST", status=200)[1]
        self.assertIn("fojasia.institutional.ops", challenge["message"])
        code, body = request("/v1/cn-00/institutional/wallet/bind", "gestor", {
            "account": REQUESTER, "chainId": 43113, "nonce": challenge["nonce"],
            "signature": "0x" + "11" * 65,
        }, "POST")
        self.assertIn(code, {403, 409})
        catalog = request("/v1/cn-00/institutional", "gestor", status=200)[1]
        self.assertFalse(catalog["submitAllowed"])
        report = request("/v1/cn-00/institutional/intents/report", "gestor", {
            "intentId": "10000000-0000-4000-8000-000000000099",
            "account": REQUESTER, "chainId": 43113, "txHash": "0x" + "ab" * 32,
        }, "POST")
        self.assertIn(report[0], {403, 404, 409})

    def test_registrar_receipt_cannot_be_declared_by_browser_session(self):
        status, payload = request("/v1/cn-00/status")
        if not payload.get("participantOps"):
            self.skipTest("FOJASIA_PARTICIPANT_OPS is off")
        prepare = request("/v1/cn-00/institutional/registrar/prepare", "gestor", {
            "operationId": "A5", "request": {"schemaVersion": "1.0.0"},
        }, "POST")
        self.assertEqual(prepare[0], 403)
        self.assertEqual(prepare[1]["code"], "registrar_ingest_denied")
        code, body = request("/v1/cn-00/institutional/registrar/receipt", "gestor", {
            "operationId": "A5", "txHash": "0x" + "11" * 32,
            "request": {"schemaVersion": "1.0.0"},
        }, "POST")
        self.assertEqual(code, 403)
        self.assertEqual(body["code"], "registrar_ingest_denied")
        authorize = request("/v1/cn-00/institutional/registrar/authorize", "gestor", {
            "operationId": "A5", "intentId": "10000000-0000-4000-8000-000000000099",
            "request": {"schemaVersion": "1.0.0"},
        }, "POST")
        self.assertEqual(authorize[0], 403)
        self.assertEqual(authorize[1]["code"], "registrar_ingest_denied")
        execute = request("/v1/cn-00/institutional/registrar/execute", "gestor", {
            "operationId": "A5", "intentId": "10000000-0000-4000-8000-000000000099",
            "authorizationId": "10000000-0000-4000-8000-000000000098",
            "request": {"schemaVersion": "1.0.0"},
        }, "POST")
        self.assertEqual(execute[0], 403)
        self.assertEqual(execute[1]["code"], "registrar_ingest_denied")

    def test_t40_fuji_writes_remain_disabled(self):
        status, payload = request("/v1/cn-00/status")
        if not payload.get("participantOps"):
            self.skipTest("FOJASIA_PARTICIPANT_OPS is off")
        catalog = request("/v1/cn-00/institutional", "gestor", status=200)[1]
        self.assertFalse(catalog["fujiWritesEnabled"])
        self.assertFalse(catalog["submitAllowed"])


if __name__ == "__main__":
    unittest.main()
