from types import SimpleNamespace
from unittest.mock import patch

import pytest

from autoheal.core.config import Settings
from autoheal.core.resources import Snapshot, evaluate, inspect_resources, thread_environment


@pytest.mark.parametrize(
    ("ram", "disk", "allowed"),
    [
        (1536, 2048, True),
        (2000, 3000, True),
        (1535, 2048, False),
        (1536, 2047, False),
        (None, None, False),
    ],
)
def test_reserves(ram: int | None, disk: int | None, allowed: bool) -> None:
    state = Snapshot(
        8 * 1024**3,
        ram * 1024**2 if ram else None,
        50,
        disk * 1024**2 if disk else None,
        12,
        6,
        None,
    )
    decision = evaluate(Settings(min_memory_mib=1536, min_disk_mib=2048), "training", state)
    assert decision.permitted is allowed
    assert bool(decision.reasons) == bool(decision.actions) == (not allowed)
    if not allowed:
        assert "RAM" in decision.reasons[0] or "disk" in decision.reasons[0]


def test_monitor() -> None:
    cfg = Settings(max_training_threads=1)
    with (
        patch(
            "psutil.virtual_memory",
            return_value=SimpleNamespace(total=100, available=20, percent=80),
        ),
        patch("psutil.cpu_percent", return_value=25) as cpu,
        patch("psutil.cpu_count", side_effect=[12, 6, 12, 6]),
        patch("shutil.disk_usage", return_value=SimpleNamespace(free=333)),
    ):
        assert inspect_resources(cfg) == Snapshot(100, 20, 80, 333, 12, 6, None)
        cpu.assert_not_called()
        assert inspect_resources(cfg, measure_cpu=True).cpu_percent == 25
    assert set(thread_environment(cfg).values()) == {"1"}


def test_missing() -> None:
    with (
        patch("psutil.virtual_memory", side_effect=OSError),
        patch("shutil.disk_usage", side_effect=OSError),
        patch("psutil.cpu_count", side_effect=OSError),
    ):
        decision = evaluate(Settings(), "dataset")
        assert not decision.permitted and len(decision.reasons) == 2
        assert "unavailable" in decision.reasons[0]
