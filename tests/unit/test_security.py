"""Security regression with synthetic credentials and a controlled rate clock."""

import logging
import os
from hashlib import sha256
from pathlib import Path

import pytest
from test_backend import API, call, grants, tx

from autoheal.backend.http import Grant, create_app
from autoheal.ml.serving_bundle import bounded


def test_failure_budget_and_redaction(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr("autoheal.backend.http.monotonic", lambda: 119)
    app = create_app(grants=grants())
    caplog.set_level(logging.INFO, "autoheal.api")
    url = API + "models"
    for headers in [
        [],
        [b"Bearer unit"] * 2,
        [b"Bearer  unit"],
        [b"Basic unit"],
        [b"Bearer " + b"a" * 257],
        [b"Bearer private-probe"],
    ] * 2:
        assert call(app, url, auth=headers)[0] == 401
    assert call(app, url, auth=[])[0] == 429
    assert call(app, url, auth=[b"bearer unit"])[0] == 200
    assert (
        "authentication_failed" in caplog.text
        and "private-probe" not in caplog.text
        and "unit" not in caplog.text
    )
    monkeypatch.setattr("autoheal.backend.http.monotonic", lambda: 120)
    assert call(app, url, auth=[])[0] == 401


def test_grant_limits_and_scope(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("autoheal.backend.http.monotonic", lambda: 1)
    auth = grants()
    key = next(iter(auth))
    with pytest.raises(ValueError):
        Grant.model_validate({**auth[key].model_dump(), "scopes": ["admin"]})
    auth[key] = auth[key].model_copy(update={"scopes": frozenset(["read"])})
    app = create_app(grants=auth)
    for route in ["predictions", "predictions/batch", "feedback"]:
        assert call(app, API + route, {})[0] == 403
    for _ in range(60):
        assert call(app, API + "models")[0] == 200
    assert call(app, API + "models")[0] == 429
    assert call(app, API + "experiments")[0] == 200
    monkeypatch.setattr("autoheal.backend.http.monotonic", lambda: 60)
    assert call(app, API + "models")[0] == 200


def test_ambiguous_json_and_types() -> None:
    app = create_app(grants=grants())
    path = API + "predictions"
    data = tx(1).model_dump(mode="json")
    for patch in (
        {"schema_version": True},
        {"event_at": 0},
        {"amount_minor": True},
        {"amount_minor": 2**63},
        {"role": "admin"},
    ):
        assert call(app, path, {**data, **patch})[0] == 422
    for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b"\xff"):
        status, error = call(app, path, {}, raw=raw)
        assert status == 422 and error["code"] == "invalid_input"


def test_bundle_parent(tmp_path: Path) -> None:
    f = tmp_path / "payload"
    f.write_bytes(b"data")
    digest = sha256(b"data").hexdigest()
    assert bounded(f, digest) == b"data"
    with pytest.raises(ValueError):
        bounded(tmp_path / "sub" / ".." / "payload", digest)
    if os.name == "posix":
        (tmp_path / "link").symlink_to(tmp_path, target_is_directory=True)
        with pytest.raises(ValueError):
            bounded(tmp_path / "link" / "payload", digest)
