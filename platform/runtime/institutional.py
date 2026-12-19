"""FIA-024: isolated manual/mock component. No portal, network or worker effects."""
from dataclasses import asdict, dataclass
from datetime import datetime
from hashlib import sha256
import json
import re
from threading import RLock
from uuid import UUID

from fojasia_api.policy import Principal


class AdapterDenied(ValueError):
    pass


def instant(value):
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError('aware_datetime_required')
    return value


def identifier(value):
    if type(value) is not str or not re.fullmatch(r'[a-z0-9][a-z0-9:_-]{0,95}', value):
        raise ValueError('invalid_opaque_identifier')
    return value


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), default=str).encode()).hexdigest()


@dataclass(frozen=True)
class Capability:
    institution: str
    jurisdiction: str
    document_type: str
    channel: str
    version: int
    valid_from: datetime
    valid_until: datetime
    provenance_ref: str
    synthetic: bool = True

    def __post_init__(self):
        for field in ('institution', 'jurisdiction', 'document_type', 'provenance_ref'):
            identifier(getattr(self, field))
        if (self.channel not in ('manual', 'mock') or type(self.channel) is not str
                or type(self.version) is not int or self.version < 1 or self.synthetic is not True):
            raise ValueError('only_synthetic_versioned_manual_mock')
        if instant(self.valid_from) >= instant(self.valid_until):
            raise ValueError('invalid_capability_validity')

    @property
    def key(self):
        return self.institution, self.jurisdiction, self.document_type, self.channel


class Catalog:
    def __init__(self, entries):
        self.entries = tuple(entries)
        if any(type(c) is not Capability for c in self.entries):
            raise ValueError('typed_capabilities_required')
        keys = [(c.key, c.version) for c in self.entries]
        if len(set(keys)) != len(keys):
            raise ValueError('duplicate_capability_version')

    def resolve(self, key, at):
        instant(at)
        matches = [c for c in self.entries if c.key == key]
        if not matches:
            raise AdapterDenied('capability_unknown')
        # Never silently fall back when the newest version is not yet valid or expired.
        cap = max(matches, key=lambda c: c.version)
        if not cap.valid_from <= at < cap.valid_until:
            raise AdapterDenied('capability_expired_or_not_yet_valid')
        return cap


@dataclass(frozen=True)
class Scope:
    organization_id: UUID
    expediente_id: UUID
    document_id: UUID
    version_id: UUID
    document_sha256: str
    workflow_version: int
    institution: str
    jurisdiction: str
    document_type: str
    channel: str

    def __post_init__(self):
        for field in ('organization_id', 'expediente_id', 'document_id', 'version_id'):
            if type(getattr(self, field)) is not UUID:
                raise ValueError('uuid_scope_required')
        for field in ('institution', 'jurisdiction', 'document_type'):
            identifier(getattr(self, field))
        if (type(self.document_sha256) is not str or not re.fullmatch('[a-f0-9]{64}', self.document_sha256)
                or type(self.workflow_version) is not int or self.workflow_version < 1
                or type(self.channel) is not str or self.channel not in ('manual', 'mock')):
            raise ValueError('invalid_synthetic_scope')

    @property
    def key(self):
        return self.institution, self.jurisdiction, self.document_type, self.channel


@dataclass(frozen=True)
class Proposal:
    scope: Scope
    requested_by: UUID
    capability_sha256: str
    scope_sha256: str


@dataclass(frozen=True)
class Decision:
    scope_sha256: str
    approver: UUID
    approved: bool
    expires_at: datetime


class ManualMockAdapter:
    """Server-injected policy fixtures; not authentication or production persistence.

    current_scope(principal, scope) must verify grants and current document/workflow.
    decision(scope_hash) must load trusted approval evidence, never client claims.
    Missing callbacks deny. The lock/ledger only reconcile this isolated instance.
    """

    def __init__(self, catalog, *, current_scope=None, decision=None, scenario='success'):
        if scenario not in ('success', 'error', 'uncertain'):
            raise ValueError('invalid_mock_scenario')
        self.catalog = catalog
        self.current_scope = current_scope or (lambda _p, _s: False)
        self.decision = decision or (lambda _h: None)
        self.scenario = scenario
        self._receipts = {}
        self._lock = RLock()

    def _check(self, principal, scope):
        if (type(principal) is not Principal or type(scope) is not Scope
                or principal.organization_id != scope.organization_id
                or 'document:upload' not in principal.permissions
                or self.current_scope(principal, scope) is not True):
            raise AdapterDenied('permission_or_current_scope_required')

    def prepare(self, principal, scope, at):
        self._check(principal, scope)
        cap = self.catalog.resolve(scope.key, at)
        cap_hash = digest(asdict(cap))
        fingerprint = digest({'scope': asdict(scope), 'requestedBy': principal.actor_id,
                              'capabilitySha256': cap_hash, 'amountMinor': 0, 'currency': 'TEST'})
        return Proposal(scope, principal.actor_id, cap_hash, fingerprint)

    def perform(self, principal, proposal, idempotency_key, at):
        instant(at)
        if type(proposal) is not Proposal or type(idempotency_key) is not UUID:
            raise ValueError('typed_proposal_and_uuid_key_required')
        with self._lock:
            expected = self.prepare(principal, proposal.scope, at)
            if proposal != expected:
                raise AdapterDenied('proposal_or_capability_changed')
            scope = proposal.scope
            if scope.channel == 'mock':
                decision = self.decision(proposal.scope_sha256)
                if (type(decision) is not Decision or decision.approved is not True
                        or type(decision.approver) is not UUID or decision.approver == principal.actor_id
                        or decision.scope_sha256 != proposal.scope_sha256
                        or not at < instant(decision.expires_at)):
                    raise AdapterDenied('specific_current_approval_required')
            key = scope.organization_id, scope.expediente_id, idempotency_key
            if key in self._receipts:
                prior_hash, receipt = self._receipts[key]
                if prior_hash != proposal.scope_sha256:
                    raise AdapterDenied('idempotency_conflict')
                return json.loads(json.dumps(receipt))
            mock = scope.channel == 'mock'
            receipt_id = digest({'scope': proposal.scope_sha256, 'key': str(idempotency_key)})
            state = {'success': 'received', 'error': 'failed', 'uncertain': 'pending_reconciliation'}[self.scenario] if mock else 'awaiting_manual'
            receipt = {'schemaVersion': 1, 'receiptId': receipt_id, 'scopeSha256': proposal.scope_sha256,
                       'synthetic': True, 'source_kind': scope.channel,
                       'provenance_ref': 'synthetic:' + receipt_id,
                       'label': 'SIMULACIÓN — SIN EFECTOS EXTERNOS' if mock else 'TAREA MANUAL — NO ENVIADA',
                       'simulated': mock, 'state': state, 'folio': 'sim:' + receipt_id[:24] if mock else None,
                       'organizationId': str(scope.organization_id), 'expedienteId': str(scope.expediente_id),
                       'documentId': str(scope.document_id), 'versionId': str(scope.version_id),
                       'origin': 'synthetic:platform', 'destination': 'synthetic:' + scope.institution,
                       'responsible': str(principal.actor_id), 'occurredAt': at.isoformat(),
                       'evidenceRef': self.catalog.resolve(scope.key, at).provenance_ref,
                       'externalExecutionAllowed': False, 'cost': None, 'procedure': None,
                       'nextStep': 'reconcile_same_receipt_no_resubmit' if state == 'pending_reconciliation' else
                                   'human_review' if state in ('failed', 'awaiting_manual') else 'review_synthetic_receipt'}
            self._receipts[key] = proposal.scope_sha256, receipt
            return json.loads(json.dumps(receipt))
