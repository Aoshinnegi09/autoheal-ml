"""The last committed demo journal revision is the routing map."""

from time import perf_counter
from typing import Self

from pydantic import model_validator

from autoheal.backend.registry import Name, Record, Version
from autoheal.backend.service import Fault, Service
from autoheal.backend.store import Entry, records
from autoheal.core.reproducibility import stable_id
from autoheal.features import signature
from autoheal.monitoring.engine import advance, save
from autoheal.monitoring.stats import Report


class Strategy(Record):
    version: Name = "sticky-v1"
    salt: Name = "account-demo-59"
    stages: tuple[int, ...] = (25, 50)

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if (
            not self.stages
            or len(self.stages) > 5
            or sorted(set(self.stages)) != list(self.stages)
            or not 0 < min(self.stages) <= max(self.stages) <= 50
        ):
            raise ValueError("invalid allocation")
        return self


DEFAULT_STRATEGY = Strategy()


def assigned(route: Report, account: str) -> bool:
    digest = stable_id([route["release_id"], route["strategy"]["salt"], account])
    return int(digest[:16], 16) * 100 < int(route["allocation"]) * (1 << 64)


def identity(s: Service, rows: list[Entry], key: str) -> Report:
    v, m = s.bundle(rows, key)
    p = m.pipeline
    return dict(
        model_id=v.model_id,
        digest=v.artifact,
        features=signature(p.config),
        threshold=v.threshold,
        preprocessing=stable_id(
            [
                p.names,
                p.medians.tolist(),
                p.centers.tolist(),
                p.scales.tolist(),
                p.categories,
                p.recipe.model_dump(),
            ]
        ),
    )


def current(s: Service) -> Report:
    with s.store.transaction() as rows:
        history = records(rows, "release")
        if not history:
            raise Fault(404, "no_release")
        return history[-1]


def start(s: Service, v: Version, config: Strategy = DEFAULT_STRATEGY) -> Report:
    if not s.store.demo or not v.demo:
        raise Fault(403, "demo_only")
    with s.store.transaction(True) as rows:
        history = records(rows, "release")
        if history:
            if history[0]["model_id"] == v.model_id and history[0]["strategy"] == config.model_dump(
                mode="json"
            ):
                return history[-1]
            raise Fault(409, "release_exists")
        comparison = records(rows, "candidate")
        if not comparison or not v.parent or v.rollback_to != v.parent:
            raise Fault(409, "missing_candidate")
        c = comparison[-1]
        if (
            not c.get("staged")
            or c["candidate_id"] != v.model_id
            or c["verdict"] != "eligible"
            or len(c["gates"]) < 15
            or not all(c["gates"].values())
            or s.bundle(rows)[0].model_id != v.parent
        ):
            raise Fault(409, "ineligible")
        ref = records(rows, "reference")[0]["meta"]
        prior = identity(s, rows, v.parent)
        child = identity(s, rows, v.model_id)
        if (
            prior["model_id"] != ref["model_id"]
            or prior["features"] != child["features"]
            or child["threshold"] != prior["threshold"]
        ):
            raise Fault(409, "incompatible")
        strategy = config.model_dump(mode="json")
        parent_id = stable_id(["demo", prior["digest"], ref["dataset"]])
        release_id = stable_id([parent_id, child["digest"], strategy, c["window"]["dataset"]])
        stamp = s.clock().isoformat()
        route = dict(
            environment="demo",
            release_id=release_id,
            parent_release_id=parent_id,
            previous=v.parent,
            model_id=v.model_id,
            active=v.parent,
            allocation=0,
            strategy=strategy,
            policy=ref["policy"],
            reference=ref["performance"],
            candidate=child,
            incumbent=prior,
            incident_id=c["incident_id"],
            created=stamp,
            activated=None,
            at=stamp,
            revision=1,
            state="SHADOW",
            reason="validated",
            rollback_eligible=True,
            event_id=stable_id([release_id, 1]),
            evidence_id=stable_id(c),
        )
        save(s, rows, "release", route)
        return route


def check(s: Service, rows: list[Entry], expected: Report) -> None:
    if not s.store.demo:
        raise Fault(403, "demo_only")
    history = records(rows, "release")
    if not history or history[-1] != expected:
        raise Fault(409, "stale_revision")


def valid(s: Service, rows: list[Entry], meta: Report) -> bool:
    try:
        return identity(s, rows, meta["model_id"]) == meta
    except (Fault, ValueError):
        return False


TRANSITIONS = {
    "SHADOW": {"CANARY", "REJECTED", "SHADOW_FAILED", "HOLD", "MANUAL_INTERVENTION"},
    "CANARY": {"CANARY", "ACTIVE", "REJECTED", "CANARY_FAILED", "HOLD", "MANUAL_INTERVENTION"},
    "ACTIVE": {"RECOVERY_VERIFIED", "ROLLBACK_PENDING", "HOLD"},
    "ROLLBACK_PENDING": {"ROLLED_BACK", "MANUAL_INTERVENTION"},
    "ROLLED_BACK": {"ROLLBACK_VERIFIED", "UNRESOLVED", "MANUAL_INTERVENTION", "HOLD"},
}
INCIDENT = {
    "REJECTED": "CANDIDATE_REJECTED",
    "CANARY_FAILED": "CANDIDATE_REJECTED",
    "SHADOW_FAILED": "CANDIDATE_REJECTED",
    "HOLD": "RELEASE_HELD",
    "RECOVERY_VERIFIED": "RECOVERED",
    "ROLLBACK_PENDING": "ROLLBACK_REQUESTED",
    "ROLLED_BACK": "ROLLED_BACK",
    "ROLLBACK_VERIFIED": "RECOVERED",
    "UNRESOLVED": "UNRESOLVED",
    "MANUAL_INTERVENTION": "MANUAL_INTERVENTION",
}


def _commit(
    s: Service,
    rows: list[Entry],
    old: Report,
    state: str,
    reason: str,
    active: str | None,
    allocation: int,
    evidence: Report,
) -> Report:
    check(s, rows, old)
    if state not in TRANSITIONS.get(old["state"], set()):
        raise Fault(409, "invalid_transition")
    revision = old["revision"] + 1
    stamp = s.clock().isoformat()
    if stamp < old["at"]:
        raise Fault(409, "clock_regression")
    result = dict(
        old,
        state=state,
        at=stamp,
        reason=reason,
        active=active,
        allocation=allocation,
        revision=revision,
        event_id=stable_id([old["release_id"], revision]),
        evidence=evidence,
        rollback_eligible=state in {"CANARY", "ACTIVE", "ROLLBACK_PENDING"},
        activated=stamp if state == "ACTIVE" else old["activated"],
    )
    if state in INCIDENT:
        advance(
            s, rows, old["incident_id"], INCIDENT[state], reason, release_event=result["event_id"]
        )
    save(s, rows, "release", result)
    return result


def rollback(s: Service, pending: Report, *, interrupt: str = "") -> Report:
    tick = perf_counter()
    if pending["state"] != "ROLLBACK_PENDING":
        raise Fault(409, "no_rollback")
    operation = stable_id([pending["event_id"], "restore"])
    with s.store.transaction(True) as rows:
        for r in records(rows, "release"):
            if r.get("evidence", {}).get("operation") == operation:
                if not s.store.demo or pending not in records(rows, "release"):
                    raise Fault(409, "stale_revision")
                return r
        check(s, rows, pending)
        ok = (
            valid(s, rows, pending["incumbent"])
            and pending["previous"] == pending["incumbent"]["model_id"]
        )
        result = _commit(
            s,
            rows,
            pending,
            "ROLLED_BACK" if ok else "MANUAL_INTERVENTION",
            "target_verified" if ok else "unsafe_target",
            pending["previous"] if ok else None,
            0,
            dict(operation=operation, validation_ms=(perf_counter() - tick) * 1000),
        )
        if interrupt == "before":
            raise InterruptedError
    if interrupt == "after":
        raise InterruptedError
    return result


def progress(s: Service, rows: list[Entry], route: Report, health: Report) -> Report:
    check(s, rows, route)
    state = route["state"]
    if state not in ("SHADOW", "CANARY", "ACTIVE", "ROLLED_BACK"):
        raise Fault(409, "terminal_release")
    parent = route["previous"]
    child = route["model_id"]

    def step(target: str, reason: str, key: str | None, traffic: int = 0) -> Report:
        return _commit(s, rows, route, target, reason, key, traffic, health)

    if state != "ACTIVE" and not valid(s, rows, route["incumbent"]):
        return step("MANUAL_INTERVENTION", "invalid_incumbent", None)
    broken = state != "ROLLED_BACK" and not valid(s, rows, route["candidate"])
    if broken or health["errors"] or health["latency_breach"]:
        reason = "invalid_artifact" if broken else "operational_failure"
        if state == "ACTIVE":
            return step("ROLLBACK_PENDING", reason, None)
        if state == "ROLLED_BACK":
            return step("MANUAL_INTERVENTION", reason, None)
        return step("REJECTED", reason, parent)
    if not health["supported"]:
        return step(
            "HOLD",
            "insufficient_support",
            parent if state in ("SHADOW", "CANARY") else route["active"],
        )
    if state == "ROLLED_BACK":
        if health["passed"]:
            return step("ROLLBACK_VERIFIED", "restored_health", parent)
        return step("UNRESOLVED", "fallback_unhealthy", None)
    if state == "ACTIVE":
        if health["passed"]:
            return step("RECOVERY_VERIFIED", "post_release_passed", child, 100)
        return step("ROLLBACK_PENDING", "failed_post_release", None)
    if not health["passed"]:
        return step(
            "SHADOW_FAILED" if state == "SHADOW" else "CANARY_FAILED", "quality_gate", parent
        )
    stages = route["strategy"]["stages"]
    index = 0 if state == "SHADOW" else stages.index(route["allocation"]) + 1
    if index < len(stages):
        return step("CANARY", "shadow_passed" if index == 0 else "expand", parent, stages[index])
    return step("ACTIVE", "canary_passed", child, 100)


def preflight(s: Service, route: Report) -> Report:
    """Fence a broken serving bundle before collecting any new outcomes."""
    with s.store.transaction(True) as rows:
        check(s, rows, route)
        if route["state"] not in ("CANARY", "ACTIVE", "ROLLED_BACK", "SHADOW"):
            raise Fault(409, "terminal_release")
        if route["state"] != "ACTIVE" and not valid(s, rows, route["incumbent"]):
            return _commit(
                s,
                rows,
                route,
                "MANUAL_INTERVENTION",
                "invalid_incumbent",
                None,
                0,
                dict(check="preflight"),
            )
        if route["state"] in ("ACTIVE", "CANARY") and not valid(s, rows, route["candidate"]):
            live = route["state"] == "ACTIVE"
            return _commit(
                s,
                rows,
                route,
                "ROLLBACK_PENDING" if live else "REJECTED",
                "invalid_artifact",
                None if live else route["previous"],
                0,
                dict(check="preflight", n=0, delay_s=0),
            )
        return route
