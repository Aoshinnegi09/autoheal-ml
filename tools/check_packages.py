"""Check installed Linux environment against pins and package-local RECORD entries."""

import base64
import hashlib
import sys
from collections import Counter
from importlib.metadata import distribution, distributions
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

root = Path(sys.prefix).resolve()
assert root == Path(".venv").resolve()
site = root / "lib/python3.11/site-packages"
actual = Counter(canonicalize_name(dist.name) for dist in distributions(path=[str(site)]))
assert {d.version for d in distributions() if canonicalize_name(d.name) == "autoheal-ml"} == {
    "0.1.0"
}
assert max(actual.values()) == 1
expected = {"autoheal-ml", "pip", "setuptools"}
verified = 0
for lock in ("requirements.lock", "requirements-api.lock", "requirements-xgb.lock"):
    for line in Path(lock).read_text().splitlines():
        if not line or line.startswith("#"):
            continue
        req = Requirement(line.split(" --hash")[0])
        if req.marker and not req.marker.evaluate():
            continue
        key = canonicalize_name(req.name)
        assert key not in expected
        expected.add(key)
        dist = distribution(key)
        assert dist.version in req.specifier, key
        for entry in dist.files or []:
            if entry.hash is None:
                continue
            path = Path(entry.locate()).resolve()
            assert path.is_relative_to(root)
            with path.open("rb") as f:
                digest = hashlib.file_digest(f, entry.hash.mode)
            assert (
                base64.urlsafe_b64encode(digest.digest()).decode().rstrip("=") == entry.hash.value
            ), key
            verified += 1
assert expected == set(actual)
print("distributions", len(expected), "matched RECORD hashes", verified)
