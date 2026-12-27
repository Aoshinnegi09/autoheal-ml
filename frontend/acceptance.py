"""WSL loopback acceptance runner. Run from repo root with the project venv."""

import argparse
import hashlib
import http.client
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import quote

import psutil

HOST = "127.0.0.1"
API = "/api/v1/"
ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "frontend"
NODE = UI / ".tools/node-v24.24.0-linux-x64/bin/node"


def admit(retries=2):
    command = "[math]::Floor((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024);[math]::Floor((Get-PSDrive C).Free/1MB)"
    ram, disk = map(
        int,
        subprocess.check_output(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command], timeout=15
        ).split(),
    )
    linux = psutil.virtual_memory().available // 2**20
    space = shutil.disk_usage(ROOT).free // 2**20
    print("Admission MiB Windows/Ubuntu", ram, disk, linux, space, flush=True)
    if min(disk, space) >= 2048 and min(ram, linux) < 1536 and retries:
        time.sleep(25)
        return admit(retries - 1)
    if min(ram, linux) < 1536 or min(disk, space) < 2048:
        raise SystemExit("Resource gate blocked")
    return str(ram), str(disk)


def request(port, path, token=None, body=None, status=200):
    c = http.client.HTTPConnection(HOST, port, timeout=7)
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    try:
        c.request(
            "POST" if body is not None else "GET",
            path,
            None if body is None else json.dumps(body),
            headers,
        )
        r = c.getresponse()
        if r.status != status or r.getheader("content-type") != "application/json":
            raise RuntimeError(f"{path.split('?')[0]} expected {status}, got {r.status}")
        return json.loads(r.read())
    finally:
        c.close()


@contextmanager
def owned(args, port):
    with socket.socket() as test:
        test.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        test.bind((HOST, port))
    child = subprocess.Popen(
        args, cwd=UI, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    try:
        for _ in range(900):
            if child.poll() is not None:
                raise RuntimeError(f"Launcher exited on {port}")
            with socket.socket() as check:
                if check.connect_ex((HOST, port)) == 0:
                    if not any(
                        c.laddr.ip == HOST and c.laddr.port == port and c.status == "LISTEN"
                        for c in psutil.Process(child.pid).net_connections("inet")
                    ):
                        raise RuntimeError("Listener ownership mismatch")
                    yield
                    return
            time.sleep(0.2)
        raise TimeoutError("Service startup")
    finally:
        child.stdin.close()
        if port == 18000 and child.poll() is None:
            child.terminate()
        try:
            child.wait(timeout=8)
        except subprocess.TimeoutExpired:
            child.terminate()
            child.wait(timeout=10)


def writable(api):
    at = "2024-01-01T00:00:00Z"
    tx = dict(
        event_id="sample1",
        account_id="a1",
        merchant_id="m1",
        amount_minor=92000,
        category="retail",
        channel="web",
        arrival_at=at,
        event_at=at,
    )
    for bad in [
        {},
        dict(tx, amount_minor=0),
        dict(tx, amount_minor=-1),
        dict(tx, event_at="invalid"),
        dict(tx, arrival_at="2023-12-31T00:00:00Z"),
    ]:
        api("predictions", bad, 422)
    result = api("predictions", tx)
    assert result == api("predictions", tx)
    api("predictions", dict(tx, amount_minor=3), 409)
    batch = api(
        "predictions/batch",
        {"transactions": [dict(tx, event_id="sample2"), dict(tx, event_id="sample3")]},
    )
    assert len(batch) == 2 and api("metrics/summary")["pending"] == 3
    outcome = dict(
        event_id=tx["event_id"],
        observed_at="2024-01-02T00:00:00Z",
        available_at="2024-01-03T00:00:00Z",
        fraud=True,
        revision=1,
        source="review",
    )
    feedback = dict(prediction_id=result["prediction_id"], outcome=outcome)
    api(
        "feedback",
        dict(
            feedback,
            outcome=dict(outcome, available_at=(datetime.now(UTC) + timedelta(days=1)).isoformat()),
        ),
        422,
    )
    assert api("feedback", feedback)["revision"] == 1
    first = api("metrics/summary")
    assert first["mature"] == 1 and first["pending"] == 2
    api("feedback", dict(feedback, outcome=dict(outcome, fraud=False)), 409)
    outcome.update(revision=2, fraud=False, available_at="2024-01-04T00:00:00Z")
    assert api("feedback", feedback)["revision"] == 2
    last = api("metrics/summary")
    assert last["mature"] == 1 and last["metrics"] != first["metrics"]
    events = [x["event"] for x in api("audit-events")["records"]]
    assert events.count("Feedback") == 2
    print(
        "Prediction",
        result["version"],
        result["score"],
        result["threshold"],
        result["risk"],
        "mature/pending",
        last["mature"],
        last["pending"],
        events,
        flush=True,
    )


def inspect_case(api, case):
    s = api("simulations")["records"][-1]
    assert s["scenario"] == case
    api("predictions", {}, 403)
    print(case, s.get("state"), s.get("action"), s.get("cause"), s["elapsed_s"], flush=True)
    for path in [
        "monitoring/summary",
        "monitoring/performance",
        "incidents",
        "recovery/history",
        "recovery/candidates",
    ]:
        api(path)
    if case in "GHIJKLM":
        r = api("releases/current")
        assert r["state"] == s["state"]
        if case == "M":
            assert s["interruptions"] == 2 and s["rollback_count"] == 1
        if case != "I":
            return
        assert s["previous"] == s["active_model"] != s["model_id"]
        assert [x["state"] for x in s["timeline"]] == [
            "SHADOW",
            "CANARY",
            "CANARY",
            "ACTIVE",
            "ROLLBACK_PENDING",
            "ROLLED_BACK",
            "ROLLBACK_VERIFIED",
        ]
        assert [x["allocation"] for x in s["timeline"][:4]] == [0, 25, 50, 100]
        assert [x["passed"] for x in s["stages"]] == [True, True, True, False, True]
        assert api("rollback/status")["active"] == s["previous"]
        for step in s["timeline"]:
            replay = api(
                "recovery/replay/" + s["incident_id"] + "?at=" + quote(step["at"], safe="")
            )
            expected = max(x["revision"] for x in s["timeline"] if x["at"] == step["at"])
            assert replay["routing"]["revision"] == expected
        assert api("comparisons/strategies") == s["comparison"]
        print(
            "routing",
            [
                (x["configured_pct"], x["observed_pct"], x["effective"]["mature"])
                for x in s["stages"]
            ],
            flush=True,
        )
        print(
            "active gates",
            s["stages"][-2]["gates"],
            "restore gates",
            s["stages"][-1]["gates"],
            flush=True,
        )
        assert r["incumbent"]["digest"] != r["candidate"]["digest"]
        assert len(api("rollback/history")["records"]) == 3
        assert len(api("deployment/canary")["records"]) == 2
        assert api("audit-events")["records"]
        print(
            "release",
            s["exposed_after_failure"],
            s["rollback_ms"],
            s["verification_delay_s"],
            s["stages"][-1]["effective"]["metrics"],
            flush=True,
        )


def run(case, browser):
    ram, disk = admit()
    if case == "layout":
        with owned([NODE, "acceptance-preview.mjs"], 15173):
            script = subprocess.check_output(
                ["wslpath", "-w", str(UI / "layout.cjs")], text=True
            ).strip()
            subprocess.run(["node.exe", script, "--preview"], timeout=180, check=True)
        return
    token = secrets.token_urlsafe(32)
    args = [
        sys.executable,
        "-m",
        "autoheal.backend",
        "--demo",
        "--port",
        "18000",
        "--windows-ram-mib",
        ram,
        "--windows-disk-mib",
        disk,
        "--token-sha256",
        hashlib.sha256(token.encode()).hexdigest(),
    ]
    if case != "write":
        args += ["--scenario", case]
    with owned(args, 18000):
        request(18000, "/health/live")
        request(18000, "/health/ready", status=503 if case == "L" else 200)
        request(18000, API + "system/status", status=401)
        request(18000, API + "system/status", secrets.token_urlsafe(32), status=401)

        def api(path, body=None, status=200):
            return request(18000, API + path, token, body, status)

        status = api("system/status")
        assert status["demo"] and status["storage"] == "Memory"
        assert api("models")["records"] and api("experiments")["records"]
        if case == "write":
            writable(api)
        else:
            inspect_case(api, case)
        if browser:
            admit()
            with owned([NODE, "acceptance-preview.mjs"], 15173):
                assert request(15173, API + "system/status", token) == api("system/status")
                script = subprocess.check_output(
                    ["wslpath", "-w", str(UI / "connected.cjs")], text=True
                ).strip()
                subprocess.run(
                    ["node.exe", script, case], input=token.encode(), timeout=130, check=True
                )
    print(case, "finished", flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    parser = argparse.ArgumentParser()
    parser.add_argument("cases", nargs="+", choices=["layout", "write", *list("ABCDEFGHIJKLM")])
    parser.add_argument("--browser", action="store_true")
    options = parser.parse_args()
    for k in [
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
        "GOMAXPROCS",
        "RAYON_NUM_THREADS",
    ]:
        os.environ[k] = "1"
    for case in options.cases:
        run(case, options.browser)
