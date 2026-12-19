"""Mocked HTTP helper tests for FIA-080. Real FastAPI coverage lives in test_fia080_fastapi.py."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import json
import sys
import tempfile
import unittest

PLATFORM = Path(__file__).resolve().parents[1]
TESTS = Path(__file__).resolve().parent
if str(PLATFORM) not in sys.path:
    sys.path.insert(0, str(PLATFORM))
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from runtime.deployments import GATEWAY, load_catalog  # noqa: E402
from evidence_http import (  # noqa: E402
    HttpError, authenticate, parse_verify_body, read_evidence, verify_candidate,
)

SMOKE = json.loads((GATEWAY / "deployments/fuji-c-chain/fojasia-institutional/smoke-register.json").read_text())
PRINCIPALS = {
    "token-gestor-fixture-aaaaaaaaaaaaaaaaaaaaaaaa": {"role": "gestor", "case": "FJ-0001"},
    "token-aprobador-fixture-bbbbbbbbbbbbbbbbbbbbbb": {"role": "aprobador", "case": "FJ-0001"},
    "token-profesional-fixture-cccccccccccccccccccc": {"role": "profesional", "case": "FJ-0001"},
    "token-externo-fixture-dddddddddddddddddddddddd": {"role": "externo", "case": "FJ-0001"},
    "token-otro-caso-fixture-eeeeeeeeeeeeeeeeeeeeee": {"role": "gestor", "case": "FJ-0002"},
}


class Handler(BaseHTTPRequestHandler):
    proofs_dir = None
    live = False

    def log_message(self, *_args):
        pass

    def _send(self, status, payload):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _actor(self):
        return authenticate(self.headers.get("Authorization"), PRINCIPALS)

    def do_GET(self):
        try:
            if self.path != "/v1/cn-00/recepcion/evidencia":
                return self._send(404, {"code": "not_found"})
            actor = self._actor()
            runner = None if self.live else (lambda *args, **kwargs: type("R", (), {
                "returncode": 0,
                "stdout": json.dumps({
                    "status": "match", "chainId": 43113,
                    "contractAddress": SMOKE["destination"]["contractAddress"],
                    "txHash": SMOKE["txHash"], "receipt": SMOKE["receipt"],
                }),
            })())
            return self._send(200, read_evidence(actor, SMOKE["evidence"], self.proofs_dir, runner=runner))
        except HttpError as error:
            return self._send(error.status, {"code": error.code})

    def do_POST(self):
        try:
            if self.path != "/v1/cn-00/verify":
                return self._send(404, {"code": "not_found"})
            actor = self._actor()
            length = int(self.headers.get("Content-Length", "0"))
            candidate = parse_verify_body(self.rfile.read(length))
            runner = None if self.live else (lambda *args, **kwargs: type("R", (), {
                "returncode": 0 if candidate == SMOKE["evidence"]["sha256"] else 3,
                "stdout": json.dumps({
                    "status": "match" if candidate == SMOKE["evidence"]["sha256"] else "mismatch",
                    "chainId": 43113,
                    "contractAddress": SMOKE["destination"]["contractAddress"],
                    "txHash": SMOKE["txHash"], "receipt": SMOKE["receipt"],
                }),
            })())
            return self._send(200, verify_candidate(actor, SMOKE["evidence"], candidate, self.proofs_dir, runner=runner))
        except HttpError as error:
            return self._send(error.status, {"code": error.code})


def request(base, path, token=None, body=None, method="GET"):
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = None if body is None else json.dumps(body).encode()
    if data is not None:
        headers["Content-Type"] = "application/json"
    try:
        with urlopen(Request(base + path, data=data, headers=headers, method=method), timeout=20) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        try:
            return error.code, json.load(error)
        finally:
            error.close()


class EvidenceHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        proofs = Path(cls.temp.name)
        fixture = dict(SMOKE)
        fixture["fixture"] = "fia-080-r1.1-institutional-smoke"
        (proofs / f"{SMOKE['evidence']['reference']}.json").write_text(json.dumps(SMOKE))
        Handler.proofs_dir = proofs
        Handler.live = False
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.temp.cleanup()

    def test_unauthenticated_requests_are_rejected(self):
        self.assertEqual(request(self.base, "/v1/cn-00/recepcion/evidencia")[0], 401)
        self.assertEqual(request(self.base, "/v1/cn-00/verify", body={"sha256": "a" * 64}, method="POST")[0], 401)

    def test_actor_without_permission_is_rejected(self):
        token = "token-externo-fixture-dddddddddddddddddddddddd"
        self.assertEqual(request(self.base, "/v1/cn-00/recepcion/evidencia", token)[0], 403)
        other = "token-otro-caso-fixture-eeeeeeeeeeeeeeeeeeeeee"
        self.assertEqual(request(self.base, "/v1/cn-00/verify", other, {"sha256": "a" * 64}, "POST")[0], 403)

    def test_authorized_actor_and_second_client_can_read(self):
        first = request(self.base, "/v1/cn-00/recepcion/evidencia",
                        "token-gestor-fixture-aaaaaaaaaaaaaaaaaaaaaaaa")
        second = request(self.base, "/v1/cn-00/verify",
                         "token-profesional-fixture-cccccccccccccccccccc",
                         {"sha256": SMOKE["evidence"]["sha256"]}, "POST")
        self.assertEqual(first[0], 200)
        self.assertEqual(first[1]["verification"]["status"], "match")
        self.assertEqual(second[0], 200)
        self.assertEqual(second[1]["status"], "match")
        self.assertEqual(second[1]["deploymentKind"], "institutional")

    def test_client_cannot_inject_rpc_or_contract(self):
        token = "token-aprobador-fixture-bbbbbbbbbbbbbbbbbbbbbb"
        status, payload = request(self.base, "/v1/cn-00/verify", token, {
            "sha256": SMOKE["evidence"]["sha256"],
            "rpcUrl": "https://example.invalid",
            "contractAddress": "0x" + "11" * 20,
        }, "POST")
        self.assertEqual(status, 422)
        self.assertEqual(payload["code"], "invalid_input")

    def test_evidence_isolation_uses_server_side_reference(self):
        source = (PLATFORM / "runtime" / "server.py").read_text()
        self.assertIn('anchor_evidence("document_version", document["id"], document["sha256"], document["version"])', source)
        self.assertIn('anchor_evidence("manifest", review["approval_id"], review["manifest_sha256"])', source)
        self.assertNotIn("body.reference", source)
        self.assertNotIn("body.contractAddress", source)
        self.assertNotIn("evidence_http", source)
        self.assertFalse((PLATFORM / "runtime" / "evidence_http.py").exists())


@unittest.skipUnless((GATEWAY / "node_modules" / "ethers").exists(), "gateway dependencies unavailable")
class LiveInstitutionalPathTests(unittest.TestCase):
    def test_f04_live_fuji_read_uses_confirmed_smoke_without_changing_it(self):
        catalog = load_catalog()
        with tempfile.TemporaryDirectory() as tmp:
            proofs = Path(tmp)
            target = proofs / f"{SMOKE['evidence']['reference']}.json"
            target.write_text(json.dumps(SMOKE))
            Handler.proofs_dir = proofs
            Handler.live = True
            server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base = f"http://127.0.0.1:{server.server_port}"
                status, payload = request(base, "/v1/cn-00/recepcion/evidencia",
                                          "token-gestor-fixture-aaaaaaaaaaaaaaaaaaaaaaaa")
                persisted = json.loads(target.read_text())
            finally:
                server.shutdown()
                server.server_close()
                Handler.live = False
        self.assertEqual(status, 200)
        verification = payload["verification"]
        self.assertEqual(verification["status"], "match")
        self.assertEqual(verification["contractAddress"].lower(), SMOKE["destination"]["contractAddress"].lower())
        self.assertEqual(verification["txHash"], SMOKE["txHash"])
        self.assertEqual(verification["deploymentKind"], "institutional")
        self.assertEqual(verification["rpcProfileId"], "fuji-fojasia-institutional")
        self.assertEqual(verification["documentVersion"], 1)
        self.assertEqual(SMOKE["evidence"]["sha256"], "cb1eb478324659e5d071506abc64f97824f5a4f6db50600470e92d262e2c24bc")
        self.assertEqual(SMOKE["evidence"]["reference"], "ev-66955dd66a355cb8e9023104f267e7ea")
        self.assertEqual(catalog["activeProfile"], "fuji-c-chain")
        self.assertEqual(persisted["receipt"], SMOKE["receipt"])
        self.assertEqual(persisted["evidence"], SMOKE["evidence"])
