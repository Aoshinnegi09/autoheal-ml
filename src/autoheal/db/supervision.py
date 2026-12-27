"""Recompute evidence against a pinned replay clock. No cross-run label lookup."""

from datetime import timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from autoheal.contracts import Outcome
from autoheal.core.reproducibility import canonical_json, stable_id
from autoheal.features import Config, signature
from autoheal.features.dataset import Plan
from autoheal.features.quality import DEFAULT_POLICY
from autoheal.ingestion.records import fingerprint

from .ingest import instant, now, transaction, verified_run
from .ledger import (
    DatasetRow,
    DefinitionRow,
    Line,
    SnapshotRow,
    SupervisionRow,
)
from .models import OutcomeRow, TransactionRow
from .snapshots import decode, definition, identity


def assess_training(s: Session, dataset: str, outcome_run: str, c: Config) -> dict[str, Any]:
    data = s.get_one(DatasetRow, dataset)
    tx = verified_run(s, data.run_id, "transactions")
    lab = verified_run(s, outcome_run, "outcomes")
    plan = Plan.model_validate_json(canonical_json(data.plan))
    spec = s.get_one(DefinitionRow, data.version)
    if (
        data.status != "features_only"
        or data.source != tx.checksum
        or tx.dataset != lab.dataset
        or identity(tx, plan, c) != dataset
        or signature(c) != data.version
        or spec.spec != definition(c).spec
        or spec.schema_digest != definition(c).schema_digest
    ):
        raise ValueError("incompatible lineage")
    members = s.scalar(
        select(func.count())
        .select_from(Line)
        .join(TransactionRow, TransactionRow.event_id == Line.event_id)
        .where(Line.run_id == tx.id)
    )
    snapshots = s.scalar(
        select(func.count()).select_from(SnapshotRow).where(SnapshotRow.dataset_id == dataset)
    )
    if members != tx.accepted or snapshots != data.samples or data.samples > tx.accepted:
        raise ValueError("membership mismatch")
    start, end = plan.boundaries[:2]
    cutoff = plan.cutoffs[0]
    # Domain join constrains the target population before any fraud field is selected.
    eligible = (
        select(TransactionRow, Line, SnapshotRow)
        .join(Line, Line.event_id == TransactionRow.event_id)
        .outerjoin(
            SnapshotRow,
            (SnapshotRow.event_id == TransactionRow.event_id) & (SnapshotRow.dataset_id == dataset),
        )
        .where(
            Line.run_id == tx.id,
            Line.classification == "accepted",
            TransactionRow.arrival_at >= start,
            TransactionRow.arrival_at < end,
        )
        .order_by(TransactionRow.arrival_at, Line.ordinal)
    )
    labels = (
        select(OutcomeRow, Line.digest)
        .join(Line, (Line.event_id == OutcomeRow.event_id) & (Line.revision == OutcomeRow.revision))
        .join(TransactionRow, TransactionRow.event_id == OutcomeRow.event_id)
        .where(
            Line.run_id == lab.id,
            Line.classification == "accepted",
            TransactionRow.arrival_at >= start,
            TransactionRow.arrival_at < end,
            OutcomeRow.available_at <= cutoff,
        )
        .order_by(OutcomeRow.event_id, OutcomeRow.revision.desc())
    )
    latest: dict[str, Outcome] = {}
    for row, digest in s.execute(labels.execution_options(yield_per=500)):
        if row.source not in ("synthetic", "review"):
            raise ValueError("outcome source")
        o = Outcome(
            event_id=row.event_id,
            revision=row.revision,
            source="review" if row.source == "review" else "synthetic",
            fraud=row.fraud,
            observed_at=instant(row.observed_at),
            available_at=instant(row.available_at),
        )
        if fingerprint(o) != digest:
            raise ValueError("outcome changed")
        latest.setdefault(o.event_id, o)
    n = pos = neg = pending = immature = 0
    last = None
    lineage = stable_id([dataset, lab.id, lab.prefix])
    for raw, line, snapshot in s.execute(eligible.execution_options(yield_per=500)):
        t = transaction(raw)
        if snapshot is None or line.digest != fingerprint(t) or snapshot.sequence != n:
            raise ValueError("missing training member")
        decode(snapshot, t, c)
        last = t.arrival_at
        n += 1
        label = latest.get(t.event_id)
        if cutoff - last < timedelta(seconds=plan.maturity_s):
            immature += 1
            label = None
        elif label is None:
            pending += 1
        elif label.visible(t, cutoff):
            pos += 1
        else:
            neg += 1
        lineage = stable_id([lineage, snapshot.digest, fingerprint(label) if label else None])
    policy = DEFAULT_POLICY
    reasons = []
    if last is None or not 0 <= (cutoff - last).total_seconds() <= policy.max_age_s:
        reasons.append("freshness")
    decision = "BLOCKED" if reasons else "PASS"
    coverage = (pos + neg) / max(n, 1)
    for name, value, limit in (
        ("positive", pos, policy.per_class),
        ("negative", neg, policy.per_class),
        ("samples", pos + neg, policy.samples),
        ("coverage", coverage, policy.coverage),
    ):
        if value < limit:
            reasons.append(name)
    if reasons and decision == "PASS":
        decision = "INSUFFICIENT_DATA"
    return dict(
        dataset=dataset,
        outcome_run=outcome_run,
        outcome_checksum=lab.checksum,
        version=data.version,
        cutoff=cutoff.isoformat(),
        maturity_s=plan.maturity_s,
        policy=policy.model_dump(),
        rows=n,
        positive=pos,
        negative=neg,
        pending=pending,
        immature=immature,
        coverage=coverage,
        lineage=lineage,
        status=decision,
        reasons=reasons,
    )


def attest(s: Session, dataset: str, outcome_run: str, c: Config) -> str:
    from datetime import datetime

    evidence = assess_training(s, dataset, outcome_run, c)
    key = stable_id(evidence)
    s.execute(
        insert(SupervisionRow)
        .values(
            id=key,
            dataset_id=dataset,
            outcome_run=outcome_run,
            cutoff=datetime.fromisoformat(evidence["cutoff"]),
            decision=evidence["status"],
            evidence=evidence,
            recorded=now(s),
        )
        .on_conflict_do_nothing(index_elements=["id"])
    )
    verify(s, key, c)
    return key


def verify(s: Session, key: str, c: Config) -> dict[str, Any]:
    row = s.get_one(SupervisionRow, key)
    evidence = assess_training(s, row.dataset_id, row.outcome_run, c)
    if (
        stable_id(evidence) != key
        or row.evidence != evidence
        or row.decision != evidence["status"]
        or instant(row.cutoff).isoformat() != evidence["cutoff"]
    ):
        raise ValueError("stale training evidence")
    return dict(evidence_id=key, training_eligible=row.decision == "PASS", **evidence)
