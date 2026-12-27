"""Scenario injection is separate from scoring, gates and routing."""

from datetime import datetime, timedelta
from random import Random
from time import perf_counter

from autoheal.backend.demo import demo
from autoheal.backend.service import Service
from autoheal.backend.store import Feedback, records
from autoheal.contracts import Outcome, Transaction
from autoheal.core.reproducibility import stable_id
from autoheal.monitoring.engine import assess, freeze, log
from autoheal.monitoring.recovery import admit, decide, retrain
from autoheal.monitoring.simulation import feed
from autoheal.monitoring.stats import Policy, Report

from .controller import DEFAULT_STRATEGY, Strategy, current, preflight, rollback, start
from .research import counterfactual, strategies, temporal
from .traffic import finish, snapshot


def prepare(ram: int, disk: int, config: Strategy = DEFAULT_STRATEGY) -> Service:
    admit(ram, disk)
    p = Policy()
    s = demo()
    s.maturity = timedelta(hours=1)
    freeze(s, feed(s, p, "C", 0, 64, 58))
    for i in (1, 2):
        investigation = assess(s, feed(s, p, "C", i, 64, 58))
    incident = investigation["incident_id"]
    val = feed(s, p, "C", 3, 50, 58)
    v = retrain(s, incident, val, ram, disk)
    decide(s, incident, v, feed(s, p, "C", 4, 100, 58), staged=True)
    start(s, v, config)
    return s


def cohort(s: Service, route: Report, n: int, reverse: bool, seed: int) -> Service:
    worker = snapshot(s, route)
    day = datetime.fromisoformat(route["at"]).replace(
        hour=0, minute=0, second=0, microsecond=0
    ) + timedelta(days=35)
    predicted = day + timedelta(minutes=15)
    worker.clock = lambda: predicted
    rng = Random(seed)
    amounts = list(range(n))
    rng.shuffle(amounts)
    txs = []
    preds = []
    for i, j in enumerate(amounts):
        t = day + timedelta(seconds=i)
        txs.append(
            Transaction(
                event_id=f"release_{route['revision']}_{i}",
                account_id=f"a{i}",
                merchant_id=f"m{i % 5}",
                amount_minor=100 + int((j + rng.random()) * 99000 / n),
                category="retail",
                channel="web",
                event_at=t,
                arrival_at=t,
            )
        )
    for offset in range(0, n, 32):
        preds.extend(worker.predict(txs[offset : offset + 32], "release", f"batch_{offset}"))
    receipt = predicted + timedelta(minutes=20)
    worker.clock = lambda: receipt
    labels = [
        Feedback(
            prediction_id=p.prediction_id,
            outcome=Outcome(
                event_id=t.event_id,
                fraud=t.amount_minor > 69000 if reverse else t.amount_minor < 31000,
                observed_at=predicted,
                available_at=receipt,
            ),
        )
        for t, p in zip(txs, preds, strict=True)
    ]
    for offset in range(0, n, 32):
        worker.feedback_batch(labels[offset : offset + 32], "release", f"labels_{offset}")
    at = predicted + worker.maturity
    s.clock = worker.clock = lambda: at
    return worker


def simulate(case: str, ram: int, disk: int, seed: int = 60) -> tuple[Service, Report]:
    if case not in tuple("GHIJKLM"):
        raise ValueError("unknown case")
    tick = perf_counter()
    s = prepare(ram, disk)
    route = current(s)
    static = []
    duration = None
    interrupted = 0
    if case == "J":
        s.artifacts[route["candidate"]["digest"]] += b"damaged"
    while route["state"] in ("SHADOW", "CANARY", "ACTIVE", "ROLLED_BACK"):
        admit(ram, disk)
        stage = route["state"]
        reverse = (case == "H" and stage == "CANARY") or (
            case in ("I", "L", "M") and stage in ("ACTIVE", "ROLLED_BACK")
        )
        n = (
            (40 if case == "K" else 480 if route["allocation"] < 50 else 300)
            if stage == "CANARY"
            else 120
        )
        checked = preflight(s, route)
        if checked == route:
            worker = cohort(s, route, n, reverse, seed + route["revision"])
            static.append(counterfactual(worker, route))
            route = finish(s, route, worker)
        else:
            route = checked
        if route["state"] == "ROLLBACK_PENDING":
            if case == "L":
                s.artifacts[route["incumbent"]["digest"]] = b"unavailable"
            t = perf_counter()
            if case == "M":
                for side in ("before", "after"):
                    try:
                        rollback(s, route, interrupt=side)
                    except InterruptedError:
                        interrupted += 1
            done = rollback(s, route)
            duration = (perf_counter() - t) * 1000
            if case == "M" and rollback(s, route) != done:
                raise RuntimeError("reconciliation")
            route = done
    with s.store.transaction() as rows:
        history = records(rows, "release")
    result = dict(
        scenario=case,
        simulation_id=stable_id(["release-v1", case, seed, route["release_id"]]),
        seed=seed,
        release_id=route["release_id"],
        incident_id=route["incident_id"],
        state=route["state"],
        active_model=route["active"],
        elapsed_s=perf_counter() - tick,
        healthy_reference=route["reference"],
        previous=route["previous"],
        model_id=route["model_id"],
        exposed_after_failure=next(
            (r["evidence"]["n"] for r in history if r["state"] == "ROLLBACK_PENDING"), None
        ),
        detection_s=next(
            (r["evidence"]["delay_s"] for r in history if r["state"] == "ROLLBACK_PENDING"), None
        ),
        verification_delay_s=(
            datetime.fromisoformat(route["at"]) - datetime.fromisoformat(history[-2]["at"])
        ).total_seconds()
        if route["state"] in ("ROLLBACK_VERIFIED", "UNRESOLVED")
        else None,
        rollback_ms=duration,
        interruptions=interrupted,
        rollback_count=sum(r["state"] == "ROLLED_BACK" for r in history),
        stages=[r["evidence"] for r in history if "stage" in r.get("evidence", {})],
        timeline=[
            {
                k: r[k]
                for k in ("event_id", "at", "state", "revision", "allocation", "active", "reason")
            }
            for r in history
        ],
    )
    comparison = strategies(s, static, result)
    log(s, "strategy", comparison)
    result["comparison"] = comparison
    if case == "G":
        admit(ram, disk)
        result["temporal"] = temporal(s)
        log(s, "temporal", result["temporal"])
    result["elapsed_s"] = perf_counter() - tick
    log(s, "simulation", result)
    return s, result
