"""Point-in-time evidence, actual model recovery, and protected API contracts."""

import os
import platform
import shutil
from collections.abc import Iterator
from datetime import timedelta
from hashlib import sha256

import psutil
import pytest
from test_backend import call, grants

from autoheal.backend.demo import demo
from autoheal.backend.http import create_app
from autoheal.backend.registry import Version
from autoheal.backend.service import Fault, Service, items
from autoheal.backend.store import Change, Decision, Entry, Feedback, Memory
from autoheal.ml.lifecycle import State
from autoheal.monitoring.engine import assess, freeze, move, records
from autoheal.monitoring.recovery import WORKER, admit, claim, decide, retrain, verify
from autoheal.monitoring.simulation import BASE, Scenario, feed, simulate
from autoheal.monitoring.stats import Policy, Report, categorical, compare, holm, numeric
from autoheal.monitoring.windows import performance, window

P = Policy()
API = "/api/v1/"


@pytest.fixture(scope="module")
def host() -> Iterator[tuple[int, int]]:
    if (
        "microsoft" in platform.release().lower()
        and not {"WINDOWS_RAM_MIB", "WINDOWS_DISK_MIB"} <= os.environ.keys()
    ):
        pytest.skip("Fresh Windows resource measurements required")
    ram = int(os.getenv("WINDOWS_RAM_MIB", str(psutil.virtual_memory().available // 2**20)))
    disk = int(os.getenv("WINDOWS_DISK_MIB", str(shutil.disk_usage(".").free // 2**20)))
    admit(ram, disk)
    # Research guards consume the admitted host readings via the environment.
    # WSL requires supplied Windows measurements. Native runners are their own host.
    with pytest.MonkeyPatch.context() as readings:
        readings.setenv("WINDOWS_RAM_MIB", str(ram))
        readings.setenv("WINDOWS_DISK_MIB", str(disk))
        yield ram, disk


def test_psi_support_and_bins() -> None:
    x = [1] * 60 + [None] * 5
    r = numeric(x, x, P)
    assert r["psi"] == 0 and r["ks"] == 0 and r["p"] is None
    shifted = numeric(x, [0, 2] * 32 + [float("nan")], P)
    assert shifted["counts"] == [[0, 60, 0, 5], [32, 0, 32, 1]]
    assert sum(shifted["contributions"]) == pytest.approx(shifted["psi"])
    assert shifted["psi"] > 0.25 and shifted["outside_rate"] == 1
    assert numeric([], x, P)["psi"] is None
    assert numeric([1], [2], P)["p"] is None
    assert numeric([None], [1], P)["ks"] is None
    assert numeric([2] * 60, [100] * 60, P)["edges"] == [2, 2]
    assert categorical([], ["a"])["js_bits"] is None
    assert categorical(["a"] * 60, ["a"] * 59 + ["b"])["p"] is None
    assert categorical(["a"] * 60, ["b"] * 60)["js_bits"] == pytest.approx(1)
    with pytest.raises(ValueError):
        Policy(features=("made_up",))


def test_holm_effect_and_prediction_shift() -> None:
    assert holm(dict(a=0.01, b=0.02, c=0.04)) == pytest.approx(dict(a=0.03, b=0.04, c=0.04))
    x = [dict(amount_minor=i + 1, score=i / 200) for i in range(60)]
    y = [dict(amount_minor=i + 1, score=0.6 + i / 200) for i in range(60)]
    r = compare(x, y, Policy(features=("amount_minor",)))
    assert r["score"]["ks"] == 1 and r["score"]["significant"] and r["score"]["practical"]
    assert r["score"]["wasserstein"] == pytest.approx(0.6)
    assert not r["amount_minor"]["practical"]
    assert (
        compare(x, y[:5], Policy(features=("amount_minor",)))["score"]["severity"] == "insufficient"
    )
    assert performance([False] * 5, [0.3] * 5, 0.5, P)["roc_auc"] is None


def test_chronology_revisions_and_tampering(host: tuple[int, int]) -> None:
    s = demo()
    s.maturity = timedelta(hours=1)
    original = feed(s, P, "A", 0, 64, 58)
    freeze(s, original)
    with pytest.raises(Fault, match="locked"):
        freeze(s, original)
    end = BASE + timedelta(minutes=30)
    assert window(s, P, BASE, end, end).meta["missing"] == 64
    with pytest.raises(ValueError):
        window(s, P, BASE, end, s.clock() + timedelta(seconds=1))
    cutoff = s.clock()
    with s.store.transaction() as rows:
        f = items(rows, Feedback)[0]
    s.clock = lambda: cutoff + timedelta(minutes=1)
    revision = f.model_copy(
        update={
            "outcome": f.outcome.model_copy(update={"revision": 2, "fraud": not f.outcome.fraud})
        }
    )
    s.feedback(revision, "simulation", "revision")
    assert window(s, P, BASE, end, cutoff).meta == original.meta
    changed = window(s, P, BASE, end, s.clock())
    assert changed.meta["positive"] != original.meta["positive"] and changed.meta["revisions"] == 1
    assert window(s, P, BASE, end, s.clock(), limit=4).meta["n"] == 4
    w = feed(s, P, "A", 1, 64, 58)
    s.artifacts[next(iter(s.artifacts))] = b"bad"
    result = assess(s, w)
    assert result["cause"] == "artifact_failure" and result["action"] == "BLOCK_RETRAINING"
    assert assess(s, w) == result
    w.meta["mature"] = 10000
    with pytest.raises(ValueError, match="altered"):
        assess(s, w)


@pytest.mark.parametrize(
    ("case", "cause", "action"),
    [
        ("A", "stable", "OBSERVE"),
        ("B", "input_shift", "INVESTIGATE"),
        ("D", "quality_failure", "BLOCK_RETRAINING"),
        ("E", "feedback_delay", "WAIT_FOR_LABELS"),
    ],
)
def test_controls(host: tuple[int, int], case: Scenario, cause: str, action: str) -> None:
    s, r = simulate(case, *host)
    assert r["cause"] == cause and r["action"] == action and r["training_ms"] is None
    with s.store.transaction() as rows:
        latest = records(rows, "evaluation")[-1]
        assert r["incident_count"] == int(case != "A")
        if case == "D":
            assert latest["quality"]["issues"]["invalid_amount"] == 7
        if case == "E":
            assert r["before"] == {} and latest["current"]["missing"] == 64
        if case == "B":
            assert (
                latest["ranked"] == ["channel"]
                and latest["features"]["channel"]["unseen_rate"] == 1
            )
    with pytest.raises(Fault, match="ineligible"):
        claim(s, "unrelated")


@pytest.fixture(scope="module")
def recovered(host: tuple[int, int]) -> tuple[Service, Report]:
    return simulate("C", *host)


def test_end_to_end(recovered: tuple[Service, Report], host: tuple[int, int]) -> None:
    s, r = recovered
    assert r["state"] == "RECOVERED" and r["incident_count"] == 1
    assert r["after"]["cost_per_event"] < r["before"]["cost_per_event"]
    with s.store.transaction() as rows:
        events = records(rows, "transition")
        assert [e["sequence"] for e in events] == list(range(1, len(events) + 1))
        assert [e["at"] for e in events] == sorted(e["at"] for e in events)
        assert [e["streak"] for e in records(rows, "evaluation")] == [1, 2]
        assert all(Entry.model_validate_json(row.model_dump_json()) == row for row in rows)
        first, child = items(rows, Version)
        assert child.parent == child.rollback_to == first.model_id
        assert s.selected(child.model_id) and s.champion(rows) is None
        candidate = records(rows, "candidate")[0]
        assert all(candidate["gates"].values()) and candidate["cost_benefit_interval"][0] > 0
        step = next(e for e in events if e["state"] == "EVALUATING")
        assert step["train"]["at"] < step["validation"]["start"] < candidate["window"]["start"]
        assert candidate["window"]["at"] < events[-1]["post"]["start"]
        assert len(items(rows, Decision)) == 442
    with pytest.raises(Fault, match="attempt_limit"):
        claim(s, events[0]["incident_id"])
    with pytest.raises(Fault, match="invalid_transition"):
        move(s, events[0]["incident_id"], "RETRAINING", "retry")
    _, again = simulate("C", *host)
    for key in ("simulation_id", "reference", "before", "after", "recovered"):
        assert again[key] == r[key]


def test_rejection(host: tuple[int, int]) -> None:
    s, r = simulate("F", *host)
    assert r["state"] == "CANDIDATE_REJECTED" and "cost" in r["reasons"]
    with s.store.transaction() as rows:
        v = items(rows, Version)[-1]
        assert items(rows, Change)[-1].state == State.REJECTED and v.parent == r["active_model"]
        assert records(rows, "candidate")[0]["cost_benefit_interval"][1] < 0
    with pytest.raises(Fault, match="inactive"):
        s.select_demo(v.model_id)


def test_blocked_worker_and_holdout(host: tuple[int, int]) -> None:
    with pytest.raises(Fault, match="resource"):
        admit(1535, host[1])
    with pytest.raises(Fault, match="ineligible"):
        claim(Service(Memory()), "x")
    s = demo()
    s.maturity = timedelta(hours=1)
    freeze(s, feed(s, P, "A", 0, 64, 58))
    first = assess(s, feed(s, P, "C", 1, 64, 58))
    assert first["action"] == "INVESTIGATE"
    report = assess(s, feed(s, P, "C", 2, 64, 58))
    key = report["incident_id"]
    val = feed(s, P, "C", 3, 50, 58)
    with WORKER, pytest.raises(Fault, match="busy"):
        retrain(s, key, val, *host)
    v = retrain(s, key, val, *host)
    with pytest.raises(Fault, match="cooldown"):
        claim(s, key)
    with pytest.raises(Fault, match="evaluation_required"):
        s.select_demo(v.model_id)
    blocked = decide(s, key, v, val)
    assert blocked["verdict"] == "blocked" and "independent" in blocked["reasons"]
    with pytest.raises(Fault, match="consumed"):
        decide(s, key, v, val)
    with pytest.raises(Fault, match="blocked"):
        verify(s, key, val)


def test_monitor_api(recovered: tuple[Service, Report]) -> None:
    s, r = recovered
    auth = grants()
    app = create_app(s, grants=auth)
    with s.store.transaction() as rows:
        expected = records(rows, "evaluation")[-1]
    meta = expected["current"]
    body = {k: meta[k] for k in ("start", "end", "at")}
    url = API + "monitoring/evaluate"
    assert call(app, url, body)[0] == 403
    key = sha256(b"unit").hexdigest()
    auth[key] = auth[key].model_copy(update={"scopes": frozenset(("read", "monitor"))})
    assert call(app, url, body) == call(app, url, body) == (200, expected)
    assert call(app, url, dict(body, start=body["end"]))[0] == 422
    incident = "incidents/" + expected["incident_id"]
    for path in [
        "monitoring/" + p
        for p in ("summary", "history", "features", "predictions", "quality", "performance")
    ] + [
        "incidents",
        incident,
        incident + "/timeline",
        "recovery/status",
        "recovery/history",
        "recovery/candidates",
        "recovery/candidates/" + r["active_model"],
        "simulations/" + r["simulation_id"],
    ]:
        code, result = call(app, API + path)
        assert code == 200 and "account_id" not in str(result), path
    assert call(app, API + "incidents/" + "0" * 64)[0] == 404
    closed = create_app(grants=auth)
    assert call(closed, url, body)[0] == 403
    assert call(closed, API + "monitoring/summary")[0] == 404


def test_cli_evidence(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], host: tuple[int, int]
) -> None:
    import json
    import sys

    from autoheal.monitoring.__main__ import main

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "monitor",
            "--demo",
            "--windows-ram-mib",
            str(host[0]),
            "--windows-disk-mib",
            str(host[1]),
            "--case",
            "D",
        ],
    )
    main()
    data = json.loads(capsys.readouterr().out)
    assert data["result"]["blocked"] == 1 and not data["candidate"]
    assert data["transition"][-1]["state"] == "RETRAINING_BLOCKED"
    assert len(data["evaluation"]) == 2 and data["result"]["training_ms"] is None


def test_incomplete_windows_and_invalid_references(host: tuple[int, int]) -> None:
    s = demo()
    s.maturity = timedelta(hours=1)
    ref = feed(s, P, "A", 0, 64, 58)
    end = BASE + timedelta(minutes=30)
    empty = window(s, P, BASE - timedelta(hours=2), BASE, BASE)
    with pytest.raises(Fault, match="untrusted"):
        freeze(s, empty)
    with pytest.raises(Fault, match="reference_required"):
        assess(s, ref)
    freeze(s, ref)
    with pytest.raises(Fault, match="incompatible"):
        assess(s, ref)
    s.clock = lambda: end + timedelta(days=3)
    stale = window(s, P, BASE, end, s.clock())
    assert stale.meta["issues"] == {"stale": 1}
    assert (
        assess(s, window(s, P, end + timedelta(hours=2), s.clock(), s.clock()))["cause"]
        == "insufficient"
    )
    s.maturity = timedelta(days=10)
    assert window(s, P, BASE, end, s.clock()).meta["immature"] == 64


def test_failed_training_preserves_model(
    host: tuple[int, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    from autoheal.monitoring import recovery

    s = demo()
    s.maturity = timedelta(hours=1)
    ref = feed(s, P, "A", 0, 64, 58)
    freeze(s, ref)
    assess(s, feed(s, P, "C", 1, 64, 58))
    decision = assess(s, feed(s, P, "C", 2, 64, 58))
    val = feed(s, P, "C", 3, 50, 58)

    def interrupt(*args: object) -> None:
        raise RuntimeError("interrupted")

    monkeypatch.setattr(recovery, "fit", interrupt)
    with pytest.raises(RuntimeError, match="interrupted"):
        retrain(s, decision["incident_id"], val, *host)
    assert not WORKER.locked() and s.selected(ref.meta["model_id"])
    with s.store.transaction() as rows:
        assert records(rows, "transition")[-1]["state"] == "FAILED"
        assert len(items(rows, Version)) == 1 and not records(rows, "candidate")
