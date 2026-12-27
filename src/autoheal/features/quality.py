"""Training-only admission using two independently ingested training extracts."""

from datetime import datetime
from pathlib import Path

from pydantic import Field

from autoheal.contracts import utc
from autoheal.core.reproducibility import stable_id
from autoheal.ingestion import Contract, QualityReport
from autoheal.ingestion.records import Reason

from . import Config
from .dataset import Dataset, audit


class Policy(Contract):
    samples: int = Field(default=100, ge=1)
    per_class: int = Field(default=5, ge=1)
    coverage: float = Field(default=0.8, ge=0, le=1)
    max_age_s: int = Field(default=86400 * 7, ge=0)
    duplicate_limit: float = Field(default=0.01, ge=0, le=1)


DEFAULT_POLICY = Policy()
Evidence = tuple[QualityReport, Path]


def assess(
    data: Dataset,
    clock: datetime,
    expected: Config,
    transactions: Evidence | None = None,
    outcomes: Evidence | None = None,
    policy: Policy = DEFAULT_POLICY,
) -> dict[str, object]:
    now = utc(clock)
    blocked = []
    sparse = []
    warnings = []
    observed: dict[str, object] = {}
    for i, (kind, item) in enumerate(
        zip(("transactions", "outcomes"), (transactions, outcomes), strict=True)
    ):
        if item is None:
            blocked.append(kind + "_missing")
            continue
        report, path = item
        m = report.manifest
        try:
            m.verify(path)
        except (OSError, ValueError):
            blocked.append(kind + "_checksum")
        ratio = report.duplicates / max(1, m.rows)
        conflicts = dict(report.reasons).get(Reason.CONFLICT, 0)
        observed[kind] = dict(
            identity=m.identity,
            accepted=report.accepted,
            duplicates=report.duplicates,
            invalid=report.rejected,
            duplicate_ratio=ratio,
            invalid_ratio=report.rejected / max(1, m.rows),
            conflict_ratio=conflicts / max(1, m.rows),
        )
        if (
            m.kind != kind
            or report.accepted_digest != data.train_sources[i]
            or report.rejected
            or min(report.duplicates, report.accepted) < 0
            or ratio > policy.duplicate_limit
        ):
            blocked.append(kind + "_integrity")
        elif ratio:
            warnings.append(kind + "_duplicates")
    rows = data.training()
    if data.config != expected or data.plan.cutoffs[0] > now:
        blocked.append("config_or_clock")
    if transactions and transactions[0].accepted != len(rows):
        blocked.append("reconciliation")
    if data.manifest.get("digest") != stable_id(
        {k: v for k, v in data.manifest.items() if k != "digest"}
    ):
        blocked.append("manifest")
    if data.manifest.get("plan") != data.plan.model_dump(mode="json") or data.train_sources != (
        data.manifest.get("train_transactions"),
        data.manifest.get("train_outcomes"),
    ):
        blocked.append("lineage")
    last = None
    seen = set()
    for r in rows:
        v = r.vector
        order = (v.decision_at, v.sequence)
        try:
            v.validate(expected)
            if (
                v.event_id != r.tx.event_id
                or v.event_at != r.tx.event_at
                or v.decision_at != r.tx.arrival_at
                or v.event_id in seen
                or (last and order <= last)
                or (r.available and r.available > data.plan.cutoffs[0])
                or (
                    r.target is not None
                    and (
                        not r.available
                        or r.exclusion
                        or (data.plan.cutoffs[0] - v.decision_at).total_seconds()
                        < data.plan.maturity_s
                    )
                )
            ):
                raise ValueError("leakage")
        except ValueError:
            blocked.append("feature_or_timeline")
            break
        last = order
        seen.add(v.event_id)
    if len(seen) == len(rows) and data.manifest.get("training_digest") != stable_id(
        [audit(r) for r in rows]
    ):
        blocked.append("training_digest")
    age = (now - rows[-1].tx.arrival_at).total_seconds() if rows else None
    if age is not None and not 0 <= age <= policy.max_age_s:
        blocked.append("freshness")
    pos = sum(r.target is True for r in rows)
    neg = sum(r.target is False for r in rows)
    coverage = (pos + neg) / max(1, len(rows))
    observed.update(
        rows=len(rows), samples=pos + neg, positive=pos, negative=neg, coverage=coverage, age_s=age
    )
    for name, value, minimum in [
        ("samples", pos + neg, policy.samples),
        ("positive", pos, policy.per_class),
        ("negative", neg, policy.per_class),
        ("coverage", coverage, policy.coverage),
    ]:
        if value < minimum:
            sparse.append(name)
    status = (
        "BLOCKED"
        if blocked
        else "INSUFFICIENT_DATA"
        if sparse
        else "WARNING"
        if warnings
        else "PASS"
    )
    return dict(
        status=status,
        reasons=blocked + sparse + warnings,
        observed=observed,
        thresholds=policy.model_dump() | dict(invalid_limit=0, conflict_limit=0),
    )
