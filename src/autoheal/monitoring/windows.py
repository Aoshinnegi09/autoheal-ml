"""Point-in-time reconstruction from decisions and bitemporal feedback."""

from collections import Counter
from dataclasses import dataclass, replace
from datetime import datetime

from autoheal.backend.service import Service, items
from autoheal.backend.store import Decision, Feedback, Observation
from autoheal.contracts import Outcome, utc
from autoheal.core.reproducibility import stable_id
from autoheal.features import DEFAULT, signature
from autoheal.features.dataset import Example
from autoheal.features.history import History
from autoheal.ml.metrics import evaluate

from .stats import Policy, Report


def performance(y: list[bool], scores: list[float], threshold: float, p: Policy) -> Report:
    if not y:
        return {}
    m = evaluate(y, scores, threshold)
    cost = m["fp"] * p.fp_minor + m["fn"] * p.fn_minor
    return dict(
        **{
            k: m[k]
            for k in (
                "precision",
                "recall",
                "f1",
                "average_precision",
                "roc_auc",
                "fpr",
                "fnr",
                "confusion",
                "brier",
            )
        },
        prevalence=sum(y) / len(y),
        cost_minor=cost,
        cost_per_event=cost / len(y),
    )


@dataclass(frozen=True)
class Window:
    meta: Report
    data: list[Report]
    examples: list[Example]

    def stage(self, name: str) -> tuple[Example, ...]:
        return tuple(replace(e, stage=name) for e in self.examples)


def window(
    s: Service, p: Policy, start: datetime, end: datetime, at: datetime, limit: int = 512
) -> Window:
    if not utc(start) < utc(end) <= utc(at) <= s.clock() or not 1 <= limit <= 512:
        raise ValueError("window bounds")
    start, end, at = utc(start), utc(end), utc(at)
    with s.store.transaction() as rows:
        visible = [r for r in rows if r.recorded <= at]
    labels: dict[str, tuple[Outcome, datetime]] = {}
    counts: Counter[str] = Counter()
    issues: Counter[str] = Counter()
    for row in visible:
        f = row.payload
        if isinstance(f, Observation) and f.kind == "quarantine" and start <= row.recorded < end:
            issues[f.data["reason"]] += 1
        if isinstance(f, Feedback) and f.outcome.available_at <= at:
            key = f.prediction_id
            if key in labels and labels[key][0].revision >= f.outcome.revision:
                issues["revision_order"] += 1
                continue
            labels[key] = (f.outcome, row.recorded)
            counts[key] += 1
    history = History()
    samples = []
    for i, d in enumerate(items(visible, Decision)):
        if d.tx.arrival_at >= end:
            continue
        v = history.push(d.tx, i)
        if start <= d.tx.arrival_at:
            samples.append((d, v))
    samples = samples[-limit:]
    data: list[Report] = []
    examples = []
    missing = immature = revisions = late = 0
    model_ids = {d.result.model_id for d, _ in samples}
    thresholds = {d.result.threshold for d, _ in samples}
    if len(model_ids) > 1 or len(thresholds) > 1:
        raise ValueError("mixed deployments")
    threshold = next(iter(thresholds), None)
    y = []
    scores = []
    ids = []
    for d, v in samples:
        result = d.result
        tx = d.tx
        late += int(tx.arrival_at > tx.event_at)
        key = result.prediction_id
        revisions += max(0, counts[key] - 1)
        data.append(dict({k: v.values[k] for k in p.features}, score=result.score))
        ids.append([key, tx.model_dump(mode="json"), result.score])
        if key not in labels:
            missing += 1
            continue
        o, receipt = labels[key]
        if at - tx.arrival_at < s.maturity:
            immature += 1
            continue
        target = o.visible(tx, at)
        if target is None:
            raise ValueError("invisible")
        examples.append(
            Example(tx, v, "train", target, None, o.revision, max(receipt, o.available_at))
        )
        ids[-1].append(o.model_dump(mode="json"))
        y.append(target)
        scores.append(result.score)
    n = len(samples)
    coverage = len(y) / max(1, n)
    enough = (
        len(y) >= p.samples
        and min(sum(y), len(y) - sum(y)) >= p.per_class
        and coverage >= p.coverage
    )
    if n and (at - samples[-1][0].tx.arrival_at - s.maturity).total_seconds() > p.freshness_s:
        issues["stale"] += 1
    meta: Report = dict(
        dataset=stable_id(ids),
        model_id=next(iter(model_ids), None),
        features=signature(DEFAULT),
        threshold=threshold,
        start=start.isoformat(),
        end=end.isoformat(),
        at=at.isoformat(),
        n=n,
        limit=limit,
        method="arrival-v1/holm-v1",
        policy=p.model_dump(mode="json"),
        maturity_s=s.maturity.total_seconds(),
        missing=missing,
        immature=immature,
        mature=len(y),
        positive=sum(y),
        negative=len(y) - sum(y),
        coverage=coverage,
        supported=enough,
        revisions=revisions,
        late=late,
        issues=dict(issues),
        flagged_rate=sum(d.result.risk == "flag" for d, _ in samples) / n if n else None,
        performance=performance(y, scores, threshold, p) if threshold is not None else {},
    )
    meta["window_id"] = stable_id(meta)
    return Window(meta, data, examples)


def reconstruct(s: Service, w: Window) -> Window:
    """Use only immutable ledger decisions and cutoffs for a release comparison."""
    m = w.meta
    rebuilt = window(
        s,
        Policy.model_validate(m["policy"]),
        datetime.fromisoformat(m["start"]),
        datetime.fromisoformat(m["end"]),
        datetime.fromisoformat(m["at"]),
        m["limit"],
    )
    if rebuilt.meta != m or rebuilt.data != w.data:
        raise ValueError("altered evidence")
    return rebuilt
