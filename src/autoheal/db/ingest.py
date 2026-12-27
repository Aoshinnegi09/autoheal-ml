"""Bounded source replay and transactional run ownership."""

from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from itertools import islice
from pathlib import Path
from time import perf_counter
from typing import Literal
from uuid import uuid4

from pydantic import Field
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, sessionmaker

from autoheal.contracts import Outcome, Transaction, utc
from autoheal.core.config import Settings
from autoheal.core.reproducibility import stable_id
from autoheal.core.resources import evaluate
from autoheal.ingestion import Contract, Manifest
from autoheal.ingestion.gates import validate_batch
from autoheal.ingestion.readers import SourceError, csv_rows, parquet_rows
from autoheal.ingestion.records import Reason, Record, Rejection, fingerprint, parse

from .ledger import Line, Receipt, Report, Run
from .models import OutcomeRow, TransactionRow

LEASE = timedelta(minutes=2)


class Job(Contract):
    manifest: Manifest
    dataset: str = Field(pattern="^[0-9a-f]{64}$")
    policy: Literal["strict-v1"] = "strict-v1"
    mode: Literal["live", "replay"] = "replay"
    attempt: int = Field(default=0, ge=0, le=1000000)

    @property
    def key(self) -> str:
        return stable_id(self.model_dump())


@dataclass(frozen=True)
class Item:
    ordinal: int
    record: Record | None
    reason: Reason | None
    digest: str


def chunks(job: Job, path: Path, settings: Settings) -> Iterator[list[Item]]:
    m = job.manifest
    if m.batch_size > settings.batch_size or m.rows > settings.dataset_size:
        raise SourceError("configured_limit")
    m.verify(path)
    source = (
        csv_rows(path, m.kind)
        if m.format == "csv"
        else parquet_rows(path, m.kind, m.batch_size, m.rows)
    )
    n = 0
    while True:
        if not evaluate(settings, "dataset").permitted:
            raise RuntimeError("resource_limit")
        rows = list(islice(source, m.batch_size))
        if not rows:
            break
        items = []
        for row in rows:
            n += 1
            if n > m.rows:
                raise SourceError("row_count")
            try:
                if row is None:
                    raise Rejection(Reason.WIDTH)
                r = parse(m.kind, row, csv=m.format == "csv")
                items.append(Item(n, r, None, fingerprint(r)))
            except Rejection as exc:
                items.append(
                    Item(n, None, exc.reason, stable_id([m.checksum, n, exc.reason.value]))
                )
        m.verify(path)
        yield items
    if n != m.rows:
        raise SourceError("row_count")
    m.verify(path)


def instant(value: datetime) -> datetime:
    # SQLite test dialect returns naive database timestamps. PostgreSQL uses timestamptz.
    return value.replace(tzinfo=UTC) if value.tzinfo is None else utc(value)


def now(s: Session) -> datetime:
    clock = (
        func.clock_timestamp()
        if s.get_bind().dialect.name == "postgresql"
        else func.current_timestamp()
    )
    return instant(s.execute(select(clock)).scalar_one())


def transaction(row: TransactionRow) -> Transaction:
    return Transaction.model_validate(
        {
            k: instant(v) if isinstance(v := getattr(row, k), datetime) else v
            for k in Transaction.model_fields
        }
    )


def persist(s: Session, r: Record) -> tuple[str, Reason | None]:
    if isinstance(r, Outcome):
        parent = s.get(TransactionRow, r.event_id)
        if parent is None:
            return "rejected", Reason.LINK
        if r.observed_at < instant(parent.arrival_at):
            return "rejected", Reason.ORDER
        statement = (
            insert(OutcomeRow)
            .values(**r.model_dump())
            .on_conflict_do_nothing(index_elements=["event_id", "revision"])
            .returning(OutcomeRow.event_id)
        )
    else:
        statement = (
            insert(TransactionRow)
            .values(**r.model_dump())
            .on_conflict_do_nothing(index_elements=["event_id"])
            .returning(TransactionRow.event_id)
        )
    if s.scalar(statement) is not None:
        return "accepted", None
    if isinstance(r, Outcome):
        existing = s.get_one(OutcomeRow, (r.event_id, r.revision))
        prior: Record = Outcome.model_validate(
            {
                k: instant(v) if isinstance(v := getattr(existing, k), datetime) else v
                for k in Outcome.model_fields
            }
        )
    else:
        prior = transaction(s.get_one(TransactionRow, r.event_id))
    return ("duplicate", None) if prior == r else ("rejected", Reason.CONFLICT)


def counters(lines: list[Line]) -> dict[str, int]:
    c = Counter(line.classification for line in lines)
    return dict(
        accepted=c["accepted"],
        duplicates=c["duplicate"],
        rejected=c["rejected"],
        conflicts=sum(line.reason == Reason.CONFLICT for line in lines),
    )


def chain(previous: str, lines: list[Line]) -> str:
    return stable_id(
        [
            previous,
            [
                [
                    r.ordinal,
                    r.kind,
                    r.digest,
                    r.event_id,
                    r.revision,
                    r.classification,
                    r.reason,
                    r.retryable,
                ]
                for r in lines
            ],
        ]
    )


def summarize(s: Session, run: Run, stamp: datetime) -> Report:
    reasons = {
        str(k): n
        for k, n in s.execute(
            select(Line.reason, func.count())
            .where(Line.run_id == run.id, Line.classification == "rejected")
            .group_by(Line.reason)
        )
    }
    n = max(run.position, 1)
    counts = dict(
        accepted=run.accepted,
        duplicates=run.duplicates,
        rejected=run.rejected,
        conflicts=run.conflicts,
    )
    blocks = []
    if not run.accepted:
        blocks.append("no_new_records")
    if run.rejected:
        blocks.append("invalid")
    if run.duplicates / n > 0.01:
        blocks.append("duplicate_limit")
    decision = "blocked" if blocks else "pass"
    evidence = dict(
        run=run.id,
        policy=run.policy,
        input=run.position,
        counts=counts,
        invalid_ratio=run.rejected / n,
        duplicate_ratio=run.duplicates / n,
        conflict_ratio=run.conflicts / n,
        reasons=reasons,
        missing=sum(reasons.get(k, 0) for k in (Reason.MISSING, Reason.PENDING)),
        schema_valid=not run.rejected,
        blocks=blocks,
        decision=decision,
    )
    return Report(
        run_id=run.id,
        policy=run.policy,
        decision=decision,
        evidence=evidence,
        digest=stable_id(evidence),
        evaluated=stamp,
        **counts,
    )


class Repository:
    def __init__(self, factory: sessionmaker[Session], settings: Settings):
        self.factory = factory
        self.settings = settings

    def claim(self, job: Job, owner: str, resume: bool) -> Run:
        m = job.manifest
        with self.factory.begin() as s:
            stamp = now(s)
            if not resume:
                s.execute(
                    insert(Run)
                    .values(
                        id=job.key,
                        source=m.identity,
                        checksum=m.checksum,
                        dataset=job.dataset,
                        manifest=m.model_dump(),
                        policy=job.policy,
                        mode=job.mode,
                        attempt=job.attempt,
                        status="running",
                        owner=owner,
                        started=stamp,
                        updated=stamp,
                        expires=stamp + LEASE,
                        recoveries=0,
                        position=0,
                        prefix=job.key,
                        quality="pending",
                        **counters([]),
                    )
                    .on_conflict_do_nothing(index_elements=["id"])
                )
            run = s.get_one(Run, job.key, with_for_update=True)
            if (
                run.source,
                run.manifest,
                run.dataset,
                run.checksum,
                run.policy,
                run.mode,
                run.attempt,
            ) != (
                m.identity,
                m.model_dump(),
                job.dataset,
                m.checksum,
                job.policy,
                job.mode,
                job.attempt,
            ):
                raise SourceError("identity")
            if run.status != "complete" and run.owner != owner:
                if not resume or (run.expires and instant(run.expires) > stamp):
                    raise ValueError("resume_required_or_busy")
                run.owner = owner
                run.status = "running"
                run.recoveries += 1
                run.updated = stamp
                run.expires = stamp + LEASE
            s.flush()
            s.expunge(run)
            return run

    def locked(self, s: Session, key: str, owner: str) -> Run:
        run = s.get_one(Run, key, with_for_update=True)
        if (
            run.owner != owner
            or run.status != "running"
            or not run.expires
            or instant(run.expires) <= now(s)
        ):
            raise RuntimeError("ownership_lost")
        return run

    def commit_batch(
        self, key: str, owner: str, seq: int, items: list[Item], prefix: str
    ) -> Receipt:
        start = perf_counter()
        with self.factory.begin() as s:
            run = self.locked(s, key, owner)
            if run.prefix != prefix or run.position + 1 != items[0].ordinal:
                raise SourceError("stale_checkpoint")
            accepted = []
            lines = []
            for item in items:
                r = item.record
                status, reason = persist(s, r) if r else ("rejected", item.reason)
                if r and status == "accepted":
                    accepted.append(r)
                lines.append(
                    Line(
                        run_id=key,
                        ordinal=item.ordinal,
                        sequence=seq,
                        digest=item.digest,
                        kind=run.manifest["kind"],
                        event_id=r.event_id if r else None,
                        revision=r.revision if isinstance(r, Outcome) else None,
                        classification=status,
                        reason=reason.value if reason else None,
                        retryable=reason == Reason.LINK,
                    )
                )
            validate_batch(accepted)
            counts = counters(lines)
            stamp = now(s)
            if not run.expires or instant(run.expires) <= stamp:
                raise RuntimeError("lease_timeout")
            for line in lines:
                line.processed = stamp
            receipt = Receipt(
                run_id=key,
                sequence=seq,
                first=items[0].ordinal,
                last=items[-1].ordinal,
                previous=prefix,
                digest=chain(prefix, lines),
                committed=stamp,
                duration_ms=int((perf_counter() - start) * 1000),
                **counts,
            )
            s.add(receipt)
            s.flush()
            s.add_all(lines)
            run.prefix = receipt.digest
            run.position = receipt.last
            run.updated = stamp
            run.expires = stamp + LEASE
            for name, count in counts.items():
                setattr(run, name, getattr(run, name) + count)
            s.flush()
            s.expunge(receipt)
            return receipt

    def process(self, job: Job, path: Path, *, resume_id: str | None = None) -> str:
        if resume_id is not None and resume_id != job.key:
            raise SourceError("resume_identity")
        if not evaluate(self.settings, "dataset").permitted:
            raise RuntimeError("resource_limit")
        if (
            job.manifest.batch_size > self.settings.batch_size
            or job.manifest.rows > self.settings.dataset_size
        ):
            raise SourceError("configured_limit")
        job.manifest.verify(path)
        owner = uuid4().hex
        run = self.claim(job, owner, resume_id is not None)
        prefix = job.key
        totals: Counter[str] = Counter()
        last = 0
        try:
            for seq, items in enumerate(chunks(job, path, self.settings), 1):
                if items[0].ordinal <= run.position:
                    with self.factory.begin() as s:
                        if run.status != "complete":
                            self.locked(s, run.id, owner).expires = now(s) + LEASE
                        receipt = s.get_one(Receipt, (run.id, seq))
                        lines = list(
                            s.scalars(
                                select(Line)
                                .where(
                                    Line.run_id == run.id,
                                    Line.ordinal.between(items[0].ordinal, items[-1].ordinal),
                                )
                                .order_by(Line.ordinal)
                            )
                        )
                        if (
                            receipt.first != items[0].ordinal
                            or receipt.last != items[-1].ordinal
                            or receipt.last > run.position
                            or receipt.previous != prefix
                            or receipt.digest != chain(prefix, lines)
                            or [(x.ordinal, x.digest, x.sequence) for x in lines]
                            != [(i.ordinal, i.digest, seq) for i in items]
                            or any(getattr(receipt, k) != v for k, v in counters(lines).items())
                        ):
                            raise SourceError("corrupt_checkpoint")
                        s.expunge(receipt)
                else:
                    if run.status == "complete":
                        raise SourceError("short_checkpoint")
                    if last == run.position and (
                        run.prefix != prefix
                        or any(getattr(run, k) != totals[k] for k in counters([]))
                    ):
                        raise SourceError("corrupt_resume")
                    receipt = self.commit_batch(run.id, owner, seq, items, prefix)
                prefix = receipt.digest
                last = receipt.last
                totals.update({k: getattr(receipt, k) for k in counters([])})
            with self.factory.begin() as s:
                current = (
                    s.get_one(Run, run.id)
                    if run.status == "complete"
                    else self.locked(s, run.id, owner)
                )
                if (
                    current.position != last
                    or prefix != current.prefix
                    or any(getattr(current, k) != totals[k] for k in counters([]))
                ):
                    raise SourceError("ledger_mismatch")
                stamp = now(s)
                report = summarize(s, current, stamp)
                if current.status == "complete":
                    stored = s.get_one(Report, current.id)
                    if (
                        stored.decision != report.decision
                        or stored.policy != report.policy
                        or any(getattr(stored, k) != totals[k] for k in counters([]))
                        or stored.digest != report.digest
                        or stored.evidence != report.evidence
                        or current.quality != report.decision
                    ):
                        raise SourceError("report_mismatch")
                else:
                    s.add(report)
                    current.status = "complete"
                    current.quality = report.decision
                    current.completed = current.updated = stamp
                    current.owner = current.expires = None
            return run.id
        except Exception:
            # New transaction resolves uncertain commit outcomes. Never resubmit here.
            with self.factory.begin() as s:
                current = s.get_one(Run, run.id, with_for_update=True)
                if current.owner == owner and current.status == "running":
                    current.updated = now(s)
                    current.status = "failed"
                    current.failure = "batch_or_source_failure"
                    current.owner = current.expires = None
            raise


def outcome_at(
    s: Session, event_id: str, cutoff: datetime, *, mode: Literal["replay", "live"]
) -> bool | None:
    cutoff = utc(cutoff)
    q = select(OutcomeRow.fraud).where(
        OutcomeRow.event_id == event_id, OutcomeRow.available_at <= cutoff
    )
    if mode not in ("replay", "live"):
        raise ValueError("mode")
    lineage = (
        select(Line.ordinal)
        .join(Run, Run.id == Line.run_id)
        .where(
            Line.event_id == OutcomeRow.event_id,
            Line.revision == OutcomeRow.revision,
            Line.classification.in_(("accepted", "duplicate")),
            Run.mode == mode,
            Run.status == "complete",
        )
    )
    if mode == "live":
        lineage = lineage.where(Line.processed <= cutoff, Run.completed <= cutoff)
    return s.scalar(q.where(lineage.exists()).order_by(OutcomeRow.revision.desc()).limit(1))


def verified_run(s: Session, key: str, kind: str) -> Run:
    r = s.get_one(Run, key)
    q = s.get_one(Report, key)
    m = Manifest.model_validate(r.manifest)
    if (
        r.status != "complete"
        or r.quality != "pass"
        or r.mode != "replay"
        or m.kind != kind
        or m.checksum != r.checksum
        or m.identity != r.source
        or r.accepted != r.position
        or r.position != m.rows
        or r.policy != "strict-v1"
        or Job(manifest=m, dataset=r.dataset, attempt=r.attempt).key != key
        or q.decision != "pass"
        or q.digest != stable_id(q.evidence)
        or q.evidence.get("run") != key
        or q.accepted != r.accepted
    ):
        raise ValueError("unverified source")
    prefix = key
    position = 0
    for seq in range(1, (m.rows + m.batch_size - 1) // m.batch_size + 1):
        batch = s.get_one(Receipt, (key, seq))
        lines = list(
            s.scalars(
                select(Line).where(Line.run_id == key, Line.sequence == seq).order_by(Line.ordinal)
            )
        )
        end = min(m.rows, position + m.batch_size)
        if (
            batch.previous != prefix
            or batch.first != position + 1
            or batch.last != end
            or batch.accepted != end - position
            or [x.ordinal for x in lines] != list(range(position + 1, end + 1))
            or any(x.classification != "accepted" or x.kind != kind for x in lines)
            or chain(prefix, lines) != batch.digest
        ):
            raise ValueError("batch evidence mismatch")
        prefix = batch.digest
        position = end
    if prefix != r.prefix:
        raise ValueError("prefix mismatch")
    return r


def reconciled_counts(s: Session, key: str) -> dict[str, int | str]:
    """Public totals for one operator-selected completed source, without raw lineage."""
    run = s.get_one(Run, key)
    report = s.get_one(Report, key)
    manifest = Manifest.model_validate(run.manifest)
    counters = ("accepted", "duplicates", "rejected", "conflicts")
    counts = {name: getattr(run, name) for name in counters}
    if (
        run.status != "complete"
        or manifest.rows != run.position
        or run.position != run.accepted + run.duplicates + run.rejected
        or manifest.identity != run.source
        or run.checksum != manifest.checksum
        or Job(manifest=manifest, dataset=run.dataset, attempt=run.attempt).key != key
        or stable_id(report.evidence) != report.digest
        or report.evidence.get("run") != key
        or report.evidence.get("counts") != counts
        or report.evidence.get("input") != run.position
        or report.evidence.get("decision") != run.quality
        or report.decision != run.quality
        or any(getattr(report, k) != counts[k] for k in counters)
    ):
        raise ValueError("ingestion reconciliation")
    return {
        "ingestion_input": run.position,
        "ingestion_accepted": run.accepted,
        "ingestion_duplicates": run.duplicates,
        "ingestion_rejected": run.rejected,
        "ingestion_quality": run.quality,
    }
