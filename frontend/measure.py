"""Local HTTP timing using the acceptance runner's isolated listener."""

import hashlib
import secrets
import sys
from time import perf_counter

from acceptance import API, admit, owned, request


def measure() -> None:
    ram, disk = admit()
    token = secrets.token_urlsafe(32)
    command = [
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
    start = perf_counter()
    with owned(command, 18000):
        request(18000, "/health/ready")
        print("ready ms", round(1000 * (perf_counter() - start), 2))
        event = dict(
            account_id="a1",
            merchant_id="m1",
            amount_minor=92000,
            category="retail",
            channel="web",
            arrival_at="2024-01-01T00:00:00Z",
            event_at="2024-01-01T00:00:00Z",
        )
        for path in [
            "/health/live",
            API + "system/status",
            API + "predictions",
            API + "predictions/batch",
        ]:
            samples = []
            for index in range(22):
                body = None
                if path.endswith("predictions"):
                    body = dict(event, event_id=f"s{index}")
                if path.endswith("batch"):
                    body = {
                        "transactions": [dict(event, event_id=f"b{index}_{i}") for i in range(2)]
                    }
                start = perf_counter()
                request(18000, path, token if path.startswith(API) else None, body)
                samples.append(1000 * (perf_counter() - start))
            times = sorted(samples[2:])
            print(path, "p50/p95 ms", round(times[9], 3), round(times[18], 3))


if __name__ == "__main__":
    measure()
