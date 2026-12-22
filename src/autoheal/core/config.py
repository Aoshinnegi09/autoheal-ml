"""Immutable settings. Nothing is loaded at import time."""

import os
from pathlib import Path, PureWindowsPath
from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from autoheal import __version__

ROOT = Path(__file__).resolve().parents[3]


class ConfigurationError(ValueError):
    """Unsafe configuration cannot be used."""


class Settings(BaseSettings):
    """Project-local settings with conservative Phase 1 limits."""

    model_config = SettingsConfigDict(
        env_prefix="AUTOHEAL_",
        frozen=True,
        extra="forbid",
        hide_input_in_errors=True,
        allow_inf_nan=False,
    )
    app_name: Literal["AutoHeal ML"] = "AutoHeal ML"
    app_version: str = Field(default=__version__, pattern=r"^\d+\.\d+\.\d+$")
    environment: Literal["local", "ci", "production"] = "local"
    debug: bool = False
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    mode: Literal["demo", "test", "manual-approval"] = "manual-approval"
    max_training_threads: int = Field(default=2, ge=1, le=2)
    max_concurrent_training_jobs: int = Field(default=1, ge=1, le=1)
    min_memory_mib: int = Field(default=1536, ge=512)
    min_disk_mib: int = Field(default=2048, ge=512)
    batch_size: int = Field(default=500, ge=1, le=1000)
    dataset_size: int = Field(default=10000, ge=1, le=10000)
    seed: int = Field(default=42, ge=0, lt=2**32)
    project_root: Path = ROOT
    data_dir: Path = Path("data")
    artifact_dir: Path = Path("artifacts")
    output_dir: Path = Path("outputs")
    log_dir: Path = Path("logs")
    temp_dir: Path = Path("tmp")
    db_host: Literal["127.0.0.1", "localhost"] = "127.0.0.1"
    db_port: int = Field(default=55432, ge=1024, le=65535)
    db_name: str = Field(default="autoheal", pattern=r"^[a-z][a-z0-9_]{0,39}$")
    db_test_name: str = Field(default="autoheal_test", pattern=r"^autoheal_test[a-z0-9_]{0,20}$")
    db_user: str = Field(default="autoheal", pattern=r"^[a-z][a-z0-9_]{0,39}$")
    db_password: SecretStr | None = Field(default=None, exclude=True, repr=False, min_length=16)
    db_timeout: int = Field(default=5, ge=2, le=30)
    db_pool_size: int = Field(default=2, ge=1, le=4)

    @model_validator(mode="after")
    def validate_policy(self) -> Self:
        if self.db_name == self.db_test_name or self.db_name in {
            "postgres",
            "template0",
            "template1",
        }:
            raise ConfigurationError("Use separate application and test databases")
        if self.db_password and len(self.db_password.get_secret_value().strip()) < 16:
            raise ConfigurationError("Invalid database secret")
        if self.environment == "production" and (self.debug or self.mode != "manual-approval"):
            raise ConfigurationError("Production requires manual approval and debug off")
        if self.batch_size > self.dataset_size:
            raise ConfigurationError("Batch exceeds dataset")
        if not self.project_root.is_absolute() or self.project_root.resolve() != ROOT:
            raise ConfigurationError("Root must match the source checkout")
        for path in (
            self.data_dir,
            self.artifact_dir,
            self.output_dir,
            self.log_dir,
            self.temp_dir,
        ):
            self.resolve_dir(path)
        return self

    def resolve_dir(self, path: Path) -> Path:
        """Resolve only relative output paths under designated writable trees."""
        if (
            path.anchor
            or PureWindowsPath(path).anchor
            or not path.parts
            or path.parts[0] not in {"data", "artifacts", "outputs", "logs", "tmp"}
            or any(
                part in (".", "..")
                or part.endswith((" ", "."))
                or not all(c.isalnum() or c in "_-." for c in part)
                or PureWindowsPath(part).is_reserved()
                for part in path.parts
            )
        ):
            raise ConfigurationError("Unsafe project path")
        target = ROOT / path
        if target.resolve() != target or (target.exists() and not target.is_dir()):
            raise ConfigurationError("Redirected path or existing file")
        return target

    def public_config(self) -> dict[str, object]:
        """Export public settings without the machine-dependent checkout path."""
        return self.model_dump(mode="json", exclude={"project_root"})


def load_settings() -> Settings:
    """Reject misspelled safety overrides before reading process settings."""
    for name in os.environ:
        key = name.lower()
        if key.startswith("autoheal_") and key[9:] not in Settings.model_fields:
            raise ConfigurationError("Unknown AUTOHEAL_ setting")
    return Settings()
