"""Exercise the ASGI application directly without a socket or external service."""

import asyncio
import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Any
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from starlette.types import Message

from autoheal.backend.demo import scenario
from autoheal.backend.http import Grant, create_app
from autoheal.backend.registry import Run, Version, load
from autoheal.backend.service import Fault, Service, items
from autoheal.backend.store import Change, Entry, Feedback, Memory, Postgres
from autoheal.contracts import Outcome, Transaction
from autoheal.features.history import History
from autoheal.ml.lifecycle import Evidence, State

T = datetime(2024, 1, 1, tzinfo=UTC)
API = "/api/v1/"
Fixture = tuple[Run, Version, bytes]


@pytest.fixture(scope="module")
def artifact() -> Fixture:
    return scenario()


@pytest.fixture
def service(artifact: Fixture) -> Service:
    s = Service(Memory(demo=True))
    s.register(*artifact)
    s.select_demo(artifact[1].model_id)
    return s


def tx(i: int) -> Transaction:
    t = T + timedelta(minutes=i)
    return Transaction(
        event_id=str(i),
        account_id="a1",
        merchant_id="m2",
        amount_minor=10000 + i,
        category="retail",
        channel="web",
        event_at=t,
        arrival_at=t,
    )


def test_registry(service: Service, artifact: Fixture) -> None:
    run, v, raw = artifact
    with pytest.raises(Fault, match="duplicate"):
        service.register(*artifact)
    with pytest.raises(ValueError):
        load(raw, v, run.model_copy(update={"features": "0" * 64}))
    with pytest.raises(ValueError):
        load(raw + b"x", v, run)
    bad = json.loads(raw)
    bad["scales"][0] = 0
    blob = json.dumps(bad).encode()
    digest = sha256(blob).hexdigest()
    other = run.model_copy(update={"artifact": digest})
    with pytest.raises(ValueError, match="dimensions"):
        load(blob, v.model_copy(update={"artifact": digest, "run_id": other.run_id}), other)
    service.artifacts[v.artifact] = b"changed"
    with pytest.raises(Fault, match="artifact"):
        service.predict([tx(1)], "a", "r")
    service.artifacts[v.artifact] = raw
    assert service.predict([tx(1)], "a", "r")[0].demo
    ev = Change(model_id=v.model_id, state=State.EVALUATED, evidence=Evidence())
    service.change(ev)
    with pytest.raises(ValueError):
        service.change(ev.model_copy(update={"state": State.CANDIDATE}))
    reject = ev.model_copy(update={"state": State.REJECTED})
    with pytest.raises(Fault):
        service.change(reject)
    service.change(reject.model_copy(update={"reason": "insufficient_support"}))
    with pytest.raises(Fault, match="inactive"):
        service.select_demo(v.model_id)
    with pytest.raises(Fault, match="no_champion"):
        service.predict([tx(2)], "a", "x")
    production = Service(Memory())
    with pytest.raises(Fault, match="demo_only"):
        production.select_demo(v.model_id)
    with pytest.raises(Fault, match="lineage"):
        production.register(*artifact)
    with production.store.transaction() as rows:
        assert not rows


def test_replay_parity(service: Service, artifact: Fixture) -> None:
    run, v, raw = artifact
    m = load(raw, v, run)
    h = History()
    batch = [tx(i) for i in range(3)]
    expected = m.score([h.push(t, i) for i, t in enumerate(batch)])
    predictions = service.predict(batch, "x", "r")
    assert [p.score for p in predictions] == pytest.approx(expected)
    assert predictions == service.predict(batch, "x", "retry")
    assert predictions[0].risk == ("flag" if expected[0] >= v.threshold else "allow")
    with pytest.raises(Fault, match="conflict"):
        service.predict(batch, "y", "r")
    with pytest.raises(Fault, match="arrival_order"):
        service.predict([tx(5), tx(4)], "x", "r")
    assert service.predict([tx(4)], "x", "r")
    with pytest.raises(Fault, match="batch_size"):
        service.predict(batch * 12, "x", "r")
    with service.store.transaction() as rows:
        assert all(Entry.model_validate_json(e.model_dump_json()) == e for e in rows)


def test_feedback_cutoffs(service: Service) -> None:
    service.clock = lambda: T
    pred = service.predict([tx(0)], "a", "r")[0]

    def summary() -> dict[str, Any]:
        with service.store.transaction() as rows:
            return service.summary(rows, service.clock())

    assert summary()["pending"] == 1 and summary()["metrics"] is None
    f = Feedback(
        prediction_id=pred.prediction_id,
        outcome=Outcome(event_id="0", fraud=False, observed_at=T, available_at=T),
    )
    assert service.feedback(f, "b", "r") == service.feedback(f, "b", "again") == 1
    assert summary()["immature"] == 1
    corrected = f.model_copy(update={"outcome": f.outcome.model_copy(update={"fraud": True})})
    with pytest.raises(Fault, match="conflict"):
        service.feedback(corrected, "b", "r")
    service.clock = lambda: T + timedelta(days=8)
    before = summary()
    assert before["mature"] == 1
    service.clock = lambda: T + timedelta(days=9)
    service.feedback(
        f.model_copy(update={"outcome": corrected.outcome.model_copy(update={"revision": 2})}),
        "b",
        "r",
    )
    assert before != summary()
    with service.store.transaction() as rows:
        assert service.summary(rows, T + timedelta(days=8)) == before
        assert len(items(rows, Feedback)) == 2


def call(
    app: FastAPI,
    path: str,
    body: Any = None,
    token: str = "unit",
    *,
    auth: list[bytes] | None = None,
    raw: bytes | None = None,
) -> tuple[int, Any]:
    async def send_request() -> tuple[int, Any]:
        url, _, query = path.partition("?")
        messages = []

        async def receive() -> Message:
            return dict(
                type="http.request",
                body=raw
                if raw is not None
                else json.dumps(body).encode()
                if body is not None
                else b"",
                more_body=False,
            )

        async def send(msg: Message) -> None:
            messages.append(msg)

        await app(
            dict(
                type="http",
                method="GET" if body is None else "POST",
                path=url,
                scheme="http",
                http_version="1.1",
                query_string=query.encode(),
                headers=[
                    *(
                        (b"authorization", value)
                        for value in (auth if auth is not None else [b"Bearer " + token.encode()])
                    ),
                    (b"content-type", b"application/json"),
                ],
            ),
            receive,
            send,
        )
        head, last = messages
        assert dict(head["headers"])[b"x-request-id"]
        headers = dict(head["headers"])
        assert headers[b"x-content-type-options"] == b"nosniff"
        if head["status"] == 429:
            assert 1 <= int(headers[b"retry-after"]) <= 60
        return head["status"], json.loads(last["body"])

    return asyncio.run(send_request())


def grants() -> dict[str, Grant]:
    return {
        sha256(b"unit").hexdigest(): Grant(
            subject="unit",
            expires=datetime.now(UTC) + timedelta(hours=1),
            scopes=frozenset(("read", "predict", "feedback")),
        )
    }


def test_routes(service: Service, artifact: Fixture) -> None:
    run, v, raw = artifact
    second = run.model_copy(update={"seed": 58})
    service.register(second)
    app = create_app(service, grants=grants(), origin="http://localhost:5173")
    assert API + "predictions/batch" in app.openapi()["paths"]
    code, session = call(app, API + "system/status")
    assert code == 200 and session["scopes"] == ["feedback", "predict", "read"]
    assert datetime.fromisoformat(session["expires"]) > datetime.now(UTC)
    for path in ("live", "ready"):
        assert call(app, "/health/" + path)[0] == 200
    assert call(app, API + "models/champion")[0] == 503
    for path in (
        "system/status",
        "models",
        "models/" + v.model_id,
        "experiments",
        "experiments/" + run.run_id,
        "audit-events",
        "data-quality",
        "metrics/summary",
    ):
        assert call(app, API + path)[0] == 200, path
    assert call(app, API + "experiments?limit=1")[1]["next_cursor"] == 1
    assert (
        call(app, API + f"experiments/compare?left={run.run_id}&right={second.run_id}")[1][
            "validation_delta"
        ]["brier"]
        == 0
    )
    t = tx(1)
    body = t.model_dump(mode="json")
    code, p = call(app, API + "predictions", body)
    assert code == 200 and p["demo"]
    assert call(app, API + "predictions/batch", {"transactions": [body]}) == (200, [p])
    assert call(app, API + "predictions/" + p["prediction_id"]) == (200, p)
    assert call(app, API + "predictions")[1]["records"] == [p]
    outcome = Outcome(
        event_id=t.event_id, fraud=True, observed_at=t.arrival_at, available_at=t.arrival_at
    )
    assert call(
        app,
        API + "feedback",
        dict(prediction_id=p["prediction_id"], outcome=outcome.model_dump(mode="json")),
    ) == (200, {"revision": 1})
    assert call(app, API + "metrics/summary")[1]["mature"] == 1
    assert call(app, API + "predictions", dict(body, amount_minor=13))[0] == 409


def test_access_and_failure() -> None:
    auth = grants()
    app = create_app(grants=auth)
    assert call(app, "/health/ready")[0] == 503
    assert call(app, API + "models", token="unknown")[0] == 401
    assert call(app, API + "predictions", tx(1).model_dump(mode="json"))[0] == 503
    assert call(app, API + "models?limit=101")[0] == 422
    assert call(app, API + "predictions/batch", dict(transactions=[{}] * 33))[0] == 422
    status, result = call(app, API + "predictions", dict(password="never-print"))
    assert status == 422 and "never-print" not in str(result)
    assert call(app, API + "predictions", "a" * 65537)[0] == 413
    key = next(iter(auth))
    auth[key] = auth[key].model_copy(update={"scopes": frozenset(["read"])})
    assert call(app, API + "feedback", {})[0] == 403
    auth[key] = auth[key].model_copy(update={"expires": datetime.now(UTC) - timedelta(seconds=1)})
    assert call(app, API + "system/status")[0] == 401
    auth.clear()
    assert call(app, API + "models")[0] == 401
    factory = MagicMock()
    factory.begin.side_effect = RuntimeError("sensitive connection")
    app = create_app(Service(Postgres(factory)), grants=grants())
    status, result = call(app, API + "system/status")
    assert status == 503 and "sensitive" not in str(result)
    assert call(app, "/health/live")[0] == 200
    with pytest.raises(ValueError):
        create_app(origin="*")


def test_recovery_and_comparison(service: Service, artifact: Fixture) -> None:
    run, v, _ = artifact
    restored = Service(service.store)
    restored.select_demo(v.model_id)
    assert restored.predict([tx(1)], "x", "a") == service.predict([tx(1)], "x", "retry")
    fail = run.model_copy(
        update={"failure": "fit", "artifact": None, "validation": {}, "training": {}}
    )
    service.register(fail)
    with service.store.transaction() as rows:
        with pytest.raises(Fault, match="incomparable"):
            service.compare(rows, run.run_id, fail.run_id)
        with pytest.raises(Fault, match="not_found"):
            service.compare(rows, "missing", fail.run_id)
        items(rows, Run)[0].validation.clear()
    with service.store.transaction() as rows:
        assert items(rows, Run)[0].run_id == run.run_id


def test_journal_integrity_and_identity(artifact: Fixture) -> None:
    from autoheal.core.reproducibility import stable_id

    factory = MagicMock()
    session = factory.begin.return_value.__enter__.return_value
    conn = session.connection.return_value
    check = conn.exec_driver_sql.return_value.one
    check.return_value = ("autoheal", "autoheal", "wrong", 170012, "p6_backend")
    repo = Postgres(factory)
    with pytest.raises(ValueError, match="target"), repo.transaction():
        pass
    check.return_value = ("autoheal", "autoheal", "7722070494469959718", 170012, "p6_backend")
    session.execute.return_value = []
    run = artifact[0]
    Service(repo).register(run)
    statement = session.execute.call_args.args[0]
    assert statement.is_insert
    params = session.execute.call_args.args[1][0]
    assert params["sequence"] == 1
    raw = params["entry"]
    assert params["digest"] == stable_id(["", 1, raw])
    session.execute.return_value = [(1, raw, params["digest"])]
    with repo.transaction() as rows:
        assert items(rows, Run) == [run]
    session.execute.return_value = [(1, raw + " ", params["digest"])]
    with pytest.raises(ValueError, match="integrity"), repo.transaction():
        pass


def test_cli_admission(monkeypatch: pytest.MonkeyPatch) -> None:
    import sys

    import uvicorn

    from autoheal.backend.__main__ import main

    run = MagicMock()
    monkeypatch.setattr(uvicorn.Server, "run", run)
    monkeypatch.setattr("socket.socket", MagicMock())
    config = MagicMock()
    monkeypatch.setattr(uvicorn, "Config", config)
    args = [
        "backend",
        "--demo",
        "--token-sha256",
        "a" * 64,
        "--windows-disk-mib",
        "2048",
        "--windows-ram-mib",
    ]
    monkeypatch.setattr(sys, "argv", [*args, "1535"])
    with pytest.raises(SystemExit):
        main()
    run.assert_not_called()
    monkeypatch.setattr(sys, "argv", [*args, "2048"])
    monkeypatch.setattr("psutil.virtual_memory", lambda: MagicMock(available=2048 * 2**20))
    monkeypatch.setattr("shutil.disk_usage", lambda path: MagicMock(free=4096 * 2**20))
    for key in (
        "OMP_NUM_THREADS",
        "MKL_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
    ):
        monkeypatch.setenv(key, "1")
    main()
    assert config.call_args.kwargs["host"] == "127.0.0.1"
    assert config.call_args.kwargs["workers"] == 1
    run.assert_called_once()
    copy = MagicMock()
    monkeypatch.setattr("subprocess.run", copy)
    monkeypatch.setattr(
        sys, "argv", [*args[:2], "--port", "18000", "--copy-new-token", *args[4:], "2048"]
    )
    main()
    copy.assert_called_once()
    assert config.call_args.kwargs["port"] == 18000
    assert len(copy.call_args.kwargs["input"]) == 43
    assert copy.call_args.args[0] == ["/mnt/c/Windows/System32/clip.exe"]
