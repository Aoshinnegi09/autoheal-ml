"""Independent, synthetic development stream. Never reads historical outcome files."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from math import exp
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from typing import Literal

from autoheal.contracts import Outcome, Transaction
from autoheal.core.config import Settings
from autoheal.features.dataset import Dataset, Plan, assemble
from autoheal.features.quality import assess

from .pilot import extract

VERSION = "behavior-v1"
START = datetime(2025, 1, 1, tzinfo=UTC)
EDGES = tuple(START + timedelta(days=i) for i in (0, 25, 35, 42, 50, 55, 60))
PLAN = Plan(boundaries=EDGES, cutoffs=EDGES[1:-1], maturity_s=21600)


def stream(n: int, seed: int) -> tuple[list[Transaction], dict[str, list[Outcome]]]:
    if not 1 <= n <= 4000 or not 0 <= seed < 2**32:
        raise ValueError("bounded pilot")
    rng = Random(seed)
    labels = Random(seed + 100000)
    events = []
    outcomes = {}
    typical = [rng.lognormvariate(9, 0.8) for _ in range(100)]
    last = 0
    for i in range(n):
        t = START + timedelta(seconds=i * 4320000 // n)
        burst = i > 0 and rng.random() < 0.17
        a = last if burst else rng.randrange(100)
        last = a
        m = a % 30 if rng.random() < 0.58 else rng.randrange(30)
        relative = rng.lognormvariate(0, 0.85)
        channel: Literal["web", "mobile", "pos"] = rng.choice(("web", "mobile", "pos"))
        tx = Transaction(
            event_id=f"research_{seed}_{i}",
            account_id=f"a{a}",
            merchant_id=f"m{m}",
            event_at=t,
            arrival_at=t + timedelta(seconds=rng.randrange(45)),
            channel=channel,
            category=("travel", "retail", "food", "utilities")[m % 4],
            amount_minor=max(1, round(typical[a] * relative)),
        )
        events.append(tx)
        shift = i / n
        logit = (
            -4.6
            + 1.65 * burst
            + 1.2 * (t.hour < 6)
            + 1.0 * (m != a % 30)
            + 2.35 * (relative > 2.2)
            + 1.25 * (burst and channel == "web")
            + 0.8 * shift * (channel == "mobile")
            + 0.7 * (shift >= 0.7 and m < 6)
        )
        fraud = (labels.random() < 1 / (1 + exp(-logit))) != (labels.random() < 0.007)
        delay = labels.randint(1, 18)
        if labels.random() >= 0.03:
            seen = tx.arrival_at + timedelta(hours=delay)
            outcomes[tx.event_id] = [
                Outcome(
                    event_id=tx.event_id,
                    fraud=fraud,
                    observed_at=seen,
                    available_at=seen + timedelta(minutes=15),
                )
            ]
    return events, outcomes


def cohort(
    n: int, seed: int, guard: Callable[[], None]
) -> tuple[Dataset, dict[str, list[Outcome]], dict[str, object]]:
    guard()
    events, labels = stream(n, seed)
    if any(PLAN.stage(t.arrival_at) >= 4 for t in events):
        raise ValueError("development only")
    data = assemble(events, labels, PLAN, guard=guard)
    train = [r.tx for r in data.training()]
    known = [o for t in train for o in labels.get(t.event_id, []) if o.available_at <= EDGES[1]]
    index = {t.event_id: t for t in events}
    cfg = Settings(db_password=None)
    with TemporaryDirectory() as folder:
        a = extract(Path(folder) / "train.csv", train, index, cfg)
        b = extract(Path(folder) / "known.csv", known, index, cfg, labels=True)
        gate = assess(data, EDGES[1], data.config, a, b)
    return data, labels, gate
