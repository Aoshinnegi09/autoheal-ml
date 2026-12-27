"""Local SQL contract harness. SQLite cannot prove PostgreSQL locking or durability."""

import csv
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from io import StringIO
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from alembic import command
from alembic.config import Config as Alembic
from sqlalchemy import Connection, create_engine, event, func, select
from sqlalchemy.exc import OperationalError

from autoheal.contracts import Outcome, Transaction
from autoheal.core.config import Settings
from autoheal.core.reproducibility import file_checksum, stable_id
from autoheal.db import sessions
from autoheal.db.cli import inspect_state, main, verify_target
from autoheal.db.ingest import Job, Repository, outcome_at
from autoheal.db.ledger import Base, DatasetRow, Line, Receipt, Report, Run, SnapshotRow
from autoheal.db.models import OutcomeRow, TransactionRow
from autoheal.db.snapshots import materialize, read
from autoheal.features import Config
from autoheal.features.dataset import Plan
from autoheal.features.history import replay
from autoheal.ingestion import Manifest
from autoheal.ingestion.readers import SourceError
from autoheal.ml.lifecycle import Evidence, State, record, transition

T = datetime(2025, 1, 1, tzinfo=UTC)


def tx(i: int) -> Transaction:
    t = T + timedelta(minutes=i)
    return Transaction(
        event_id=str(i),
        account_id="a1",
        merchant_id="m1",
        amount_minor=2**63 - 1,
        event_at=t,
        arrival_at=t,
        channel="web",
        category="food",
    )


def lab(i: int, revision: int = 1) -> Outcome:
    return Outcome(
        event_id=str(i),
        revision=revision,
        fraud=revision > 1,
        observed_at=T + timedelta(hours=1),
        available_at=T + timedelta(hours=revision),
    )


def source(path: Path, *rows: Transaction | Outcome, size: int = 2) -> Job:
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].model_dump()))
        writer.writeheader()
        writer.writerows(r.model_dump(mode="json") for r in rows)
    return Job(
        manifest=Manifest(
            kind="transactions" if isinstance(rows[0], Transaction) else "outcomes",
            format="csv",
            rows=len(rows),
            checksum=file_checksum(path),
            batch_size=size,
        ),
        dataset=stable_id("fixture"),
    )


@pytest.fixture
def repo() -> Iterator[Repository]:
    engine = create_engine("sqlite+pysqlite:///:memory:")

    @event.listens_for(engine, "before_cursor_execute", retval=True)
    def adapt(
        conn: Connection,
        cursor: object,
        statement: str,
        params: object,
        context: object,
        many: bool,
    ) -> tuple[str, object]:
        return statement.replace(" ~ ", " REGEXP "), params

    with engine.begin() as c:
        c.exec_driver_sql("PRAGMA foreign_keys=ON")
        Base.metadata.create_all(c)
    yield Repository(sessions(engine), Settings(batch_size=2))
    engine.dispose()


def test_accounting(repo: Repository, tmp_path: Path) -> None:
    path = tmp_path / "items.csv"
    bad = tx(3).model_copy(update={"event_id": "secret\nraw"})
    job = source(
        path, tx(1), tx(1), tx(1), tx(1).model_copy(update={"amount_minor": 2}), bad, tx(2)
    )
    key = repo.process(job, path)
    assert repo.process(job, path) == key == repo.process(job, path, resume_id=key)
    with repo.factory.begin() as s:
        run = s.get_one(Run, key)
        assert (run.accepted, run.duplicates, run.rejected, run.conflicts, run.position) == (
            2,
            2,
            2,
            1,
            6,
        )
        assert s.get_one(TransactionRow, "1").amount_minor == 2**63 - 1
        assert inspect_state(s, "quality", key)["decision"] == "blocked"
        assert len(inspect_state(s, "batches", key)["batches"]) == 3
        quarantine = inspect_state(s, "quarantine", key)
        assert len(quarantine["entries"]) == 2 and "secret" not in str(quarantine)
        assert inspect_state(s, "status", key)["checkpoint"] == 6
        from autoheal.db.ingest import reconciled_counts

        assert reconciled_counts(s, key) == dict(
            ingestion_input=6,
            ingestion_accepted=2,
            ingestion_duplicates=2,
            ingestion_rejected=2,
            ingestion_quality="blocked",
        )
        report = s.get_one(Report, key)
        original = report.digest
        report.digest = "0" * 64
        with pytest.raises(ValueError, match="reconciliation"):
            reconciled_counts(s, key)
        report.digest = original
    attempt = job.model_copy(update={"attempt": 1})
    assert repo.process(attempt, path) != key
    with repo.factory.begin() as s:
        assert s.scalar(select(func.count()).select_from(TransactionRow)) == 2
        assert s.get_one(Run, attempt.key).accepted == 0


def test_delayed(repo: Repository, tmp_path: Path) -> None:
    p = tmp_path / "out.csv"
    job = source(p, lab(1, 2), lab(1), lab(1), lab(1).model_copy(update={"fraud": True}))
    repo.process(job, p)
    with repo.factory.begin() as s:
        assert s.get_one(Line, (job.key, 1)).retryable
    events = tmp_path / "tx.csv"
    repo.process(source(events, tx(1), tx(2)), events)
    retry = job.model_copy(update={"attempt": 1})
    repo.process(retry, p)
    with repo.factory.begin() as s:
        r = s.get_one(Run, retry.key)
        assert (r.accepted, r.duplicates, r.conflicts) == (2, 1, 1)
        assert s.scalar(select(func.count()).select_from(OutcomeRow)) == 2
        assert outcome_at(s, "1", T, mode="replay") is None
        assert outcome_at(s, "1", T + timedelta(hours=1), mode="replay") is False
        assert outcome_at(s, "1", T + timedelta(hours=2), mode="replay") is True
        assert outcome_at(s, "2", T + timedelta(days=1), mode="replay") is None
        assert outcome_at(s, "1", T + timedelta(days=1), mode="live") is None


def test_atomic(repo: Repository, tmp_path: Path) -> None:
    p = tmp_path / "source"
    job = source(p, tx(1), tx(2), tx(3))
    with patch(
        "autoheal.db.ingest.validate_batch",
        side_effect=OperationalError("statement", {}, Exception()),
    ):
        with pytest.raises(OperationalError):
            repo.process(job, p)
    with repo.factory.begin() as s:
        assert s.get_one(Run, job.key).status == "failed"
        for table in (TransactionRow, Receipt, Line, Report):
            assert not s.scalar(select(func.count()).select_from(table))
    with pytest.raises(ValueError):
        repo.process(job, p)
    assert repo.process(job, p, resume_id=job.key) == job.key


def test_lost_ack(repo: Repository, tmp_path: Path) -> None:
    p = tmp_path / "source"
    job = source(p, tx(1), tx(2), tx(3))
    commit = repo.commit_batch

    def lost(key: str, owner: str, seq: int, items: list[object], prefix: str) -> None:
        from autoheal.db.ingest import Item

        commit(key, owner, seq, [i for i in items if isinstance(i, Item)], prefix)
        raise ConnectionError

    with patch.object(repo, "commit_batch", side_effect=lost), pytest.raises(ConnectionError):
        repo.process(job, p)
    with repo.factory.begin() as s:
        assert s.get_one(Run, job.key).position == 2
    with pytest.raises(SourceError):
        repo.process(job, p, resume_id="wrong")
    original = p.read_bytes()
    p.write_bytes(original + b"X")
    with pytest.raises(SourceError):
        repo.process(job, p, resume_id=job.key)
    p.write_bytes(original)
    repo.process(job, p, resume_id=job.key)
    with repo.factory.begin() as s:
        r = s.get_one(Run, job.key)
        assert r.recoveries == 1 and r.accepted == 3
        s.get_one(Receipt, (job.key, 1)).digest = "f" * 64
    with pytest.raises(SourceError):
        repo.process(job, p)


def test_lease(repo: Repository, tmp_path: Path) -> None:
    p = tmp_path / "tx"
    job = source(p, tx(1))
    repo.claim(job, "first", False)
    with pytest.raises(ValueError):
        repo.claim(job, "second", True)
    with repo.factory.begin() as s:
        s.get_one(Run, job.key).expires = datetime.now(UTC) - timedelta(minutes=1)
    repo.claim(job, "second", True)
    with repo.factory.begin() as s, pytest.raises(RuntimeError):
        repo.locked(s, job.key, "first")


def test_snapshots(repo: Repository, tmp_path: Path) -> None:
    events = [tx(2), tx(1), tx(3)]
    p = tmp_path / "tx"
    key = repo.process(source(p, *events), p)
    b = tuple(T + timedelta(days=i) for i in range(7))
    plan = Plan(boundaries=b, cutoffs=b[1:-1], maturity_s=120)
    c = Config()
    dataset = materialize(repo.factory, key, c, plan, repo.settings)
    assert materialize(repo.factory, key, c, plan, repo.settings) == dataset
    with repo.factory.begin() as s:
        for v in replay(events):
            assert read(s, dataset, v.event_id, c) == v
        assert read(s, dataset, "3", c).values["account_5m_sum"] == 2 * (2**63 - 1)
        assert not inspect_state(s, "eligibility", dataset)["training_eligible"]
        assert s.get_one(DatasetRow, dataset).samples == 3
        with pytest.raises(ValueError):
            read(s, dataset, "1", Config(night_end=7))
        s.get_one(SnapshotRow, (dataset, "1")).digest = "a" * 64
        for state in (State.TRAINED, State.EVALUATED, State.REJECTED):
            model = record(s, dataset, "a" * 64, "b" * 64, state, Evidence())
        assert inspect_state(s, "model", model)["state"] == "REJECTED"
    with repo.factory.begin() as s, pytest.raises(ValueError):
        read(s, dataset, "1", c)
    with pytest.raises(ValueError):
        materialize(repo.factory, key, Config(feedback=True), plan, repo.settings)


def test_states() -> None:
    weak = Evidence(samples=766, positives=22, converged=True)
    assert "independent_evaluation" in weak.reasons()
    assert len(Evidence().reasons()) == 11
    for a, b in [
        (State.EVALUATED, State.CANDIDATE),
        (State.TRAINED, State.DEPLOYED),
        (State.CANDIDATE, State.APPROVED),
        (State.REJECTED, State.TRAINED),
    ]:
        with pytest.raises(ValueError):
            transition(a, b, weak)


def test_sql() -> None:
    buf = StringIO()
    cfg = Alembic("alembic.ini", output_buffer=buf)
    command.upgrade(cfg, "p2_initial:head", sql=True)
    sql = buf.getvalue()
    assert sql.count("CREATE TABLE") == 10 and "ALTER TABLE" not in sql and "CASCADE" not in sql
    assert "TIMESTAMP WITH TIME ZONE" in sql and "p4_lineage" in sql and "p4_supervision" in sql
    command.downgrade(cfg, "head:p2_initial", sql=True)
    assert buf.getvalue().count("DROP TABLE") == 10


def test_cli(tmp_path: Path, capfd: pytest.CaptureFixture[str]) -> None:
    p = tmp_path / "tx"
    job = source(p, tx(1))
    j = tmp_path / "job"
    j.write_text(job.model_dump_json())
    assert main(["validate", "--source", str(p), "--job", str(j), "--json"]) == 0
    assert job.key in capfd.readouterr().out
    assert main(["status", "--id", job.key]) == 3
    j.write_text("secret-invalid")
    assert main(["validate", "--job", str(j)]) == 1
    assert "secret" not in capfd.readouterr().err
    conn = MagicMock()
    conn.exec_driver_sql.return_value.one.return_value = ("wrong",)
    with pytest.raises(ValueError):
        verify_target(conn)


def test_live_receipt_and_earliest_revision(repo: Repository, tmp_path: Path) -> None:
    events = tmp_path / "events"
    repo.process(source(events, tx(1)), events)
    path = tmp_path / "labels"
    invalid = lab(1).model_copy(update={"observed_at": T})
    job = source(path, invalid, lab(1, 2)).model_copy(update={"mode": "live"})
    repo.process(job, path)
    with repo.factory.begin() as s:
        assert s.get_one(Run, job.key).rejected == 1
        assert outcome_at(s, "1", T + timedelta(hours=3), mode="live") is None
        assert outcome_at(s, "1", datetime.now(UTC) + timedelta(minutes=1), mode="live") is True
        assert outcome_at(s, "1", datetime.now(UTC), mode="replay") is None


def test_parquet_checkpoint(repo: Repository, tmp_path: Path) -> None:
    from importlib import import_module

    pa = import_module("pyarrow")
    pq = import_module("pyarrow.parquet")
    path = tmp_path / "events.parquet"
    pq.write_table(
        pa.Table.from_pylist([tx(i).model_dump() for i in range(5)]), path, row_group_size=3
    )
    job = Job(
        dataset=stable_id("pq"),
        manifest=Manifest(
            kind="transactions",
            format="parquet",
            checksum=file_checksum(path),
            rows=5,
            batch_size=2,
        ),
    )
    repo.process(job, path)
    repo.process(job, path, resume_id=job.key)
    with repo.factory.begin() as s:
        assert s.get_one(Receipt, (job.key, 2)).last == 4
        assert s.get_one(Run, job.key).accepted == 5
        s.get_one(Report, job.key).decision = "blocked"
    with pytest.raises(SourceError):
        repo.process(job, path)


def test_failure_after_lineage_insert(repo: Repository, tmp_path: Path) -> None:
    p = tmp_path / "tx"
    job = source(p, tx(4), tx(5))

    def fail(mapper: object, connection: object, target: object) -> None:
        raise RuntimeError("injected")

    event.listen(Line, "after_insert", fail)
    try:
        with pytest.raises(RuntimeError, match="injected"):
            repo.process(job, p)
    finally:
        event.remove(Line, "after_insert", fail)
    with repo.factory.begin() as s:
        assert s.get_one(Run, job.key).position == 0
        assert s.get(TransactionRow, "4") is None and s.get(Receipt, (job.key, 1)) is None
    repo.process(job, p, resume_id=job.key)


def test_untrusted_counts_and_settings(repo: Repository, tmp_path: Path) -> None:
    p = tmp_path / "a"
    job = source(p, tx(1), tx(2))
    with pytest.raises(SourceError):
        repo.process(
            job.model_copy(update={"manifest": job.manifest.model_copy(update={"rows": 1})}), p
        )
    with pytest.raises(SourceError):
        Repository(repo.factory, Settings(batch_size=1)).process(job, p)
    with repo.factory.begin() as s, pytest.raises(ValueError):
        inspect_state(s, "status", "wrong")
    with pytest.raises(ValueError):
        transition(State.APPROVED, State.DEPLOYED, Evidence(approval=True))


def test_interrupted_recovery(repo: Repository, tmp_path: Path) -> None:
    from autoheal.db.ingest import chunks

    p = tmp_path / "rows"
    job = source(p, tx(1), tx(2), tx(3))
    run = repo.claim(job, "interrupted", False)
    repo.commit_batch(job.key, "interrupted", 1, next(chunks(job, p, repo.settings)), run.prefix)
    with repo.factory.begin() as s:
        stored = s.get_one(Run, job.key)
        stored.expires = datetime.now(UTC) - timedelta(minutes=5)
        original = stored.prefix
        stored.prefix = "0" * 64
    with pytest.raises(SourceError):
        repo.process(job, p, resume_id=job.key)
    with repo.factory.begin() as s:
        assert s.get(TransactionRow, "3") is None
        s.get_one(Run, job.key).prefix = original
    repo.process(job, p, resume_id=job.key)
    with repo.factory.begin() as s:
        assert s.get_one(Run, job.key).accepted == 3


def test_excluded_members_and_integrity(repo: Repository, tmp_path: Path) -> None:
    p = tmp_path / "tx"
    # Promotion starts at day four. Neither protected slice can become a member.
    job = source(p, tx(1), tx(4 * 1440), tx(5 * 1440))
    repo.process(job, p)
    b = tuple(T + timedelta(days=i) for i in range(7))
    plan = Plan(boundaries=b, cutoffs=b[1:-1], maturity_s=0)
    key = materialize(repo.factory, job.key, Config(), plan, repo.settings)
    with repo.factory.begin() as s:
        assert s.get_one(DatasetRow, key).samples == 1
        row = s.get_one(SnapshotRow, (key, "1"))
        row.payload += b"trailing bytes"
    with repo.factory.begin() as s, pytest.raises(ValueError, match="framing"):
        read(s, key, "1", Config())
    with repo.factory.begin() as s:
        s.get_one(DatasetRow, key).source = "0" * 64
    with pytest.raises(ValueError):
        materialize(repo.factory, job.key, Config(), plan, repo.settings)


def test_dummy_private_input(
    repo: Repository, tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    import io
    import os
    from contextlib import nullcontext

    p = tmp_path / "tx"
    job = source(p, tx(1))
    repo.process(job, p)
    dummy = "private-fixture-value-123"
    reader, writer = os.pipe()
    with os.fdopen(writer, "wb") as stream:
        stream.write((dummy + "\n").encode())
    with (
        io.TextIOWrapper(os.fdopen(reader, "rb")) as pipe,
        patch("sys.stdin", pipe),
        patch.dict(os.environ, {}, clear=True),
        patch("autoheal.db.cli.database", return_value=nullcontext(MagicMock())) as db,
        patch("autoheal.db.cli.event.listen"),
        patch("autoheal.db.cli.sessions", return_value=repo.factory),
    ):
        assert main(["status", "--id", job.key, "--authorized", "--json"]) == 0
        assert db.call_args.args[0].db_password.get_secret_value() == dummy
    result = capfd.readouterr()
    assert dummy not in result.out + result.err and job.key in result.out


def test_rejected_and_unavailable(repo: Repository, tmp_path: Path) -> None:
    p = tmp_path / "tx"
    job = source(p, tx(1), tx(1))
    repo.process(job, p)
    b = tuple(T + timedelta(days=i) for i in range(7))
    with pytest.raises(ValueError):
        materialize(
            repo.factory,
            job.key,
            Config(),
            Plan(boundaries=b, cutoffs=b[1:-1], maturity_s=0),
            repo.settings,
        )
    with repo.factory.begin() as s:
        with pytest.raises(ValueError):
            record(s, "x", "bad", "bad", State.TRAINED, Evidence())
    for field, reason in [
        ("schema_compatible", "incompatible_schema"),
        ("converged", "nonconvergence"),
        ("checksum_valid", "invalid_checksum"),
        ("leakage_free", "leakage"),
        ("quality_passed", "quality"),
        ("independent_passed", "independent_evaluation"),
    ]:
        checks = {k: True for k in Evidence.model_fields if k not in ("samples", "positives")}
        checks[field] = False
        e = Evidence.model_validate(dict(samples=100, positives=10, **checks))
        assert e.reasons() == [reason]
        with pytest.raises(ValueError):
            transition(State.EVALUATED, State.CANDIDATE, e)


@pytest.mark.parametrize("count", [6, 110])
def test_training_evidence(repo: Repository, tmp_path: Path, count: int) -> None:
    from autoheal.db.ledger import SupervisionRow
    from autoheal.db.supervision import attest, verify

    store = Repository(repo.factory, Settings(batch_size=128))
    path = tmp_path / "tx"
    op = tmp_path / "labels"
    events = [tx(i) for i in range(count)] + [tx(1439), tx(1440), tx(6000)]
    job = source(path, *events, size=128)
    store.process(job, path)
    labels = [
        Outcome(
            event_id=str(i),
            observed_at=T + timedelta(hours=3),
            available_at=T + timedelta(hours=4),
            fraud=i % 10 == 0,
        )
        for i in range(count - 1)
    ]
    labels.append(
        labels[0].model_copy(
            update={"revision": 2, "fraud": False, "available_at": T + timedelta(days=2)}
        )
    )
    outcome = source(op, *labels, size=128)
    store.process(outcome, op)
    b = tuple(T + timedelta(days=i) for i in range(7))
    plan = Plan(boundaries=b, cutoffs=b[1:-1], maturity_s=120)
    dataset = materialize(store.factory, job.key, Config(), plan, store.settings)
    with repo.factory.begin() as s:
        key = attest(s, dataset, outcome.key, Config())
        assert attest(s, dataset, outcome.key, Config()) == key
        result = inspect_state(s, "eligibility", key)
        assert result["training_eligible"] == (count == 110)
        assert result["rows"] == count + 1 and result["immature"] == result["pending"] == 1
        assert result["positive"] == (11 if count == 110 else 1)
        assert s.scalar(select(func.count()).select_from(SupervisionRow)) == 1
        with pytest.raises(ValueError):
            verify(s, key, Config(night_end=8))
        s.get_one(Line, (outcome.key, 1)).digest = "b" * 64
    with repo.factory.begin() as s, pytest.raises(ValueError, match="batch evidence"):
        verify(s, key, Config())


def test_wrong_database_and_recovery(repo: Repository, tmp_path: Path) -> None:
    from autoheal.db.ingest import verified_run

    conn = MagicMock()
    for version in ("p2_initial", "p4_lineage"):
        conn.exec_driver_sql.return_value.one.return_value = (
            "autoheal",
            "autoheal",
            "7722070494469959718",
            170012,
            version,
        )
        with pytest.raises(ValueError):
            verify_target(conn)
    p = tmp_path / "rows"
    job = source(p, tx(1), tx(2))
    repo.process(job, p)
    with repo.factory.begin() as s:
        with pytest.raises(ValueError):
            verified_run(s, job.key, "outcomes")
        s.get_one(Run, job.key).prefix = "0" * 64
    with repo.factory.begin() as s, pytest.raises(ValueError, match="prefix"):
        verified_run(s, job.key, "transactions")

    boundaries = tuple(T + timedelta(days=i) for i in range(7))
    plan = Plan(boundaries=boundaries, cutoffs=boundaries[1:-1], maturity_s=0)
    with pytest.raises(ValueError, match="prefix"):
        materialize(repo.factory, job.key, Config(), plan, repo.settings)
