import csv
import json
from collections import UserDict
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from random import Random
from statistics import stdev

import pytest

from autoheal.contracts import Outcome, Transaction
from autoheal.core.config import Settings
from autoheal.core.reproducibility import file_checksum
from autoheal.features import Config, Value, definitions, signature
from autoheal.features.analysis import profile
from autoheal.features.dataset import Plan, assemble
from autoheal.features.history import History, replay
from autoheal.features.quality import Evidence, Policy, assess
from autoheal.ingestion import Manifest, ingest

T = datetime(2024, 2, 29, 23, 55, tzinfo=UTC)


def at(m: int) -> datetime:
    return T + timedelta(minutes=m)


def tx(i: int, m: int, delay: int = 0, a: int = 1, b: int = 1, amount: int = 100) -> Transaction:
    return Transaction(
        event_id=str(i),
        account_id=f"a{a}",
        merchant_id=f"m{b}",
        category="food",
        channel="web",
        amount_minor=amount,
        event_at=at(m),
        arrival_at=at(m + delay),
    )


def label(i: int, m: int, y: bool, rev: int = 1) -> Outcome:
    return Outcome(event_id=str(i), fraud=y, revision=rev, observed_at=at(m), available_at=at(m))


B = tuple(at(i * 60) for i in range(7))
PLAN = Plan(boundaries=B, cutoffs=B[1:-1], maturity_s=120)
C = Config()


def test_boundaries_and_order() -> None:
    events = [tx(9, 0), tx(2, 0), tx(3, 5), tx(4, 6), tx(5, 1, 6), tx(6, 7)]
    first, tied, edge, expired, late, next_row = [v.values for v in replay(events)]
    assert first["account_new"] and first["merchant_new"] and first["pair_new"]
    assert first["account_5m_mean"] is first["account_activity_ratio"] is None
    assert tied["pair_count"] == 1 and tied["pair_previous_s"] == 0
    assert tied["account_5m_std"] is None
    assert edge["account_5m_count"] == 2 and edge["month"] == 3 and edge["hour"] == 0
    assert expired["account_5m_count"] == 1 and expired["account_deviation"] is None
    assert late["pair_count"] == 2 and late["arrival_delay_s"] == 360
    assert next_row["pair_count"] == 5 and next_row["account_5m_count"] == 2
    assert replay(events[:4]) == replay(events)[:4]


def test_integer_precision() -> None:
    big = 2**63 - 1
    v = replay([tx(i, i, amount=big - 3 + i) for i in range(4)])[-1].values
    assert v["account_5m_sum"] == 3 * big - 6
    assert v["merchant_5m_std"] == 1 and v["account_deviation"] == 2
    assert v["amount_minor"] == big


def test_oracle() -> None:
    rng = Random(42)
    events = [
        tx(
            i,
            rng.randrange(100),
            rng.randrange(30),
            rng.randrange(4),
            rng.randrange(3),
            rng.randrange(1, 10000),
        )
        for i in range(70)
    ]
    order = sorted(enumerate(events), key=lambda p: (p[1].arrival_at, p[0]))
    history = History()
    vectors = replay(events)
    assert vectors == tuple(history.push(t, i) for i, t in order)
    assert vectors == replay(iter(events[:30] + events[30:]))
    for j, (_, t) in enumerate(order):
        values = vectors[j].values
        for family in ("account", "merchant"):
            for w in C.windows:
                amounts = [
                    r.amount_minor
                    for _, r in order[:j]
                    if t.event_at - timedelta(minutes=w) <= r.event_at <= t.event_at
                    and getattr(t, family + "_id") == getattr(r, family + "_id")
                ]
                k = f"{family}_{w}m_"
                assert values[k + "count"] == len(amounts)
                assert values[k + "sum"] == sum(amounts)
                assert values[k + "std"] == (stdev(amounts) if len(amounts) > 1 else None) or (
                    len(amounts) > 1 and values[k + "std"] == pytest.approx(stdev(amounts))
                )


def test_feedback() -> None:
    c = Config(feedback=True, support=2)
    events = [tx(i, i) for i in range(5)]
    labels = {
        "0": [label(0, 1, False), label(0, 4, True, 2)],
        "1": [label(1, 3, True)],
        "3": [label(3, 3, True)],
    }
    v = replay(events, c, labels)
    assert len(v[0].values) == 205
    assert v[2].values["merchant_legitimate"] == 1 and v[2].values["account_rate"] is None
    assert v[3].values["account_rate"] == 0.5 and v[3].values["account_coverage"] == 2 / 3
    assert v[4].values["account_frauds"] == 3
    assert (
        replay(events[:4], c, {"0": labels["0"][:1], "1": labels["1"], "3": [label(3, 3, False)]})
        == v[:4]
    )
    assert replay(events, C, labels) == replay(events)


def test_contracts() -> None:
    assert len(definitions(C)) == 193 and signature(C) != signature(Config(night_end=7))
    h = History(Config(max_events=1))
    v = h.push(tx(1, 0), 1)
    for t, i in [(tx(1, 1), 2), (tx(2, 0), 1), (tx(2, 2), 2)]:
        with pytest.raises(ValueError):
            h.push(t, i)
    changes: list[dict[str, Value]] = [
        {"target": True},
        {"amount_minor": False},
        {"hour_sin": 1.1},
        {"log_amount": float("nan")},
        {"account_5m_count": -1},
        {"channel": "bad"},
        {"weekday_cos": float("inf")},
    ]
    for change in changes:
        with pytest.raises(ValueError):
            replace(v, values=dict(v.values) | change).validate(h.config)
    with pytest.raises(ValueError):
        replay([tx(1, 0), tx(2, 1)], h.config)
    with pytest.raises(ValueError):
        Config(windows=(10, 5))


def test_periods() -> None:
    class Guard(UserDict[str, list[Outcome]]):
        def __getitem__(self, key: str) -> list[Outcome]:
            assert key != "5"
            return super().__getitem__(key)

    events = [tx(i, 60 * i) for i in range(6)] + [tx(6, 59), tx(7, 30)]
    labels = Guard(
        {
            "0": [label(0, 10, True), label(0, 60, False, 2), label(0, 61, True, 3)],
            "6": [label(6, 59, True)],
        }
    )
    data = assemble(events, labels, PLAN)
    assert [r.stage for r in data.rows] == ["train"] * 3 + [
        "validation",
        "calibration",
        "threshold",
        "promotion",
    ]
    assert data.sealed_ids == ("5",)
    assert data.rows[0].target is False and data.rows[0].revision == 2
    assert [r.exclusion for r in data.training()] == [None, "pending", "immature"]
    assert data.fit_train(len) == 1
    assert data.manifest == assemble(events, labels, PLAN).manifest
    assert profile(data) == profile(assemble([events[0], *events[-2:]], labels, PLAN))
    assert profile(data)["revised"] == 1
    with pytest.raises(ValueError):
        assemble([tx(1, -1)], {}, PLAN)
    with pytest.raises(ValueError):
        Plan(boundaries=B, cutoffs=B[2:], maturity_s=0)
    with pytest.raises(ValueError):
        assemble(events, labels, PLAN, Config(max_outcomes=1))
    with pytest.raises(ValueError):
        assemble(events, {}, PLAN).fit_train(len)


def evidence(
    path: Path, events: list[Transaction], records: list[Transaction] | list[Outcome]
) -> Evidence:
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0].model_dump()))
        writer.writeheader()
        writer.writerows(r.model_dump(mode="json") for r in records)
    m = Manifest(
        kind="transactions" if isinstance(records[0], Transaction) else "outcomes",
        format="csv",
        checksum=file_checksum(path),
        rows=len(records),
        batch_size=10,
    )
    return ingest(path, m, Settings(), lambda _: None, events={t.event_id: t for t in events}), path


def test_quality(tmp_path: Path) -> None:
    events = [tx(i, i, amount=i + 1) for i in range(30)]
    labels = [label(i, i + 1, i % 3 == 0) for i in range(30)]
    data = assemble(events, {o.event_id: [o] for o in labels}, PLAN)
    a = evidence(tmp_path / "a.csv", events, events)
    b = evidence(tmp_path / "b.csv", events, labels)
    p = Policy(samples=10, duplicate_limit=0.1)
    assert assess(data, B[1], C, a, b, p)["status"] == "PASS"
    assert assess(data, B[1], C, a, b)["status"] == "INSUFFICIENT_DATA"
    assert assess(data, B[1], C)["status"] == "BLOCKED"
    assert assess(data, at(20000), C, a, b, p)["status"] == "BLOCKED"
    assert assess(data, T, C, a, b, p)["status"] == "BLOCKED"
    assert assess(data, B[1], Config(night_end=7), a, b, p)["status"] == "BLOCKED"
    d = evidence(tmp_path / "d.csv", events, [*events, events[0]])
    assert assess(data, B[1], C, d, b, p)["status"] == "WARNING"
    bad = evidence(tmp_path / "bad.csv", events, [*events, tx(0, 0)])
    assert assess(data, B[1], C, bad, b, p)["status"] == "BLOCKED"
    altered = replace(data, rows=(replace(data.rows[0], target=False), *data.rows[1:]))
    assert assess(altered, B[1], C, a, b, p)["status"] == "BLOCKED"
    a[1].write_text("tampered")
    assert assess(data, B[1], C, a, b, p)["status"] == "BLOCKED"
    report = profile(data)
    assert report["correlations"] and report["amount"]["median"] == 15.5
    json.dumps(report, allow_nan=False)


def test_invalid_timeline_and_batches() -> None:
    from autoheal.synthetic import Parameters, batches

    def run(size: int) -> str:
        events = [
            t
            for batch in batches(Parameters(count=25, batch=size, anchor=T, days=1))
            for t, _ in batch
        ]
        boundaries = tuple(T + timedelta(days=i) for i in range(7))
        plan = Plan(boundaries=boundaries, cutoffs=boundaries[1:-1], maturity_s=0)
        return str(assemble(events, {}, plan).manifest["digest"])

    assert run(3) == run(10)
    v = replay([tx(1, 1)])[0]
    with pytest.raises(ValueError):
        replace(v, decision_at=T).validate(C)
    with pytest.raises(ValueError):
        replace(v, values=dict(reversed(list(v.values.items())))).validate(C)
    with pytest.raises(ValueError):
        assemble([tx(1, 1)] * 2, {}, PLAN)
    with pytest.raises(ValueError):
        replay(
            [tx(1, 1), tx(2, 2)],
            Config(feedback=True, max_outcomes=1),
            {"1": [label(1, 1, False), label(1, 2, True, 2)]},
        )


def test_future_and_sparse() -> None:
    rows = [tx(1, 0), tx(2, 1), tx(3, 2, b=2)]
    labels = {"1": [label(1, 3, False)]}
    d = assemble(rows, labels, PLAN)
    assert d.rows[2].vector.values["merchant_new"]
    assert d.rows[2].vector.values["account_5m_counterparties"] == 1
    assert d.rows[2].vector.values["pair_new"]
    assert d.fit_train(tuple) == assemble(
        [*rows, tx(4, 60, amount=2**63 - 1)], labels, PLAN
    ).fit_train(tuple)
    assert profile(d)["neg_per_positive"] is None
    with pytest.raises(ValueError):
        profile(assemble([], {}, PLAN))
    with pytest.raises(ValueError):
        profile(d, 0)
    d.manifest["digest"] = "changed"
    reasons = assess(d, B[1], C)["reasons"]
    assert isinstance(reasons, list) and "manifest" in reasons


def test_association_support() -> None:
    from collections import Counter

    from autoheal.features.analysis import cramers_v

    groups = {"a": Counter(confirmed=10, fraud=10), "b": Counter(confirmed=10, fraud=0)}
    assert cramers_v(groups) == 1
    groups["b"]["confirmed"] = 9
    assert cramers_v(groups) is None
