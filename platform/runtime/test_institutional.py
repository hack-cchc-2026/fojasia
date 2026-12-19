"""FIA-024 boundaries and receipts, independent of portals, DB and HACK services."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import unittest
from uuid import uuid4

from .institutional import (AdapterDenied, Capability, Catalog, Decision,
                                     ManualMockAdapter, Scope)
from fojasia_api.policy import Principal, Role


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.at = datetime(2026, 12, 14, 15, tzinfo=timezone.utc)
        self.cap = Capability('cbr-buin', 'buin', 'dominio-sintetico', 'mock', 1,
                              self.at-timedelta(days=1), self.at+timedelta(days=1), 'fixture:fia024')
        self.catalog = Catalog([self.cap, replace(self.cap, channel='manual')])
        self.scope = Scope(uuid4(), uuid4(), uuid4(), uuid4(), 'a'*64, 1, *self.cap.key)
        self.principal = Principal(self.scope.organization_id, uuid4(), frozenset({Role.GESTOR}))
        self.approver = uuid4()
        self.allowed = True
        self.approved = True
        self.adapter = ManualMockAdapter(self.catalog,
            current_scope=lambda p, s: self.allowed and s == self.scope,
            decision=lambda h: Decision(h, self.approver, self.approved, self.at+timedelta(minutes=5)))
        self.key = uuid4()

    def proposal(self):
        return self.adapter.prepare(self.principal, self.scope, self.at)

    def perform(self, proposal=None, key=None, at=None):
        return self.adapter.perform(self.principal, proposal or self.proposal(), key or self.key, at or self.at)

    def test_success_has_explicit_simulation_and_handoff_provenance(self):
        r = self.perform()
        self.assertEqual(r['state'], 'received')
        self.assertEqual(r['source_kind'], 'mock')
        self.assertTrue(r['simulated'] and r['synthetic'])
        self.assertIn('SIMULACIÓN', r['label'])
        self.assertFalse(r['externalExecutionAllowed'])
        self.assertEqual(r['versionId'], str(self.scope.version_id))
        self.assertEqual(r['responsible'], str(self.principal.actor_id))
        self.assertEqual(r['evidenceRef'], 'fixture:fia024')
        self.assertIsNone(r['cost'])
        self.assertIsNone(r['procedure'])

    def test_manual_only_prepares_unsent_task(self):
        self.scope = replace(self.scope, channel='manual')
        self.approved = False
        r = self.perform()
        self.assertEqual(r['state'], 'awaiting_manual')
        self.assertEqual(r['label'], 'TAREA MANUAL — NO ENVIADA')
        self.assertIsNone(r['folio'])
        self.assertFalse(r['simulated'] or r['externalExecutionAllowed'])

    def test_replay_and_concurrent_retries_return_one_receipt(self):
        p = self.proposal()
        with ThreadPoolExecutor(max_workers=4) as pool:
            receipts = list(pool.map(lambda _: self.perform(p), range(12)))
        self.assertTrue(all(r == receipts[0] for r in receipts))
        receipts[0]['state'] = 'tampered'
        self.assertEqual(self.perform(p)['state'], 'received')

    def test_error_is_terminal_for_same_key(self):
        self.adapter.scenario = 'error'
        r = self.perform()
        self.assertEqual(r['state'], 'failed')
        self.adapter.scenario = 'success'
        self.assertEqual(self.perform(), r)

    def test_uncertain_result_reconciles_without_resubmission(self):
        self.adapter.scenario = 'uncertain'
        r = self.perform()
        self.assertEqual(r['state'], 'pending_reconciliation')
        self.assertEqual(r['nextStep'], 'reconcile_same_receipt_no_resubmit')
        self.adapter.scenario = 'success'
        self.assertEqual(self.perform(), r)

    def test_permission_is_revalidated_before_replay(self):
        p = self.proposal()
        self.perform(p)
        self.allowed = False
        with self.assertRaises(AdapterDenied): self.perform(p)

    def test_default_policy_and_missing_role_or_wrong_tenant_deny(self):
        a = ManualMockAdapter(self.catalog)
        with self.assertRaises(AdapterDenied): a.prepare(self.principal, self.scope, self.at)
        for p in (replace(self.principal, roles=frozenset()), replace(self.principal, organization_id=uuid4())):
            with self.assertRaises(AdapterDenied): self.adapter.prepare(p, self.scope, self.at)

    def test_specific_approval_required_and_rejection_blocks_replay(self):
        p = self.proposal()
        self.perform(p)
        self.approved = False
        with self.assertRaises(AdapterDenied): self.perform(p)

    def test_no_self_approval_expired_or_different_scope(self):
        p = self.proposal()
        for d in (Decision(p.scope_sha256, self.principal.actor_id, True, self.at+timedelta(minutes=1)),
                  Decision(p.scope_sha256, self.approver, True, self.at),
                  Decision('b'*64, self.approver, True, self.at+timedelta(minutes=1)), None):
            self.adapter.decision = lambda h: d
            with self.assertRaises(AdapterDenied): self.perform(p)

    def test_changed_scope_or_capability_cannot_use_old_proposal(self):
        p = self.proposal()
        self.scope = replace(self.scope, workflow_version=2)
        with self.assertRaises(AdapterDenied): self.perform(p)
        self.scope = p.scope
        self.adapter.catalog = Catalog([replace(self.cap, version=2)])
        with self.assertRaises(AdapterDenied): self.perform(p)

    def test_same_key_different_scope_conflicts(self):
        self.perform()
        self.scope = replace(self.scope, version_id=uuid4())
        with self.assertRaisesRegex(AdapterDenied, 'idempotency_conflict'): self.perform()

    def test_catalog_is_exact_and_latest_version_never_falls_back(self):
        for changes in ({'jurisdiction':'other'}, {'institution':'other'}, {'document_type':'other'}):
            self.scope = replace(self.scope, **changes)
            with self.assertRaises(AdapterDenied): self.proposal()
        future = replace(self.cap, version=2, valid_from=self.at+timedelta(hours=1))
        with self.assertRaises(AdapterDenied): Catalog([self.cap, future]).resolve(self.cap.key, self.at)
        with self.assertRaises(ValueError): Catalog([self.cap, self.cap])

    def test_invalid_inputs_cannot_enable_real_channel_or_inject_identifiers(self):
        for changes in ({'channel':'authorized'}, {'synthetic':False}, {'institution':'https://example.com'},
                        {'version':True}, {'valid_until':self.at.replace(tzinfo=None)}):
            with self.assertRaises(ValueError): replace(self.cap, **changes)
        for changes in ({'document_sha256':'invalid'}, {'workflow_version':True}, {'channel':'real'},
                        {'expediente_id':str(uuid4())}):
            with self.assertRaises(ValueError): replace(self.scope, **changes)


if __name__ == '__main__':
    unittest.main()
