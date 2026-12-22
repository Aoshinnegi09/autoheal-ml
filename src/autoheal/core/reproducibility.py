"""Deterministic identities for public metadata and files."""

import hashlib
import json
import platform
import random
from pathlib import Path


def seed_metadata(seed: int) -> dict[str, int | str]:
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("Expected an unsigned 32-bit seed")
    return {"seed": seed, "python": platform.python_version(), "generator": "random.Random"}


def seeded_rng(seed: int) -> random.Random:
    """Return an independent generator."""
    seed_metadata(seed)
    return random.Random(seed)


def seed_python(seed: int) -> None:
    """Explicitly reset the process-wide Python generator."""
    seed_metadata(seed)
    random.seed(seed)


def _validate(value: object) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise TypeError("Metadata keys must be strings")
            _validate(item)
    elif isinstance(value, list):
        for item in value:
            _validate(item)
    elif value is not None and type(value) not in (str, int, float, bool):
        raise TypeError("Unsupported metadata type")


def canonical_json(value: object) -> str:
    """Encode public JSON data only. Call Settings.public_config for configuration."""
    _validate(value)
    return json.dumps(
        value, sort_keys=True, allow_nan=False, separators=(",", ":"), ensure_ascii=False
    )


def stable_id(value: object) -> str:
    """Use the full SHA-256 digest as the persistent metadata ID."""
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def file_checksum(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(65536):
            digest.update(chunk)
    return digest.hexdigest()
