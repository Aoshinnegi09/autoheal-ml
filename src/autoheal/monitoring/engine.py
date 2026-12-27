"""Versioned observation records and deterministic incident policy."""

from typing import Literal

from autoheal.backend.service import Fault, Service, items
from autoheal.backend.store import Entry, Observation
from autoheal.backend.store import records as records
from autoheal.core.reproducibility import stable_id

from .stats import Policy, Report, compare
from .windows import Window, reconstruct

Kind = Literal[
    "reference",
    "evaluation",
    "transition",
    "candidate",
    "simulation",
    "quarantine",
    "release",
    "exposures",
    "strategy",
    "temporal",
]
NEXT = {
    "DETECTED": {"INVESTIGATING"},
    "INVESTIGATING": {"WAITING_FOR_EVIDENCE", "RETRAINING_BLOCKED", "RETRAINING", "CLOSED"},
    "WAITING_FOR_EVIDENCE": {"INVESTIGATING"},
    "RETRAINING_BLOCKED": {"INVESTIGATING"},
    "RETRAINING": {"EVALUATING", "FAILED"},
    "EVALUATING": {"CANDIDATE_REJECTED", "RECOVERY_PENDING", "FAILED"},
    "RECOVERY_PENDING": {
        "RECOVERED",
        "ROLLBACK_REQUESTED",
        "FAILED",
        "CANDIDATE_REJECTED",
        "RELEASE_HELD",
        "MANUAL_INTERVENTION",
    },
    "ROLLBACK_REQUESTED": {"ROLLED_BACK", "MANUAL_INTERVENTION"},
    "ROLLED_BACK": {"RECOVERED", "UNRESOLVED", "MANUAL_INTERVENTION", "RELEASE_HELD"},
    "RECOVERED": {"CLOSED"},
}


def save(s: Service, rows: list[Entry], kind: Kind, data: Report) -> None:
    key = stable_id([kind, data])
    if not any(e.key == key for e in items(rows, Observation)):
        s.append(rows, Observation(key=key, kind=kind, data=data), "monitor", key)


def log(s: Service, kind: Kind, data: Report) -> None:
    with s.store.transaction(True) as rows:
        save(s, rows, kind, data)


def advance(
    s: Service, rows: list[Entry], incident: str, state: str, reason: str, **extra: object
) -> None:
    events = [e for e in records(rows, "transition") if e["incident_id"] == incident]
    if (events and state not in NEXT.get(events[-1]["state"], set())) or (
        not events and state != "DETECTED"
    ):
        raise Fault(409, "invalid_transition")
    save(
        s,
        rows,
        "transition",
        dict(
            incident_id=incident,
            state=state,
            reason=reason,
            sequence=len(events) + 1,
            at=s.clock().isoformat(),
            **extra,
        ),
    )


def move(s: Service, incident: str, state: str, reason: str, **extra: object) -> None:
    with s.store.transaction(True) as rows:
        advance(s, rows, incident, state, reason, **extra)


def freeze(s: Service, w: Window) -> None:
    w = reconstruct(s, w)
    policy = Policy.model_validate(w.meta["policy"])
    metrics = w.meta["performance"]
    if (
        not w.meta["supported"]
        or w.meta["issues"]
        or metrics["recall"] < policy.recall_floor
        or metrics["fpr"] > policy.max_fpr
    ):
        raise Fault(409, "untrusted_reference")
    with s.store.transaction(True) as rows:
        v, _ = s.bundle(rows)
        if records(rows, "reference") or v.model_id != w.meta["model_id"]:
            raise Fault(409, "reference_locked")
        save(s, rows, "reference", dict(meta=w.meta, data=w.data, created=s.clock().isoformat()))


def assess(s: Service, w: Window) -> Report:
    w = reconstruct(s, w)
    m = w.meta
    with s.store.transaction(True) as rows:
        refs = records(rows, "reference")
        if not refs:
            raise Fault(409, "reference_required")
        ref = refs[0]["meta"]
        p = Policy.model_validate(ref["policy"])
        previous = records(rows, "evaluation")
        for old in previous:
            if old["current"]["window_id"] == m["window_id"]:
                return old
        if (
            (previous and m["at"] < previous[-1]["current"]["at"])
            or m["start"] < ref["at"]
            or m["policy"] != ref["policy"]
            or m["maturity_s"] != ref["maturity_s"]
            or m["features"] != ref["features"]
            or (m["n"] and (m["model_id"], m["threshold"]) != (ref["model_id"], ref["threshold"]))
        ):
            raise Fault(409, "incompatible_reference")
        if len(previous) >= 32:
            raise Fault(409, "monitoring_capacity")
        drift = compare(refs[0]["data"], w.data, p)
        score = drift.pop("score")
        ranked = sorted(
            [k for k, r in drift.items() if r["severity"] == "substantial"],
            key=lambda k: -(drift[k].get("psi") or drift[k].get("js_bits") or 0),
        )
        issues = dict(m["issues"])
        try:
            v, _ = s.bundle(rows)
            if v.model_id != ref["model_id"]:
                issues["deployment"] = 1
        except Fault:
            issues["artifact"] = 1
        metrics = m["performance"]
        baseline = ref["performance"]
        breach = False
        if m["supported"]:
            loss = baseline["average_precision"] - metrics["average_precision"]
            breach = (
                loss >= max(p.ap_drop, p.relative_drop * baseline["average_precision"])
                and metrics["cost_per_event"] - baseline["cost_per_event"] >= p.cost_rise
            )
        last = previous[-1] if previous else None
        streak = 0
        if breach and not issues:
            streak = 1
            if last and last["current"]["end"] <= m["start"]:
                streak += last["streak"]
        signals = []
        if ranked:
            signals.append("input_shift")
        if score["severity"] == "substantial":
            signals.append("score_shift")
        if issues:
            cause, action = (
                ("artifact_failure" if "artifact" in issues else "quality_failure"),
                "BLOCK_RETRAINING",
            )
        elif not m["supported"]:
            cause, action = (
                ("feedback_delay" if m["missing"] or m["immature"] else "insufficient"),
                "WAIT_FOR_LABELS",
            )
        elif breach:
            cause = "performance_degradation"
            signals.append("suspected_concept_change")
            action = "REQUEST_RETRAINING" if streak >= p.consecutive else "INVESTIGATE"
        elif signals:
            cause, action = signals[0], "INVESTIGATE"
        else:
            cause, action = "stable", "OBSERVE"
        timeline = records(rows, "transition")
        incident = None
        active = timeline[-1] if timeline else None
        if active and active["state"] in ("WAITING_FOR_EVIDENCE", "RETRAINING_BLOCKED"):
            incident = active["incident_id"]
            advance(s, rows, incident, "INVESTIGATING", cause)
        elif action != "OBSERVE":
            if active and active["state"] != "CLOSED":
                raise Fault(409, "active_recovery")
            incident = stable_id([ref["window_id"], m["window_id"]])
            advance(s, rows, incident, "DETECTED", cause, model_id=ref["model_id"])
            advance(s, rows, incident, "INVESTIGATING", cause)
        report = dict(
            investigation_id=stable_id([m["window_id"], cause]),
            incident_id=incident,
            reference=ref,
            current=m,
            features=drift,
            predictions=score,
            ranked=ranked,
            signals=signals,
            cause=cause,
            action=action,
            eligible_for_review=action == "REQUEST_RETRAINING",
            blockers=list(issues)
            or ([] if action == "REQUEST_RETRAINING" else [cause if not breach else "persistence"]),
            policy_id=stable_id(m["policy"]),
            evidence_limits=["selection_bias"] if m["coverage"] < 1 else [],
            next_step={
                "REQUEST_RETRAINING": "check_worker_admission",
                "BLOCK_RETRAINING": "repair_source_or_artifact",
                "INVESTIGATE": "review_and_wait",
                "WAIT_FOR_LABELS": "collect_evidence",
                "OBSERVE": "monitor",
            }[action],
            streak=streak,
            quality=dict(
                status="critical" if issues else "healthy" if m["supported"] else "insufficient",
                issues=issues,
            ),
            severity="critical" if issues or breach else "warning" if incident else "healthy",
            limitation="Associations only. Ties suppress KS inference. Partial feedback can bias metrics.",
        )
        save(s, rows, "evaluation", report)
        if incident and action != "REQUEST_RETRAINING":
            state = {"BLOCK_RETRAINING": "RETRAINING_BLOCKED", "OBSERVE": "CLOSED"}.get(
                action, "WAITING_FOR_EVIDENCE"
            )
            advance(s, rows, incident, state, action)
        return report
