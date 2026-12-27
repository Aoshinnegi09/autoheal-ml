"""No Docker, PostgreSQL or real credentials."""

import json
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from test_monitoring import host as host

from autoheal.core.reproducibility import file_checksum
from autoheal.db.operator import admit, inspect_target, main, settings
from autoheal.ml.serving_bundle import export, load, verify


def test_fresh_process_sqlite(tmp_path: Path, host: tuple[int, int]) -> None:
    path = tmp_path / "private.sqlite"

    def child(mode: str) -> dict[str, object]:
        out = subprocess.check_output(
            [sys.executable, str(Path(__file__).with_name("test_durable.py")), str(path), mode],
            timeout=45,
        )
        return dict(json.loads(out))

    first = child("create")
    assert first["predictions"] == 1 and first["revisions"] == [1, 2]
    assert first["selected"] in first["models"] if isinstance(first["models"], list) else False
    assert child("reopen") == first


def test_read_only_identity() -> None:
    c = MagicMock()
    query = c.exec_driver_sql.return_value
    identity = (
        "autoheal",
        "autoheal",
        "autoheal",
        16384,
        "autoheal",
        "7722070494469959718",
        "170012",
        "UTC",
        "on",
        "repeatable read",
        "2500ms",
        "1s",
    )
    query.one.side_effect = [identity, (0, 0)]
    query.scalar_one.side_effect = [1, "p2_initial"]
    query.scalars.return_value.all.return_value = ["alembic_version", "outcomes", "transactions"]
    assert inspect_target(c)["select_one"]
    assert "READ ONLY" in c.exec_driver_sql.call_args_list[0].args[0]
    query.one.side_effect = [identity[:3] + (999,) + identity[4:]]
    with pytest.raises(ValueError, match="identity"):
        inspect_target(c)
    query.one.side_effect = [identity]
    query.scalar_one.side_effect = [1, "p6_backend"]
    with pytest.raises(ValueError, match="inventory"):
        inspect_target(c)


def test_secret_rejection(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    dummy = "!$&'|<>:+=% example Ω"
    cfg = settings((dummy + "\n").encode())
    assert cfg.db_password and cfg.db_password.get_secret_value() == dummy
    assert dummy not in repr(cfg)
    for invalid in (b"x" * 512 + b"\n", b"missing terminator", b"first\nsecond\n", b"bad\0\n"):
        with pytest.raises(PermissionError):
            settings(invalid)
    monkeypatch.setenv("PGHOST", "invalid")
    monkeypatch.setattr(sys, "argv", ["operator", "check", "2048", "2048"])
    assert main() == 1
    assert capsys.readouterr().err == "Operator refused or unavailable. No automatic retry.\n"


@pytest.mark.skipif(find_spec("xgboost") is None, reason="optional CPU package")
def test_bundle(tmp_path: Path, host: tuple[int, int]) -> None:
    root = tmp_path / "bundle"
    pin = export(root)
    result = verify(root, pin)
    assert result["rows"] == 8 and max(result["errors"].values()) < 1e-6
    path = root / "manifest.json"
    original = path.read_bytes()
    path.write_bytes(original.replace(b"research-cpu-v1", b"research-cpu-v2"))
    with pytest.raises(ValueError):
        load(root, pin)
    with pytest.raises(ValueError):
        load(root, file_checksum(path))
    path.write_bytes(original)
    (root / "model.ubj").write_bytes(b"broken")
    with pytest.raises(ValueError, match="digest"):
        verify(root, pin)


def test_broker_boundary(monkeypatch: pytest.MonkeyPatch) -> None:
    from autoheal.db import broker

    assert broker.xml_path(r"C:\Project test\secrets\postgres.xml").endswith(b"postgres.xml\n")
    for path in (
        r"Z:\test.xml",
        r"C:\..\file.xml",
        "C:\\x.xml\ncommand",
        r"C:\x.xml:stream",
        r"C:\x.ps1",
    ):
        with pytest.raises(ValueError):
            broker.xml_path(path)
    monkeypatch.delenv("OPERATOR_AUTHORIZATION", raising=False)
    with pytest.raises(PermissionError):
        broker.transport("inspect", b"", 2048, 2048)
    for ram, disk in ((1535, 2048), (1536, 2047)):
        with pytest.raises(PermissionError):
            admit(ram, disk)


def test_operator_refuses_relocated_checkout(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from autoheal.db import operator

    monkeypatch.setattr(operator, "ROOT", tmp_path)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(PermissionError, match="operator context"):
        operator.preflight()
