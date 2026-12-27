"""Paired cost accounting and separate synthetic time-of-day generalization probe."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from random import Random
from statistics import mean
from time import perf_counter

from autoheal.backend.registry import pack
from autoheal.backend.service import Service, items
from autoheal.backend.store import Decision, Feedback, records
from autoheal.contracts import Transaction
from autoheal.core.reproducibility import stable_id
from autoheal.features import DEFAULT
from autoheal.features.dataset import Example
from autoheal.features.history import History
from autoheal.ml.models import Recipe, fit
from autoheal.ml.temporal import Fold
from autoheal.monitoring.stats import Policy, Report
from autoheal.monitoring.windows import performance


def counterfactual(worker: Service, route: Report) -> Report:
    """Replay immutable transactions with the original frozen incumbent only."""
    with worker.store.transaction() as rows:
        _, model = worker.bundle(rows, route["previous"])
        txs = items(rows, Decision)
        labels = {r.prediction_id: r.outcome for r in items(rows, Feedback)}
    history = History()
    tick = perf_counter()
    scores = model.score([history.push(d.tx, i) for i, d in enumerate(txs)])
    elapsed = (perf_counter() - tick) * 1000
    target = []
    for d in txs:
        y = labels[d.result.prediction_id].visible(d.tx, worker.clock())
        if y is None or worker.clock() - d.tx.arrival_at < worker.maturity:
            raise ValueError("immature replay")
        target.append(y)
    return dict(
        dataset=stable_id([d.result.prediction_id for d in txs]),
        n=len(scores),
        compute_ms=elapsed,
        metrics=performance(
            target, scores, route["incumbent"]["threshold"], Policy.model_validate(route["policy"])
        ),
    )


def strategies(s: Service, static: list[Report], report: Report) -> Report:
    with s.store.transaction() as rows:
        events = records(rows, "transition")
        validation = next(e for e in events if e["state"] == "EVALUATING")
        train = next(e for e in events if e["state"] == "RETRAINING")
        prefix = items(rows, Decision)
        targets = {f.prediction_id: f.outcome.fraud for f in items(rows, Feedback)}
        reference = records(rows, "reference")[0]["meta"]
    stages = report["stages"]
    assert len(stages) == len(static) and all(
        r["dataset"] == q["dataset"] for r, q in zip(stages, static, strict=True)
    )
    common = performance(
        [targets[d.result.prediction_id] for d in prefix],
        [d.result.score for d in prefix],
        reference["threshold"],
        Policy.model_validate(reference["policy"]),
    )
    first = datetime.fromisoformat(reference["at"])
    scheduled = first + timedelta(days=21)
    if scheduled != datetime.fromisoformat(train["at"]):
        raise ValueError("different training cutoffs require independent fits")
    actual = dict(
        attempts=1,
        independent_passes=1,
        training_ms=validation["training_ms"],
        total_minor=common["cost_minor"]
        + sum(x["effective"]["metrics"]["cost_minor"] for x in stages),
        final=stages[-1]["effective"]["metrics"],
        release_outcome=report["state"],
    )
    return dict(
        initial_model=report["previous"],
        period_days=21,
        scheduled_at=scheduled.isoformat(),
        triggered_at=train["at"],
        stream_id=stable_id(
            [[d.result.prediction_id for d in prefix], *[x["dataset"] for x in static]]
        ),
        n=len(prefix) + sum(x["n"] for x in static),
        common_prefix_minor=common["cost_minor"],
        static=dict(
            attempts=0,
            independent_passes=0,
            total_minor=common["cost_minor"] + sum(x["metrics"]["cost_minor"] for x in static),
            final=static[-1]["metrics"],
            replay_ms=sum(x["compute_ms"] for x in static),
        ),
        scheduled=actual,
        intelligent=actual,
        shared_execution=True,
        limitation="First 21-day scheduled fit coincides with the evidence-triggered fit. One attempt per strategy.",
    )


def temporal(s: Service) -> Report:
    """Use the same held-out amounts at four hours. No model is registered."""
    with s.store.transaction() as rows:
        _, original = s.bundle(rows, records(rows, "release")[0]["previous"])
    rng = Random(590)
    start = datetime(2021, 1, 1, tzinfo=UTC)

    def event(i: int, t: datetime, a: int) -> Transaction:
        return Transaction(
            event_id=str(i),
            account_id=f"a{i}",
            merchant_id=f"m{i}",
            amount_minor=a,
            channel="web",
            category="retail",
            event_at=t,
            arrival_at=t,
        )

    h = History()
    samples = []
    for i in range(360):
        t = start + timedelta(minutes=i * 6)
        tx = event(i, t, rng.randrange(100, 100000))
        y = (tx.amount_minor > 69000) != (rng.random() < 0.1)
        samples.append(
            Example(
                tx,
                h.push(tx, i),
                "train" if i < 240 else "validation",
                y,
                None,
                1,
                t + timedelta(minutes=1),
            )
        )
    fold = Fold(
        start,
        start + timedelta(days=1),
        start + timedelta(days=2),
        tuple(samples[:240]),
        tuple(samples[240:]),
        0,
        0,
    )
    wide = fit(fold, DEFAULT, Recipe(algorithm="logistic", families="basic", solver="newton"))
    amounts = [rng.randrange(100, 100000) for _ in range(120)]
    results = []
    p = Policy()
    for hour in (0, 6, 12, 18):
        h = History()
        vectors = [
            h.push(
                event(500 + i, datetime(2021, 1, 6, hour, tzinfo=UTC) + timedelta(seconds=i), a), i
            )
            for i, a in enumerate(amounts)
        ]
        for name, model in (("original", original), ("full-day-v1", wide)):
            scores = model.score(vectors)
            m = performance([a > 69000 for a in amounts], scores, 0.5, p)
            cols = [i for i, k in enumerate(model.pipeline.names) if k in ("hour_sin", "hour_cos")]
            contribution = float(
                (model.pipeline.transform(vectors)[:, cols] @ model.coefficients[cols]).mean()
            )
            results.append(
                dict(
                    hour=hour,
                    model=name,
                    metrics=m,
                    mean_score=mean(scores),
                    cyclic_logit=contribution,
                    eligible=m["recall"] >= p.recall_floor and m["fpr"] <= p.max_fpr,
                )
            )
    return dict(
        seed=590,
        training_n=240,
        holdout_n=120,
        amounts_id=stable_id(amounts),
        artifact=sha256(pack(wide)).hexdigest(),
        results=results,
    )
