"""One attempt per isolated demonstration. No operational activation."""

import shutil
from datetime import datetime
from hashlib import sha256
from threading import Lock
from time import perf_counter

import numpy as np
import psutil
from threadpoolctl import threadpool_limits  # type: ignore[import-untyped]

from autoheal.backend.registry import Run, Version, load, pack
from autoheal.backend.service import Fault, Service, items
from autoheal.backend.store import Change
from autoheal.core.reproducibility import stable_id
from autoheal.features import DEFAULT
from autoheal.ml.lifecycle import Evidence, State
from autoheal.ml.models import Recipe, fit
from autoheal.ml.temporal import Fold

from .engine import advance, move, records, save
from .stats import Policy, Report
from .windows import Window, performance, reconstruct, window

WORKER = Lock()


def admit(ram: int, disk: int) -> None:
    if (
        min(ram, psutil.virtual_memory().available // 2**20) < 1536
        or min(disk, shutil.disk_usage(".").free // 2**20) < 2048
    ):
        raise Fault(503, "resource_gate")


def claim(s: Service, incident: str) -> tuple[Report, Run]:
    with s.store.transaction(True) as rows:
        timeline = records(rows, "transition")
        reports = records(rows, "evaluation")
        if (
            not s.store.demo
            or not reports
            or reports[-1]["action"] != "REQUEST_RETRAINING"
            or reports[-1]["incident_id"] != incident
        ):
            raise Fault(403, "ineligible")
        last = reports[-1]
        attempts = [e for e in timeline if e["state"] == "RETRAINING"]
        if attempts:
            elapsed = (s.clock() - datetime.fromisoformat(attempts[-1]["at"])).total_seconds()
            raise Fault(
                409,
                "cooldown"
                if elapsed < last["current"]["policy"]["cooldown_s"]
                else "attempt_limit",
            )
        v, _ = s.bundle(rows)
        if v.model_id != last["current"]["model_id"] or records(rows, "quarantine"):
            raise Fault(409, "unsafe_source")
        parent = next(x for x in items(rows, Run) if x.run_id == v.run_id)
        advance(
            s, rows, incident, "RETRAINING", "TRAIN_CANDIDATE", evidence=last["investigation_id"]
        )
        return last, parent


def paired(test: Window, old: list[float], new: list[float], p: Policy, threshold: float) -> Report:
    y = [bool(e.target) for e in test.examples]
    a, b = [performance(y, x, threshold, p) for x in (old, new)]
    # Resample accounts as units, preserving prediction pairs.
    groups: dict[str, list[int]] = {}
    for i, e in enumerate(test.examples):
        groups.setdefault(e.tx.account_id, []).append(i)

    def cost(t: bool, z: float) -> int:
        return p.fn_minor if t and z < threshold else p.fp_minor if not t and z >= threshold else 0

    deltas = [cost(t, u) - cost(t, v) for t, u, v in zip(y, old, new, strict=True)]
    blocks = list(groups.values())
    rng = np.random.default_rng(58)
    draws = []
    recall_deltas = []
    for _ in range(300):
        idx = [i for j in rng.integers(len(blocks), size=len(blocks)) for i in blocks[j]]
        draws.append(sum(deltas[i] for i in idx) / len(idx))
        positive = [i for i in idx if y[i]]
        if positive:
            recall_deltas.append(
                sum(int(new[i] >= threshold) - int(old[i] >= threshold) for i in positive)
                / len(positive)
            )
    return dict(
        incumbent=a,
        challenger=b,
        accounts=len(groups),
        recall_gain_interval=np.quantile(recall_deltas, [0.025, 0.975]).tolist()
        if len(recall_deltas) >= 285
        else None,
        cost_benefit_interval=np.quantile(draws, [0.025, 0.975]).tolist(),
    )


def retrain(s: Service, incident: str, validation: Window, ram: int, disk: int) -> Version:
    admit(ram, disk)
    if not WORKER.acquire(blocking=False):
        raise Fault(409, "busy")
    try:
        last, parent = claim(s, incident)
        try:
            with threadpool_limits(limits=1):
                return train(s, incident, last, parent, validation)
        except Exception:
            move(s, incident, "FAILED", "training_failure")
            raise
    finally:
        WORKER.release()


def train(s: Service, incident: str, last: Report, parent: Run, val: Window) -> Version:
    val = reconstruct(s, val)
    ref = last["reference"]
    current = last["current"]
    p = Policy.model_validate(ref["policy"])
    split = datetime.fromisoformat(val.meta["start"])
    at = datetime.fromisoformat(current["at"])
    start = datetime.fromisoformat(ref["end"])
    if (
        val.meta["policy"] != ref["policy"]
        or val.meta["at"] != s.clock().isoformat()
        or not val.meta["supported"]
        or val.meta["issues"]
        or split <= at
        or val.meta["model_id"] != ref["model_id"]
    ):
        raise Fault(409, "invalid_validation")
    cohort = window(s, p, start, datetime.fromisoformat(current["end"]), at)
    if cohort.meta["issues"] or not cohort.meta["supported"]:
        raise Fault(409, "training_quality")
    fold = Fold(
        start,
        split,
        datetime.fromisoformat(val.meta["at"]),
        cohort.stage("train"),
        val.stage("validation"),
        cohort.meta["n"] - len(cohort.examples),
        val.meta["n"] - len(val.examples),
    )
    recipe = Recipe(algorithm="logistic", families="basic", solver="newton")
    begin = perf_counter()
    model = fit(fold, DEFAULT, recipe)
    elapsed = (perf_counter() - begin) * 1000
    raw = pack(model)
    digest = sha256(raw).hexdigest()

    def report(w: Window) -> Report:
        return performance(
            [bool(e.target) for e in w.examples],
            model.score([e.vector for e in w.examples]),
            ref["threshold"],
            p,
        )

    a, b = report(cohort), report(val)

    def metrics(m: Report) -> Report:
        return {key: m[key] for key in ("average_precision", "roc_auc", "brier")}

    run = parent.model_copy(
        update=dict(
            experiment="recovery-v1",
            dataset=stable_id([cohort.meta["dataset"], val.meta["dataset"]]),
            split=stable_id([cohort.meta["window_id"], val.meta["window_id"]]),
            seed=58,
            trained=s.clock(),
            duration_ms=elapsed,
            parameters=recipe,
            training=metrics(a),
            validation=metrics(b),
            cost_minor=b["cost_minor"],
            artifact=digest,
        )
    )
    v = Version(
        run_id=run.run_id,
        version=2,
        parent=ref["model_id"],
        rollback_to=ref["model_id"],
        threshold=ref["threshold"],
        artifact=digest,
        demo=True,
    )
    vectors = [e.vector for e in val.examples]
    if model.score(vectors) != load(raw, v, run).score(vectors):
        raise ValueError("serialization mismatch")
    s.register(run, v, raw)
    move(
        s,
        incident,
        "EVALUATING",
        "EVALUATE_CANDIDATE",
        candidate_id=v.model_id,
        training_ms=elapsed,
        train=cohort.meta,
        validation=val.meta,
    )
    return v


def decide(s: Service, incident: str, v: Version, test: Window, *, staged: bool = False) -> Report:
    start = perf_counter()
    with s.store.transaction() as rows:
        step = records(rows, "transition")[-1]
        if (
            step["state"] != "EVALUATING"
            or step.get("candidate_id") != v.model_id
            or step["incident_id"] != incident
        ):
            raise Fault(409, "evaluation_consumed")
        base, inc = s.bundle(rows)
        _, model = s.bundle(rows, v.model_id)
    test = reconstruct(s, test)
    m = test.meta
    p = Policy.model_validate(step["train"]["policy"])
    independent = (
        m["at"] == s.clock().isoformat()
        and m["start"] > step["at"]
        and m["model_id"] == base.model_id == v.parent
        and m["policy"] == step["train"]["policy"]
    )
    gates = dict(
        independent=independent,
        quality=not m["issues"],
        support=m["supported"] and m["mature"] >= 100,
        integrity=sha256(s.artifact(rows, v)).hexdigest() == v.artifact
        and sha256(s.artifact(rows, base)).hexdigest() == base.artifact,
        schema=inc.pipeline.config == model.pipeline.config == DEFAULT
        and m["features"] == step["train"]["features"],
        converged=model.converged,
    )
    evidence: Report = {}
    if all(gates.values()):
        x = [e.vector for e in test.examples]
        tick = perf_counter()
        old = inc.score(x)
        evidence_latency = (perf_counter() - tick) * 1000 / len(x)
        tick = perf_counter()
        new = model.score(x)
        latency = (perf_counter() - tick) * 1000 / len(x)
        evidence = paired(test, old, new, p, v.threshold)
        a, b = evidence["incumbent"], evidence["challenger"]
        evidence["incumbent_ms_per_event"] = evidence_latency
        groups: dict[str, list[int]] = {}
        for i, e in enumerate(test.examples):
            groups.setdefault(e.tx.channel, []).append(i)
        evidence["channel_support"] = {k: len(g) for k, g in groups.items()}
        gates.update(
            recall_interval=evidence["recall_gain_interval"] is not None
            and evidence["recall_gain_interval"][0] >= 0,
            channels=all(
                len(g) >= p.samples
                and sum(test.examples[i].target is True for i in g) >= p.per_class
                and sum(test.examples[i].target is False for i in g) >= p.per_class
                and sum(new[i] >= v.threshold for i in g if test.examples[i].target)
                >= sum(old[i] >= base.threshold for i in g if test.examples[i].target)
                for g in groups.values()
            ),
            ap=b["average_precision"] - a["average_precision"] >= p.improvement,
            recall=b["recall"] >= max(p.recall_floor, a["recall"]),
            precision=(b["precision"] or 0) >= (a["precision"] or 0),
            fpr=b["fpr"] <= min(p.max_fpr, a["fpr"]),
            brier=b["brier"] <= a["brier"],
            cost=evidence["accounts"] >= 10 and evidence["cost_benefit_interval"][0] > 0,
            latency=latency <= p.latency_ms,
        )
        evidence["ms_per_event"] = latency
    passed = all(gates.values())
    verdict = (
        "eligible"
        if passed
        else "blocked"
        if not independent or m["issues"]
        else "inconclusive"
        if not gates["support"]
        else "rejected"
    )
    report = dict(
        incident_id=incident,
        candidate_id=v.model_id,
        parent=v.parent,
        gates=gates,
        reasons=[k for k, value in gates.items() if not value],
        staged=staged,
        verdict=verdict,
        window=m,
        evaluation_ms=(perf_counter() - start) * 1000,
        **evidence,
    )
    ev = Evidence(
        samples=m["mature"],
        positives=m["positive"],
        converged=model.converged,
        leakage_free=independent,
        checksum_valid=True,
        schema_compatible=True,
        quality_passed=not m["issues"],
        cost_acceptable=gates.get("cost", False),
        independent_passed=passed,
    )
    with s.store.transaction(True) as rows:
        if records(rows, "transition")[-1] != step or s.bundle(rows)[0] != base:
            raise Fault(409, "stale_attempt")
        s.bundle(rows, v.model_id)
        s.record_change(rows, Change(model_id=v.model_id, state=State.EVALUATED, evidence=ev))
        if not passed:
            s.record_change(
                rows,
                Change(
                    model_id=v.model_id,
                    state=State.REJECTED,
                    evidence=ev,
                    reason=report["reasons"][0],
                ),
            )
        save(s, rows, "candidate", report)
        advance(
            s,
            rows,
            incident,
            "RECOVERY_PENDING" if passed else "CANDIDATE_REJECTED",
            "VERIFY_RECOVERY" if passed else "REJECT_CANDIDATE",
            candidate_id=v.model_id,
        )
    if passed and not staged:
        s.select_demo(v.model_id)
    return report


def verify(s: Service, incident: str, post: Window) -> None:
    post = reconstruct(s, post)
    with s.store.transaction(True) as rows:
        step = records(rows, "transition")[-1]
        ref = records(rows, "reference")[0]["meta"]
        p = Policy.model_validate(ref["policy"])
        m = post.meta
        if (
            step["state"] != "RECOVERY_PENDING"
            or step["incident_id"] != incident
            or step["candidate_id"] != m["model_id"]
            or m["start"] <= step["at"]
            or not m["supported"]
            or m["mature"] < 100
            or m["issues"]
            or m["policy"] != ref["policy"]
        ):
            raise Fault(409, "verification_blocked")
        if s.bundle(rows)[0].model_id != m["model_id"]:
            raise Fault(409, "stale_attempt")
        a, b = ref["performance"], m["performance"]
        ok = (
            b["average_precision"] >= a["average_precision"] - p.ap_drop / 2
            and b["recall"] >= p.recall_floor
            and b["fpr"] <= p.max_fpr
            and b["cost_per_event"] <= a["cost_per_event"] + p.cost_rise / 2
        )
        advance(
            s,
            rows,
            incident,
            "RECOVERED" if ok else "ROLLBACK_REQUESTED",
            "verified" if ok else "REQUEST_ROLLBACK",
            post=m,
        )
