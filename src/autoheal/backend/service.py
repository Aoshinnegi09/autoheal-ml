"""Single-workspace, bounded replay inference. No production release authority."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from time import perf_counter
from typing import Any, TypeVar

from autoheal.contracts import Outcome, Transaction, utc
from autoheal.core.reproducibility import stable_id
from autoheal.features.history import History
from autoheal.ml.lifecycle import Evidence, State, transition
from autoheal.ml.metrics import evaluate
from autoheal.ml.models import Model

from .registry import Run, Version, load
from .store import (
    Change,
    Decision,
    Entry,
    Feedback,
    Journal,
    Memory,
    Observation,
    PostgresDemo,
    Prediction,
    records,
)

T = TypeVar("T")


def items(rows: list[Entry], kind: type[T]) -> list[T]:
    return [r.payload for r in rows if isinstance(r.payload, kind)]


class Fault(Exception):
    def __init__(self, status: int, code: str):
        self.status = status
        self.code = code
        super().__init__(code)


def now() -> datetime:
    return datetime.now(UTC)


def lookup(records: dict[str, T], key: str) -> T:
    if key not in records:
        raise Fault(404, "not_found")
    return records[key]


class Service:
    def __init__(
        self,
        store: Journal,
        *,
        clock: Callable[[], datetime] = now,
        maturity: timedelta = timedelta(days=7),
    ):
        if maturity < timedelta(0) or (
            store.demo and not isinstance(store, (Memory, PostgresDemo))
        ):
            raise ValueError("invalid workspace")
        self.store = store
        self.clock = clock
        self.maturity = maturity
        self.artifacts: dict[str, bytes] = {}
        self._demo_id: str | None = None

    def append(
        self,
        rows: list[Entry],
        payload: Run | Version | Change | Decision | Feedback | Observation,
        actor: str,
        request: str,
    ) -> None:
        if len(rows) >= 4096:
            raise Fault(503, "capacity")
        rows.append(
            Entry(
                actor=stable_id(actor), correlation=request, recorded=self.clock(), payload=payload
            )
        )

    def register(self, run: Run, v: Version | None = None, raw: bytes = b"") -> None:
        with self.store.transaction(True) as rows:
            if any(x.run_id == run.run_id for x in items(rows, Run)):
                raise Fault(409, "duplicate_run")
            self.append(rows, run, "registry", run.run_id)
            if v is None:
                return
            versions = items(rows, Version)
            ids = {x.model_id for x in versions}
            if (
                v.demo != self.store.demo
                or v.version != len(versions) + 1
                or any(k is not None and k not in ids for k in (v.parent, v.rollback_to))
            ):
                raise Fault(409, "invalid_lineage")
            if len(versions) >= 32:
                raise Fault(503, "registry_capacity")
            load(raw, v, run)
            self.append(rows, v, "registry", run.run_id)
            rows[-1] = rows[-1].model_copy(update={"bundle_json": raw.decode("utf-8")})
            self.append(
                rows,
                Change(model_id=v.model_id, state=State.TRAINED, evidence=Evidence()),
                "registry",
                run.run_id,
            )
        self.artifacts[v.artifact] = raw

    def record_change(self, rows: list[Entry], event: Change) -> None:
        previous = lookup({e.model_id: e for e in items(rows, Change)}, event.model_id)
        transition(previous.state, event.state, event.evidence)
        if event.state == State.REJECTED and not event.reason:
            raise Fault(422, "reason_required")
        self.append(rows, event, "registry", event.model_id)

    def change(self, event: Change) -> None:
        with self.store.transaction(True) as rows:
            self.record_change(rows, event)
        if event.state == State.REJECTED and self.selected(event.model_id):
            self._demo_id = None

    def artifact(self, rows: list[Entry], v: Version) -> bytes:
        if v.artifact in self.artifacts:
            return self.artifacts[v.artifact]
        return next(((r.bundle_json or "").encode() for r in rows if r.payload == v), b"")

    def champion(self, rows: list[Entry]) -> str | None:
        if self.store.demo:
            return None
        states = {c.model_id: c.state for c in items(rows, Change)}
        deployed = [k for k, state in states.items() if state == State.DEPLOYED]
        if len(deployed) > 1:
            raise Fault(503, "ambiguous_release")
        return deployed[0] if deployed else None

    def select_demo(self, key: str) -> None:
        if not self.store.demo:
            raise Fault(403, "demo_only")
        with self.store.transaction() as rows:
            self.restore_selection(rows, key)

    def restore_selection(self, rows: list[Entry], key: str) -> None:
        """Apply the same candidate gates during atomic workspace validation."""
        if records(rows, "release"):
            raise Fault(409, "release_managed")
        version, _ = self.bundle(rows, key)
        if version.parent and not any(
            o.kind == "candidate"
            and o.data["candidate_id"] == key
            and not o.data.get("staged")
            and o.data["verdict"] == "eligible"
            and all(o.data["gates"].values())
            for o in items(rows, Observation)
        ):
            raise Fault(403, "evaluation_required")
        self._demo_id = key

    def bundle(self, rows: list[Entry], key: str | None = None) -> tuple[Version, Model]:
        routes = records(rows, "release")
        if key is None and routes:
            key = routes[-1]["active"]
            if not key:
                raise Fault(503, "manual_intervention")
        key = key or self._demo_id
        if not self.store.demo or not key:
            raise Fault(503, "no_champion")
        v = lookup({x.model_id: x for x in items(rows, Version)}, key)
        state = lookup({e.model_id: e.state for e in items(rows, Change)}, key)
        if not v.demo or state not in (State.TRAINED, State.EVALUATED, State.CANDIDATE):
            raise Fault(503, "inactive_model")
        run = lookup({r.run_id: r for r in items(rows, Run)}, v.run_id)
        try:
            model = load(self.artifact(rows, v), v, run)
        except (ValueError, KeyError) as exc:
            raise Fault(503, "invalid_artifact") from exc
        return v, model

    def predict(self, batch: list[Transaction], actor: str, request: str) -> list[Prediction]:
        if not 1 <= len(batch) <= 32:
            raise Fault(422, "batch_size")
        with self.store.transaction(True) as rows:
            existing = {d.tx.event_id: d for d in items(rows, Decision)}
            history = History()
            results = []
            routes = records(rows, "release")
            route = routes[-1] if routes else None
            challenger = None
            for tx in batch:
                pid = stable_id([actor, "prediction", tx.event_id, self.store.demo])
                if tx.event_id in existing:
                    d = existing[tx.event_id]
                    if d.tx != tx or d.result.prediction_id != pid:
                        raise Fault(409, "event_conflict")
                    results.append(d.result)
                    continue
                if tx.arrival_at > self.clock():
                    raise Fault(422, "future_event")
                if len(existing) >= 512:
                    raise Fault(503, "history_capacity")
                if not results or not history.ids:
                    primary = self.bundle(rows)
                    if route and route["state"] in ("SHADOW", "CANARY"):
                        try:
                            challenger = self.bundle(rows, route["model_id"])
                        except Fault:
                            if route["state"] == "CANARY":
                                raise
                    for i, old in enumerate(existing.values()):
                        history.push(old.tx, i)
                start = perf_counter()
                try:
                    vector = history.push(tx, len(existing))
                except ValueError as exc:
                    raise Fault(409, "arrival_order") from exc
                v, model = primary
                routing = perf_counter()
                if route and route["state"] == "CANARY" and challenger:
                    from autoheal.release.controller import assigned

                    if assigned(route, tx.account_id):
                        v, model = challenger
                routing_ms = (perf_counter() - routing) * 1000
                score = model.score([vector])[0]
                primary_ms = (perf_counter() - start) * 1000
                shadow = None
                shadow_ms = None
                error = False
                if route and route["state"] == "SHADOW":
                    tick = perf_counter()
                    try:
                        if challenger:
                            shadow = challenger[1].score([vector])[0]
                        if shadow is None or not 0 <= shadow <= 1:
                            raise ValueError("invalid output")
                    except (ValueError, ArithmeticError, RuntimeError):
                        shadow = None
                        error = True
                    shadow_ms = (perf_counter() - tick) * 1000
                result = Prediction(
                    prediction_id=pid,
                    model_id=v.model_id,
                    version=v.version,
                    demo=v.demo,
                    score=score,
                    threshold=v.threshold,
                    risk="flag" if score >= v.threshold else "allow",
                    predicted_at=self.clock(),
                    latency_ms=primary_ms,
                    release_id=route["release_id"] if route else None,
                    routing_revision=route["revision"] if route else None,
                )
                existing[tx.event_id] = Decision(
                    tx=tx,
                    fingerprint=stable_id(tx.model_dump(mode="json")),
                    result=result,
                    routing_ms=routing_ms,
                    shadow_score=shadow,
                    shadow_ms=shadow_ms,
                    challenger_error=error,
                )
                self.append(rows, existing[tx.event_id], actor, request)
                results.append(result)
            return results

    def feedback(self, f: Feedback, actor: str, request: str) -> int:
        return self.feedback_batch([f], actor, request)[0]

    def feedback_batch(self, batch: list[Feedback], actor: str, request: str) -> list[int]:
        if not 1 <= len(batch) <= 32:
            raise Fault(422, "batch_size")
        with self.store.transaction(True) as rows:
            return [self._feedback(rows, f, actor, request) for f in batch]

    def _feedback(self, rows: list[Entry], f: Feedback, actor: str, request: str) -> int:
        d = lookup({x.result.prediction_id: x for x in items(rows, Decision)}, f.prediction_id)
        o = f.outcome
        try:
            o.visible(d.tx, self.clock())
        except ValueError as exc:
            raise Fault(422, "invalid_link") from exc
        if o.available_at > self.clock() or (not self.store.demo and o.source != "review"):
            raise Fault(422, "invalid_source_time")
        for r in rows:
            old = r.payload
            if (
                isinstance(old, Feedback)
                and old.prediction_id == f.prediction_id
                and old.outcome.revision == o.revision
            ):
                if old != f or r.actor != stable_id(actor):
                    raise Fault(409, "revision_conflict")
                return o.revision
        self.append(rows, f, actor, request)
        return o.revision

    def summary(self, rows: list[Entry], at: datetime) -> dict[str, Any]:
        cutoff = utc(at)
        if cutoff > self.clock():
            raise Fault(422, "future_cutoff")
        latest: dict[str, Outcome] = {}
        decisions = []
        for r in rows:
            if r.recorded > cutoff:
                continue
            x = r.payload
            if isinstance(x, Decision):
                decisions.append(x)
            if isinstance(x, Feedback) and x.outcome.available_at <= cutoff:
                if (
                    x.prediction_id not in latest
                    or latest[x.prediction_id].revision < x.outcome.revision
                ):
                    latest[x.prediction_id] = x.outcome
        groups: dict[str, list[tuple[bool, float, float]]] = {}
        pending = immature = 0
        for d in decisions:
            p = d.result
            label = latest.get(p.prediction_id)
            if label is None:
                pending += 1
            elif cutoff - d.tx.arrival_at < self.maturity:
                immature += 1
            else:
                groups.setdefault(p.model_id, []).append((label.fraud, p.score, p.threshold))
        metrics = {}
        for key, values in groups.items():
            report = evaluate([a for a, _, _ in values], [b for _, b, _ in values], values[0][2])
            metrics[key] = {
                k: report[k]
                for k in ("precision", "recall", "f1", "average_precision", "roc_auc", "confusion")
            }
        return dict(
            total=len(decisions),
            pending=pending,
            immature=immature,
            mature=sum(map(len, groups.values())),
            metrics=metrics or None,
        )

    def selected(self, key: str, rows: list[Entry] | None = None) -> bool:
        if rows is None:
            rows = self.store.rows.copy() if isinstance(self.store, Memory) else []
        route = records(rows, "release")
        if route:
            return self.store.demo and route[-1]["active"] == key
        return self.store.demo and self._demo_id == key

    def compare(self, rows: list[Entry], left: str, right: str) -> dict[str, Any]:
        runs = {r.run_id: r for r in items(rows, Run)}
        a, b = lookup(runs, left), lookup(runs, right)
        if a.failure or b.failure or (a.dataset, a.split) != (b.dataset, b.split):
            raise Fault(409, "incomparable")
        return dict(
            left=left,
            right=right,
            validation_delta={
                k: b.validation[k] - a.validation[k]
                for k in sorted(a.validation.keys() & b.validation.keys())
            },
            cost_delta_minor=None
            if a.cost_minor is None or b.cost_minor is None
            else b.cost_minor - a.cost_minor,
        )
