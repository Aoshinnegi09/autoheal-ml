import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest
from test_monitoring import host as host

from autoheal.core.reproducibility import file_checksum
from autoheal.features import DEFAULT
from autoheal.features.dataset import assemble
from autoheal.ml.cards import cards
from autoheal.ml.cohort import PLAN, START, stream
from autoheal.ml.external import benchmark, stream_sample
from autoheal.ml.holdout import PLAN_HASH, capacity, domain, run, split
from autoheal.ml.paysim import HEADER
from autoheal.ml.policies import comparison


def test_cutoff_and_domain(host: tuple[int, int]) -> None:
    tx, labels = stream(2000, 706)
    rows = assemble(tx, labels, PLAN).rows
    a, b = split(rows)
    edge = START + timedelta(days=46)
    assert all(
        r.available and r.available <= edge and r.tx.arrival_at + timedelta(hours=6) <= edge
        for r in a
    )
    assert all(r.tx.arrival_at >= edge for r in b)
    assert split(tuple(replace(r, target=not r.target) if r in b else r for r in rows))[0] == a
    reference = tuple(r for r in rows if r.stage == "validation")
    original = domain(reference, b, 706)
    v = reference[0].vector
    with pytest.raises(ValueError, match="feature_signature"):
        replace(v, values=dict(reversed(list(v.values.items())))).validate(DEFAULT)
    stable = domain(reference, reference, 706)
    shifted = tuple(
        replace(r, tx=r.tx.model_copy(update={"amount_minor": r.tx.amount_minor * 100}))
        for r in reference
    )
    assert stable["auc"] == pytest.approx(0.5)
    assert domain(reference, shifted, 706)["auc"] > 0.9
    assert domain(reference, tuple(replace(r, target=None) for r in b), 706) == original
    with pytest.raises(ValueError):
        domain(a[:2], b, 706)
    with pytest.raises(ValueError):
        split(a)


def test_budget_ties() -> None:
    d = capacity([True] + [False] * 99, [0.2] * 100, 1)
    assert d["precision"] == 1 and d["cost_minor"] == 200
    with pytest.raises(ValueError):
        capacity([True], [0.1], 50)


def test_pilot_and_evidence(host: tuple[int, int]) -> None:
    with pytest.raises(ValueError):
        run(63)
    pilot = run(706)
    assert len(pilot["models"]) == 5
    for e in pilot["examples"]:
        assert len(e["variants"]) == 9 and not e["variants"][0]["delta"]
        assert any(v["changed"] and v["delta"] for v in e["variants"])
        assert e["original"]["amount_minor"] == e["variants"][0]["amount"]
    root = Path("docs/holdout-v1")
    assert file_checksum(root / "plan.md") == PLAN_HASH
    for seed in range(707, 710):
        record = json.loads((root / f"h64-{seed}.json").read_text())
        assert cards(record).count("Withheld") == 5
        with pytest.raises(ValueError):
            cards(dict(record, eligible=True))


def test_policy_fairness() -> None:
    a = comparison(707, "sustained")
    b = comparison(707, "delayed")
    assert a["static"]["errors"] == b["static"]["errors"]
    assert a["scheduled"]["attempts"] == [3, 6, 9, 12]
    assert b["adaptive"]["attempts"][0] == a["adaptive"]["attempts"][0] + 2
    assert len({m["errors"][0] for m in a.values()}) == 1
    assert all(
        y - x >= 2
        for x, y in zip(a["adaptive"]["attempts"], a["adaptive"]["attempts"][1:], strict=False)
    )
    with pytest.raises(ValueError):
        comparison(707, "unknown")


def test_external(tmp_path: Path) -> None:
    p = tmp_path / "sim.csv"
    header = ",".join(HEADER) + "\n"
    rows = [f"{i},TRANSFER,10.00,C{i},10,0,C4,0,10,{i % 2},0\n" for i in range(1, 101)]
    p.write_text(header + "".join(rows))
    sample = stream_sample(p, file_checksum(p), 1)
    assert benchmark(sample)["evaluation"] == 30
    with pytest.raises(ValueError):
        stream_sample(p, "0" * 64, 1)
    with pytest.raises(ValueError):
        benchmark(stream_sample(p, file_checksum(p)))
    for body in [
        rows[0] * 2,
        rows[1] + rows[0],
        rows[0].replace("C1", ""),
        rows[0].replace("10.00", "NaN"),
    ]:
        p.write_text(header + body)
        with pytest.raises(ValueError):
            stream_sample(p, file_checksum(p), 1)
