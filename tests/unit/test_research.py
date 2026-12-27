"""Protected periods are never needed by this development experiment."""

import json
import sys
from dataclasses import replace
from datetime import timedelta
from importlib import import_module
from pathlib import Path

import pytest
from test_monitoring import host as host

from autoheal.core.reproducibility import file_checksum, stable_id
from autoheal.features.dataset import assemble
from autoheal.ml.cohort import PLAN, START, stream
from autoheal.ml.paysim import HEADER, read_sample
from autoheal.ml.research import GRID, boost, experiment, guard, metrics, scores, search, truth
from autoheal.ml.temporal import outer
from autoheal.monitoring.sequential import error_changes


def test_import_contract(tmp_path: Path) -> None:
    p = tmp_path / "sample.csv"
    header = ",".join(HEADER) + "\n"
    row = "2,TRANSFER,23.01,C1,40,17,C2,0,23,1,1\n"
    p.write_text(header + row)
    digest = file_checksum(p)
    sample = read_sample(p, digest)
    assert sample.features[0].hundredths == 2301 and sample.targets == (True,)
    p.write_text(header + row.replace("C1", "C9").replace(",40,", ",90,").replace(",1,1", ",0,0"))
    assert read_sample(p, file_checksum(p)).features == sample.features
    with pytest.raises(ValueError, match="digest"):
        read_sample(p, digest)
    for text in (header, row, header + row.replace("23.01", ""), header + row + "1" + row[1:]):
        p.write_text(text)
        with pytest.raises(ValueError):
            read_sample(p, file_checksum(p))


def test_development_and_detector(host: tuple[int, int]) -> None:
    events, labels = stream(800, 63)
    assert (events, labels) == stream(800, 63)
    with pytest.raises(ValueError):
        stream(4001, 63)
    assert all(PLAN.stage(t.arrival_at) < 4 for t in events)
    d = assemble(events, labels, PLAN)
    rows = outer(d).validation
    assert len(rows) > 100
    assert all(r.available and r.available <= PLAN.cutoffs[1] for r in rows)
    assert not {"fraud", "logit", "burst", "relative"} & set(rows[0].vector.values)
    for stage in ("promotion", "sealed"):
        with pytest.raises(ValueError):
            truth((replace(rows[0], stage=stage),))
    with pytest.raises(ValueError):
        truth((replace(rows[0], available=PLAN.cutoffs[1] + timedelta(seconds=1)),))
    y = truth(rows)

    def alarms(pred: list[bool]) -> list[int]:
        return error_changes(rows, pred, cutoff=PLAN.cutoffs[1], maturity=timedelta(hours=6))

    assert not alarms(y)
    assert alarms(y[:60] + [not t for t in y[60:]])
    with pytest.raises(ValueError):
        error_changes(rows, y, cutoff=START, maturity=timedelta(hours=6))
    with pytest.raises(ValueError):
        error_changes([rows[0]] * 2, y[:2], cutoff=PLAN.cutoffs[1], maturity=timedelta(hours=6))
    s = [(i % 9) / 10 for i in range(len(y))]
    result = metrics(rows, s, 0.5)
    sk = import_module("sklearn.metrics")
    assert result["average_precision"] == pytest.approx(sk.average_precision_score(y, s))
    assert result["roc_auc"] == pytest.approx(sk.roc_auc_score(y, s))
    assert result["confusion"] == sk.confusion_matrix(y, [v >= 0.5 for v in s]).tolist()
    assert result["cost_minor"] == 500 * result["fp"] + 50000 * result["fn"] + 200 * (
        result["tp"] + result["fp"]
    )
    assert metrics(rows, [0.0] * len(y), 0.5)["precision"] is None
    with pytest.raises(ValueError):
        search([])
    assert search([outer(d)] * 2)["winner"] is None


def test_research_pilot(host: tuple[int, int]) -> None:
    r = experiment(1500, 63)
    assert r["status"] == "complete" and not r["eligible"]
    assert r["periods"]["calibration"]["positive"] == 27
    assert len(r["search"]["trials"]) == 6
    models = r["models"]
    assert "brier" not in models["isolation"]["validation"]
    assert models["tuned"]["calibration"]["status"] == "sigmoid"
    assert models["forest"]["explain"]["impurity"]
    assert models["logistic"]["explain"]["local"]
    assert set(models["tuned"]["explain"]["permutation_ap_loss"]) == {
        "current",
        "calendar",
        "account",
        "merchant",
        "pair",
    }


def test_frozen_reproduction(host: tuple[int, int]) -> None:
    root = Path("docs/research-v1")
    for line in (root / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split()
        assert file_checksum(root / name) == digest
    record = json.loads((root / "research-63.json").read_text())
    events, labels = stream(4000, 63)
    d = assemble(events, labels, PLAN, guard=guard)
    if sys.platform == "win32":
        # Native libm differences affect exact floats; require Windows-local repeatability.
        repeated = assemble(events, labels, PLAN, guard=guard)
        assert d.manifest["digest"] == repeated.manifest["digest"]
    else:
        assert d.manifest["digest"] == record["dataset"]
    f = outer(d)
    m = boost(f, GRID[0])
    score_digest = stable_id(scores(m, f.validation))
    if sys.platform == "win32":
        assert score_digest == stable_id(scores(m, f.validation))
    else:
        assert score_digest == record["models"]["boost"]["score_digest"]


def test_gate_and_unsupported_paths(host: tuple[int, int], monkeypatch: pytest.MonkeyPatch) -> None:
    from autoheal.ml.research import calibration_line

    report = experiment(100, 63)
    assert report["status"] == "BLOCKED" and "models" not in report
    events, labels = stream(800, 63)
    fold = outer(assemble(events, labels, PLAN))
    assert (
        calibration_line(fold.validation, [0.1] * len(fold.validation))["status"]
        == "INSUFFICIENT_DATA"
    )
    with pytest.raises(ValueError):
        boost(fold, (512, 0.2, True))
    monkeypatch.setenv("OMP_NUM_THREADS", "3")
    with pytest.raises(RuntimeError, match="single thread"):
        guard()


def test_research_cannot_supply_release_approval() -> None:
    from pydantic import ValidationError

    from autoheal.ml.lifecycle import Evidence, State, transition

    record = json.loads(Path("docs/research-v1/research-63.json").read_text())
    assert not record["eligible"]
    with pytest.raises(ValidationError):
        Evidence.model_validate(record)
    with pytest.raises(ValueError):
        transition(State.CANDIDATE, State.APPROVED, Evidence())
