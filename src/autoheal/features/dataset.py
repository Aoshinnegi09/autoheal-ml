"""Supervision is resolved independently of the feature engine."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Self, TypeVar

from pydantic import Field, model_validator

from autoheal.contracts import Transaction, utc
from autoheal.core.reproducibility import stable_id
from autoheal.ingestion import Contract
from autoheal.ingestion.records import as_of, fingerprint

from . import DEFAULT, SCHEMA, TRANSFORM, Config, Value, Vector, signature
from .history import Labels, eligible, replay

STAGES = ("train", "validation", "calibration", "threshold", "promotion", "sealed")
T = TypeVar("T")


class Plan(Contract):
    boundaries: tuple[datetime, ...]
    cutoffs: tuple[datetime, ...]
    maturity_s: int = Field(ge=0)

    @model_validator(mode="after")
    def valid(self) -> Self:
        b = self.boundaries
        if (
            len(b) != 7
            or len(self.cutoffs) != 5
            or any(utc(x).utcoffset() != x.utcoffset() for x in (*b, *self.cutoffs))
            or any(a >= z for a, z in zip(b, b[1:], strict=False))
            or any(not b[i] <= x <= b[i + 1] for i, x in enumerate(self.cutoffs))
        ):
            raise ValueError("invalid UTC split or cutoff")
        return self

    def stage(self, date: datetime) -> int:
        if not self.boundaries[0] <= date < self.boundaries[-1]:
            raise ValueError("outside plan")
        return sum(date >= b for b in self.boundaries[1:])


@dataclass(frozen=True)
class Example:
    tx: Transaction
    vector: Vector
    stage: str
    target: bool | None
    exclusion: str | None
    revision: int | None
    available: datetime | None


@dataclass(frozen=True)
class Dataset:
    plan: Plan
    config: Config
    rows: tuple[Example, ...]
    sealed_ids: tuple[str, ...]
    train_sources: tuple[str, str]
    manifest: dict[str, object]

    def training(self) -> tuple[Example, ...]:
        return tuple(
            r for r in self.rows if self.plan.stage(r.tx.arrival_at) == 0 and r.stage == "train"
        )

    def fit_train(self, fit: Callable[[tuple[Mapping[str, Value], ...]], T]) -> T:
        values = tuple(r.vector.values for r in self.training() if r.target is not None)
        if not values:
            raise ValueError("no supervised examples")
        return fit(values)


def audit(r: Example) -> list[object]:
    v = r.vector
    return [
        r.tx.event_id,
        r.stage,
        r.exclusion,
        r.revision,
        r.available.isoformat() if r.available else None,
        r.target,
        fingerprint(r.tx),
        v.sequence,
        v.version,
        stable_id(dict(v.values)),
    ]


def assemble(
    events: Sequence[Transaction],
    labels: Labels,
    plan: Plan,
    config: Config = DEFAULT,
    *,
    guard: Callable[[], None] | None = None,
    timings: dict[str, float] | None = None,
) -> Dataset:
    if len(events) > config.max_events or len({t.event_id for t in events}) != len(events):
        raise ValueError("capacity or duplicate")
    opened = [t for t in events if plan.stage(t.arrival_at) < 5]
    sealed = tuple(t.event_id for t in events if plan.stage(t.arrival_at) == 5)
    train = [t for t in opened if plan.stage(t.arrival_at) == 0]
    evidence: list[str] = []
    rows = []
    count = 0
    for t in opened:
        count += len(labels.get(t.event_id, ()))
        if count > config.max_outcomes:
            raise ValueError("label capacity")
    from time import perf_counter

    start = perf_counter()
    vectors = replay(opened, config, labels, guard=guard)
    if timings is not None:
        timings["feature_s"] = perf_counter() - start
    for v in vectors:
        tx = opened[v.sequence]
        i = plan.stage(v.decision_at)
        cutoff = plan.cutoffs[i]
        known = eligible(tx, labels, cutoff)
        if i == 0:
            evidence.extend(fingerprint(o) for o in known)
        y = as_of(tx, known, cutoff)
        latest = max(known, key=lambda o: o.revision, default=None)
        reason = (
            "immature"
            if (cutoff - v.decision_at).total_seconds() < plan.maturity_s
            else "pending"
            if y is None
            else None
        )
        rows.append(
            Example(
                tx,
                v,
                STAGES[i],
                None if reason else y,
                reason,
                latest.revision if latest else None,
                latest.available_at if latest else None,
            )
        )
    sources = (stable_id([fingerprint(t) for t in train]), stable_id(sorted(evidence)))
    manifest: dict[str, object] = dict(
        schema=SCHEMA,
        transform=TRANSFORM,
        version=signature(config),
        config=config.model_dump(mode="json"),
        plan=plan.model_dump(mode="json"),
        source=stable_id([fingerprint(t) for t in opened]),
        train_transactions=sources[0],
        train_outcomes=sources[1],
        sealed=list(sealed),
        rows=[audit(r) for r in rows],
        training_digest=stable_id([audit(r) for r in rows if r.stage == "train"]),
    )
    manifest["digest"] = stable_id(manifest)
    return Dataset(plan, config, tuple(rows), sealed, sources, manifest)
