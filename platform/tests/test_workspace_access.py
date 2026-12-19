from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runtime.workspace_access import INVITE_SECONDS, SESSION_SECONDS, WorkspaceAccess, WorkspaceIdentity


class WorkspaceAccessTest(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory())) / "access"
        self.now = 100
        self.access = WorkspaceAccess(root, clock=lambda: self.now)

    def test_link_is_single_use_even_with_concurrent_requests(self):
        invite = self.access.issue("gestor")
        self.assertIsNone(self.access.role_for(invite))
        with ThreadPoolExecutor(max_workers=2) as executor:
            sessions = list(executor.map(self.access.redeem, [invite, invite]))
        session, = (token for token in sessions if token is not None)
        self.assertEqual(self.access.role_for(session), "gestor")
        self.assertIsNone(self.access.redeem(session))

    def test_invites_expire_and_sessions_expire_or_can_be_revoked(self):
        expired = self.access.issue("gestor")
        self.now += INVITE_SECONDS
        self.assertIsNone(self.access.redeem(expired))
        session = self.access.redeem(self.access.issue("aprobador"))
        self.assertEqual(self.access.role_for(session), "aprobador")
        self.now += SESSION_SECONDS
        self.assertIsNone(self.access.role_for(session))
        active = self.access.redeem(self.access.issue("profesional"))
        self.access.revoke(active)
        self.assertIsNone(self.access.role_for(active))

    def test_identity_reuses_the_existing_principal_for_the_granted_role(self):
        existing = Mock()
        professional = object()
        session = self.access.redeem(self.access.issue("profesional"))
        identity = WorkspaceIdentity(self.access, {"profesional": professional}, existing)
        self.assertIs(identity.authenticate(session), professional)
        existing.authenticate.assert_not_called()
        self.assertIs(identity.authenticate("legacy-token"), existing.authenticate.return_value)
        existing.authenticate.assert_called_once_with("legacy-token")
