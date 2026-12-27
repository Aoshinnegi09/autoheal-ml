"""The generator alone knows the injected fault. The monitor receives journal evidence."""

from datetime import UTC, datetime, timedelta
from random import Random
from time import perf_counter
from typing import Literal

from autoheal.backend.demo import demo
from autoheal.backend.service import Service
from autoheal.backend.store import Feedback
from autoheal.contracts import Outcome, Transaction
from autoheal.core.reproducibility import stable_id
from autoheal.ingestion.records import Rejection, parse

from .engine import assess, freeze, log, records
from .recovery import admit, decide, retrain, verify
from .stats import Policy, Report
from .windows import Window, window

BASE = datetime(2025, 1, 1, 0, tzinfo=UTC)
Scenario = Literal["A", "B", "C", "D", "E", "F"]


def feed(s: Service, p: Policy, scenario: Scenario, index: int, n: int, seed: int) -> Window:
    start = BASE + timedelta(days=7 * index)
    end = start + timedelta(minutes=30)
    at = end + timedelta(hours=1)
    rng = Random(seed + index)
    order = list(range(n))
    rng.shuffle(order)
    txs = []
    labels = []
    s.clock = lambda: end - timedelta(seconds=1)
    for i, j in enumerate(order):
        t = start + timedelta(seconds=10 * i)
        amount = 100 + int((j + rng.random()) * 99000 / n)
        raw = dict(
            event_id=f"w{index}_{i}",
            account_id=f"a{i % 20}",
            merchant_id=f"m{i % 5}",
            category="retail",
            amount_minor=amount,
            currency="INR",
            schema_version=1,
            channel="pos" if scenario == "B" and index else "web",
            event_at=t,
            arrival_at=t,
        )
        if scenario == "D" and index and i % 10 == 0:
            raw["amount_minor"] = -1
        try:
            tx = parse("transactions", raw)
        except Rejection as exc:
            log(s, "quarantine", dict(reason=exc.reason.value, identity=stable_id(raw["event_id"])))
            continue
        assert isinstance(tx, Transaction)
        txs.append(tx)
        changed = index > 0 and (scenario == "C" or (scenario == "F" and index < 4))
        labels.append(amount < 31000 if changed else amount > 69000)
    predictions = []
    for offset in range(0, len(txs), 32):
        predictions.extend(
            s.predict(txs[offset : offset + 32], "simulation", f"batch{index}_{offset}")
        )
    s.clock = lambda: at
    if not (index and scenario == "E"):
        feedback = [
            Feedback(
                prediction_id=z.prediction_id,
                outcome=Outcome(
                    event_id=t.event_id,
                    fraud=y,
                    observed_at=end,
                    available_at=end + timedelta(minutes=15),
                ),
            )
            for z, t, y in zip(predictions, txs, labels, strict=True)
        ]
        for offset in range(0, len(feedback), 32):
            s.feedback_batch(
                feedback[offset : offset + 32], "simulation", f"outcome{index}_{offset}"
            )
    return window(s, p, start, end, at)


def simulate(case: Scenario, ram: int, disk: int, seed: int = 58) -> tuple[Service, Report]:
    admit(ram, disk)
    tick = perf_counter()
    p = Policy()
    s = demo()
    s.maturity = timedelta(hours=1)
    ref = feed(s, p, case, 0, 64, seed)
    freeze(s, ref)
    for index in (1, 2):
        admit(ram, disk)
        current = feed(s, p, case, index, 64, seed)
        decision = assess(s, current)
    incident = decision["incident_id"]
    candidate: Report = {}
    if decision["action"] == "REQUEST_RETRAINING":
        admit(ram, disk)
        val = feed(s, p, case, 3, 50, seed)
        v = retrain(s, incident, val, ram, disk)
        admit(ram, disk)
        test = feed(s, p, case, 4, 100, seed)
        candidate = decide(s, incident, v, test)
        if candidate["verdict"] == "eligible":
            admit(ram, disk)
            post = feed(s, p, case, 5, 100, seed)
            verify(s, incident, post)
    with s.store.transaction() as rows:
        timeline = records(rows, "transition")
        active, _ = s.bundle(rows)
    states = [r["state"] for r in timeline]

    def duration(left: str, right: str) -> float | None:
        times = {e["state"]: datetime.fromisoformat(e["at"]) for e in reversed(timeline)}
        return (
            (times[right] - times[left]).total_seconds()
            if left in times and right in times
            else None
        )

    report = dict(
        simulation_id=stable_id(["v1", case, seed, ref.meta["dataset"], p.model_dump(mode="json")]),
        scenario=case,
        seed=seed,
        active_model=active.model_id,
        event_clock="synthetic_utc",
        wall_clock="perf_counter_seconds",
        maturity_s=s.maturity.total_seconds(),
        reference_id=ref.meta["window_id"],
        cause=decision["cause"],
        signals=decision["signals"],
        action=decision["action"],
        state=states[-1] if states else None,
        incident_count=states.count("DETECTED"),
        rejected=states.count("CANDIDATE_REJECTED"),
        recovered=states.count("RECOVERED"),
        blocked=int("RETRAINING_BLOCKED" in states),
        false_alerts=int(case == "A" and bool(states)),
        unnecessary_retraining=int(case not in ("C", "F") and "RETRAINING" in states),
        detection_s=(
            datetime.fromisoformat(timeline[0]["at"]) - (BASE + timedelta(days=7))
        ).total_seconds()
        if timeline
        else None,
        investigation_s=duration("DETECTED", "INVESTIGATING"),
        recovery_s=duration("DETECTED", "RECOVERED"),
        reference=ref.meta["performance"],
        before=current.meta["performance"],
        after=timeline[-1].get("post", {}).get("performance") if timeline else None,
        training_ms=next((e["training_ms"] for e in timeline if "training_ms" in e), None),
        evaluation_ms=candidate.get("evaluation_ms"),
        candidate=candidate.get("verdict"),
        reasons=candidate.get("reasons"),
        elapsed_s=perf_counter() - tick,
    )
    log(s, "simulation", report)
    return s, report
