import hashlib
import random
from pathlib import Path
from unittest.mock import mock_open, patch

import pytest

from autoheal.core.reproducibility import (
    canonical_json,
    file_checksum,
    seed_metadata,
    seed_python,
    seeded_rng,
    stable_id,
)


def test_seeds() -> None:
    old = random.getstate()
    try:
        first, second = seeded_rng(12), seeded_rng(12)
        assert first is not second and first.random() == second.random()
        seed_python(12)
        sample = random.random()
        seed_python(12)
        assert random.random() == sample
        assert seed_metadata(12)["seed"] == 12
        with pytest.raises(ValueError):
            seeded_rng(-1)
    finally:
        random.setstate(old)


def test_canonical() -> None:
    value = {"b": [1, None], "a": True}
    assert canonical_json(value) == '{"a":true,"b":[1,null]}'
    assert stable_id(value) == stable_id({"a": True, "b": [1, None]})
    assert stable_id(value) != stable_id({"a": False, "b": [1, None]})
    for invalid in ({1: "text"}, float("nan"), object()):
        with pytest.raises((TypeError, ValueError)):
            canonical_json(invalid)


def test_files(tmp_path: Path) -> None:
    path = tmp_path / "sample"
    with pytest.raises(FileNotFoundError):
        file_checksum(path)
    binary = b"abcdef" * 30000
    path.write_bytes(binary)
    digest = file_checksum(path)
    assert digest == hashlib.sha256(binary).hexdigest()
    path.write_bytes(b"changed")
    assert digest != file_checksum(path)
    reader = mock_open(read_data=b"x" * 70000)
    with patch.object(Path, "open", reader):
        file_checksum(path)
    calls = reader.return_value.read.call_args_list
    assert len(calls) == 3 and all(call.args == (65536,) for call in calls)
