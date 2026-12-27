"""Strict source decoding at the Phase 2 contract boundary."""

import re
from collections.abc import Iterable, Mapping
from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import ValidationError

from autoheal.contracts import Outcome, Transaction, utc
from autoheal.core.reproducibility import stable_id

Kind = Literal["transactions", "outcomes"]
Record = Transaction | Outcome
TIMES = {"event_at", "arrival_at", "observed_at", "available_at"}
MODELS: dict[Kind, type[Transaction] | type[Outcome]] = {
    "transactions": Transaction,
    "outcomes": Outcome,
}


class Reason(StrEnum):
    WIDTH = "csv_width"
    MISSING = "missing_field"
    EXTRA = "unexpected_field"
    MONEY = "invalid_amount"
    INTEGER = "invalid_integer"
    TIME = "invalid_timestamp"
    ORDER = "invalid_chronology"
    ID = "invalid_identifier"
    VALUE = "invalid_domain"
    FRAUD = "invalid_fraud"
    PENDING = "missing_fraud"
    LINK = "unknown_event"
    CONFLICT = "conflicting_payload"


class Rejection(ValueError):
    def __init__(self, reason: Reason):
        super().__init__(reason.value)
        self.reason = reason


def integer(value: object, maximum: int, csv: bool, reason: Reason) -> int:
    if csv and isinstance(value, str) and re.fullmatch(r"[0-9]{1,19}", value):
        value = int(value)
    if type(value) is not int or not 1 <= value <= maximum:
        raise Rejection(reason)
    return value


def timestamp(value: object) -> datetime:
    try:
        if (
            isinstance(value, str)
            and re.fullmatch(
                r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
                r"(?:\.[0-9]{1,6})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])",
                value,
            )
            and not value.endswith("-00:00")
        ):
            value = datetime.fromisoformat(value)
        if type(value) is datetime:
            return utc(value)
    except (ValueError, OverflowError):
        raise Rejection(Reason.TIME) from None
    raise Rejection(Reason.TIME)


def nullable_fraud(value: object, *, csv: bool = False) -> bool | None:
    if value is None or (csv and value in ("", "Missing")):
        return None
    if csv and value in ("True", "False"):
        return value == "True"
    if type(value) is bool:
        return value
    raise Rejection(Reason.FRAUD)


def parse(kind: Kind, raw: Mapping[str, object], *, csv: bool = False) -> Record:
    model = MODELS[kind]
    fields = model.model_fields.keys()
    if fields - raw.keys():
        raise Rejection(Reason.MISSING)
    if raw.keys() - fields:
        raise Rejection(Reason.EXTRA)
    data = dict(raw)
    for key in fields:
        value = data[key]
        if key == "fraud":
            data[key] = nullable_fraud(value, csv=csv)
            if data[key] is None:
                raise Rejection(Reason.PENDING)
        elif value is None or value == "":
            raise Rejection(Reason.MISSING)
        elif key in TIMES:
            data[key] = timestamp(value)
        elif key == "amount_minor":
            data[key] = integer(value, 2**63 - 1, csv, Reason.MONEY)
        elif key in ("revision", "schema_version"):
            data[key] = integer(value, 2**31 - 1, csv, Reason.INTEGER)
    try:
        return model.model_validate(data, strict=True)
    except ValidationError as exc:
        loc = exc.errors(include_input=False)[0]["loc"]
        if not loc:
            raise Rejection(Reason.ORDER) from None
        raise Rejection(Reason.ID if str(loc[0]).endswith("_id") else Reason.VALUE) from None


def fingerprint(record: Record) -> str:
    return stable_id(record.model_dump(mode="json"))


def as_of(event: Transaction, outcomes: Iterable[Outcome], cutoff: datetime) -> bool | None:
    """Select the highest eligible revision for one event, independent of arrival order."""
    cutoff = utc(cutoff)
    latest: Outcome | None = None
    seen: dict[int, Outcome] = {}
    for item in outcomes:
        if seen.setdefault(item.revision, item) != item:
            raise Rejection(Reason.CONFLICT)
        if item.visible(event, cutoff) is not None and (
            latest is None or item.revision > latest.revision
        ):
            latest = item
    return latest.fraud if latest else None
