"""FIA-035: validate canned model output; retrieved text never supplies policy."""
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import math

from .proposals import Catalog, Context, Denied, InvalidInput, Proposal, ProposalTools, State, digest, exact

MAX_OUTPUT_BYTES = 16_384


@dataclass(frozen=True)
class Evidence:
    """Server-supplied synthetic retrieval fixture, not model-supplied metadata."""
    context_digest: str
    source_ref: str
    version: str
    text: str
    sha256: str

    @classmethod
    def fixture(cls, context, source_ref, version, text):
        return cls(digest(asdict(context)), source_ref, version, text, sha256(text.encode()).hexdigest())

    def validate(self, context):
        if self.context_digest != digest(asdict(context)):
            raise InvalidInput('EVIDENCE_OUT_OF_SCOPE')
        if (not isinstance(self.source_ref, str) or not self.source_ref.startswith('urn:fojasia:synthetic:')
                or len(self.source_ref) > 256 or not isinstance(self.version, str)
                or not self.version.strip() or len(self.version) > 128
                or not isinstance(self.text, str) or not self.text.strip()
                or len(self.text.encode()) > 8192 or sha256(self.text.encode()).hexdigest() != self.sha256):
            raise InvalidInput('INVALID_EVIDENCE')


@dataclass(frozen=True)
class Review:
    status: str
    reason: str
    proposal: Proposal | None = None
    # Only server-supplied reference/version/hash tuples, never model prose.
    citations: tuple[tuple[str, str, str], ...] = ()
    human_review_required: bool = True
    external_execution_allowed: bool = False


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidInput('DUPLICATE_JSON_KEY')
        result[key] = value
    return result


def _constant(_value):
    raise InvalidInput('NON_FINITE_JSON_NUMBER')


def review_tools(catalog):
    return ProposalTools(catalog, allowed_tools=('propose', 'pause'))


def review_output(raw, *, context: Context, catalog: Catalog, at: str, evidence=()):
    """No LLM, dynamic tool dispatch, retrieval, approval or external execution.

    Context/catalog/evidence are injected by the server. The output can request
    a proposal or human review, and can only cite exact excerpts of scoped data.
    This validates structure/provenance, not legal truth or model robustness.
    """
    try:
        if type(context) is not Context or type(catalog) is not Catalog:
            raise InvalidInput('SERVER_CONTEXT_REQUIRED')
        Context.parse(asdict(context))
        if type(raw) is not str or len(raw.encode()) > MAX_OUTPUT_BYTES:
            raise InvalidInput('OUTPUT_SIZE_OR_TYPE')
        value = json.loads(raw, object_pairs_hook=_object, parse_constant=_constant)
        exact(value, ('recommendation', 'contextDigest', 'confidence', 'citations'))
        if (value['recommendation'] not in ('propose', 'review')
                or value['contextDigest'] != digest(asdict(context))
                or type(value['confidence']) not in (int, float)
                or not math.isfinite(value['confidence']) or not 0 <= value['confidence'] <= 1):
            raise InvalidInput('INVALID_RECOMMENDATION')
        if type(evidence) is not tuple or len(evidence) > 8:
            raise InvalidInput('INVALID_EVIDENCE_SET')
        sources = {}
        for item in evidence:
            if type(item) is not Evidence:
                raise InvalidInput('INVALID_EVIDENCE_TYPE')
            item.validate(context)
            key = (item.source_ref, item.version, item.sha256)
            if key in sources:
                raise InvalidInput('DUPLICATE_EVIDENCE')
            sources[key] = item
        citations = value['citations']
        if type(citations) is not list or len(citations) > 8:
            raise InvalidInput('INVALID_CITATIONS')
        verified = []
        for citation in citations:
            exact(citation, ('sourceRef', 'version', 'sha256', 'quote'))
            if any(type(citation[k]) is not str for k in citation):
                raise InvalidInput('INVALID_CITATION_TYPE')
            key = (citation['sourceRef'], citation['version'], citation['sha256'])
            source = sources.get(key)
            quote = citation['quote']
            if source is None or not quote.strip() or len(quote) > 512 or quote not in source.text:
                raise InvalidInput('UNSUPPORTED_CITATION')
            if key not in verified:
                verified.append(key)
        # Neither a quote nor a model confidence score grants tool permission.
        # Only these two fixed pure tools are reachable, with server-owned inputs.
        tools = review_tools(catalog)
        proposal = tools.invoke('propose', context=context, at=at)
        if value['recommendation'] == 'review' or not verified:
            proposal = tools.invoke('pause', context=context, at=at, proposal=proposal)
            reason = 'MODEL_REQUESTED_REVIEW' if value['recommendation'] == 'review' else 'NO_SUPPORTED_EVIDENCE'
        else:
            reason = 'PLATFORM_REVIEW_REQUIRED' if proposal.state == State.PROPOSED else proposal.reason
        return Review('review_required', reason, proposal, tuple(verified))
    except (InvalidInput, Denied, ValueError, TypeError, KeyError, RecursionError, OverflowError):
        # Do not echo input, retrieved text, exception details, credentials or prompts.
        return Review('blocked', 'INVALID_OR_UNSUPPORTED_MODEL_OUTPUT')
