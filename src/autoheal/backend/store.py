"""Small append-only journal with one serialized writer per environment."""

from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from threading import Lock
from typing import Any, Literal, Protocol

import sqlalchemy as sa
from pydantic import AwareDatetime, Field
from sqlalchemy.orm import Session, sessionmaker

from autoheal.contracts import Outcome, Transaction
from autoheal.core.reproducibility import stable_id
from autoheal.db.ledger import journal
from autoheal.ml.lifecycle import Evidence, State

from .registry import Digest, Name, Probability, Record, Run, Version


class Prediction(Record):
    prediction_id: Digest
    model_id: Digest
    version: int
    demo: bool
    score: Probability
    threshold: Probability
    risk: Literal["flag", "allow"]
    predicted_at: AwareDatetime
    latency_ms: float
    release_id: Digest | None = None
    routing_revision: int | None = None
    semantics: Literal["uncalibrated_score"] = "uncalibrated_score"


class Decision(Record):
    fingerprint: Digest | None = None
    tx: Transaction
    result: Prediction
    routing_ms: float = 0
    shadow_score: Probability | None = None
    shadow_ms: float | None = None
    challenger_error: bool = False


class Feedback(Record):
    prediction_id: Digest
    outcome: Outcome


class Change(Record):
    model_id: Digest
    state: State
    evidence: Evidence
    reason: Name | None = None


class Observation(Record):
    key: Digest
    kind: Literal[
        "reference",
        "evaluation",
        "transition",
        "candidate",
        "simulation",
        "quarantine",
        "release",
        "exposures",
        "strategy",
        "temporal",
    ]
    data: dict[str, Any]


class Workspace(Record):
    format: Literal["demo-v1"]
    selected: Digest | None
    scenario: str | None = Field(pattern="^[A-M]$")
    maturity_seconds: int = Field(ge=0, le=31536000)


class Entry(Record):
    bundle_json: str | None = Field(default=None, max_length=262144, repr=False)
    actor: Digest
    correlation: Name
    recorded: AwareDatetime
    payload: Run | Version | Decision | Feedback | Change | Observation | Workspace


class Journal(Protocol):
    @property
    def demo(self) -> bool: ...
    def transaction(self, write: bool = False) -> AbstractContextManager[list[Entry]]: ...


class Memory:
    def __init__(self, *, demo: bool = False):
        self.demo = demo
        self.rows: list[Entry] = []
        self.lock = Lock()

    @contextmanager
    def transaction(self, write: bool = False) -> Iterator[list[Entry]]:
        if not self.lock.acquire(timeout=2):
            raise TimeoutError
        try:
            # Only observations and runs contain mutable collections.
            view = [
                x.model_copy(deep=True) if isinstance(x.payload, (Run, Observation)) else x
                for x in self.rows
            ]
            yield view
            if write:
                self.rows.extend(x.model_copy(deep=True) for x in view[len(self.rows) :])
        finally:
            self.lock.release()


class Postgres:
    """Injected, identity-checked session factory only. Never creates schema."""

    demo = False

    pinned: Entry | None = None

    def __init__(self, factory: sessionmaker[Session]):
        self.factory = factory

    def verify(self, conn: sa.Connection) -> None:
        from autoheal.db.cli import verify_target

        verify_target(conn)

    @contextmanager
    def transaction(self, write: bool = False) -> Iterator[list[Entry]]:

        with self.factory.begin() as s:
            conn = s.connection()
            conn.exec_driver_sql("SET LOCAL statement_timeout = '2500ms'")
            conn.exec_driver_sql("SET LOCAL lock_timeout = '1000ms'")
            self.verify(conn)
            if write:
                conn.exec_driver_sql(
                    "LOCK TABLE public.backend_journal IN SHARE ROW EXCLUSIVE MODE"
                )
            view: list[Entry] = []
            previous = ""
            size = 0
            for seq, raw, digest in s.execute(
                sa.select(
                    journal.c.sequence,
                    sa.case((sa.func.octet_length(journal.c.entry) <= 1048576, journal.c.entry)),
                    journal.c.digest,
                )
                .order_by(journal.c.sequence)
                .limit(4097)
                .execution_options(yield_per=16)
            ):
                if raw is None:
                    raise ValueError("journal entry size")
                size += len(raw.encode())
                if (
                    size > 16777216
                    or seq > 4096
                    or seq != len(view) + 1
                    or stable_id([previous, seq, raw]) != digest
                ):
                    raise ValueError("journal integrity")
                view.append(Entry.model_validate_json(raw))
                previous = digest
            if view and isinstance(view[0].payload, Workspace) != self.demo:
                raise ValueError("journal workspace mismatch")
            if self.pinned and (not view or view[0] != self.pinned):
                raise ValueError("workspace changed")
            if (
                write
                and self.pinned
                and isinstance(self.pinned.payload, Workspace)
                and self.pinned.payload.scenario
            ):
                raise PermissionError("read-only simulation")
            start = len(view)
            yield view
            if write:
                pending = []
                for seq, row in enumerate(view[start:], start + 1):
                    raw = row.model_dump_json()
                    length = len(raw.encode())
                    size += length
                    if length > 1048576 or size > 16777216 or seq > 4096:
                        raise ValueError("journal capacity")
                    previous = stable_id([previous, seq, raw])
                    pending.append(dict(sequence=seq, entry=raw, digest=previous))
                for offset in range(0, len(pending), 64):
                    s.execute(journal.insert(), pending[offset : offset + 64])


class PostgresDemo(Postgres):
    """Single synthetic workspace on an explicitly pinned database."""

    demo = True

    def __init__(
        self,
        factory: sessionmaker[Session],
        name: str,
        oid: int,
        *,
        ingestion_run: str | None = None,
    ):
        import re

        if (name, oid) != ("autoheal", 16384) and not (
            re.fullmatch(r"autoheal_test[a-z0-9_]{0,20}_[0-9a-f]{16}", name) and oid > 16384
        ):
            raise ValueError("unexpected database")
        super().__init__(factory)
        self.name, self.oid = name, oid
        if ingestion_run is not None and not re.fullmatch("[a-f0-9]{64}", ingestion_run):
            raise ValueError("invalid source")
        self.ingestion_run = ingestion_run

    def reconciliation(self) -> dict[str, int | str]:
        from autoheal.db.ingest import reconciled_counts

        if self.ingestion_run is None:
            return {}
        with self.factory.begin() as s:
            conn = s.connection()
            conn.exec_driver_sql("SET LOCAL statement_timeout = '2500ms'")
            self.verify(conn)
            return reconciled_counts(s, self.ingestion_run)

    def verify(self, conn: sa.Connection) -> None:
        conn.exec_driver_sql("SET LOCAL search_path TO pg_catalog, public, pg_temp")
        row = conn.exec_driver_sql(
            "SELECT current_database(), current_user, d.oid, pg_get_userbyid(d.datdba), "
            "session_user, current_setting('TimeZone'), current_setting('transaction_isolation'), "
            "system_identifier::text, current_setting('server_version_num')::int, "
            "(SELECT version_num FROM public.alembic_version) "
            "FROM pg_catalog.pg_database d CROSS JOIN pg_catalog.pg_control_system() "
            "WHERE d.datname=current_database()"
        ).one()
        if tuple(row) != (
            self.name,
            "autoheal",
            self.oid,
            "autoheal",
            "autoheal",
            "UTC",
            "read committed",
            "7722070494469959718",
            170012,
            "p6_backend",
        ):
            raise ValueError("unexpected target")


def records(rows: list[Entry], kind: str) -> list[dict[str, Any]]:
    return [
        r.payload.data
        for r in rows
        if isinstance(r.payload, Observation) and r.payload.kind == kind
    ]
