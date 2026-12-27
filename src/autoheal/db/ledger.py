"""Operational tables. No cascade deletes of lineage or audit evidence."""

from datetime import datetime
from typing import Annotated, Any

from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Table,
    Text,
)
from sqlalchemy import CheckConstraint as Check
from sqlalchemy.orm import Mapped, mapped_column

from .models import Base as Base

Digest = Annotated[str, mapped_column(String(64))]
Instant = Annotated[datetime, mapped_column(DateTime(timezone=True))]
Document = Annotated[dict[str, Any], mapped_column(JSON)]
COUNTS = "accepted>=0 AND duplicates>=0 AND rejected>=0 AND conflicts BETWEEN 0 AND rejected"
TOTAL = "accepted+duplicates+rejected"


class Counts:
    accepted: Mapped[int]
    duplicates: Mapped[int]
    rejected: Mapped[int]
    conflicts: Mapped[int]


class Run(Counts, Base):
    __tablename__ = "ingestion_runs"
    id: Mapped[Digest] = mapped_column(primary_key=True)
    source: Mapped[Digest]
    checksum: Mapped[Digest]
    dataset: Mapped[Digest]
    manifest: Mapped[Document]
    policy: Mapped[str]
    mode: Mapped[str]
    attempt: Mapped[int]
    status: Mapped[str]
    started: Mapped[Instant]
    updated: Mapped[Instant]
    completed: Mapped[Instant | None]
    owner: Mapped[str | None]
    expires: Mapped[Instant | None]
    recoveries: Mapped[int]
    failure: Mapped[str | None]
    position: Mapped[int]
    prefix: Mapped[Digest]
    quality: Mapped[str]
    __table_args__ = (
        Check(
            COUNTS
            + " AND position="
            + TOTAL
            + " AND position<=10000 AND recoveries>=0 AND attempt>=0",
            name="run_counts",
        ),
        Check(
            "status IN ('running','failed','complete') AND mode IN ('replay','live') AND quality IN ('pending','pass','blocked')",
            name="run_status",
        ),
        Check(
            "(status='running')=(owner IS NOT NULL) AND (owner IS NULL)=(expires IS NULL) AND (status='complete')=(completed IS NOT NULL)",
            name="run_ownership",
        ),
        Index("ix_run_dataset", "dataset", "source"),
    )


class Receipt(Counts, Base):
    __tablename__ = "ingestion_batches"
    run_id: Mapped[str] = mapped_column(ForeignKey("ingestion_runs.id"), primary_key=True)
    sequence: Mapped[int] = mapped_column(primary_key=True)
    first: Mapped[int]
    last: Mapped[int]
    previous: Mapped[Digest]
    digest: Mapped[Digest]
    committed: Mapped[Instant]
    duration_ms: Mapped[int]
    __table_args__ = (
        Check(
            COUNTS
            + " AND last-first+1="
            + TOTAL
            + " AND first>0 AND last>=first AND sequence>0 AND duration_ms>=0",
            name="batch_counts",
        ),
    )


class Line(Base):
    __tablename__ = "ingestion_records"
    run_id: Mapped[Digest] = mapped_column(primary_key=True)
    ordinal: Mapped[int] = mapped_column(primary_key=True)
    sequence: Mapped[int]
    digest: Mapped[Digest]
    kind: Mapped[str]
    event_id: Mapped[str | None]
    revision: Mapped[int | None]
    classification: Mapped[str]
    reason: Mapped[str | None]
    retryable: Mapped[bool]
    processed: Mapped[Instant]
    __table_args__ = (
        ForeignKeyConstraint(
            ["run_id", "sequence"], ["ingestion_batches.run_id", "ingestion_batches.sequence"]
        ),
        Check(
            "ordinal>0 AND classification IN ('accepted','duplicate','rejected') AND kind IN ('transactions','outcomes') AND (classification='rejected')=(reason IS NOT NULL)",
            name="line_class",
        ),
        Check(
            "(revision IS NULL OR revision>0) AND (classification='rejected' OR event_id IS NOT NULL)",
            name="line_identity",
        ),
        Index("ix_quarantine", "run_id", "classification", "ordinal"),
        Index("ix_line_lookup", "event_id", "revision", "processed"),
    )


class Report(Counts, Base):
    __tablename__ = "ingestion_quality_reports"
    run_id: Mapped[str] = mapped_column(ForeignKey("ingestion_runs.id"), primary_key=True)
    digest: Mapped[Digest]
    policy: Mapped[str]
    evidence: Mapped[Document]
    decision: Mapped[str]
    evaluated: Mapped[Instant]
    __table_args__ = (Check(COUNTS + " AND decision IN ('pass','blocked')", name="quality_counts"),)


class DefinitionRow(Base):
    __tablename__ = "feature_definitions"
    version: Mapped[Digest] = mapped_column(primary_key=True)
    schema_digest: Mapped[Digest]
    spec: Mapped[Document]


class DatasetRow(Base):
    __tablename__ = "dataset_manifests"
    id: Mapped[Digest] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("ingestion_runs.id"))
    version: Mapped[str] = mapped_column(ForeignKey("feature_definitions.version"))
    source: Mapped[Digest]
    plan: Mapped[Document]
    created: Mapped[Instant]
    samples: Mapped[int]
    status: Mapped[str]
    __table_args__ = (
        Check(
            "samples BETWEEN 0 AND 10000 AND status IN ('building','blocked','features_only')",
            name="dataset_status",
        ),
    )


class SnapshotRow(Base):
    __tablename__ = "feature_snapshots"
    dataset_id: Mapped[str] = mapped_column(ForeignKey("dataset_manifests.id"), primary_key=True)
    event_id: Mapped[str] = mapped_column(ForeignKey("transactions.event_id"), primary_key=True)
    sequence: Mapped[int]
    cutoff: Mapped[Instant]
    computed: Mapped[Instant]
    digest: Mapped[Digest]
    payload: Mapped[bytes]
    __table_args__ = (
        Check("sequence>=0", name="snapshot_sequence"),
        Index("ix_snapshot_cutoff", "dataset_id", "cutoff", "sequence"),
    )


class TransitionRow(Base):
    __tablename__ = "model_transitions"
    model_id: Mapped[Digest] = mapped_column(primary_key=True)
    sequence: Mapped[int] = mapped_column(primary_key=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("dataset_manifests.id"))
    experiment: Mapped[Digest]
    artifact: Mapped[Digest]
    state: Mapped[str]
    evidence: Mapped[Document]
    recorded: Mapped[Instant]
    __table_args__ = (
        Check(
            "sequence>0 AND state IN ('TRAINED','EVALUATED','REJECTED','CANDIDATE','APPROVED','DEPLOYED','RETIRED','ROLLED_BACK')",
            name="model_state",
        ),
    )


class SupervisionRow(Base):
    __tablename__ = "training_evidence"
    id: Mapped[Digest] = mapped_column(primary_key=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("dataset_manifests.id"))
    outcome_run: Mapped[str] = mapped_column(ForeignKey("ingestion_runs.id"))
    cutoff: Mapped[Instant]
    decision: Mapped[str]
    evidence: Mapped[Document]
    recorded: Mapped[Instant]
    __table_args__ = (
        Check("decision IN ('PASS','BLOCKED','INSUFFICIENT_DATA')", name="training_decision"),
        Index("ix_training_dataset", "dataset_id", "recorded"),
    )


journal = Table(
    "backend_journal",
    Base.metadata,
    Column("sequence", Integer, primary_key=True, autoincrement=False),
    Column("entry", Text, nullable=False),
    Column("digest", String(64), nullable=False),
)
