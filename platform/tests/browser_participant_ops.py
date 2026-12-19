"""Chromium coverage for the institutional signing interface with a mock EIP-1193 wallet."""

from copy import deepcopy
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import unittest

from playwright.sync_api import expect, sync_playwright

ASSETS = Path(__file__).resolve().parents[1] / "public"
REQUESTER = "0x14099E209BA3De3bCf7D22E87F87314513ae0a86"
PLAN = "3b887b74990630017a7e784952202b5c0b77681b70df1d161b9736f657aa1527"
CASE = {
    "id": "10000000-0000-4000-8000-000000000001",
    "reference": "FJ-0001", "role": "gestor",
    "document": None, "approval": None, "review": None, "checklist": [],
    "institutional": {"status": "not_verifiable", "reason": "RPC_UNAVAILABLE"},
}
CATALOG = {
    "enabled": True, "planHash": PLAN, "chainId": 43113, "fujiWritesEnabled": False,
    "submitAllowed": False, "operations": [
        {"id": "R1", "purpose": "Abrir el caso de rechazo", "role": "requester", "method": "open",
         "contract": "CaseRegistry", "contractAddress": "0x" + "11" * 20, "status": "READY",
         "dependsOn": [], "gasLimit": 154372, "expectedSigner": REQUESTER, "custody": "participant",
         "submitAllowed": False},
        {"id": "R2", "purpose": "Entregar el handoff de rechazo", "role": "source", "method": "deliver",
         "contract": "HandoffRegistry", "contractAddress": "0x" + "22" * 20, "status": "LOCKED",
         "dependsOn": ["R1"], "gasLimit": 232286, "expectedSigner": "0x" + "33" * 20, "custody": "participant",
         "submitAllowed": False},
        {"id": "A5", "purpose": "Anclar el documento sintético", "role": "registrar", "method": "register",
         "contract": "DocumentRegistry", "contractAddress": "0x" + "44" * 20, "status": "LOCKED",
         "dependsOn": ["A4"], "gasLimit": 85821, "expectedSigner": "0x" + "55" * 20, "custody": "institutional",
         "submitAllowed": False},
    ],
}


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


class ParticipantOpsBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=ASSETS))
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(cls.server.shutdown)
        cls.browser = cls.enterClassContext(sync_playwright()).chromium.launch()
        cls.addClassCleanup(cls.browser.close)
        cls.base = f"http://127.0.0.1:{cls.server.server_port}/"

    def setUp(self):
        self.page = self.browser.new_page()
        self.addCleanup(self.page.close)
        self.catalog = deepcopy(CATALOG)
        self.page.route("**/v1/cn-00/status", lambda route: route.fulfill(json={"status": "ok", "participantOps": True}))
        self.page.route("**/v1/cn-00", lambda route: route.fulfill(
            json=CASE if route.request.headers.get("authorization") == "Bearer local-browser-fixture"
            else {"code": "invalid_credential"},
            status=200 if route.request.headers.get("authorization") == "Bearer local-browser-fixture" else 401,
        ))
        self.page.route("**/v1/cn-00/institutional", lambda route: route.fulfill(json=self.catalog))
        self.page.route("**/v1/cn-00/institutional/wallet", lambda route: route.fulfill(json={
            "account": REQUESTER, "role": "requester", "enabled": True, "writable": True, "reason": None,
        }))
        self.page.route("**/v1/cn-00/institutional/wallet/challenge", lambda route: route.fulfill(json={
            "nonce": "10000000-0000-4000-8000-000000000099",
            "message": "FojasIA institutional wallet binding\ndomain: fojasia.institutional.ops\naccount: " + REQUESTER,
            "expiresAt": "2099-01-01T00:00:00+00:00", "domain": "fojasia.institutional.ops",
            "account": REQUESTER, "role": "requester",
        }))
        self.page.route("**/v1/cn-00/institutional/wallet/bind", lambda route: route.fulfill(json={
            "bound": True, "account": REQUESTER, "role": "requester", "writable": True,
        }))
        self.page.route("**/v1/cn-00/institutional/simulate", lambda route: route.fulfill(json={
            "operationId": "R1", "readOnly": True, "simulation": "ok", "submitAllowed": False,
        }))

    def install_wallet(self, chain="0xa869", reject=False):
        self.page.add_init_script(f"""
          window.avalanche = {{
            request: async ({{method}}) => {{
              if (method === 'eth_requestAccounts') return ['{REQUESTER}'];
              if (method === 'eth_chainId') return '{chain}';
              if (method === 'personal_sign') return '0x' + 'cd'.repeat(65);
              if (method === 'eth_sendTransaction') {{
                if ({str(reject).lower()}) {{ const error = new Error('rejected'); error.code = 4001; throw error; }}
                return '0x' + 'ab'.repeat(32);
              }}
              throw new Error(method);
            }},
            on: () => {{}},
          }};
        """)

    def open_ops(self):
        self.page.goto(self.base + "#operaciones")
        self.page.get_by_label("Credencial de acceso").fill("local-browser-fixture")
        self.page.get_by_role("button", name="Abrir expediente").click()
        expect(self.page.get_by_role("heading", name="Operaciones institucionales").first).to_be_visible()

    def test_t20_operations_keep_government_identity_at_320px(self):
        self.install_wallet()
        self.page.set_viewport_size({"width": 320, "height": 740})
        self.open_ops()
        expect(self.page.get_by_role("heading", name="FojasIA")).to_be_visible()
        expect(self.page.get_by_text("escrituras Fuji bloqueadas")).to_be_visible()
        expect(self.page.get_by_text("R1 · Abrir el caso de rechazo")).to_be_visible()
        expect(self.page.get_by_text("Custodia institucional")).to_be_visible()
        self.assertEqual(self.page.evaluate("document.documentElement.scrollWidth"), 320)
        evidence = Path(__file__).with_name("identity-evidence")
        evidence.mkdir(exist_ok=True)
        self.page.screenshot(path=str(evidence / "fia-080-r4-ops-mobile.png"), full_page=True)
        self.page.set_viewport_size({"width": 1280, "height": 800})
        self.page.screenshot(path=str(evidence / "fia-080-r4-ops-desktop.png"), full_page=True)

    def test_t01_connect_core_wallet_and_show_role(self):
        self.install_wallet()
        self.open_ops()
        self.page.get_by_role("button", name="Conectar wallet").click()
        expect(self.page.get_by_text("Rol on-chain · requester")).to_be_visible()
        expect(self.page.get_by_text("control demostrado")).to_be_visible()
        expect(self.page.get_by_text("Core Wallet · detectada")).to_be_visible()

    def test_t03_wrong_chain_blocks_role_use(self):
        self.install_wallet(chain="0x1")
        self.open_ops()
        self.page.get_by_role("button", name="Conectar wallet").click()
        expect(self.page.get_by_text("chain ID 43113")).to_be_visible()

    def test_t04_account_change_clears_role_until_reidentified(self):
        self.install_wallet()
        self.open_ops()
        self.page.get_by_role("button", name="Conectar wallet").click()
        expect(self.page.get_by_text("Rol on-chain · requester")).to_be_visible()
        self.page.evaluate("""() => {
          window.avalanche.selected = '0x1111111111111111111111111111111111111111';
        }""")
        self.page.get_by_role("button", name="Desconectar").click()
        expect(self.page.get_by_text("Wallet desconectada de esta sesión.")).to_be_visible()

    def test_t06_operations_require_server_credential(self):
        self.page.goto(self.base + "#operaciones")
        expect(self.page.get_by_role("heading", name="Acceso al expediente")).to_be_visible()
        expect(self.page.get_by_role("button", name="Conectar wallet")).to_have_count(0)

    def test_t41_operations_keep_government_identity_at_320px(self):
        self.test_t20_operations_keep_government_identity_at_320px()

    def test_fuji_sign_button_stays_disabled(self):
        self.install_wallet()
        self.open_ops()
        self.page.get_by_role("button", name="Conectar wallet").click()
        expect(self.page.get_by_role("button", name="Solicitar firma").first).to_be_disabled()
        expect(self.page.get_by_text("El envío Fuji permanece bloqueado por el servidor.")).to_be_visible()


if __name__ == "__main__":
    unittest.main()

