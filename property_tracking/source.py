"""FIA-052 source contract and deterministic demo adapter."""

from datetime import UTC, date, datetime
from typing import Annotated, Protocol

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints


class Parcel(BaseModel, frozen=True):
    commune: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    block: int = Field(strict=True, gt=0)
    lot: int = Field(strict=True, gt=0)


class Observation(BaseModel, frozen=True):
    parcel: Parcel
    amount_clp: int = Field(strict=True, gt=0)
    period: date
    version: str = Field(min_length=1, max_length=100)
    source: str = Field(min_length=1, max_length=80)
    simulated: bool
    observed_at: AwareDatetime


class SourceUnavailable(Exception):
    """A failed read must not replace a valid reference."""


class ValuationSource(Protocol):
    def read(self, parcel: Parcel, *, after_version: str | None) -> Observation: ...


DEMO_PARCEL = Parcel(commune="Buin", block=123, lot=45)


class SimulatedValuations:
    def read(self, parcel: Parcel, *, after_version: str | None) -> Observation:
        if parcel != DEMO_PARCEL:
            raise SourceUnavailable("parcel_not_in_fixture")
        if after_version is None:
            amount, period, version = 70_000_000, date(2026, 7, 1), "synthetic-2026-07"
        else:
            amount, period, version = 75_000_000, date(2026, 12, 1), "synthetic-2026-12"
        return Observation(parcel=parcel, amount_clp=amount, period=period, version=version,
                           source="Adaptador de avalúo ficticio", simulated=True, observed_at=datetime.now(UTC))
