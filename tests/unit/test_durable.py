"""Offline SQL contract. SQLite supplies transactions, never PostgreSQL identity or locks."""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest
import sqlalchemy as sa
from sqlalchemy.pool import StaticPool
from test_backend import API, call, grants, tx
from test_monitoring import host as host

from autoheal.backend.demo import demo
from autoheal.backend.durable import checkpoint, postgres_demo, reopen, validate
from autoheal.backend.http import create_app
from autoheal.backend.service import Fault, Service
from autoheal.backend.store import Decision, Feedback, PostgresDemo
from autoheal.contracts import Outcome
from autoheal.core.config import Settings
from autoheal.db import sessions
from autoheal.db.ledger import journal


@pytest.fixture
def offline() -> Iterator[sa.Engine]:
    with harness("sqlite://", True) as engine:
        yield engine


@contextmanager
def harness(url: str, create: bool) -> Iterator[sa.Engine]:
    engine = sa.create_engine(url, poolclass=StaticPool, connect_args={"check_same_thread": False})

    @sa.event.listens_for(engine, "connect")
    def connect(c: Any, record: Any) -> None:
        c.create_function("octet_length", 1, lambda s: len(s.encode()))

    @sa.event.listens_for(engine, "before_cursor_execute", retval=True)
    def dialect(
        c: Any, cursor: Any, sql: str, params: Any, context: Any, many: bool
    ) -> tuple[str, Any]:
        if sql.startswith(("SET LOCAL ", "LOCK TABLE ")):
            return "SELECT 1", ()
        if sql.startswith("SELECT current_database()"):
            return (
                "SELECT 'autoheal','autoheal',16384,'autoheal','autoheal','UTC','read committed','7722070494469959718',170012,'p6_backend'",
                (),
            )
        return sql, params

    try:
        if create:
            journal.create(engine)
        yield engine
    finally:
        engine.dispose()


def adapter(engine: sa.Engine) -> PostgresDemo:
    return PostgresDemo(sessions(engine), "autoheal", 16384)


def test_reopen_transactions(offline: sa.Engine) -> None:
    with pytest.raises(ValueError, match="missing workspace"):
        reopen(adapter(offline))
    source = demo()
    service, header = reopen(adapter(offline), initialize=source)
    with pytest.raises(Fault, match="workspace_exists"):
        reopen(adapter(offline), initialize=source)
    p = service.predict([tx(1)], "user", "original")[0]
    f = Feedback(
        prediction_id=p.prediction_id,
        outcome=Outcome(
            event_id="1", observed_at=tx(1).arrival_at, available_at=tx(1).arrival_at, fraud=False
        ),
    )
    assert service.feedback(f, "reviewer", "first") == 1
    second, restored = reopen(adapter(offline))
    assert restored == header
    assert second.predict([tx(1)], "user", "retry") == [p]
    assert second.feedback(f, "reviewer", "retry") == 1
    with pytest.raises(Fault, match="conflict"):
        second.predict([tx(2), tx(1).model_copy(update={"amount_minor": 1})], "user", "conflict")
    with pytest.raises(Fault, match="conflict"):
        second.feedback(
            f.model_copy(update={"outcome": f.outcome.model_copy(update={"fraud": True})}),
            "reviewer",
            "retry",
        )
    second.feedback(
        f.model_copy(
            update={"outcome": f.outcome.model_copy(update={"fraud": True, "revision": 2})}
        ),
        "reviewer",
        "correct",
    )
    with pytest.raises(InterruptedError), second.store.transaction(True) as rows:
        rows.append(rows[-1])
        raise InterruptedError
    third, _ = reopen(adapter(offline))
    app = create_app(third, grants=grants())
    assert call(app, "/health/ready")[0] == 200
    status = call(app, API + "system/status")[1]
    assert status["storage"] == "PostgresDemo" and status["schema_revision"] == "p6_backend"
    assert len(call(app, API + "predictions")[1]["records"]) == 1
    assert [r["revision"] for r in call(app, API + "feedback")[1]["records"]] == [1, 2]
    events = call(app, API + "audit-events")[1]["records"]
    assert len({e["event_id"] for e in events}) == len(events) == 7
    assert call(app, API + "metrics/summary")[1]["mature"] == 1
    with offline.begin() as c:
        c.execute(journal.update().where(journal.c.sequence == 2).values(entry="damaged"))
    assert call(app, "/health/ready")[0] == 503
    assert call(app, API + "system/status")[0] == 503


def test_refuse_corruption_and_wrong_identity(offline: sa.Engine) -> None:
    with pytest.raises(ValueError, match="database"):
        PostgresDemo(sessions(offline), "autoheal", 16385)
    target = adapter(offline)
    conn = MagicMock()
    conn.exec_driver_sql.return_value.one.return_value = (
        "autoheal",
        "autoheal",
        16384,
        "autoheal",
        "autoheal",
        "UTC",
        "read committed",
        "7722070494469959718",
        170012,
        "p2_initial",
    )
    with pytest.raises(ValueError, match="target"):
        target.verify(conn)
    s = demo()
    s.predict([tx(1)], "user", "one")
    rows = checkpoint(s)
    decision = rows[-1].payload
    assert isinstance(decision, Decision)
    rows[-1] = rows[-1].model_copy(
        update={"payload": decision.model_copy(update={"fingerprint": "0" * 64})}
    )
    with pytest.raises(ValueError, match="decision"):
        validate(Service(target), rows)
    rows = checkpoint(s)
    rows[2] = rows[2].model_copy(update={"bundle_json": "{}"})
    with pytest.raises(ValueError, match="artifact"):
        validate(Service(target), rows)
    with pytest.raises(ValueError, match="capacity"), target.transaction(True) as view:
        view.extend([rows[0]] * 4097)
    with target.transaction() as empty:
        assert not empty


def test_operator_boundary(
    host: tuple[int, int], offline: sa.Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    from contextlib import nullcontext

    from autoheal.backend import durable

    monkeypatch.setattr(durable, "database", lambda settings: nullcontext(offline))
    # Isolate the offline fixture from runner PostgreSQL installation variables.
    for name in tuple(os.environ):
        if name.startswith("PG"):
            monkeypatch.delenv(name)
    cfg = Settings(db_password=None)
    args = dict(windows_ram_mib=host[0], windows_disk_mib=host[1])
    with monkeypatch.context() as overrides:
        overrides.setenv("PGHOST", "localhost")
        with (
            pytest.raises(PermissionError, match="unsafe target"),
            postgres_demo(cfg, grants(), windows_ram_mib=host[0], windows_disk_mib=host[1]),
        ):
            pass
    with (
        pytest.raises(PermissionError),
        postgres_demo(
            cfg.model_copy(update={"db_host": "localhost"}),
            grants(),
            windows_ram_mib=args["windows_ram_mib"],
            windows_disk_mib=args["windows_disk_mib"],
        ),
    ):
        pass
    with postgres_demo(
        cfg,
        grants(),
        initialize=demo(),
        windows_ram_mib=args["windows_ram_mib"],
        windows_disk_mib=args["windows_disk_mib"],
    ) as app:
        assert call(app, "/health/ready")[0] == 200
    with postgres_demo(
        cfg,
        grants(),
        windows_ram_mib=args["windows_ram_mib"],
        windows_disk_mib=args["windows_disk_mib"],
    ) as app:
        assert call(app, API + "models")[0] == 200


def test_interrupted_sql_chunks(offline: sa.Engine) -> None:
    source = demo()
    for start in (0, 32):
        source.predict([tx(i) for i in range(start, start + 32)], "user", "chunk")
    inserts = 0

    @sa.event.listens_for(offline, "before_cursor_execute")
    def interrupt(c: Any, cursor: Any, sql: str, params: Any, context: Any, many: bool) -> None:
        nonlocal inserts
        if sql.startswith("INSERT INTO backend_journal"):
            inserts += 1
            if inserts == 2:
                raise InterruptedError

    with pytest.raises(InterruptedError):
        reopen(adapter(offline), initialize=source)
    assert inserts == 2
    with offline.connect() as conn:
        assert conn.scalar(sa.select(sa.func.count()).select_from(journal)) == 0
    restored, _ = reopen(adapter(offline), initialize=source)
    with restored.store.transaction() as rows:
        assert len(rows) == 68


def offline_worker(path: Path, create: bool) -> dict[str, object]:
    from autoheal.backend.durable import fingerprint

    if create == path.exists():
        raise ValueError("unexpected workspace")
    with harness("sqlite:///" + str(path), create) as engine:
        service, _ = reopen(adapter(engine), initialize=demo() if create else None)
        app = create_app(service, grants=grants())
        assert call(app, "/health/ready")[0] == 200
        if create:
            prediction = service.predict([tx(1)], "operator", "first")[0]
            for i in (1, 2):
                f = Feedback(
                    prediction_id=prediction.prediction_id,
                    outcome=Outcome(
                        event_id="1",
                        observed_at=tx(1).arrival_at,
                        available_at=tx(1).arrival_at,
                        fraud=i == 2,
                        revision=i,
                    ),
                )
                service.feedback(f, "reviewer", "feedback")
        before = fingerprint(service)
        service.predict([tx(1)], "operator", "retry")
        assert fingerprint(service) == before
        return before


if __name__ == "__main__":
    import json
    import sys

    print(json.dumps(offline_worker(Path(sys.argv[1]), sys.argv[2] == "create")))
