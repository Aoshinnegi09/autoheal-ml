"""Private-pipe operator entry point. Inspection never provisions or migrates."""

import hashlib
import json
import os
import re
import shutil
import stat
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import psutil
from pydantic import SecretStr
from sqlalchemy import Connection

from autoheal.core.config import ROOT, Settings
from autoheal.core.reproducibility import file_checksum

from . import database

ROOT_DIGEST = "c35756e99d1eb08aa0e15ec925e20abbc6f6e9fe1d7ad603553ceef0506b1ef4"
PYTHON_PIN = "6f95b6ad5629c8976b64ef0b8d3a06d48882afea8ae812d455bd6bed772605dc"


def admit(ram: int, disk: int) -> None:
    if (
        min(ram, psutil.virtual_memory().available // 1048576) < 1536
        or min(disk, shutil.disk_usage(ROOT).free // 1048576) < 2048
    ):
        raise PermissionError("resource admission")


def preflight() -> None:
    executable = Path(sys.executable)
    if (
        hashlib.sha256(str(ROOT).encode()).hexdigest() != ROOT_DIGEST
        or Path.cwd() != ROOT
        or executable != ROOT / ".venv/bin/python"
        or not sys.flags.isolated
        or sys.version_info[:3] != (3, 11, 18)
        or file_checksum(executable) != PYTHON_PIN
        or any(k.startswith(("PG", "AUTOHEAL_", "LD_", "PYTHON")) for k in os.environ)
    ):
        raise PermissionError("operator context")


def settings(raw: bytes) -> Settings:
    if len(raw) > 512 or not raw.endswith(b"\n") or any(b < 32 or b == 127 for b in raw[:-1]):
        raise PermissionError("private transport")
    return Settings(db_password=SecretStr(raw[:-1].decode("utf8")), db_pool_size=1, db_timeout=3)


def inspect_target(conn: Connection) -> dict[str, Any]:
    conn.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
    conn.exec_driver_sql("SET LOCAL search_path TO pg_catalog, pg_temp")
    conn.exec_driver_sql("SET LOCAL statement_timeout='2500ms'")
    conn.exec_driver_sql("SET LOCAL lock_timeout='1000ms'")
    observed = conn.exec_driver_sql(
        "SELECT current_database(),current_user,session_user,d.oid,pg_get_userbyid(d.datdba),system_identifier::text,current_setting('server_version_num'),current_setting('TimeZone'),current_setting('transaction_read_only'),current_setting('transaction_isolation'),current_setting('statement_timeout'),current_setting('lock_timeout') FROM pg_database d CROSS JOIN pg_control_system() WHERE d.datname=current_database()"
    ).one()
    if (
        tuple(observed)
        != (
            "autoheal",
            "autoheal",
            "autoheal",
            16384,
            "autoheal",
            "7722070494469959718",
            "170012",
            "UTC",
            "on",
            "repeatable read",
            "2500ms",
            "1s",
        )
        or conn.exec_driver_sql("SELECT 1").scalar_one() != 1
    ):
        raise ValueError("identity")
    tables = (
        conn.exec_driver_sql(
            "SELECT relname FROM pg_class WHERE relnamespace='public'::regnamespace AND relkind IN ('r','p','f','v','m') ORDER BY relname LIMIT 14"
        )
        .scalars()
        .all()
    )
    if (
        tables != ["alembic_version", "outcomes", "transactions"]
        or conn.exec_driver_sql("SELECT version_num FROM public.alembic_version").scalar_one()
        != "p2_initial"
    ):
        raise ValueError("inventory")
    counts = conn.exec_driver_sql(
        "SELECT (SELECT count(*) FROM public.transactions),(SELECT count(*) FROM public.outcomes)"
    ).one()
    if tuple(counts) != (0, 0):
        raise ValueError("contents changed")
    return dict(
        identity=list(observed),
        revision="p2_initial",
        tables=tables,
        counts=list(counts),
        select_one=True,
    )


def execute(mode: str, ram: int, disk: int, digest: str) -> None:
    preflight()
    admit(ram, disk)
    if mode not in ("check", "inspect", "serve") or (
        mode == "serve" and not re.fullmatch("[0-9a-f]{64}", digest)
    ):
        raise PermissionError
    if not stat.S_ISFIFO(os.fstat(sys.stdin.fileno()).st_mode):
        raise PermissionError
    config = settings(sys.stdin.buffer.read(513))
    if mode == "check":
        if config.db_password != SecretStr("dummy!$&'|<>:+=% example Ω"):
            raise PermissionError
        print("dummy transport OK")
    elif mode == "inspect":
        with database(config) as engine, engine.connect() as conn:
            print(json.dumps(inspect_target(conn)))
    else:
        import uvicorn

        from autoheal.backend.durable import postgres_demo
        from autoheal.backend.http import Grant

        grant = Grant(
            subject="local-review",
            expires=datetime.now(UTC) + timedelta(minutes=30),
            scopes=frozenset({"read"}),
        )
        with postgres_demo(
            config, {digest: grant}, windows_ram_mib=ram, windows_disk_mib=disk
        ) as app:
            uvicorn.run(
                app,
                host="127.0.0.1",
                port=8000,
                workers=1,
                access_log=False,
                proxy_headers=False,
                ws="none",
                log_level="critical",
            )


def main() -> int:
    try:
        mode, ram, disk, *extra = sys.argv[1:]
        execute(mode, int(ram), int(disk), extra[0] if extra else "")
        return 0
    except Exception:
        print("Operator refused or unavailable. No automatic retry.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
