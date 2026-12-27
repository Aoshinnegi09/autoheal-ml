"""Isolated release worker, transactional retries and historical views."""

import json
import sys
from datetime import datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import Engine
from test_backend import call, grants
from test_durable import adapter
from test_durable import offline as offline
from test_monitoring import host as host

from autoheal.backend.http import create_app
from autoheal.backend.registry import Version
from autoheal.backend.service import Fault, Service, items
from autoheal.backend.store import Decision, Entry, Feedback, Memory, records
from autoheal.features.history import History
from autoheal.release.__main__ import main
from autoheal.release.api import replay
from autoheal.release.controller import (
    Strategy,
    assigned,
    current,
    preflight,
    rollback,
    start,
)
from autoheal.release.lab import cohort, prepare, simulate
from autoheal.release.traffic import finish, observations, snapshot

Result = tuple[Service, dict[str, Any]]


@pytest.fixture(scope="module")
def restored(host: tuple[int, int]) -> Result:
    return simulate("I", *host)


def test_sticky_buckets() -> None:
    with pytest.raises(ValueError):
        Strategy(stages=(25, 5))
    route = dict(release_id="0" * 64, strategy=Strategy(stages=(5, 10, 25, 50)).model_dump())
    seen: set[str] = set()
    for pct in (0, 5, 10, 25, 50, 100):
        active = {str(i) for i in range(500) if assigned(dict(route, allocation=pct), str(i))}
        assert seen <= active
        if pct > 0:
            assert len(active) > len(seen)
        seen = active
    assert len(seen) == 500


def test_shadow_and_stale_revision(host: tuple[int, int]) -> None:
    s = prepare(*host)
    route = current(s)
    with s.store.transaction() as rows:
        first, v = items(rows, Version)
        assert s.bundle(rows)[0] == first and s.champion(rows) is None
        model = s.bundle(rows, v.model_id)[1]
    assert start(s, v) == route
    with pytest.raises(Fault, match="release_exists"):
        start(s, v, Strategy(stages=(10,)))
    with pytest.raises(Fault, match="demo_only"):
        start(Service(Memory()), v)
    with pytest.raises(Fault, match="managed"):
        s.select_demo(v.model_id)
    w = cohort(s, route, 120, False, 61)
    with w.store.transaction() as rows:
        batch = items(rows, Decision)
        assert (
            len(batch) == len(items(rows, Feedback)) == len({x.tx.event_id for x in batch}) == 120
        )
        assert all(x.result.model_id == first.model_id for x in batch)
        h = History()
        scores = model.score([h.push(x.tx, i) for i, x in enumerate(batch)])
        assert scores == pytest.approx([x.shadow_score for x in batch])
    assert w.predict([batch[0].tx], "release", "retry") == [batch[0].result]
    assert all(
        x["target"] is None for x in observations(w, route, s.clock() - timedelta(minutes=59))
    )
    with pytest.raises(Fault, match="future"):
        observations(w, route, s.clock() + timedelta(seconds=1))
    next_route = finish(s, route, w)
    assert next_route["state"] == "CANARY" and next_route["allocation"] == 25
    with pytest.raises(Fault, match="stale"):
        finish(s, route, w)
    with pytest.raises(Fault, match="stale"):
        snapshot(s, route)
    with pytest.raises(Fault, match="no_rollback"):
        rollback(s, next_route)
    s.artifacts[v.artifact] = b"changed"
    assert preflight(s, next_route)["state"] == "REJECTED"
    assert s.selected(first.model_id)


@pytest.mark.parametrize(
    ("case", "state"),
    [
        ("H", "CANARY_FAILED"),
        ("J", "REJECTED"),
        ("K", "HOLD"),
        ("L", "MANUAL_INTERVENTION"),
        ("M", "ROLLBACK_VERIFIED"),
    ],
)
def test_failure_modes(host: tuple[int, int], case: str, state: str) -> None:
    s, r = simulate(case, *host)
    assert r["state"] == state
    stage = r["stages"][-1]
    if case == "J":
        assert (
            stage["errors"] == 120
            and stage["effective"]["mature"] == 120
            and stage["challenger"]["n"] == 120
            and stage["challenger"]["mature"] == 0
            and stage["observed_pct"] == 0
            and not stage["challenger"]["metrics"]
        )
    if case == "K":
        assert not stage["supported"] and stage["challenger"]["mature"] < 100
    if case == "H":
        assert stage["supported"] and not stage["passed"]
    if case == "L":
        assert r["active_model"] is None and not r["rollback_count"]
        with pytest.raises(Fault, match="manual"), s.store.transaction() as rows:
            s.bundle(rows)
    else:
        assert s.selected(r["previous"])
    if case == "M":
        assert r["interruptions"] == 2 and r["rollback_count"] == 1


def test_cli_activation(
    host: tuple[int, int], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "release",
            "--demo",
            "--windows-ram-mib",
            str(host[0]),
            "--windows-disk-mib",
            str(host[1]),
            "--case",
            "G",
        ],
    )
    main()
    result = json.loads(capsys.readouterr().out)
    assert result["state"] == "RECOVERY_VERIFIED" and result["active_model"] == result["model_id"]
    assert [x["configured_pct"] for x in result["stages"]] == [0, 25, 50, 100]
    assert all(x["passed"] for x in result["stages"])
    for m in result["stages"][1:3]:
        assert m["challenger"]["mature"] >= 100 and m["incumbent"]["mature"] >= 100
        assert m["observed_pct"] == pytest.approx(100 * m["challenger"]["n"] / m["n"])
    comparison = result["comparison"]
    assert (
        comparison["intelligent"] == comparison["scheduled"]
        and comparison["static"]["attempts"] == 0
    )
    assert comparison["n"] == 342 + sum(x["n"] for x in result["stages"])
    probe = result["temporal"]["results"]
    assert (
        len(probe) == 8
        and not next(x for x in probe if x["hour"] == 12 and x["model"] == "original")["eligible"]
    )


def test_rollback_replay(restored: Result) -> None:
    s, r = restored
    assert r["state"] == "ROLLBACK_VERIFIED" and r["rollback_count"] == 1
    assert r["exposed_after_failure"] == 120 and r["verification_delay_s"] > 0
    with s.store.transaction() as rows:
        routes = records(rows, "release")
        assert [x["revision"] for x in routes] == list(range(1, len(routes) + 1))
        assert all(Entry.model_validate_json(e.model_dump_json()) == e for e in rows)
        first = records(rows, "exposures")[0]["observations"][0]
        assert s.bundle(rows)[0].model_id == r["previous"]
        pending = next(x for x in routes if x["state"] == "ROLLBACK_PENDING")
        assert records(rows, "transition")[-1]["state"] == "RECOVERED"
    assert rollback(s, pending)["state"] == "ROLLED_BACK"
    for _ in range(3):
        assert rollback(s, pending)["state"] == "ROLLED_BACK"
        assert current(s) == routes[-1]
    with s.store.transaction() as rows:
        assert records(rows, "release") == routes
    with pytest.raises(Fault, match="stale"):
        rollback(s, dict(pending, previous="0" * 64))
    cutoff = datetime.fromisoformat(first["predicted"])
    past = replay(s, r["incident_id"], cutoff)
    assert past.routing == routes[0] and past.cohorts[0]["mature"] == 0
    assert len(past.cohorts) == 1 and past.cohorts[0]["pending"] == 120
    assert all(datetime.fromisoformat(e["at"]) <= cutoff for e in past.events)
    assert current(s) == routes[-1]
    with pytest.raises(Fault, match="future"):
        replay(s, r["incident_id"], s.clock() + timedelta(seconds=1))
    with pytest.raises(Fault, match="unknown"):
        replay(s, "0" * 64, s.clock())
    with pytest.raises(Fault, match="terminal"):
        preflight(s, current(s))


def test_release_contracts(restored: Result) -> None:
    s, r = restored
    app = create_app(s, grants=grants())
    base = "/api/v1/"
    assert call(app, base + "releases/current", token="invalid")[0] == 401
    for path in (
        "releases",
        "releases/current",
        "releases/history",
        "releases/" + r["release_id"],
        "releases/" + r["release_id"] + "/timeline",
        "deployment/summary",
        "deployment/shadow",
        "deployment/canary",
        "deployment/routing",
        "rollback/history",
        "rollback/status",
        "recovery/replay/" + r["incident_id"],
        "simulations",
        "simulations/" + r["simulation_id"] + "/results",
        "comparisons/strategies",
    ):
        status, data = call(app, base + path)
        assert status == 200 and "account_id" not in str(data) and "bundle_json" not in str(data), (
            path
        )
    assert call(app, base + "releases/history?limit=1")[1]["next_cursor"] == 1
    assert call(app, base + "releases/history?limit=21")[0] == 422
    assert call(app, base + "models/champion")[0] == 503
    empty = create_app(grants=grants())
    assert call(empty, base + "releases/current")[0] == 404
    assert call(empty, base + "comparisons/strategies")[0] == 404


def test_restored_pointer_can_still_fail(restored: Result) -> None:
    from autoheal.backend.store import Observation

    original, summary = restored
    fork = Memory(demo=True)
    with original.store.transaction() as rows:
        for row in rows:
            fork.rows.append(row)
            if (
                isinstance(row.payload, Observation)
                and row.payload.kind == "release"
                and row.payload.data["state"] == "ROLLED_BACK"
            ):
                break
    isolated = Service(fork, maturity=original.maturity)
    restored_map = current(isolated)
    assert restored_map["active"] == summary["previous"]
    # Keep the inverted fraud relationship so the old model still fails.
    worker = cohort(isolated, restored_map, 120, False, 71)
    result = finish(isolated, restored_map, worker)
    assert result["state"] == "UNRESOLVED" and result["active"] is None
    assert current(original)["state"] == "ROLLBACK_VERIFIED"


def test_sql_checkpoint_replay(restored: Result, offline: Engine) -> None:
    from autoheal.backend.durable import reopen, validate

    s, report = restored
    reopen(adapter(offline), initialize=s)
    recovered, header = reopen(adapter(offline))
    assert header.scenario == "I" and recovered.maturity == s.maturity
    with pytest.raises(PermissionError), recovered.store.transaction(True):
        pass
    assert current(recovered) == current(s)
    assert current(recovered)["active"] == report["previous"]
    app = create_app(recovered, grants=grants())
    assert call(app, "/api/v1/monitoring/summary")[0] == 200
    assert call(app, "/api/v1/rollback/status")[1]["active"] == report["previous"]
    with recovered.store.transaction() as rows:
        route = records(rows, "release")[-1]
        route["evidence"]["passed"] = False
        with pytest.raises(ValueError, match="unverified rollback"):
            validate(recovered, rows)
        route["revision"] = 99
        with pytest.raises(ValueError, match="release history"):
            validate(recovered, rows)
