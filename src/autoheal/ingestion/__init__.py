"""Single-source streaming ingestion. The caller owns persistence of complete batches."""

import json
import logging
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from itertools import islice
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from autoheal.contracts import Outcome, Transaction
from autoheal.core.config import Settings
from autoheal.core.reproducibility import file_checksum, stable_id
from autoheal.core.resources import evaluate

from .gates import validate_batch
from .readers import MAX_BYTES, SourceError, csv_rows, parquet_rows
from .records import Kind, Reason, Record, Rejection, fingerprint, parse

logger = logging.getLogger(__name__)


class Contract(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")


class Manifest(Contract):
    kind: Kind
    format: Literal["csv", "parquet"]
    checksum: str = Field(pattern="^[a-f0-9]{64}$")
    rows: int = Field(ge=0, le=10000)
    batch_size: int = Field(ge=1, le=1000)
    parser: Literal["v1"] = "v1"
    schema_version: Literal[1] = 1

    @property
    def identity(self) -> str:
        return stable_id(self.model_dump())

    @classmethod
    def synthetic(cls, folder: Path, kind: Kind, batch_size: int) -> "Manifest":
        """Read a Phase 2 content-addressed bundle. ingest checks the selected file."""
        with (folder / "manifest.json").open("rb") as stream:
            raw = stream.read(65537)
        if len(raw) > 65536:
            raise SourceError("manifest_limit")
        try:
            info = json.loads(raw)
            version = info.pop("dataset_version")
            if not (folder.name == version == stable_id(info)) or info["schema_version"] != 1:
                raise ValueError
            counts = [info[k] for k in ("transactions", "fraud", "legitimate", "pending")]
            if any(type(n) is not int or n < 0 for n in counts) or counts[0] != sum(counts[1:]):
                raise ValueError
            return cls(
                kind=kind,
                format="csv",
                batch_size=batch_size,
                checksum=info["checksums"][kind + ".csv"],
                rows=counts[0] if kind == "transactions" else counts[1] + counts[2],
            )
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise SourceError("invalid_manifest") from exc

    def verify(self, path: Path) -> None:
        if (
            not path.is_file()
            or path.stat().st_size > MAX_BYTES
            or file_checksum(path) != self.checksum
        ):
            raise SourceError("source_mismatch")


class Checkpoint(Contract):
    manifest_id: str
    processed: int = Field(gt=0)
    prefix_sha256: str = Field(pattern="^[a-f0-9]{64}$")


@dataclass(frozen=True)
class Quarantine:
    manifest_id: str
    ordinal: int
    reason: Reason


@dataclass(frozen=True)
class Batch:
    accepted: tuple[Record, ...]
    duplicates: tuple[int, ...]
    rejected: tuple[Quarantine, ...]
    checkpoint: Checkpoint


@dataclass(frozen=True)
class QualityReport:
    manifest: Manifest
    accepted: int
    duplicates: int
    reasons: tuple[tuple[Reason, int], ...]
    accepted_digest: str | None = None

    @property
    def rejected(self) -> int:
        return sum(n for _, n in self.reasons)

    def __post_init__(self) -> None:
        if self.accepted + self.duplicates + self.rejected != self.manifest.rows:
            raise SourceError("row_count")

    @property
    def clean(self) -> bool:
        return self.accepted > 0 and not self.rejected


def ingest(
    path: Path,
    manifest: Manifest,
    settings: Settings,
    consume: Callable[[Batch], None],
    *,
    events: Mapping[str, Transaction] | None = None,
    resume: Checkpoint | None = None,
) -> QualityReport:
    """Replay from the start, suppressing only a validated, acknowledged prefix."""

    def guard() -> None:
        decision = evaluate(settings, "dataset")
        if not decision.permitted:
            raise RuntimeError(" ".join(decision.reasons))

    guard()
    if manifest.rows > settings.dataset_size or manifest.batch_size > settings.batch_size:
        raise SourceError("configured_limit")
    if manifest.kind == "outcomes" and events is None:
        raise SourceError("event_lookup_required")
    mid = manifest.identity
    size = manifest.batch_size
    if resume and (
        resume.manifest_id != mid
        or resume.processed > manifest.rows
        or (resume.processed != manifest.rows and resume.processed % size)
    ):
        raise SourceError("checkpoint_mismatch")
    manifest.verify(path)
    csv = manifest.format == "csv"
    rows = (
        csv_rows(path, manifest.kind)
        if csv
        else parquet_rows(path, manifest.kind, size, manifest.rows)
    )
    seen: dict[tuple[str, int], str] = {}
    reasons: Counter[Reason] = Counter()
    count = duplicates = 0
    digest = mid
    while True:
        guard()
        chunk = list(islice(rows, size))
        if not chunk:
            break
        if count + len(chunk) > manifest.rows:
            raise SourceError("row_count")
        accepted: list[Record] = []
        repeated: list[int] = []
        errors: list[Quarantine] = []
        for raw in chunk:
            count += 1
            try:
                if raw is None:
                    raise Rejection(Reason.WIDTH)
                item = parse(manifest.kind, raw, csv=csv)
                revision = 0
                if isinstance(item, Outcome):
                    revision = item.revision
                    event = events.get(item.event_id) if events is not None else None
                    if event is None or event.event_id != item.event_id:
                        raise Rejection(Reason.LINK)
                    if item.observed_at < event.arrival_at:
                        raise Rejection(Reason.ORDER)
                key = (item.event_id, revision)
                value = fingerprint(item)
                previous = seen.get(key)
                if previous is None:
                    seen[key] = value
                    accepted.append(item)
                elif previous == value:
                    duplicates += 1
                    repeated.append(count)
                else:
                    raise Rejection(Reason.CONFLICT)
            except Rejection as exc:
                reasons[exc.reason] += 1
                errors.append(Quarantine(mid, count, exc.reason))
                value = exc.reason.value
            digest = stable_id([digest, count, value])
        validate_batch(accepted)
        point = Checkpoint(manifest_id=mid, processed=count, prefix_sha256=digest)
        if resume and count <= resume.processed:
            if count == resume.processed and point != resume:
                raise SourceError("checkpoint_mismatch")
            continue
        consume(Batch(tuple(accepted), tuple(repeated), tuple(errors), point))
    manifest.verify(path)
    report = QualityReport(
        manifest,
        len(seen),
        duplicates,
        tuple(sorted(reasons.items())),
        stable_id(sorted(seen.values()) if manifest.kind == "outcomes" else list(seen.values())),
    )
    logger.info(
        "Ingestion complete",
        extra={
            "event": "ingestion_complete",
            "correlation_id": mid,
            "metadata": {
                "count": count,
                "items": [
                    {"status": key, "count": value}
                    for key, value in (
                        ("accepted", report.accepted),
                        ("duplicates", duplicates),
                        ("rejected", report.rejected),
                    )
                ],
            },
        },
    )
    return report
