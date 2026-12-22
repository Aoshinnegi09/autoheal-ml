import os
from pathlib import Path

import pytest
from pydantic import ValidationError

from autoheal.core.config import ConfigurationError, Settings, load_settings
from autoheal.core.reproducibility import canonical_json, stable_id


@pytest.fixture(autouse=True)
def clean(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in os.environ:
        if key.upper().startswith("AUTOHEAL_"):
            monkeypatch.delenv(key)


def test_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = load_settings()
    assert settings.mode == "manual-approval" and not settings.debug
    assert settings.max_training_threads == 2 and settings.max_concurrent_training_jobs == 1
    assert settings.resolve_dir(settings.temp_dir) == settings.project_root / "tmp"
    assert "project_root" not in settings.public_config()
    for line in (settings.project_root / ".env.example").read_text(encoding="utf-8").splitlines():
        if line.startswith("AUTOHEAL_"):
            key, value = line.split("=", 1)
            monkeypatch.setenv(key, value.strip('"'))
    assert load_settings() == settings


@pytest.mark.parametrize("mode", ["demo", "test", "manual-approval"])
def test_override(mode: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUTOHEAL_MODE", mode)
    monkeypatch.setenv("AUTOHEAL_SEED", "91")
    config = load_settings()
    assert config.mode == mode and config.seed == 91
    assert stable_id(config.public_config()) != stable_id(Settings(seed=92).public_config())


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("MODE", "automatic"),
        ("MAX_TRAINING_THREADS", "3"),
        ("MAX_TRAINING_THREADS", "0"),
        ("MIN_MEMORY_MIB", "-1"),
        ("MIN_DISK_MIB", "0"),
        ("MAX_CONCURRENT_TRAINING_JOBS", "2"),
        ("DATASET_SIZE", "0"),
        ("DATASET_SIZE", "10001"),
        ("DATASET_SIZE", "4"),
        ("BATCH_SIZE", "abc"),
        ("PROJECT_ROOT", ".."),
        ("OUTPUT_DIR", "../bad"),
        ("LOG_DIR", "logs/../src"),
        ("TEMP_DIR", "C:/temp"),
        ("DATA_DIR", "/tmp"),
        ("ARTIFACT_DIR", "artifacts/CON"),
        ("DATA_DIR", "data/../../bad"),
        ("LOG_DIR", "logs\\..\\secret"),
        ("OUTPUT_DIR", ".git"),
        ("TEMP_DIR", "tmp/test:stream"),
        ("SEED", "-2"),
    ],
)
def test_invalid(key: str, value: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUTOHEAL_" + key, value)
    with pytest.raises(ValidationError):
        load_settings()


def test_safety(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        Settings(environment="production", debug=True)
    monkeypatch.setenv("AUTOHEAL_PASWORD", "private-marker")
    with pytest.raises(ConfigurationError) as error:
        load_settings()
    assert "private-marker" not in str(error.value)
    assert "private-marker" not in canonical_json(Settings().public_config())
    monkeypatch.setattr("autoheal.core.config.ROOT", tmp_path)
    (tmp_path / "tmp").write_text("file")
    with pytest.raises(ValidationError):
        Settings(project_root=tmp_path)
    assert not (tmp_path / "logs").exists()
