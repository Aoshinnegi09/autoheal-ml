"""Arrival-ordered replay with event-time indices."""

from bisect import bisect_left, bisect_right, insort_right
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from itertools import islice
from math import cos, log1p, sin, sqrt, tau
from operator import attrgetter
from types import MappingProxyType

from autoheal.contracts import Outcome, Transaction
from autoheal.ingestion.records import as_of

from . import DEFAULT, Config, Value, Vector, signature

Labels = Mapping[str, Sequence[Outcome]]
time_key = attrgetter("event_at")


def eligible(tx: Transaction, labels: Labels, cutoff: datetime) -> tuple[Outcome, ...]:
    return tuple(o for o in labels.get(tx.event_id, ()) if o.available_at <= cutoff)


def current(t: Transaction, c: Config) -> dict[str, Value]:
    h, d = t.event_at.hour, t.event_at.weekday()
    return dict(
        amount_minor=t.amount_minor,
        log_amount=log1p(t.amount_minor),
        hour=h,
        weekday=d,
        weekend=d >= 5,
        month=t.event_at.month,
        day=t.event_at.day,
        night=(h - c.night_start) % 24 < (c.night_end - c.night_start) % 24,
        hour_sin=sin(tau * h / 24),
        hour_cos=cos(tau * h / 24),
        weekday_sin=sin(tau * d / 7),
        weekday_cos=cos(tau * d / 7),
        category=t.category,
        channel=t.channel,
        currency=t.currency,
        arrival_delay_s=(t.arrival_at - t.event_at).total_seconds(),
    )


def feedback(
    rows: list[Transaction], t: Transaction, labels: Labels, config: Config
) -> dict[str, Value]:
    frauds = known = 0
    last = None
    remaining = config.max_outcomes
    for r in rows:
        remaining -= len(labels.get(r.event_id, ()))
        if remaining < 0:
            raise ValueError("feedback capacity")
        y = as_of(r, eligible(r, labels, t.arrival_at), t.arrival_at)
        if y is not None:
            known += 1
            if y:
                frauds += 1
                last = (t.event_at - r.event_at).total_seconds()
    return dict(
        frauds=frauds,
        legitimate=known - frauds,
        known=known,
        rate=frauds / known if known >= config.support else None,
        coverage=known / len(rows) if rows else None,
        last_fraud_s=last,
    )


def behavior(
    t: Transaction, history: list[Transaction], family: str, c: Config, labels: Labels
) -> dict[str, Value]:
    end = bisect_right(history, t.event_at, key=time_key)
    result: dict[str, Value] = {}
    recent = 0
    for w in c.windows:
        lower = t.event_at - min(
            timedelta(minutes=w), t.event_at - datetime.min.replace(tzinfo=UTC)
        )
        rows = history[bisect_left(history, lower, key=time_key) : end]
        n = len(rows)
        if w == c.windows[0]:
            recent = n
        amounts = [r.amount_minor for r in rows]
        total = sum(amounts)
        std = sqrt((n * sum(a * a for a in amounts) - total**2) / (n * (n - 1))) if n > 1 else None
        stats: dict[str, Value] = dict(
            count=n,
            sum=total,
            min=min(amounts, default=None),
            max=max(amounts, default=None),
            counterparties=len(
                {r.merchant_id if family == "account" else r.account_id for r in rows}
            ),
            categories=len({r.category for r in rows}),
            channels=len({r.channel for r in rows}),
            mean=total / n if n else None,
            std=std,
            velocity=n * 60 / w,
            spend_velocity=total * 60 / w,
        )
        result.update({f"{w}m_{k}": v for k, v in stats.items()})
    z = (t.amount_minor * n - total) / n / std if std and n >= c.support else None
    result.update(
        new=not end,
        previous_s=(t.event_at - history[end - 1].event_at).total_seconds() if end else None,
        history_s=(t.event_at - history[0].event_at).total_seconds() if end else None,
        mean_ratio=t.amount_minor * n / total if n else None,
        max_ratio=t.amount_minor / max(amounts) if n else None,
        deviation=z,
        unusual=abs(z) > c.unusual_z if z is not None else None,
        activity_ratio=recent * w / (n * c.windows[0]) if n else None,
        burst=recent >= c.burst_count if n else None,
    )
    if c.feedback:
        result.update(feedback(rows, t, labels, c))
    return {family + "_" + k: v for k, v in result.items()}


class History:
    def __init__(self, config: Config = DEFAULT, labels: Labels | None = None):
        self.config = config
        self.labels: Labels = {} if labels is None else labels
        self.index: dict[tuple[str, ...], list[Transaction]] = defaultdict(list)
        self.ids: set[str] = set()
        self.last: tuple[datetime, int] | None = None

    def push(self, t: Transaction, sequence: int) -> Vector:
        order = (t.arrival_at, sequence)
        if (
            t.event_id in self.ids
            or (self.last and order <= self.last)
            or type(sequence) is not int
            or sequence < 0
        ):
            raise ValueError("duplicate or ambiguous delivery")
        if len(self.ids) >= self.config.max_events:
            raise ValueError("state capacity")
        a, m = t.account_id, t.merchant_id
        keys = [
            ("account", a),
            ("merchant", m),
            ("pair", a, m),
            ("category", a, t.category),
            ("channel", a, t.channel),
        ]
        data = current(t, self.config)
        for key in keys[:2]:
            data.update(behavior(t, self.index.get(key, []), key[0], self.config, self.labels))
        pair = self.index.get(keys[2], [])
        n = bisect_right(pair, t.event_at, key=time_key)
        data.update(
            pair_count=n,
            pair_previous_s=(t.event_at - pair[n - 1].event_at).total_seconds() if n else None,
            pair_new=not n,
        )
        for key in keys[3:]:
            data[key[0] + "_seen"] = bool(
                bisect_right(self.index.get(key, []), t.event_at, key=time_key)
            )
        vector = Vector(
            t.event_id,
            sequence,
            t.event_at,
            t.arrival_at,
            signature(self.config),
            MappingProxyType(data),
        )
        vector.validate(self.config)
        for key in keys:
            insort_right(self.index[key], t, key=time_key)
        self.ids.add(t.event_id)
        self.last = order
        return vector


def replay(
    events: Iterable[Transaction],
    config: Config = DEFAULT,
    labels: Labels | None = None,
    *,
    guard: Callable[[], None] | None = None,
) -> tuple[Vector, ...]:
    batch = list(enumerate(islice(events, config.max_events + 1)))
    if len(batch) > config.max_events:
        raise ValueError("replay capacity")
    history = History(config, labels)
    result: list[Vector] = []
    for i, t in sorted(batch, key=lambda p: (p[1].arrival_at, p[0], p[1].event_id)):
        if guard and len(result) % 500 == 0:
            guard()
        result.append(history.push(t, i))
    return tuple(result)
