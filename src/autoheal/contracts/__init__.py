"""Closed financial event and outcome contracts."""

from datetime import UTC, datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator, model_validator


def utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timezone required")
    return value.astimezone(UTC)


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    event_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,64}$")

    @field_validator(
        "event_at", "arrival_at", "observed_at", "available_at", mode="before", check_fields=False
    )
    @classmethod
    def timestamp(cls, value: object) -> object:
        if not isinstance(value, datetime) and not (isinstance(value, str) and "-" in value[4:5]):
            raise ValueError("calendar timestamp required")
        return value


class Transaction(Event):
    account_id: str = Field(pattern=r"^a[0-9]{1,10}$")
    merchant_id: str = Field(pattern=r"^m[0-9]{1,10}$")
    category: Literal["food", "travel", "retail", "utilities"]
    amount_minor: int = Field(strict=True, gt=0, le=2**63 - 1)
    currency: Literal["INR"] = "INR"
    channel: Literal["web", "mobile", "pos"]
    event_at: datetime
    arrival_at: datetime
    schema_version: Literal[1] = 1

    @field_validator("schema_version", mode="before")
    @classmethod
    def version_number(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("integer version required")
        return value

    @field_validator("event_at", "arrival_at")
    @classmethod
    def normalize(cls, value: datetime) -> datetime:
        return utc(value)

    @model_validator(mode="after")
    def order(self) -> Self:
        if self.arrival_at < self.event_at:
            raise ValueError("Arrival before event")
        return self


class Outcome(Event):
    revision: int = Field(default=1, gt=0, strict=True, le=2147483647)
    fraud: StrictBool
    observed_at: datetime
    available_at: datetime
    source: Literal["synthetic", "review"] = "synthetic"

    @field_validator("observed_at", "available_at")
    @classmethod
    def normalize(cls, value: datetime) -> datetime:
        return utc(value)

    @model_validator(mode="after")
    def order(self) -> Self:
        if self.available_at < self.observed_at:
            raise ValueError("Availability before observation")
        return self

    def visible(self, event: Transaction, cutoff: datetime) -> bool | None:
        """Absence of evidence is distinct from a confirmed negative."""
        if self.event_id != event.event_id or self.observed_at < event.arrival_at:
            raise ValueError("Invalid outcome linkage")
        return self.fraud if self.available_at <= utc(cutoff) else None
