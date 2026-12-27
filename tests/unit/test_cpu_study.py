"""Exercise optional native code only when the reviewed CPU extra is present."""

import json
from importlib import metadata, util
from pathlib import Path

import pytest
from test_monitoring import host as host

from autoheal.core.reproducibility import file_checksum
from autoheal.features.dataset import assemble
from autoheal.ml import cpu_study, xgb
from autoheal.ml.cards import cards
from autoheal.ml.cohort import PLAN, stream
from autoheal.ml.temporal import outer


def test_optional_backend(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(metadata, "version", lambda name: "3.2.0")
    with pytest.raises(RuntimeError):
        xgb.cpu()

    def absent(name: str) -> str:
        raise metadata.PackageNotFoundError(name)

    monkeypatch.setattr(metadata, "version", absent)
    with pytest.raises(metadata.PackageNotFoundError):
        xgb.cpu()


def test_frozen_records() -> None:
    base = Path("docs/cpu-v1")
    assert file_checksum(base / "protocol.md") == cpu_study.PLAN
    for line in (base / "SHA256SUMS").read_text().splitlines():
        digest, path = line.split()
        assert file_checksum(base / path) == digest
    for seed in (811, 812, 813):
        d = json.loads((base / f"{seed}.json").read_text())
        assert d["seed"] == seed and d["plan"] == cpu_study.PLAN and not d["eligible"]
        assert len(d["models"]) == 7
        assert cards(d).count("CPU booster") == 2
        for model in d["models"].values():
            assert model["fixed"]["n"] == d["n"]
            assert model["capacity"]["5"]["k"] == d["n"] * 5 // 100
            if model["choice"]["status"] == "OK":
                assert model["selected"]["threshold"] == model["choice"]["threshold"]
                assert model["choice"]["alerts"] <= 16
        for example in d["examples"]:
            assert example["threshold"] == 0.5 and len(example["variants"]) == 9


@pytest.mark.skipif(util.find_spec("xgboost") is None, reason="optional CPU wheel")
def test_artifact_and_chronology(host: tuple[int, int], tmp_path: Path) -> None:
    tx, labels = stream(1500, 810)
    fold = outer(assemble(tx, labels, PLAN))
    m = xgb.fit(fold, True, early=True)
    params = m.pipeline[-1].get_params()
    assert params["device"] == "cpu" and params["n_jobs"] == 1 and params["scale_pos_weight"] > 1
    path = tmp_path / "model.ubj"
    audit = xgb.audit(m, fold.validation, "unit", path)
    assert audit["max_error"] < 1e-5 and audit["restored"] == 8
    assert sum(audit["local"].values()) + audit["other"] + audit["bias"] == pytest.approx(
        audit["margin"], abs=1e-5
    )
    names = audit["columns"]
    blob = path.read_bytes()
    for content, meta, order in [
        (blob[:-1], audit, names),
        (blob, audit, names[::-1]),
        (blob, dict(audit, version="invalid"), names),
        (blob, dict(audit, id="wrong"), names),
        (blob, dict(audit, schema="wrong"), names),
    ]:
        with pytest.raises(ValueError):
            xgb.restore(content, meta, order)


@pytest.mark.skipif(util.find_spec("xgboost") is None, reason="optional CPU wheel")
def test_pilot(host: tuple[int, int], tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        cpu_study.run(707, tmp_path / "old")
    pilot = cpu_study.run(810, tmp_path / "pilot")
    assert pilot["paired"]["valid"] == 300
    assert pilot["models"]["weighted_xgb"]["artifact"]["size"] > 0
