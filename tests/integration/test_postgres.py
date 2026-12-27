"""Opt in with AUTOHEAL_MODE=test. Only a newly created database is migrated."""

import csv
import re
import subprocess
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path
from typing import NamedTuple
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from psycopg import Error as PgError
from sqlalchemy import Connection, Engine, insert, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import QueuePool

from autoheal.backend.store import PostgresDemo
from autoheal.core.config import Settings, load_settings
from autoheal.core.resources import evaluate
from autoheal.db import database, healthy, sessions
from autoheal.db.ledger import Base
from autoheal.db.models import OutcomeRow, TransactionRow
from autoheal.synthetic import Parameters, batches

CLUSTER = text("SELECT system_identifier FROM pg_control_system()")


class Identity(NamedTuple):
    oid: int
    owner: str
    owner_oid: int


def _inventory(conn: Connection) -> dict[str, Identity]:
    rows = conn.execute(
        text("SELECT datname, oid, pg_get_userbyid(datdba), datdba FROM pg_database")
    )
    return {name: Identity(oid, owner, role) for name, oid, owner, role in rows}


def _verify_target(conn: Connection, cluster: str, name: str) -> None:
    if (
        str(conn.scalar(CLUSTER)) != cluster
        or conn.scalar(text("SELECT current_database()")) != name
        or conn.scalar(text("SELECT current_user")) != "autoheal"
        or conn.scalar(text("SELECT session_user")) != "autoheal"
        or conn.scalar(text("SHOW timezone")) != "UTC"
        or conn.scalar(text("SHOW server_version_num")) != "170012"
        or (
            name == "autoheal"
            and (_inventory(conn)[name].oid != 16384 or _inventory(conn)[name].owner != "autoheal")
        )
    ):
        pytest.fail("Unexpected cluster, database or role")


@contextmanager
def _disposable(
    conn: Connection, settings: Settings, cluster: str
) -> Iterator[tuple[str, Identity]]:
    _verify_target(conn, cluster, settings.db_name)
    original = _inventory(conn)
    old_oids = {db.oid for db in original.values()}
    role = conn.scalar(text("SELECT oid FROM pg_roles WHERE rolname=:role"), {"role": "autoheal"})
    prefix = settings.db_test_name
    suffix = uuid4().hex[:16]
    name = f"{prefix}_{suffix}"

    def authorize_name() -> None:
        if (
            not re.fullmatch(r"autoheal_test[a-z0-9_]{0,20}_[0-9a-f]{16}", name)
            or name != f"{prefix}_{suffix}"
            or len(name) >= 64
            or name in original
            or name in {settings.db_name, "autoheal", "postgres", "template0", "template1"}
            or role is None
        ):
            pytest.fail("Unsafe disposable database identity")

    authorize_name()
    quoted = conn.dialect.identifier_preparer.quote_identifier(name)
    conn.exec_driver_sql(f"CREATE DATABASE {quoted}")
    created = _inventory(conn).get(name)
    if (
        created is None
        or created.oid in old_oids
        or created.owner != "autoheal"
        or created.owner_oid != role
    ):
        pytest.fail("Unverified creation identity. Database preserved")
    created_name = name
    print("Created", created_name, created)
    # Only a successful CREATE and verified fresh identity reach this cleanup scope.
    try:
        yield name, created
    finally:
        primary = sys.exception()
        try:
            _verify_target(conn, cluster, settings.db_name)
            authorize_name()
            current = _inventory(conn).get(name)
            if (
                name != created_name
                or current != created
                or created.oid in old_oids
                or created.owner != "autoheal"
                or created.owner_oid != role
            ):
                pytest.fail("Database identity changed. Cleanup refused")
            conn.exec_driver_sql(f"DROP DATABASE {quoted}")
            if _inventory(conn) != original:
                pytest.fail("Database inventory differs after cleanup")
            print("Verified cleanup", name, created.oid)
        except BaseException as cleanup:
            if primary is None:
                raise
            primary.add_note(f"Cleanup unconfirmed for {name}: {type(cleanup).__name__}")


def _migrations(isolated: Connection) -> None:
    cfg = Config("alembic.ini")
    cfg.attributes["connection"] = isolated
    revision = text("SELECT version_num FROM alembic_version")
    tables = set(Base.metadata.tables) | {"alembic_version"}
    if isolated.scalar(
        text("SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace")
    ):
        pytest.fail("Disposable database is not empty")
    isolated.commit()

    def upgrade() -> None:
        command.upgrade(cfg, "head")
        assert set(inspect(isolated).get_table_names(schema="public")) == tables
        assert isolated.scalars(revision).all() == ["p6_backend"]
        isolated.commit()
        command.check(cfg)
        _schema(isolated)
        isolated.commit()

    command.upgrade(cfg, "p2_initial")
    assert isolated.scalars(revision).all() == ["p2_initial"]
    assert set(inspect(isolated).get_table_names(schema="public")) == {
        "transactions",
        "outcomes",
        "alembic_version",
    }
    isolated.commit()
    upgrade()
    upgrade()
    command.downgrade(cfg, "base")
    assert inspect(isolated).get_table_names(schema="public") == ["alembic_version"]
    assert isolated.scalars(revision).all() == []
    isolated.commit()
    upgrade()


def _schema(engine: Connection) -> None:
    schema = inspect(engine)
    for table in Base.metadata.sorted_tables:
        assert schema.get_pk_constraint(table.name)["constrained_columns"] == list(
            table.primary_key.columns.keys()
        )
        for col in schema.get_columns(table.name):
            expected = table.c[col["name"]]
            assert col["nullable"] == expected.nullable
            assert col["type"].compile(engine.dialect) == expected.type.compile(engine.dialect)
        assert set(table.columns.keys()) == {c["name"] for c in schema.get_columns(table.name)}
        assert {idx["name"]: idx["column_names"] for idx in schema.get_indexes(table.name)} == {
            idx.name: list(idx.columns.keys()) for idx in table.indexes
        }
        assert {c.name for c in table.constraints if c.name} == {
            c["name"] for c in schema.get_check_constraints(table.name)
        }
    (fk,) = schema.get_foreign_keys("outcomes")
    assert fk["constrained_columns"] == fk["referred_columns"] == ["event_id"]
    assert fk["referred_table"] == "transactions"


def _records(engine: Engine, settings: Settings) -> None:
    tx, label = next(batches(Parameters(count=1, pending=0)))[0]
    assert label
    factory = sessions(engine)
    transaction = tx.model_dump()
    outcome = label.model_dump()
    with factory.begin() as session:
        session.add(TransactionRow(**transaction))
    # Pending means no label row. Point-in-time selection is a later application concern.
    with factory.begin() as session:
        assert session.get(TransactionRow, tx.event_id) is not None
        assert session.scalar(text("SELECT count(*) FROM outcomes")) == 0
        session.add(OutcomeRow(**outcome))
    with factory.begin() as session:
        first = session.get(OutcomeRow, (tx.event_id, 1))
        assert first and first.available_at == label.available_at > tx.event_at
        session.add(
            OutcomeRow(
                **(
                    outcome
                    | {
                        "revision": 2,
                        "fraud": not label.fraud,
                        "available_at": label.available_at + timedelta(days=1),
                    }
                )
            )
        )

    def reject(
        model: type[TransactionRow] | type[OutcomeRow],
        values: dict[str, object],
        state: str,
        expected: str,
    ) -> None:
        with pytest.raises(IntegrityError) as error, factory.begin() as session:
            session.add(TransactionRow(**(transaction | {"event_id": "rollback"})))
            session.flush()
            # Core INSERT preserves explicit NULL even for defaulted columns.
            session.execute(insert(Base.metadata.tables[model.__tablename__]).values(**values))
        cause = error.value.orig
        assert isinstance(cause, PgError) and cause.sqlstate == state, expected
        assert cause.diag.table_name == model.__tablename__
        actual = cause.diag.column_name if state == "23502" else cause.diag.constraint_name
        assert actual == expected, f"Expected {expected}, got {actual}"
        with factory.begin() as session:
            assert session.get(TransactionRow, "rollback") is None

    reject(TransactionRow, transaction, "23505", "transactions_pkey")
    fresh = transaction | {"event_id": "fresh"}
    tx_cases: list[tuple[str, object, str]] = [
        ("amount_minor", 0, "ck_amount"),
        ("amount_minor", -1, "ck_amount"),
        ("currency", "USD", "ck_currency"),
        ("channel", "atm", "ck_channel"),
        ("category", "other", "ck_category"),
        ("schema_version", 2, "ck_version"),
        ("event_id", "bad!", "ck_event"),
        ("account_id", "bad", "ck_account"),
        ("merchant_id", "bad", "ck_merchant"),
        ("arrival_at", tx.event_at - timedelta(seconds=1), "ck_arrival"),
    ]
    for field, value, constraint in tx_cases:
        reject(TransactionRow, fresh | {field: value}, "23514", constraint)
    reject(OutcomeRow, outcome, "23505", "outcomes_pkey")
    reject(OutcomeRow, outcome | {"event_id": "missing"}, "23503", "outcomes_event_id_fkey")
    next_label = outcome | {"revision": 3}
    label_cases: list[tuple[str, object, str]] = [
        ("revision", 0, "ck_revision"),
        ("revision", -1, "ck_revision"),
        ("source", "unknown", "ck_source"),
        ("available_at", label.observed_at - timedelta(seconds=1), "ck_availability"),
    ]
    for field, value, constraint in label_cases:
        reject(OutcomeRow, next_label | {field: value}, "23514", constraint)
    for column in TransactionRow.__table__.columns:
        reject(TransactionRow, fresh | {column.name: None}, "23502", column.name)
    for column in OutcomeRow.__table__.columns:
        reject(OutcomeRow, next_label | {column.name: None}, "23502", column.name)
    assert isinstance(engine.pool, QueuePool)
    assert engine.pool.size() == settings.db_pool_size and engine.pool.checkedout() == 0
    engine.dispose()
    with factory.begin() as session:
        assert session.get(TransactionRow, "rollback") is None
        row = session.get(TransactionRow, tx.event_id)
        assert row and row.event_at == tx.event_at
        original = session.get(OutcomeRow, (tx.event_id, 1))
        assert original and original.fraud == label.fraud
        corrected = session.get(OutcomeRow, (tx.event_id, 2))
        assert corrected and corrected.fraud != label.fraud


def _durable(engine: Engine, settings: Settings, tmp_path: Path) -> None:
    from autoheal.core.reproducibility import file_checksum, stable_id
    from autoheal.db.ingest import Job, Repository, outcome_at
    from autoheal.db.ledger import Run
    from autoheal.ingestion import Manifest

    factory = sessions(engine)
    repo = Repository(factory, settings)
    t, o = next(batches(Parameters(count=1, seed=370, pending=0)))[0]
    assert o
    for item in (t, o):
        path = tmp_path / ("transactions.csv" if item is t else "outcomes.csv")
        with path.open("x", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(item.model_dump()))
            writer.writeheader()
            writer.writerows([item.model_dump(mode="json")] * 2)
        job = Job(
            dataset=stable_id("disposable"),
            manifest=Manifest(
                kind="transactions" if item is t else "outcomes",
                format="csv",
                checksum=file_checksum(path),
                rows=2,
                batch_size=1,
            ),
        )
        key = repo.process(job, path)
        assert repo.process(job, path, resume_id=key) == key
        with factory.begin() as s:
            run = s.get_one(Run, key)
            assert (run.accepted, run.duplicates, run.position) == (1, 1, 2)
    # Two simultaneous connections in the verified disposable database only.
    if settings.db_pool_size >= 2:
        from sqlalchemy.exc import OperationalError

        with factory.begin() as first:
            first.get_one(Run, key, with_for_update=True)
            with pytest.raises(OperationalError) as busy, factory.begin() as second:
                second.get_one(Run, key, with_for_update={"nowait": True})
            assert getattr(busy.value.orig, "sqlstate", None) == "55P03"
        with factory.begin() as second:
            assert second.get_one(Run, key, with_for_update={"nowait": True}).status == "complete"
    with factory.begin() as s:
        assert outcome_at(s, t.event_id, o.available_at, mode="replay") == o.fraud


def test_postgres(tmp_path: Path) -> None:
    settings = load_settings()
    if not evaluate(settings, "dataset").permitted:
        pytest.skip("Resource guard blocked PostgreSQL")
    if settings.mode != "test" or settings.db_password is None:
        pytest.skip("Requires isolated local PostgreSQL and explicit test mode")
    if (settings.db_host, settings.db_port, settings.db_name, settings.db_user) != (
        "127.0.0.1",
        55432,
        "autoheal",
        "autoheal",
    ):
        pytest.fail("Refusing an unverified database endpoint")
    cluster = subprocess.check_output(
        [
            "docker",
            "compose",
            "exec",
            "-T",
            "postgres",
            "psql",
            "-XAt",
            "-U",
            "autoheal",
            "-d",
            "autoheal",
            "-c",
            str(CLUSTER),
        ],
        text=True,
        timeout=15,
    ).strip()
    if cluster != "7722070494469959718":
        pytest.fail("Could not verify Compose cluster")
    admin = settings.model_copy(update={"mode": "manual-approval"})
    with database(admin) as bootstrap, bootstrap.connect() as conn:
        conn.execution_options(isolation_level="AUTOCOMMIT")
        with _disposable(conn, settings, cluster) as (name, created):
            target = settings.model_copy(update={"db_test_name": name})
            with database(target, testing=True) as engine:
                assert healthy(engine)
                with engine.connect() as isolated:
                    _verify_target(isolated, cluster, name)
                    if _inventory(isolated).get(name) != created:
                        pytest.fail("Refusing to migrate an unexpected target")
                    _migrations(isolated)
                _records(engine, settings)
                _durable(engine, settings, tmp_path)
                _journal(engine, name, created.oid, settings.db_pool_size)


def _journal(
    engine: Engine,
    name: str,
    oid: int,
    pool: int,
    adapter: Callable[[], PostgresDemo] | None = None,
) -> None:
    """Use only the already-verified disposable database."""
    from concurrent.futures import ThreadPoolExecutor
    from datetime import UTC, datetime
    from threading import Barrier

    from autoheal.backend.demo import demo
    from autoheal.backend.durable import reopen
    from autoheal.backend.service import Fault, items
    from autoheal.backend.store import Decision, Feedback
    from autoheal.contracts import Outcome, Transaction

    def store() -> PostgresDemo:
        return adapter() if adapter else PostgresDemo(sessions(engine), name, oid)

    s, _ = reopen(store(), initialize=demo())
    t = datetime(2024, 1, 1, tzinfo=UTC)
    tx = Transaction(
        event_id="db1",
        account_id="a1",
        merchant_id="m1",
        category="food",
        amount_minor=10000,
        channel="web",
        arrival_at=t,
        event_at=t,
    )
    if pool >= 2:
        barrier = Barrier(2, timeout=8)

        def submit(amount: int) -> str:
            worker, _ = reopen(store())
            barrier.wait()
            try:
                worker.predict(
                    [tx.model_copy(update={"amount_minor": amount})], "test", "concurrent"
                )
                return "accepted"
            except Fault as e:
                return e.code

        with ThreadPoolExecutor(max_workers=2) as workers:
            assert sorted(workers.map(submit, (10000, 10001))) == ["accepted", "event_conflict"]
    else:
        s.predict([tx], "test", "first")
    with s.store.transaction() as rows:
        decisions = items(rows, Decision)
        assert len(decisions) == 1
        d = decisions[0]
    feedback = Feedback(
        prediction_id=d.result.prediction_id,
        outcome=Outcome(event_id=tx.event_id, observed_at=t, available_at=t, fraud=False),
    )
    s.feedback(feedback, "review", "first")
    if pool >= 2:
        barrier = Barrier(2, timeout=8)

        def correct(fraud: bool) -> str:
            worker, _ = reopen(store())
            barrier.wait()
            revision = feedback.model_copy(
                update={
                    "outcome": feedback.outcome.model_copy(update={"revision": 2, "fraud": fraud})
                }
            )
            try:
                worker.feedback(revision, "review", "correction")
                return "accepted"
            except Fault as exc:
                return exc.code

        with ThreadPoolExecutor(max_workers=2) as workers:
            assert sorted(workers.map(correct, (True, False))) == ["accepted", "revision_conflict"]
        barrier = Barrier(2, timeout=8)
        with ThreadPoolExecutor(max_workers=2) as workers:
            assert list(workers.map(submit, (d.tx.amount_minor, d.tx.amount_minor))) == [
                "accepted",
                "accepted",
            ]
    with pytest.raises(Fault, match="conflict"):
        s.predict(
            [tx.model_copy(update={"event_id": "db2"}), tx.model_copy(update={"amount_minor": 1})],
            "test",
            "atomic",
        )
    from autoheal.backend.durable import fingerprint

    expected = fingerprint(s)
    engine.dispose()
    restored, _ = reopen(store())
    assert restored.predict([d.tx], "test", "retry") == [d.result]
    assert restored.feedback(feedback, "review", "retry") == 1
    with restored.store.transaction() as rows:
        assert len(items(rows, Decision)) == 1
        assert len(items(rows, Feedback)) == (2 if pool >= 2 else 1)
    assert fingerprint(restored) == expected
