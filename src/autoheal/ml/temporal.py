"""Expanding development folds resolved from the original outcome ledger."""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from autoheal.features.dataset import Dataset, Example
from autoheal.features.history import Labels, eligible
from autoheal.features.quality import Policy
from autoheal.ingestion.records import as_of


@dataclass(frozen=True)
class Fold:
    start: datetime
    split: datetime
    end: datetime
    train: tuple[Example, ...]
    validation: tuple[Example, ...]
    excluded_train: int
    excluded_validation: int

    def support(self) -> dict[str, int]:
        return dict(
            train_pos=sum(r.target is True for r in self.train),
            train_neg=sum(r.target is False for r in self.train),
            validation_pos=sum(r.target is True for r in self.validation),
            validation_neg=sum(r.target is False for r in self.validation),
            excluded_train=self.excluded_train,
            excluded_validation=self.excluded_validation,
        )

    def ready(self) -> bool:
        if (
            not self.start < self.split < self.end
            or min(self.excluded_train, self.excluded_validation) < 0
        ):
            return False
        seen = set()
        for rows, stage, left, right in (
            (self.train, "train", self.start, self.split),
            (self.validation, "validation", self.split, self.end),
        ):
            for r in rows:
                if (
                    r.stage != stage
                    or r.exclusion
                    or r.target is None
                    or r.tx.event_id in seen
                    or r.tx.event_id != r.vector.event_id
                    or r.tx.arrival_at != r.vector.decision_at
                    or not left <= r.tx.arrival_at < right
                    or not r.available
                    or not r.tx.arrival_at <= r.available <= right
                ):
                    return False
                seen.add(r.tx.event_id)
        p = Policy()
        n = len(self.train)
        return (
            n >= p.samples
            and n / (n + self.excluded_train) >= p.coverage
            and min(
                sum(r.target is y for r in rows)
                for rows in (self.train, self.validation)
                for y in (True, False)
            )
            >= p.per_class
        )


def folds(data: Dataset, labels: Labels, edges: Sequence[datetime]) -> list[Fold]:
    b = data.plan.boundaries
    if (
        len(edges) < 2
        or edges[-1] > b[1]
        or edges[0] <= b[0]
        or any(x >= y for x, y in zip(edges, edges[1:], strict=False))
    ):
        raise ValueError("inner folds must stay inside training")
    result = []
    for split, end in zip(edges, edges[1:], strict=False):
        train: list[Example] = []
        validation: list[Example] = []
        excluded = [0, 0]
        for r in data.training():
            when = r.tx.arrival_at
            if when >= end:
                continue
            side = int(when >= split)
            cutoff = min((split, end)[side], data.plan.cutoffs[0])
            known = eligible(r.tx, labels, cutoff)
            target = as_of(r.tx, known, cutoff)
            if target is None or cutoff - when < timedelta(seconds=data.plan.maturity_s):
                excluded[side] += 1
                continue
            latest = max(known, key=lambda o: o.revision)
            (train, validation)[side].append(
                replace(
                    r,
                    target=target,
                    stage="validation" if side else "train",
                    revision=latest.revision,
                    available=latest.available_at,
                    exclusion=None,
                )
            )
        result.append(Fold(b[0], split, end, tuple(train), tuple(validation), *excluded))
    return result


def outer(data: Dataset) -> Fold:
    train = data.training()
    validation = [
        r for r in data.rows if r.stage == "validation" and data.plan.stage(r.tx.arrival_at) == 1
    ]
    a = tuple(r for r in train if r.target is not None)
    b = tuple(r for r in validation if r.target is not None)
    return Fold(
        data.plan.boundaries[0],
        data.plan.boundaries[1],
        data.plan.boundaries[2],
        a,
        b,
        len(train) - len(a),
        len(validation) - len(b),
    )
