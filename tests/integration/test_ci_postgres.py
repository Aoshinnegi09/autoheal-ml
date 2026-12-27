"""Hosted service only. No operator settings, Docker Compose or local fallback."""

import json
import os
import re
import secrets
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import SecretStr
from sqlalchemy import Connection, Engine
from test_postgres import _durable, _journal, _migrations, _records

from autoheal.backend.durable import fingerprint, reopen
from autoheal.backend.store import PostgresDemo
from autoheal.core.config import Settings
from autoheal.db import database, sessions


def service() -> tuple[str, int]:
    cid = os.environ.get("PG_SERVICE_ID", "")
    port = int(os.environ.get("PG_SERVICE_PORT", "0"))
    if not (
        os.getenv("GITHUB_ACTIONS") == "true"
        and os.getenv("RUNNER_ENVIRONMENT") == "github-hosted"
        and os.getenv("RUNNER_OS") == "Linux"
        and os.getenv("GITHUB_RUN_ID", "").isdigit()
        and re.fullmatch("[0-9a-f]{64}", cid)
        and 1024 < port < 65536
        and port not in (5432, 55432)
        and not any(
            k.startswith(("PGHOST", "PGSERVICE", "AUTOHEAL_DB_", "DOCKER_HOST", "DOCKER_CONTEXT"))
            for k in os.environ
        )
    ):
        raise RuntimeError("Hosted service required")

    def inspect(template: str) -> str:
        return subprocess.check_output(
            ["docker", "inspect", "--format", template, cid], timeout=10, text=True
        ).strip()

    if (
        inspect("{{.Config.Image}} {{.State.Health.Status}}") != "postgres:17 healthy"
        or inspect('{{(index (index .NetworkSettings.Ports "5432/tcp") 0).HostPort}}') != str(port)
        or inspect('{{index .Config.Labels "com.docker.compose.project"}}')
        not in ("", "<no value>")
    ):
        raise RuntimeError("Unexpected service")
    return cid, port


def target(name: str, password: str) -> Settings:
    _, port = service()
    if not re.fullmatch("autoheal_test_[a-f0-9]{16}", name):
        raise RuntimeError("Invalid disposable database")
    return Settings(
        environment="ci",
        mode="test",
        db_user="autoheal_ci",
        db_name="autoheal_ci",
        db_host="127.0.0.1",
        db_test_name=name,
        db_password=SecretStr(password),
        db_port=port,
        db_pool_size=2,
    )


def journal(engine: Engine, name: str, oid: int, cluster: str) -> PostgresDemo:
    class Hosted(PostgresDemo):
        def verify(self, conn: Connection) -> None:
            conn.exec_driver_sql("SET LOCAL search_path TO pg_catalog, public, pg_temp")
            check(conn, name, oid, cluster)
            if (
                conn.exec_driver_sql("SELECT version_num FROM public.alembic_version").scalar_one()
                != "p6_backend"
            ):
                raise RuntimeError("Unexpected migration head")

    return Hosted(sessions(engine), name, oid)


def check(conn: Connection, name: str, oid: int, cluster: str) -> None:
    row = conn.exec_driver_sql(
        "SELECT current_database(),current_user,session_user,d.oid,pg_get_userbyid(d.datdba),"
        "system_identifier::text,current_setting('server_version_num')::int/10000,current_setting('TimeZone'),"
        "current_setting('transaction_isolation') FROM pg_catalog.pg_database d CROSS JOIN pg_catalog.pg_control_system() WHERE d.datname=current_database()"
    ).one()
    if (
        oid <= 16384
        or cluster == "7722070494469959718"
        or tuple(row)
        != (
            name,
            "autoheal_ci",
            "autoheal_ci",
            oid,
            "autoheal_ci",
            cluster,
            17,
            "UTC",
            "read committed",
        )
    ):
        raise RuntimeError("Wrong CI database")


def snapshot(engine: Engine, name: str, oid: int, cluster: str) -> str:
    restored, _ = reopen(journal(engine, name, oid, cluster))
    return json.dumps(fingerprint(restored), sort_keys=True)


def test_hosted_postgres(tmp_path: Path) -> None:
    if os.getenv("AUTOHEAL_HOSTED_TEST") != "1":
        pytest.skip("Hosted job only")
    cid, _ = service()
    name = "autoheal_test_" + secrets.token_hex(8)
    password = secrets.token_hex(32)
    settings = target(name, password)

    def socket(sql: str) -> str:
        return subprocess.run(
            [
                "docker",
                "exec",
                "-i",
                cid,
                "psql",
                "-XqAt",
                "-v",
                "ON_ERROR_STOP=1",
                "-U",
                "autoheal_ci",
                "-d",
                "autoheal_ci",
            ],
            input=sql,
            text=True,
            capture_output=True,
            check=True,
            timeout=20,
        ).stdout.strip()

    cluster = socket(
        "SELECT system_identifier FROM pg_control_system() WHERE current_user='autoheal_ci' AND current_database()='autoheal_ci' AND current_setting('server_version_num')::int/10000=17;"
    )
    if not cluster.isdigit() or cluster == "7722070494469959718":
        raise RuntimeError("Unexpected cluster")
    oid = int(
        socket(
            f"ALTER ROLE autoheal_ci PASSWORD '{password}';\nCREATE DATABASE {name};\nSELECT oid FROM pg_database WHERE datname='{name}';"
        )
    )
    with database(settings, testing=True) as engine:
        with engine.connect() as conn:
            check(conn, name, oid, cluster)
            _migrations(conn)
        _records(engine, settings)
        _durable(engine, settings, tmp_path)
        _journal(engine, name, oid, 2, lambda: journal(engine, name, oid, cluster))
        expected = snapshot(engine, name, oid, cluster)
    child = subprocess.run(
        [sys.executable, __file__, name, str(oid), cluster],
        input=password,
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )
    assert child.stdout.strip() == expected


if __name__ == "__main__":
    _, db, identity, pin = sys.argv
    with database(target(db, sys.stdin.read(65)), testing=True) as fresh:
        print(snapshot(fresh, db, int(identity), pin))
