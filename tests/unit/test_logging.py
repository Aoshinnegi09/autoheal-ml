import json
from datetime import datetime, timedelta
from io import StringIO

import pytest

from autoheal.core.logging import configure_logger


def test_bounded_metadata() -> None:
    stream = StringIO()
    nested: dict[str, object] = {"database_url": "hidden"}
    nested["context"] = nested
    configure_logger("depth", stream=stream).info(
        "postgres://user:hidden@host", extra={"metadata": nested}
    )
    assert "hidden" not in stream.getvalue()
    assert "[REDACTED]" in json.loads(stream.getvalue())["message"]


def test_event() -> None:
    output = StringIO()
    configure_logger("worker", stream=output)
    log = configure_logger("worker", stream=output)
    log.debug("hidden")
    log.warning(
        "checked",
        extra={
            "event": "guard",
            "correlation_id": "c-1",
            "metadata": {
                "count": 2,
                "details": {
                    "status": "ok",
                    "password": "secret",
                    "api_key": "secret",
                    "access_token": "secret",
                    "refresh_token": "secret",
                    "Authorization": "secret",
                    "body": "secret",
                    "items": [{"operation": "postgres://user:secret@host"}],
                },
            },
        },
    )
    raw = output.getvalue()
    assert "secret" not in raw
    data = json.loads(raw)
    assert data["component"] == "autoheal.worker" and data["severity"] == "WARNING"
    assert data["correlation_id"] == "c-1" and data["event"] == "guard"
    assert data["metadata"]["details"]["status"] == "ok"
    assert data["metadata"]["count"] == 2
    assert datetime.fromisoformat(data["timestamp"]).utcoffset() == timedelta(0)


@pytest.mark.parametrize("structured", [True, False])
def test_exception(structured: bool) -> None:
    out = StringIO()
    log = configure_logger("jobs", stream=out, structured=structured)
    try:
        raise ValueError("secret exception")
    except ValueError:
        log.exception("failure password=secret")
    assert "ValueError" in out.getvalue() and "secret" not in out.getvalue()
    with pytest.raises(ValueError):
        configure_logger("unsafe name")
