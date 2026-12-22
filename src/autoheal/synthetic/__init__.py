"""Seeded engineering fixtures. Never use for real payment decisions."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from autoheal.contracts import Outcome, Transaction, utc
from autoheal.core.reproducibility import seeded_rng


class Parameters(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)
    count: int = Field(default=10000, ge=1, le=10000)
    batch: int = Field(default=500, ge=1, le=1000)
    seed: int = Field(default=42, ge=0, lt=2**32)
    accounts: int = Field(default=300, ge=1, le=10000)
    merchants: int = Field(default=100, ge=1, le=10000)
    anchor: datetime = datetime(2025, 1, 1, tzinfo=UTC)
    days: int = Field(default=30, ge=1, le=366)
    prevalence: float = Field(default=0.02, gt=0, lt=1)
    noise: float = Field(default=0.002, ge=0, le=0.1)
    pending: float = Field(default=0.05, ge=0, le=1)
    slow_fraction: float = Field(default=0.35, ge=0, le=1)
    delay_days: int = Field(default=7, ge=2, le=90)

    @model_validator(mode="after")
    def validate_anchor(self) -> Self:
        if (
            utc(self.anchor) != self.anchor
            or self.anchor.utcoffset() != timedelta(0)
            or self.anchor.year > 9997
        ):
            raise ValueError("Use a UTC anchor with room for delayed outcomes")
        return self


Pair = tuple[Transaction, Outcome | None]


def batches(p: Parameters) -> Iterator[list[Pair]]:
    """Simulate independent shopping sessions, with occasional rapid repeat purchases."""
    import numpy as np

    rng = seeded_rng(p.seed)
    labels = seeded_rng(p.seed + 1 if p.seed < 2**32 - 1 else 0)
    amounts = np.random.default_rng(p.seed)
    batch: list[Pair] = []
    account = 0
    when = p.anchor
    channels = ("mobile", "web", "pos")
    categories = ("food", "travel", "retail", "utilities")
    for i in range(p.count):
        burst = (
            i > 0
            and rng.random() < 0.12
            and when + timedelta(minutes=3) < p.anchor + timedelta(days=p.days)
        )
        if burst:
            when += timedelta(seconds=rng.randint(10, 150))
        else:
            account = int(rng.random() ** 1.6 * p.accounts)
            while True:
                when = p.anchor + timedelta(seconds=rng.randrange(p.days * 86400))
                if rng.random() < (0.25 if when.hour < 6 else 0.85 if when.weekday() < 5 else 1):
                    break
        changed = rng.random() < 0.25
        merchant = rng.randrange(p.merchants) if rng.random() < 0.35 else account % p.merchants
        channel = rng.choice(channels) if changed else channels[account % 3]
        multiplier = float(amounts.lognormal(0, 1.15)) * (6 if rng.random() < 0.02 else 1)
        amount = max(1, round((500 + (account * 7919) % 60000) * multiplier))
        event = Transaction.model_validate(
            dict(
                event_id=f"s{p.seed}-{i}",
                account_id=f"a{account}",
                merchant_id=f"m{merchant}",
                category=categories[merchant % 4],
                channel=channel,
                amount_minor=amount,
                event_at=when,
                arrival_at=when + timedelta(seconds=rng.randrange(90)),
            )
        )
        # Engineering hypothesis only. No forced class counts.
        risk = p.prevalence * (
            0.40
            + burst * 0.85
            + (when.hour < 6) * 1.1
            + (merchant != account % p.merchants) * 0.45
            + (multiplier > 3) * 1.5
            + (channel != channels[account % 3]) * 0.5
        )
        fraud = (labels.random() < min(0.95, risk)) != (labels.random() < p.noise)
        slow = labels.random() < p.slow_fraction
        minutes = labels.randint(2880, p.delay_days * 1440) if slow else labels.randint(1, 720)
        observed = event.arrival_at + timedelta(minutes=minutes)
        available = observed + timedelta(minutes=labels.randrange(60))
        outcome = (
            None
            if labels.random() < p.pending
            else Outcome(
                event_id=event.event_id, fraud=fraud, observed_at=observed, available_at=available
            )
        )
        batch.append((event, outcome))
        if len(batch) == p.batch:
            yield batch
            batch = []
    if batch:
        yield batch
