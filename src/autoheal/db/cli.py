"""Offline validation and explicitly authorized development operations."""

import argparse
import json
import os
import re
import stat
import sys
from datetime import timedelta
from pathlib import Path
from typing import Any

from pydantic import SecretStr
from sqlalchemy import Connection, event, select
from sqlalchemy.orm import Session

from autoheal.core.config import Settings
from autoheal.core.reproducibility import stable_id
from autoheal.core.resources import evaluate

from . import database, sessions
from .ingest import Job, Repository, chunks, instant, now
from .ledger import DatasetRow, Line, Receipt, Report, Run, TransitionRow

ACTIONS = (
    "validate",
    "start",
    "resume",
    "status",
    "batches",
    "quality",
    "quarantine",
    "dataset",
    "eligibility",
    "model",
)


def inspect_state(s: Session, action: str, key: str, after: int = 0) -> dict[str, Any]:
    if not re.fullmatch("[a-f0-9]{64}", key) or after < 0:
        raise ValueError("identity")
    if action == "model":
        last = s.scalars(
            select(TransitionRow)
            .filter_by(model_id=key)
            .order_by(TransitionRow.sequence.desc())
            .limit(1)
        ).one()
        return dict(model=key, state=last.state, sequence=last.sequence)
    if action == "eligibility":
        from autoheal.features import Config

        from .ledger import DefinitionRow, SupervisionRow
        from .supervision import verify

        attestation = s.get(SupervisionRow, key)
        if attestation:
            version = s.get_one(DatasetRow, attestation.dataset_id).version
            cfg = s.get_one(DefinitionRow, version).spec["config"]
            return verify(s, key, Config.model_validate_json(json.dumps(cfg)))
    if action in ("dataset", "eligibility"):
        d = s.get_one(DatasetRow, key)
        return dict(
            dataset=key,
            run=d.run_id,
            version=d.version,
            samples=d.samples,
            status=d.status,
            training_eligible=False,
            reason="supervision_not_attested",
        )
    r = s.get_one(Run, key)
    if action == "quality":
        q = s.get_one(Report, key)
        if q.digest != stable_id(q.evidence):
            raise ValueError("quality digest")
        return q.evidence
    if action == "quarantine":
        rows = s.scalars(
            select(Line)
            .where(
                Line.run_id == key,
                Line.classification == "rejected",
                Line.ordinal > after,
                Line.processed >= now(s) - timedelta(days=30),
            )
            .order_by(Line.ordinal)
            .limit(100)
        )
        return dict(
            run=key,
            entries=[dict(ordinal=x.ordinal, reason=x.reason, retryable=x.retryable) for x in rows],
        )
    if action == "batches":
        batches = s.scalars(
            select(Receipt)
            .where(Receipt.run_id == key, Receipt.sequence > after)
            .order_by(Receipt.sequence)
            .limit(100)
        )
        return dict(
            run=key,
            batches=[
                dict(sequence=b.sequence, first=b.first, last=b.last, digest=b.digest)
                for b in batches
            ],
        )
    return dict(
        run=key,
        status=r.status,
        checkpoint=r.position,
        stale=bool(r.expires and instant(r.expires) <= now(s)),
        accepted=r.accepted,
        duplicates=r.duplicates,
        rejected=r.rejected,
        conflicts=r.conflicts,
        quality=r.quality,
        recoveries=r.recoveries,
        failure=r.failure,
    )


def verify_target(conn: Connection) -> None:
    row = conn.exec_driver_sql(
        "SELECT current_database(), current_user, system_identifier::text, current_setting('server_version_num')::int, (SELECT version_num FROM public.alembic_version) FROM pg_catalog.pg_control_system()"
    ).one()
    if tuple(row) != ("autoheal", "autoheal", "7722070494469959718", 170012, "p6_backend"):
        raise ValueError("unexpected target")
    conn.exec_driver_sql("SET LOCAL search_path TO pg_catalog, public")


def execute(args: argparse.Namespace) -> dict[str, Any]:
    job = None
    settings = Settings(db_password=None)
    if args.action in ("validate", "start", "resume"):
        with args.job.open("rb") as stream:
            job = Job.model_validate_json(stream.read(4097))
            if stream.tell() > 4096:
                raise ValueError("job size")
        if args.action == "validate":
            valid = invalid = 0
            for batch in chunks(job, args.source, settings):
                valid += sum(i.record is not None for i in batch)
                invalid += sum(i.reason is not None for i in batch)
            return dict(run=job.key, parsed=valid, invalid=invalid, scope="syntax_only")
    if not args.authorized or args.action in ("start", "resume") and not args.write:
        raise PermissionError
    if (
        (
            settings.environment,
            settings.mode,
            settings.db_host,
            settings.db_port,
            settings.db_name,
            settings.db_user,
        )
        != ("local", "manual-approval", "127.0.0.1", 55432, "autoheal", "autoheal")
        or any(k.startswith("PG") for k in os.environ)
        or not evaluate(settings, "dataset").permitted
    ):
        raise PermissionError
    if args.action in ("start", "resume"):
        if not job or not args.source or (args.action == "resume" and args.id != job.key):
            raise ValueError("invalid source or identity")
        job.manifest.verify(args.source)
    elif not args.id or not re.fullmatch("[a-f0-9]{64}", args.id) or args.after < 0:
        raise ValueError("identity required")
    if sys.stdin.isatty() or not stat.S_ISFIFO(os.fstat(sys.stdin.fileno()).st_mode):
        raise PermissionError
    raw = sys.stdin.buffer.readline(513)
    if not raw.endswith(b"\n") or len(raw) > 512:
        raise PermissionError
    config = Settings.model_validate(
        settings.model_dump() | {"db_password": SecretStr(raw.rstrip(b"\r\n").decode())}
    )
    with database(config) as engine:

        def check(conn: Connection) -> None:
            if job is None:
                conn.exec_driver_sql("SET TRANSACTION READ ONLY")
            verify_target(conn)

        event.listen(engine, "begin", check)
        factory = sessions(engine)
        if job:
            if args.action == "resume" and not args.id:
                raise ValueError("resume requires id")
            key = Repository(factory, config).process(
                job, args.source, resume_id=args.id if args.action == "resume" else None
            )
            return dict(run=key)
        with factory.begin() as s:
            return inspect_state(s, args.action, args.id, args.after)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=ACTIONS)
    p.add_argument("--job", type=Path, help="Job JSON, no credentials")
    p.add_argument("--source", type=Path)
    p.add_argument("--id")
    p.add_argument("--after", default=0, type=int)
    p.add_argument("--json", action="store_true")
    p.add_argument(
        "--authorized", action="store_true", help="only after explicit live authorization"
    )
    p.add_argument("--write", action="store_true", help="requires separate ingestion authorization")
    args = p.parse_args(argv)
    try:
        result = execute(args)
        print(
            json.dumps(result) if args.json else "\n".join(f"{k} = {v}" for k, v in result.items())
        )
        return 1 if result.get("invalid") else 0
    except PermissionError:
        print('{"error":"authorization_or_target"}', file=sys.stderr)
        return 3
    except Exception:
        print('{"error":"operation_failed"}', file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
