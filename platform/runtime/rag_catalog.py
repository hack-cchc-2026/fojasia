"""Versioned metadata for the shared catalog of general guidance."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Guide:
    citationId: str
    source: str
    officialUrl: str
    quote: str
    action: str
    terms: str


@dataclass(frozen=True)
class Passage:
    guide: Guide
    section: str
    version: int
    institution: str
    document_type: str
    domains: tuple[str, ...]
    purposes: tuple[str, ...]
    jurisdiction: str
    property_types: tuple[str, ...] = ()
    original_url: str | None = None
    original_sha256: str | None = None
    scope: str = "general"
    review: str = "candidate"
    current: bool = False
    valid_from: date | None = None
    valid_until: date | None = None
    requires: tuple[tuple[str, str], ...] = ()
    exceptions: tuple[tuple[str, str], ...] = ()

    @property
    def key(self):
        return self.guide.citationId, self.section, self.version


@dataclass(frozen=True)
class Context:
    domain: str
    purpose: str
    jurisdiction: str
    as_of: date
    property_type: str | None = None
    institution: str | None = None
    facts: tuple[tuple[str, str], ...] = ()


def replay(history, incoming):
    """Load immutable passage versions. Replays may repeat identical records."""
    by_key = {}
    for passage in (*history, *incoming):
        existing = by_key.setdefault(passage.key, passage)
        if existing != passage:
            raise ValueError("conflicting_catalog_version")
    return tuple(by_key.values())


def eligible(catalog, context):
    facts = dict(context.facts)
    seen = set()
    for passage in catalog:
        if passage.scope != "general" or passage.review != "approved" or not passage.current:
            continue
        if (context.domain not in passage.domains
                or context.purpose not in passage.purposes
                or context.jurisdiction != passage.jurisdiction
                or (passage.property_types and context.property_type not in passage.property_types)
                or (context.institution and context.institution != passage.institution)
                or (passage.valid_from and context.as_of < passage.valid_from)
                or (passage.valid_until and context.as_of > passage.valid_until)):
            continue
        if any(facts.get(key) != value for key, value in passage.requires):
            continue
        if any(key not in facts or facts[key] == value for key, value in passage.exceptions):
            continue
        if passage.key[:2] in seen:
            raise ValueError("ambiguous_catalog_version")
        seen.add(passage.key[:2])
        yield passage
