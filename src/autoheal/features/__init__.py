"""Versioned feature definitions shared by replay and single-event decisions."""

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from functools import lru_cache
from math import isfinite
from typing import Literal, Self

from pydantic import Field, model_validator

from autoheal.core.reproducibility import stable_id
from autoheal.ingestion import Contract

Value = int | float | bool | str | None
SCHEMA = "inr-utc-v1"
TRANSFORM = "arrival-sequence-v1"


class Config(Contract):
    windows: tuple[int, ...] = (5, 15, 60, 360, 1440, 10080, 43200)
    night_start: int = Field(default=22, ge=0, le=23)
    night_end: int = Field(default=6, ge=0, le=23)
    feedback: bool = False
    support: int = Field(default=3, ge=2, le=10000)
    burst_count: int = Field(default=3, ge=2)
    unusual_z: float = Field(default=3, gt=0, allow_inf_nan=False)
    max_events: int = Field(default=10000, ge=1, le=10000)
    max_outcomes: int = Field(default=20000, ge=1, le=50000)

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if (
            not 2 <= len(self.windows) <= 12
            or tuple(sorted(set(self.windows))) != self.windows
            or not 1 <= self.windows[0] < self.windows[-1] <= 43200
            or self.night_start == self.night_end
        ):
            raise ValueError("Use increasing unique lookbacks in minutes and distinct night hours")
        return self


@dataclass(frozen=True)
class Definition:
    name: str
    family: str
    dtype: Literal["int", "float", "str", "bool"]
    description: str
    nullable: bool = False
    minimum: float | None = 0
    maximum: float | None = None
    minutes: int | None = None


@lru_cache(maxsize=16)
def definitions(config: Config) -> tuple[Definition, ...]:
    fields = [
        Definition("amount_minor", "current", "int", "INR paise", False, 1, 2**63 - 1),
        Definition("log_amount", "current", "float", "Natural log of one plus paise"),
        Definition("hour", "calendar", "int", "UTC hour", False, 0, 23),
        Definition("weekday", "calendar", "int", "Monday zero", False, 0, 6),
        Definition("weekend", "calendar", "bool", "Saturday or Sunday"),
        Definition("month", "calendar", "int", "UTC month", False, 1, 12),
        Definition("day", "calendar", "int", "UTC day of month", False, 1, 31),
        Definition("night", "calendar", "bool", "Configured UTC night interval"),
        *[
            Definition(f"{part}_{fn}", "calendar", "float", "Circular UTC encoding", False, -1, 1)
            for part in ("hour", "weekday")
            for fn in ("sin", "cos")
        ],
        *[
            Definition(k, "current", "str", "Validated transaction domain")
            for k in ("category", "channel", "currency")
        ],
        Definition("arrival_delay_s", "current", "float", "Arrival minus event, seconds"),
    ]
    for family in ("account", "merchant"):
        for w in config.windows:
            prefix = f"{family}_{w}m_"
            for key, desc in [
                ("count", "Events"),
                ("sum", "Exact paise"),
                ("min", "Smallest paise"),
                ("max", "Largest paise"),
                ("counterparties", "Distinct opposite entities"),
                ("categories", "Distinct categories"),
                ("channels", "Distinct channels"),
                ("mean", "Mean paise"),
                ("std", "Sample deviation in paise"),
                ("velocity", "Events per hour"),
                ("spend_velocity", "Paise per hour"),
            ]:
                fields.append(
                    Definition(
                        prefix + key,
                        family,
                        "float" if key in ("mean", "std", "velocity", "spend_velocity") else "int",
                        desc,
                        key in ("min", "max", "mean", "std"),
                        minutes=w,
                    )
                )
        for key, dtype, description, missing in [
            ("new", "bool", "No visible history", False),
            ("previous_s", "float", "Seconds since previous event", True),
            ("history_s", "float", "Seconds since earliest visible event", True),
            ("mean_ratio", "float", "Amount divided by longest window mean", True),
            ("max_ratio", "float", "Amount divided by longest window maximum", True),
            ("deviation", "float", "Signed sample z score", True),
            ("unusual", "bool", "Absolute z exceeds configured threshold", True),
            ("activity_ratio", "float", "Shortest versus longest hourly rate", True),
            ("burst", "bool", "Prior shortest-window count reaches threshold", True),
        ]:
            fields.append(
                Definition(
                    f"{family}_{key}",
                    family,
                    "float" if dtype == "float" else "bool",
                    description,
                    missing,
                    None if key == "deviation" else 0,
                )
            )
        if config.feedback:
            for key, desc in [
                ("frauds", "Confirmed frauds"),
                ("legitimate", "Confirmed negatives"),
                ("known", "Available outcomes"),
                ("rate", "Confirmed fraud fraction"),
                ("coverage", "Fraction labeled"),
                ("last_fraud_s", "Seconds since last confirmed fraudulent event"),
            ]:
                fields.append(
                    Definition(
                        f"{family}_{key}",
                        "feedback",
                        "int" if key in ("frauds", "known", "legitimate") else "float",
                        desc,
                        key in ("rate", "coverage", "last_fraud_s"),
                        0,
                        1 if key in ("rate", "coverage") else None,
                        config.windows[-1],
                    )
                )
    fields.extend(
        [
            Definition("pair_count", "pair", "int", "Earlier interactions"),
            Definition(
                "pair_previous_s", "pair", "float", "Seconds since previous interaction", True
            ),
            Definition("pair_new", "pair", "bool", "No earlier interaction"),
            Definition("category_seen", "account", "bool", "Previously observed category"),
            Definition("channel_seen", "account", "bool", "Previously observed channel"),
        ]
    )
    return tuple(fields)


@lru_cache(maxsize=16)
def signature(config: Config) -> str:
    return stable_id(
        dict(
            eligibility="arrival, source sequence strictly prior. event in [t-window,t]. feedback available by arrival",
            missing="null for undefined statistics, zero for empty counts and sums",
            schema=SCHEMA,
            transform=TRANSFORM,
            config=config.model_dump(mode="json"),
            fields=[asdict(x) for x in definitions(config)],
        )
    )


@dataclass(frozen=True)
class Vector:
    event_id: str
    sequence: int
    event_at: datetime
    decision_at: datetime
    version: str
    values: Mapping[str, Value]

    @property
    def arrival_at(self) -> datetime:
        return self.decision_at

    @property
    def observation_cutoff(self) -> datetime:
        return self.decision_at

    @property
    def outcome_cutoff(self) -> datetime:
        return self.decision_at

    def validate(self, config: Config) -> None:
        fields = definitions(config)
        if self.version != signature(config) or tuple(self.values) != tuple(f.name for f in fields):
            raise ValueError("feature_signature")
        if (
            self.decision_at.utcoffset() != timedelta(0)
            or self.event_at.utcoffset() != timedelta(0)
            or self.decision_at < self.event_at
            or type(self.sequence) is not int
            or self.sequence < 0
        ):
            raise ValueError("timeline")
        for f, x in zip(fields, self.values.values(), strict=True):
            if x is None and f.nullable:
                continue
            if type(x).__name__ != f.dtype:
                raise ValueError(f.name)
            if (
                isinstance(x, str)
                and x
                not in {
                    "category": {"food", "travel", "retail", "utilities"},
                    "channel": {"mobile", "web", "pos"},
                    "currency": {"INR"},
                }[f.name]
            ):
                raise ValueError(f.name)
            if isinstance(x, (float, int)) and (
                (isinstance(x, float) and not isfinite(x))
                or (f.minimum is not None and x < f.minimum)
                or (f.maximum is not None and x > f.maximum)
            ):
                raise ValueError(f.name)


DEFAULT = Config()
