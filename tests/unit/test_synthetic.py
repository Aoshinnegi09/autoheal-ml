import csv
import json
from datetime import UTC, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from autoheal.contracts import Outcome, Transaction
from autoheal.core.config import Settings
from autoheal.core.reproducibility import file_checksum
from autoheal.synthetic import Parameters, batches
from autoheal.synthetic.cli import generate, main, verify


@pytest.mark.parametrize(
    "payload", ["[]", "{", '{"seed":"private-marker"}', '{"private-marker":1}']
)
def test_cli_rejects_bad_parameters(payload: str, capsys: pytest.CaptureFixture[str]) -> None:
    with (
        patch("sys.argv", ["generate", "--parameters", payload]),
        patch("autoheal.synthetic.cli.generate") as publish,
        pytest.raises(SystemExit) as failure,
    ):
        main()
    assert failure.value.code == 2
    publish.assert_not_called()
    error = capsys.readouterr().err
    assert "error:" in error and "private-marker" not in error and "Traceback" not in error


def test_revision_visibility() -> None:
    event, original = next(batches(Parameters(count=1, pending=0)))[0]
    assert original
    later = original.available_at + timedelta(days=1)
    corrected = Outcome.model_validate(
        original.model_dump() | {"revision": 2, "fraud": not original.fraud, "available_at": later}
    )
    assert original.revision == 1 and corrected.event_id == original.event_id
    assert corrected.visible(event, original.available_at) is None
    assert corrected.visible(event, later) != original.visible(event, later)
    for bad in [0, -1, True, 2**31]:
        with pytest.raises(ValidationError):
            Outcome.model_validate(original.model_dump() | {"revision": bad})


def test_interrupt_after_staging(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("autoheal.core.config.ROOT", tmp_path)
    settings = Settings(project_root=tmp_path)
    with (
        patch("autoheal.synthetic.cli.check", side_effect=[None, None, RuntimeError("low RAM")]),
        pytest.raises(RuntimeError, match="low RAM"),
    ):
        generate(settings, Parameters(count=2, batch=1))
    assert not list((tmp_path / "data/generated/synthetic").iterdir())


def test_behavior() -> None:
    p = Parameters(count=300, accounts=10, merchants=8, batch=17, prevalence=0.2)
    groups = list(batches(p))
    assert max(map(len, groups)) == 17
    pairs = [pair for group in groups for pair in group]
    assert len(pairs) == len({e.event_id for e, _ in pairs}) == 300
    assert 1 < len({e.account_id for e, _ in pairs}) <= 10
    assert len({e.merchant_id for e, _ in pairs}) > 1
    assert {o.fraud if o else None for _, o in pairs} == {True, False, None}
    for e, o in pairs:
        assert e.amount_minor > 0 and e.currency == "INR" and e.channel in {"mobile", "web", "pos"}
        assert e.event_at.tzinfo == UTC and e.arrival_at >= e.event_at
        assert not {"fraud", "risk", "available_at"} & e.model_dump().keys()
        if o:
            assert e.arrival_at <= o.observed_at <= o.available_at
            assert o.visible(e, o.available_at - timedelta(seconds=1)) is None
            assert o.visible(e, o.available_at) == o.fraud
    assert groups == list(batches(p))
    assert groups != list(batches(p.model_copy(update={"seed": 99})))
    assert next(batches(Parameters(count=1, pending=1)))[0][1] is None


def test_contracts() -> None:
    event, outcome = next(batches(Parameters(count=1, pending=0)))[0]
    assert outcome
    changes: list[dict[str, object]] = [
        {"amount_minor": 0},
        {"amount_minor": 2.1},
        {"currency": "bad"},
        {"channel": "none"},
        {"fraud": True},
        {"arrival_at": event.event_at - timedelta(days=1)},
        {"event_at": event.event_at.replace(tzinfo=None)},
    ]
    for change in changes:
        with pytest.raises(ValidationError):
            Transaction.model_validate(event.model_dump() | change)
    with pytest.raises(ValidationError):
        Outcome.model_validate(outcome.model_dump() | {"available_at": event.event_at})
    with pytest.raises(ValueError):
        outcome.visible(event.model_copy(update={"event_id": "other"}), event.event_at)
    for params in [{"count": 0}, {"batch": 0}, {"prevalence": 1}, {"anchor": "2025-01-01"}]:
        with pytest.raises(ValidationError):
            Parameters.model_validate(params)


def test_publish(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("autoheal.core.config.ROOT", tmp_path)
    settings = Settings(project_root=tmp_path, batch_size=10, dataset_size=30)
    p = Parameters(count=25, batch=10, accounts=4)
    with patch("autoheal.synthetic.cli.evaluate") as guard:
        guard.return_value.permitted = False
        guard.return_value.reasons = ("low RAM",)
        guard.return_value.actions = ("wait",)
        with pytest.raises(RuntimeError, match="low RAM"):
            generate(settings, p)
        guard.return_value.permitted = True
        with patch("autoheal.synthetic.cli.batches", side_effect=InterruptedError):
            with pytest.raises(InterruptedError):
                generate(settings, p)
        assert not list(tmp_path.rglob("manifest.json"))
        folder = generate(settings, p)
        with pytest.raises(FileExistsError):
            generate(settings, p)
        with pytest.raises(ValueError):
            generate(settings, Parameters(count=31, batch=2))
        other = generate(settings, p.model_copy(update={"seed": 1}))
        assert other != folder
    verify(folder)
    info = json.loads((folder / "manifest.json").read_text())
    assert info["transactions"] == info["pending"] + info["legitimate"] + info["fraud"] == 25
    assert info["dataset_version"] == folder.name
    for name, expected in info["checksums"].items():
        assert file_checksum(folder / name) == expected
    with (folder / "transactions.csv").open() as f:
        assert len(list(csv.DictReader(f))) == 25
    (folder / "transactions.csv").write_text("tamper")
    with pytest.raises(ValueError, match="CSV"):
        verify(folder)
    (folder / "manifest.json").write_text('{"dataset_version":"bad"}')
    with pytest.raises(ValueError, match="Manifest"):
        verify(folder)


def test_repeat_checksum_and_isolation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Small independent temporary publications must agree byte for byte."""
    params = Parameters(count=12, batch=4)
    versions = []
    for name in ("one", "two"):
        checkout = tmp_path / name
        checkout.mkdir()
        monkeypatch.setattr("autoheal.core.config.ROOT", checkout)
        settings = Settings(project_root=checkout)
        with patch("autoheal.synthetic.cli.evaluate") as guard:
            guard.return_value.permitted = True
            folder = generate(settings, params)
        assert folder.parent == checkout / "data/generated/synthetic"
        verify(folder)
        versions.append(
            (
                folder.name,
                file_checksum(folder / "transactions.csv"),
                file_checksum(folder / "outcomes.csv"),
            )
        )
    assert versions[0] == versions[1]
    with pytest.raises(ValidationError):
        Parameters.model_validate({"anchor": "2024-01-01T00:00:00+02:00"})
