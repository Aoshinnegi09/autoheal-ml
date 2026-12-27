"""Content-addressed feature-only replay. Supervised release is intentionally separate."""

import json
import zlib
from dataclasses import asdict
from types import MappingProxyType

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, sessionmaker

from autoheal.contracts import Transaction
from autoheal.core.config import Settings
from autoheal.core.reproducibility import canonical_json, stable_id
from autoheal.core.resources import evaluate
from autoheal.features import Config, Vector, definitions, signature
from autoheal.features.dataset import Plan
from autoheal.features.history import History
from autoheal.ingestion.records import fingerprint

from .ingest import instant, now, transaction, verified_run
from .ledger import DatasetRow, DefinitionRow, Line, Run, SnapshotRow
from .models import TransactionRow


def definition(c: Config) -> DefinitionRow:
    if c.feedback:
        raise ValueError("feedback disabled")
    schema = [asdict(d) for d in definitions(c)]
    return DefinitionRow(
        version=signature(c),
        schema_digest=stable_id(schema),
        spec=dict(features=schema, config=c.model_dump(mode="json"), codec="ordered-zlib-v1"),
    )


def identity(run: Run, plan: Plan, c: Config) -> str:
    return stable_id(
        [
            run.id,
            run.dataset,
            run.checksum,
            run.prefix,
            signature(c),
            definition(c).schema_digest,
            plan.model_dump(mode="json"),
            "availability-v1/features-only",
        ]
    )


def encode(dataset: str, v: Vector, c: Config) -> tuple[bytes, str]:
    v.validate(c)
    values = list(v.values.values())
    digest = stable_id(
        [
            dataset,
            v.event_id,
            v.version,
            v.sequence,
            v.event_at.isoformat(),
            v.decision_at.isoformat(),
            values,
        ]
    )
    return zlib.compress(canonical_json(values).encode()), digest


def decode(row: SnapshotRow, tx: Transaction, c: Config) -> Vector:
    decoder = zlib.decompressobj()
    block = decoder.decompress(row.payload, 65536)
    if (
        not decoder.eof
        or decoder.unused_data
        or row.event_id != tx.event_id
        or instant(row.cutoff) != tx.arrival_at
    ):
        raise ValueError("snapshot framing")
    values = json.loads(block)
    if not isinstance(values, list):
        raise ValueError("snapshot type")
    data = dict(zip((d.name for d in definitions(c)), values, strict=True))
    v = Vector(
        tx.event_id, row.sequence, tx.event_at, tx.arrival_at, signature(c), MappingProxyType(data)
    )
    if encode(row.dataset_id, v, c)[1] != row.digest:
        raise ValueError("snapshot mismatch")
    return v


def read(s: Session, key: str, event_id: str, c: Config) -> Vector:
    data = s.get_one(DatasetRow, key)
    run = s.get_one(Run, data.run_id)
    spec = s.get_one(DefinitionRow, data.version)
    plan = Plan.model_validate_json(canonical_json(data.plan))
    if (
        data.status != "features_only"
        or data.version != signature(c)
        or data.source != run.checksum
        or spec.spec != definition(c).spec
        or spec.schema_digest != definition(c).schema_digest
        or identity(run, plan, c) != key
    ):
        raise ValueError("dataset incompatible")
    t = transaction(s.get_one(TransactionRow, event_id))
    return decode(s.get_one(SnapshotRow, (key, event_id)), t, c)


def materialize(
    factory: sessionmaker[Session], run_id: str, c: Config, plan: Plan, settings: Settings
) -> str:
    if not evaluate(settings, "dataset").permitted:
        raise RuntimeError("resources")
    spec = definition(c)
    with factory.begin() as s:
        run = verified_run(s, run_id, "transactions")
        key = identity(run, plan, c)
        s.execute(
            insert(DefinitionRow)
            .values(version=spec.version, schema_digest=spec.schema_digest, spec=spec.spec)
            .on_conflict_do_nothing()
        )
        stored = s.get_one(DefinitionRow, spec.version)
        if stored.spec != spec.spec or stored.schema_digest != spec.schema_digest:
            raise ValueError("feature conflict")
        s.execute(
            insert(DatasetRow)
            .values(
                id=key,
                run_id=run_id,
                source=run.checksum,
                version=spec.version,
                plan=plan.model_dump(mode="json"),
                created=now(s),
                samples=0,
                status="building",
            )
            .on_conflict_do_nothing()
        )
        count = s.scalar(
            select(func.count())
            .select_from(Line)
            .join(TransactionRow, TransactionRow.event_id == Line.event_id)
            .where(Line.run_id == run_id, Line.classification == "accepted")
        )
        if count != run.position or count > c.max_events:
            raise ValueError("incomplete lineage")
        source_checksum = run.checksum
        expected = run.position
    history = History(c)
    offset = 0
    while True:
        if not evaluate(settings, "dataset").permitted:
            raise RuntimeError("resources")
        with factory.begin() as s:
            data = s.get_one(DatasetRow, key, with_for_update=True)
            if (
                data.run_id != run_id
                or data.source != source_checksum
                or data.version != spec.version
                or data.plan != plan.model_dump(mode="json")
                or data.status == "blocked"
            ):
                raise ValueError("dataset conflict")
            query = (
                select(TransactionRow, Line.ordinal, Line.digest)
                .join(Line, Line.event_id == TransactionRow.event_id)
                .where(
                    Line.run_id == run_id,
                    Line.classification == "accepted",
                    TransactionRow.arrival_at < plan.boundaries[4],
                )
                .order_by(TransactionRow.arrival_at, Line.ordinal)
                .offset(offset)
                .limit(settings.batch_size)
            )
            group = s.execute(query).all()
            if not group:
                if not offset or offset > expected or data.samples != offset:
                    raise ValueError("membership mismatch")
                data.status = "features_only"
                return key
            stamp = now(s)
            for raw, ordinal, digest in group:
                t = transaction(raw)
                plan.stage(t.arrival_at)
                if digest != fingerprint(t):
                    raise ValueError("domain mismatch")
                v = history.push(t, ordinal - 1)
                payload, checksum = encode(key, v, c)
                prior = s.get(SnapshotRow, (key, t.event_id))
                if prior:
                    if decode(prior, t, c) != v:
                        raise ValueError("non-deterministic replay")
                elif data.status == "building":
                    s.add(
                        SnapshotRow(
                            dataset_id=key,
                            event_id=t.event_id,
                            sequence=v.sequence,
                            cutoff=v.decision_at,
                            computed=stamp,
                            payload=payload,
                            digest=checksum,
                        )
                    )
                    data.samples += 1
                else:
                    raise ValueError("missing member")
            offset += len(group)
