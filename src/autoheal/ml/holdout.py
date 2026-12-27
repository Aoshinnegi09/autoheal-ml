"""Frozen research evaluation. Standalone synthetic inputs only."""

import sys
from datetime import timedelta
from importlib import import_module
from pathlib import Path
from time import perf_counter
from typing import Any

import numpy as np
import psutil

from autoheal.core.reproducibility import file_checksum, stable_id
from autoheal.features import DEFAULT, signature
from autoheal.features.history import History, Labels
from autoheal.monitoring.stats import Policy, categorical, numeric

from .backend import Library, calibrate, inputs, train
from .cohort import START, cohort
from .comparison import POLICY, recipes
from .experiment import save
from .metrics import evaluate, select
from .research import GRID, Report, Rows, boost, guard, metrics, scores, truth
from .temporal import outer
from .uncertainty import cluster_interval

PLAN_HASH = "c95b74f2699e933f895682b72f65eefef028dbdc42f7b6f0fa10c6ef3eb386dc"
LIMIT = POLICY.model_copy(update={"capacity": 16})


def split(rows: Rows) -> tuple[Rows, Rows]:
    edge = START + timedelta(days=46)
    eligible = tuple(r for r in rows if r.stage == "threshold" and r.target is not None)
    early = tuple(
        r
        for r in eligible
        if r.available and r.available <= edge and r.tx.arrival_at + timedelta(hours=6) <= edge
    )
    late = tuple(r for r in eligible if r.tx.arrival_at >= edge)
    for group in early, late:
        y = truth(group)
        if min(sum(y), len(y) - sum(y)) < 5:
            raise ValueError("class support")
    return early, late


def capacity(y: list[bool], s: list[float], percent: int) -> Report:
    if percent not in (1, 5, 10, 20) or not sum(y) or len(y) != len(s):
        raise ValueError("support")
    k = len(y) * percent // 100
    if not k:
        raise ValueError("capacity")
    tp = sum(y[i] for i in sorted(range(len(y)), key=s.__getitem__, reverse=True)[:k])
    missed = (sum(y) - tp) * POLICY.fn
    false = (k - tp) * POLICY.fp
    cost = missed + false + k * POLICY.review
    return dict(
        k=k,
        precision=tp / k,
        recall=tp / sum(y),
        missed_minor=missed,
        false_minor=false,
        cost_minor=cost,
        per_event_minor=cost / len(y),
    )


def domain(a: Rows, b: Rows, seed: int) -> Report:
    """Fixed vocabulary and held-out accounts. No clock, outcomes or history."""
    groups = [[], []]  # type: list[list[list[float]]]
    targets = [[], []]  # type: list[list[bool]]
    for label, rows in enumerate((a, b)):
        for r in rows:
            t = r.tx
            side = int(int(t.account_id[1:]) % 3 == 0)
            groups[side].append(
                [
                    np.log1p(t.amount_minor),
                    float(t.channel == "mobile"),
                    float(t.channel == "web"),
                    *[float(t.category == c) for c in ("travel", "food", "retail")],
                ]
            )
            targets[side].append(bool(label))
    if any(min(sum(y), len(y) - sum(y)) < 30 for y in targets):
        raise ValueError("domain support")
    estimator = import_module("sklearn.ensemble").RandomForestClassifier(
        n_estimators=24,
        max_depth=4,
        min_samples_leaf=10,
        random_state=seed,
        n_jobs=1,
        class_weight="balanced",
    )
    estimator.fit(groups[0], targets[0])
    x = np.array(groups[1])
    y = targets[1]
    s = estimator.predict_proba(x)[:, 1].tolist()

    def auc(labels: list[bool], values: list[float]) -> float:
        return float(evaluate(labels, values)["roc_auc"])

    base = auc(y, s)
    rng = np.random.default_rng(seed)
    losses = {}
    for name, cols in (
        ("amount", slice(0, 1)),
        ("channel", slice(1, 3)),
        ("category", slice(3, 6)),
    ):
        changes = []
        for _ in range(5):
            z = x.copy()
            z[:, cols] = rng.permutation(x[:, cols])
            changes.append(base - auc(y, estimator.predict_proba(z)[:, 1].tolist()))
        losses[name] = float(np.mean(changes))
    null = [auc(rng.permutation(y).tolist(), s) for _ in range(99)]
    return dict(
        auc=base,
        n=len(y),
        null95=float(np.quantile(null, 0.95)),
        loss=losses,
        amount=numeric([r.tx.amount_minor for r in a], [r.tx.amount_minor for r in b], Policy()),
        channel=categorical([r.tx.channel for r in a], [r.tx.channel for r in b]),
    )


def sensitivity(m: Library, rows: Rows, labels: Labels, i: int) -> Report:
    from copy import copy

    if not 0 <= i < len(rows) or m.recipe.algorithm != "logistic":
        raise ValueError("example")
    history = History(labels=labels)
    for j in range(i):
        history.push(rows[j].tx, j)
    t = rows[i].tx
    vectors = []
    variants: list[Report] = []
    for amount in dict.fromkeys((t.amount_minor, max(1, t.amount_minor // 2), t.amount_minor * 2)):
        for channel in dict.fromkeys((t.channel, "mobile", "web", "pos")):
            # History.push mutates lists. Copy each list while sharing immutable records.
            h = copy(history)
            h.ids = history.ids.copy()
            h.index = history.index.copy()
            for key in h.index:
                h.index[key] = h.index[key].copy()
            v = h.push(
                type(t).model_validate(dict(t.model_dump(), amount_minor=amount, channel=channel)),
                i,
            )
            vectors.append(v)
            variants.append(dict(amount=amount, channel=channel))
    if vectors[0].values != rows[i].vector.values:
        raise ValueError("history mismatch")
    frame = inputs(vectors, DEFAULT, m.recipe)
    pipe = m.pipeline
    terms = pipe[:-1].transform(frame) * pipe[-1].coef_[0]
    if not np.allclose(
        terms.sum(axis=1) + pipe[-1].intercept_[0], pipe.decision_function(frame), atol=1e-8, rtol=0
    ):
        raise ValueError("additivity")
    names = pipe[:-1].get_feature_names_out()

    def top(values: Any) -> Report:
        return {
            str(names[k]): float(values[k]) for k in np.argsort(-np.abs(values))[:6] if values[k]
        }

    for j, s in enumerate(m.score(vectors)):
        variants[j].update(
            score=s,
            delta=top(terms[j] - terms[0]),
            changed={k: v for k, v in vectors[j].values.items() if v != vectors[0].values[k]},
        )
    return dict(
        time=t.event_at.isoformat(),
        category=t.category,
        threshold=0.5,
        original=dict(vectors[0].values),
        terms=top(terms[0]),
        variants=variants,
    )


def report(rows: Rows, s: list[float], cut: float) -> Report:
    d = metrics(rows, s, cut)
    d.pop("points")
    d.update(
        per_event_minor=d["cost_minor"] / len(rows),
        within_limits=d["tp"] + d["fp"] <= 16 and d["recall"] >= 0.1 and d["fpr"] <= 0.1,
    )
    return d


def run(seed: int) -> Report:
    guard()
    plan = Path("docs/holdout-v1/plan.md")
    if seed not in (706, 707, 708, 709) or file_checksum(plan) != PLAN_HASH:
        raise ValueError("protocol")
    for line in plan.read_text().splitlines():
        if "  src/" in line:
            digest, path = line.split()
            if file_checksum(Path(path)) != digest:
                raise ValueError("source drift")
    data, labels, gate = cohort(2000 if seed == 706 else 4000, seed, guard)
    fold = outer(data)
    if gate["status"] != "PASS" or not fold.ready():
        raise ValueError("training gate")
    early, late = split(data.rows)
    identity = dict(
        plan=PLAN_HASH,
        seed=seed,
        dataset=data.manifest["digest"],
        schema=signature(DEFAULT),
        code=file_checksum(Path(__file__)),
    )
    models: Report = {}
    result: Report = dict(
        **identity,
        run=stable_id(identity),
        models=models,
        train=len(fold.train),
        train_pos=sum(truth(fold.train)),
        selection=len(early),
        n=len(late),
        positives=sum(truth(late)),
        eligible=False,
        reason="synthetic research only, release gates untested",
    )
    predictions = {}
    for name in ("logistic", "balanced", "forest", "boost", "weighted_boost"):
        guard()
        start = perf_counter()
        raw = (
            boost(fold, GRID[0 if name == "boost" else 4])
            if "boost" in name
            else train(fold, DEFAULT, recipes()[name], "sklearn")
        )
        assert isinstance(raw, Library)
        if not raw.converged:
            models[name] = dict(status="nonconverged")
            continue
        fitted = calibrate(raw, data)
        fit = perf_counter() - start
        choice = select(early, scores(fitted, early), LIMIT)
        start = perf_counter()
        s = scores(fitted, late)
        latency = perf_counter() - start
        predictions[name] = s
        record = dict(
            id=stable_id([result["run"], name]),
            config=raw.pipeline[-1].get_params(deep=False),
            fit_s=fit,
            ms=1000 * latency,
            rss_mib=psutil.Process().memory_info().rss / 2**20,
            raw=report(late, scores(raw, late), 0.5),
            fixed=report(late, s, 0.5),
            choice=choice,
            selected=report(late, s, choice["threshold"]) if choice["status"] == "OK" else None,
            capacity={str(p): capacity(truth(late), s, p) for p in (1, 5, 10, 20)},
        )
        models[name] = record
        if name == "logistic":
            result["examples"] = [
                sensitivity(raw, data.rows, labels, r.vector.sequence) for r in late[:2]
            ]
    result["domain"] = domain(fold.validation, late, seed)
    result["paired"] = cluster_interval(
        late,
        predictions["weighted_boost"],
        predictions["logistic"],
        seed=seed,
        draws=300,
        stage="threshold",
    )
    return result


if __name__ == "__main__":
    save(Path(sys.argv[2]), run(int(sys.argv[1])))
