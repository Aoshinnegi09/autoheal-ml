"""Bounded, non-overlapping release cohorts. Serving uses Service.predict."""

from datetime import datetime
from math import sqrt
from statistics import mean

from autoheal.backend.registry import Run, Version
from autoheal.backend.service import Fault, Service, items
from autoheal.backend.store import Change, Decision, Entry, Feedback, Memory, Observation
from autoheal.core.reproducibility import stable_id
from autoheal.monitoring.engine import save
from autoheal.monitoring.stats import Policy, Report, numeric
from autoheal.monitoring.windows import performance

from .controller import assigned, check, progress


def snapshot(s: Service, route: Report) -> Service:
    with s.store.transaction() as rows:
        check(s, rows, route)
        if route["state"] not in ("SHADOW", "CANARY", "ACTIVE", "ROLLED_BACK"):
            raise Fault(409, "terminal_release")
        store = Memory(demo=True)
        store.rows = [
            e
            for e in rows
            if isinstance(e.payload, (Version, Run, Change))
            or (
                isinstance(e.payload, Observation)
                and e.payload.kind == "release"
                and e.payload.data == route
            )
        ]
    worker = Service(store, clock=s.clock, maturity=s.maturity)
    worker.artifacts = s.artifacts.copy()
    return worker


def observations(worker: Service, route: Report, cutoff: datetime) -> list[Report]:
    if cutoff > worker.clock():
        raise Fault(422, "future_cutoff")
    with worker.store.transaction() as rows:
        visible = [e for e in rows if e.recorded <= cutoff]
    labels: dict[str, Entry] = {}
    for e in visible:
        f = e.payload
        if isinstance(f, Feedback) and f.outcome.available_at <= cutoff:
            prev = labels[f.prediction_id].payload if f.prediction_id in labels else None
            if not isinstance(prev, Feedback) or prev.outcome.revision < f.outcome.revision:
                labels[f.prediction_id] = e
    out = []
    for d in items(visible, Decision):
        p = d.result
        tx = d.tx
        child = p.model_id == route["model_id"]
        if (
            p.release_id != route["release_id"]
            or p.routing_revision != route["revision"]
            or tx.arrival_at <= datetime.fromisoformat(route["at"])
            or child != assigned(route, tx.account_id)
            or p.model_id not in (route["model_id"], route["previous"])
        ):
            raise Fault(409, "routing_mismatch")
        row: Report = dict(
            id=p.prediction_id,
            account=stable_id(tx.account_id),
            segment=tx.channel,
            arrival=tx.arrival_at.isoformat(),
            predicted=p.predicted_at.isoformat(),
            child=child,
            score=p.score,
            shadow=d.shadow_score,
            ms=p.latency_ms,
            shadow_ms=d.shadow_ms,
            routing_ms=d.routing_ms,
            error=d.challenger_error,
            target=None,
        )
        if p.prediction_id in labels:
            entry = labels[p.prediction_id]
            f = entry.payload
            assert isinstance(f, Feedback)
            eligible = max(f.outcome.available_at, entry.recorded, tx.arrival_at + worker.maturity)
            if eligible <= cutoff:
                row.update(
                    target=f.outcome.visible(tx, cutoff),
                    revision=f.outcome.revision,
                    available=f.outcome.available_at.isoformat(),
                    eligible=eligible.isoformat(),
                )
        out.append(row)
    return out


def arm(rows: list[Report], field: str, threshold: float, p: Policy) -> Report:
    known = [r for r in rows if r["target"] is not None and r[field] is not None]
    y = [r["target"] for r in known]
    n = len(y)
    positive = sum(y)
    metrics = performance(y, [r[field] for r in known], threshold, p)
    interval = None
    if positive:
        recall = metrics["recall"]
        z = 1.96
        mid = recall + z * z / (2 * positive)
        spread = z * sqrt(recall * (1 - recall) / positive + z * z / (4 * positive**2))
        interval = [max(0.0, (mid + k * spread) / (1 + z * z / positive)) for k in (-1, 1)]
    coverage = n / max(1, len(rows))
    return dict(
        n=len(rows),
        mature=n,
        positive=positive,
        negative=n - positive,
        coverage=coverage,
        supported=n >= 100
        and min(positive, n - positive) >= p.per_class
        and coverage >= p.coverage,
        recall_wilson=interval,
        metrics=metrics,
    )


def health(route: Report, data: list[Report]) -> Report:
    p = Policy.model_validate(route["policy"])
    t = route["candidate"]["threshold"]
    shadow = route["state"] == "SHADOW"
    dual = shadow or route["state"] == "CANARY"
    restored = route["state"] == "ROLLED_BACK"
    selected = [r for r in data if r["child"]]
    control = [r for r in data if not r["child"]]
    left = arm(control, "score", t, p)
    right = arm(data if shadow else selected, "shadow" if shadow else "score", t, p)
    effective = arm(data, "score", t, p)
    tested = left if restored else right
    reference = route["reference"]
    operational = [r["ms"] + (r["shadow_ms"] or 0) for r in data]
    pairs = [r for r in data if r["shadow"] is not None]
    compared = [r["shadow"] for r in pairs] if shadow else [r["score"] for r in selected]
    supported = tested["supported"] and (not dual or left["supported"])
    gates: Report = {}
    if supported:
        m = tested["metrics"]
        gates = dict(
            recall=m["recall"] >= p.recall_floor,
            fpr=m["fpr"] <= p.max_fpr,
            ap=m["average_precision"] >= reference["average_precision"] - p.ap_drop / 2,
            cost=m["cost_per_event"] <= reference["cost_per_event"] + p.cost_rise / 2,
        )
        if dual:
            base = left["metrics"]
            gates.update(
                benefit=m["average_precision"] >= base["average_precision"] + p.improvement,
                lower_cost=m["cost_per_event"] < base["cost_per_event"],
                brier=m["brier"] <= base["brier"],
                recall_gain=m["recall"] >= base["recall"],
            )
    segments = {}
    for k in sorted({r["segment"] for r in data}):
        subset = [r for r in data if r["segment"] == k]
        segments[k] = [len(subset), sum(r["child"] for r in subset)]
        if supported:
            sub = arm(
                [r for r in subset if shadow or r["child"] != restored],
                "shadow" if shadow else "score",
                t,
                p,
            )
            gates["channel_" + k] = (
                sub["supported"]
                and sub["metrics"]["recall"] >= p.recall_floor
                and sub["metrics"]["fpr"] <= p.max_fpr
            )
    errors = sum(r["error"] for r in data)
    return dict(
        stage=route["state"],
        revision=route["revision"],
        n=len(data),
        configured_pct=route["allocation"],
        observed_pct=100 * len(selected) / len(data) if data else None,
        segments=segments,
        errors=errors,
        error_rate=errors / len(data) if data else None,
        latency_breach=bool(operational and mean(operational) > p.latency_ms),
        effective=effective,
        incumbent=left,
        challenger=right,
        supported=supported,
        passed=bool(gates) and all(gates.values()),
        gates=gates,
        serving_ms=mean(r["ms"] for r in data) if data else None,
        routing_ms=mean(r["routing_ms"] for r in data) if data else None,
        challenger_ms=mean(r["ms"] for r in selected) if selected else None,
        overhead_ms=mean(r["shadow_ms"] for r in pairs) if pairs else None,
        disagreement=mean(int((r["score"] >= t) != (r["shadow"] >= t)) for r in pairs)
        if pairs
        else None,
        absolute_difference=mean(abs(r["score"] - r["shadow"]) for r in pairs) if pairs else None,
        scores=numeric([r["score"] for r in control], compared, p) if dual else None,
        dataset=stable_id([r["id"] for r in data]),
    )


def finish(s: Service, route: Report, worker: Service) -> Report:
    data = observations(worker, route, s.clock())
    report = health(route, data)
    report["delay_s"] = (
        (s.clock() - datetime.fromisoformat(data[0]["arrival"])).total_seconds() if data else None
    )
    with s.store.transaction(True) as rows:
        check(s, rows, route)
        if len(data) > 512:
            raise Fault(409, "cohort_limit")
        save(
            s,
            rows,
            "exposures",
            dict(release_id=route["release_id"], revision=route["revision"], observations=data),
        )
        return progress(s, rows, route, report)
