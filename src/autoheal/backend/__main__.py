"""Explicit loopback-only demo launcher. No database, token files or production mode."""

import argparse
import os
import re
import secrets
import shutil
import socket
import subprocess
from datetime import UTC, datetime, timedelta
from hashlib import sha256

import psutil


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", required=True, action="store_true")
    parser.add_argument("--windows-ram-mib", required=True, type=int)
    parser.add_argument("--windows-disk-mib", required=True, type=int)
    credentials = parser.add_mutually_exclusive_group(required=True)
    credentials.add_argument("--token-sha256")
    credentials.add_argument("--copy-new-token", action="store_true")
    parser.add_argument("--scenario", choices=list("ABCDEFGHIJKLM"))
    parser.add_argument("--port", type=int, choices=(8000, 18000), default=8000)
    args = parser.parse_args()
    if not args.copy_new_token and not re.fullmatch("[0-9a-f]{64}", args.token_sha256):
        parser.error("Expected a SHA-256 digest")
    if (
        min(args.windows_ram_mib, psutil.virtual_memory().available // 2**20) < 1536
        or min(args.windows_disk_mib, shutil.disk_usage(".").free // 2**20) < 2048
    ):
        parser.error("Resource admission failed")
    for key in (
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
    ):
        os.environ[key] = "1"
    import uvicorn

    from .demo import demo
    from .http import Grant, create_app

    if args.scenario and args.scenario in "GHIJKLM":
        from autoheal.release.lab import simulate as release

        service, _ = release(args.scenario, args.windows_ram_mib, args.windows_disk_mib)
    elif args.scenario:
        from autoheal.monitoring.simulation import simulate

        service, _ = simulate(args.scenario, args.windows_ram_mib, args.windows_disk_mib)
    else:
        service = demo()
    grant = Grant(
        subject="local-demo",
        expires=datetime.now(UTC) + timedelta(minutes=30),
        scopes=frozenset(
            ("read",)
            if args.scenario and args.scenario in "GHIJKLM"
            else ("read", "monitor")
            if args.scenario
            else ("read", "predict", "feedback")
        ),
    )
    # Reserve the exact loopback address before handing out any new credential.
    with socket.socket() as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(("127.0.0.1", args.port))
        digest = args.token_sha256
        if args.copy_new_token:
            token = secrets.token_urlsafe(32).encode("ascii")
            digest = sha256(token).hexdigest()
            subprocess.run(
                ["/mnt/c/Windows/System32/clip.exe"],
                input=token,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=True,
            )
            del token
            print("New demo token copied. Paste once in Connect, then clear the clipboard.")
        app = create_app(service, grants={digest: grant})
        config = uvicorn.Config(
            app,
            host="127.0.0.1",
            port=args.port,
            workers=1,
            access_log=False,
            proxy_headers=False,
            ws="none",
        )
        uvicorn.Server(config).run(sockets=[listener])


if __name__ == "__main__":
    main()
