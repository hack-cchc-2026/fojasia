"""FIA-030: strict capability resolution and a pure proposal state machine."""
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from enum import StrEnum
from hashlib import sha256
import json
from uuid import UUID


class InvalidInput(ValueError):
    pass


class Denied(ValueError):
    pass


class Channel(StrEnum):
    MANUAL = 'manual'
    MOCK = 'mock'
    AUTHORIZED = 'authorized'


class State(StrEnum):
    PROPOSED = 'proposed'
    PAUSED = 'paused'
    REJECTED = 'rejected'
    SIMULATED = 'simulated'


class Tool(StrEnum):
    PROPOSE = 'propose'
    PAUSE = 'pause'
    REJECT = 'reject'
    SIMULATE = 'simulate'


def exact(value, keys):
    if not isinstance(value, dict) or set(value) != set(keys):
        raise InvalidInput('INVALID_FIELDS')


def text(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 128:
        raise InvalidInput('INVALID_IDENTIFIER')
    return value


def instant(value):
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            raise ValueError
        return parsed
    except (ValueError, TypeError):
        raise InvalidInput('INVALID_TIMESTAMP') from None


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


@dataclass(frozen=True)
class Context:
    organization_id: str
    expediente_id: str
    institution: str
    jurisdiction: str
    document_type: str
    requested_channel: Channel

    @classmethod
    def parse(cls, value):
        exact(value, cls.__dataclass_fields__)
        for field in ('organization_id', 'expediente_id'):
            try:
                UUID(value[field])
            except (ValueError, TypeError, AttributeError):
                raise InvalidInput('INVALID_SCOPE') from None
        for field in ('institution', 'jurisdiction', 'document_type'):
            text(value[field])
        try:
            return cls(**{**value, 'requested_channel': Channel(value['requested_channel'])})
        except (ValueError, TypeError):
            raise InvalidInput('INVALID_CHANNEL') from None

    @property
    def key(self):
        return (self.institution, self.jurisdiction, self.document_type, self.requested_channel)


@dataclass(frozen=True)
class Capability:
    institution: str
    jurisdiction: str
    document_type: str
    channel: Channel
    version: int
    validation: str
    validated_at: str
    valid_until: str
    provenance_ref: str
    synthetic: bool

    @classmethod
    def parse(cls, value):
        exact(value, cls.__dataclass_fields__)
        for field in ('institution', 'jurisdiction', 'document_type', 'provenance_ref'):
            text(value[field])
        if type(value['version']) is not int or value['version'] < 1:
            raise InvalidInput('INVALID_CAPABILITY_VERSION')
        if type(value['synthetic']) is not bool or value['validation'] not in ('pending', 'validated'):
            raise InvalidInput('INVALID_VALIDATION')
        if instant(value['validated_at']) >= instant(value['valid_until']):
            raise InvalidInput('INVALID_VALIDITY_WINDOW')
        try:
            return cls(**{**value, 'channel': Channel(value['channel'])})
        except (ValueError, TypeError):
            raise InvalidInput('INVALID_CHANNEL') from None

    @property
    def key(self):
        return (self.institution, self.jurisdiction, self.document_type, self.channel)

    def eligible(self, at):
        return self.validation == 'validated' and self.synthetic and instant(self.validated_at) <= at < instant(self.valid_until)


class Catalog:
    def __init__(self, entries):
        self._entries = tuple(Capability.parse(entry) for entry in entries)
        keys = [(entry.key, entry.version) for entry in self._entries]
        if len(set(keys)) != len(keys):
            raise InvalidInput('DUPLICATE_CAPABILITY_VERSION')

    def resolve(self, context):
        matches = [entry for entry in self._entries if entry.key == context.key]
        # The newest pending version must not silently fall back to an older approved one.
        return max(matches, key=lambda entry: entry.version) if matches else None


@dataclass(frozen=True)
class Proposal:
    context: Context
    state: State
    action: str
    reason: str
    capability_version: int | None
    capability_digest: str | None
    fingerprint: str
    simulated: bool = False
    simulation_label: str | None = None
    simulated_reference: str | None = None
    external_execution_allowed: bool = False
    procedure: None = None
    cost: None = None
    credentials: None = None


def _proposal(context, state, action, reason, capability=None):
    version = capability.version if capability else None
    cap_digest = digest(asdict(capability)) if capability else None
    fingerprint = digest({'context': asdict(context), 'capability': cap_digest})
    return Proposal(context, state, action, reason, version, cap_digest, fingerprint)


class ProposalTools:
    """The caller supplies a policy fixture; this is not authentication or a platform approval gate."""
    def __init__(self, catalog, allowed_tools=frozenset()):
        self.catalog = catalog
        try:
            self.allowed = frozenset(Tool(tool) for tool in allowed_tools)
        except (TypeError, ValueError):
            raise InvalidInput('UNKNOWN_POLICY_TOOL') from None

    def invoke(self, tool, *, context, at, proposal=None):
        try:
            tool = Tool(tool)
        except (ValueError, TypeError):
            raise Denied('TOOL_NOT_ALLOWED') from None
        if tool not in self.allowed:
            raise Denied('TOOL_NOT_ALLOWED')
        if not isinstance(context, Context):
            raise InvalidInput('TYPED_CONTEXT_REQUIRED')
        at = instant(at)
        if tool == Tool.PROPOSE:
            capability = self.catalog.resolve(context)
            if capability is None:
                return _proposal(context, State.PAUSED, 'prepare_manual_task', 'CAPABILITY_UNKNOWN')
            if not capability.eligible(at):
                return _proposal(context, State.PAUSED, 'prepare_manual_task', 'CAPABILITY_NOT_VALIDATED', capability)
            if capability.channel == Channel.MOCK:
                return _proposal(context, State.PROPOSED, 'simulate_request', 'SYNTHETIC_CAPABILITY', capability)
            return _proposal(context, State.PAUSED, 'prepare_manual_task', 'PLATFORM_REVIEW_REQUIRED', capability)
        if not isinstance(proposal, Proposal):
            raise InvalidInput('PROPOSAL_REQUIRED')
        if (proposal.external_execution_allowed or proposal.simulated or proposal.simulation_label is not None
                or proposal.simulated_reference is not None or proposal.procedure is not None
                or proposal.cost is not None or proposal.credentials is not None
                or proposal.fingerprint != digest({'context': asdict(proposal.context), 'capability': proposal.capability_digest})):
            raise Denied('INVALID_PROPOSAL')
        if proposal.state in (State.REJECTED, State.SIMULATED):
            raise Denied('TERMINAL_STATE')
        if context != proposal.context:
            return _proposal(context, State.PAUSED, 'prepare_manual_task', 'CONTEXT_CHANGED')
        if tool == Tool.REJECT:
            return replace(proposal, state=State.REJECTED, reason='REJECTED')
        if tool == Tool.PAUSE:
            return replace(proposal, state=State.PAUSED, reason='HUMAN_REVIEW_REQUIRED')
        capability = self.catalog.resolve(context)
        if capability is None or not capability.eligible(at) or digest(asdict(capability)) != proposal.capability_digest:
            return _proposal(context, State.PAUSED, 'prepare_manual_task', 'CAPABILITY_CHANGED_OR_EXPIRED', capability)
        if proposal.state != State.PROPOSED or proposal.action != 'simulate_request' or capability.channel != Channel.MOCK:
            raise Denied('SIMULATION_NOT_ALLOWED')
        return replace(proposal, state=State.SIMULATED, reason='SYNTHETIC_RESULT', simulated=True,
                       simulation_label='SIMULACIÓN — SIN EFECTOS EXTERNOS',
                       simulated_reference='sim:' + proposal.fingerprint[:24])
