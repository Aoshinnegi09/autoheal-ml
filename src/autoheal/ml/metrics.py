"""Higher scores indicate fraud. Rank ties enter the curve as one group."""

from collections.abc import Sequence
from itertools import groupby
from math import isfinite, log, sqrt
from typing import Any

from pydantic import Field

from autoheal.features.dataset import Example
from autoheal.ingestion import Contract


def ratio(n: float, d: float) -> float | None:
    return n / d if d else None


def evaluate(
    y: Sequence[bool],
    scores: Sequence[float],
    threshold: float = 0.5,
    *,
    probability: bool = True,
    k: int = 10,
    beta: float = 2,
) -> dict[str, Any]:
    if (
        not y
        or len(y) != len(scores)
        or not isfinite(threshold)
        or not isfinite(beta)
        or beta <= 0
        or any(type(t) is not bool for t in y)
        or any(not isfinite(s) or (probability and not 0 <= s <= 1) for s in scores)
    ):
        raise ValueError("invalid scores or labels")
    n = len(y)
    p = sum(y)
    neg = n - p
    order = sorted(range(n), key=scores.__getitem__, reverse=True)
    tp = fp = a = b = 0
    ap = pr = roc = 0.0
    previous = 1.0
    curve = []
    for score, group in groupby(order, key=scores.__getitem__):
        ids = list(group)
        hits = sum(y[i] for i in ids)
        misses = len(ids) - hits
        roc += (a + hits / 2) * misses
        a += hits
        b += misses
        precision = a / (a + b)
        ap += precision * hits
        pr += (precision + previous) * hits / 2
        previous = precision
        curve.append([float(score), precision, ratio(a, p)])
        if score >= threshold:
            tp, fp = a, b
    fn, tn = p - tp, neg - fp
    valid = bool(p and neg)
    top = sum(y[i] for i in order[:k]) if 0 < k <= n else None
    result: dict[str, Any] = dict(
        accuracy=(tp + tn) / n,
        balanced_accuracy=(tp / p + tn / neg) / 2 if valid else None,
        precision=ratio(tp, tp + fp),
        recall=ratio(tp, p),
        fraud_capture=ratio(tp, p),
        specificity=ratio(tn, neg),
        fpr=ratio(fp, neg),
        fnr=ratio(fn, p),
        f1=ratio(2 * tp, 2 * tp + fp + fn),
        fbeta=ratio((1 + beta**2) * tp, (1 + beta**2) * tp + fp + beta**2 * fn),
        beta=beta,
        tp=tp,
        tn=tn,
        fp=fp,
        fn=fn,
        confusion=[[tn, fp], [fn, tp]],
        alert_rate=(tp + fp) / n,
        mcc=ratio(tp * tn - fp * fn, sqrt((tp + fp) * p * neg * (tn + fn))),
        average_precision=ap / p if valid else None,
        pr_auc=pr / p if valid else None,
        roc_auc=roc / (p * neg) if valid else None,
        curve=curve,
        k=k,
        precision_at_k=top / k if top is not None else None,
        recall_at_k=ratio(top, p) if top is not None else None,
    )
    if probability:
        bins = []
        for j in range(10):
            ix = [i for i, s in enumerate(scores) if min(9, int(s * 10)) == j]
            if ix:
                bins.append(
                    [
                        j,
                        len(ix),
                        sum(scores[i] for i in ix) / len(ix),
                        sum(y[i] for i in ix) / len(ix),
                    ]
                )
        result.update(
            brier=sum((s - t) ** 2 for s, t in zip(scores, y, strict=True)) / n,
            log_loss=-sum(
                log(max(1e-15, s if t else 1 - s)) for s, t in zip(scores, y, strict=True)
            )
            / n,
            bins=bins,
            ece=sum(size * abs(pred - actual) for _, size, pred, actual in bins) / n,
        )
    return result


class Costs(Contract):
    fp: int = Field(ge=0)
    fn: int = Field(ge=0)
    review: int = Field(ge=0)
    capacity: int = Field(ge=0)
    precision: float = Field(default=0, ge=0, le=1)
    recall: float = Field(default=0, ge=0, le=1)
    max_fpr: float = Field(default=1, ge=0, le=1)


def select(
    rows: Sequence[Example], scores: Sequence[float], policy: Costs, *, probability: bool = True
) -> dict[str, Any]:
    if any(r.stage != "threshold" or r.target is None for r in rows):
        raise ValueError("threshold slice only")
    y = [r.target is True for r in rows]
    evaluate(y, scores, probability=probability)
    p = sum(y)
    neg = len(y) - p
    if min(p, neg) < 5:
        return dict(status="INSUFFICIENT_DATA")
    total = sum(r.tx.amount_minor for r in rows if r.target)
    tp = fp = captured = 0
    best = None
    for s, g in groupby(
        sorted(range(len(y)), key=scores.__getitem__, reverse=True), key=scores.__getitem__
    ):
        for i in g:
            if y[i]:
                tp += 1
                captured += rows[i].tx.amount_minor
            else:
                fp += 1
        if tp + fp > policy.capacity or fp / neg > policy.max_fpr:
            break
        if tp / (tp + fp) < policy.precision or tp / p < policy.recall:
            continue
        cost = fp * policy.fp + (p - tp) * policy.fn + (tp + fp) * policy.review
        candidate = (cost, tp + fp, -s, captured)
        if best is None or candidate < best:
            best = candidate
    if best is None:
        return dict(status="INFEASIBLE")
    cost, alerts, negative, value = best
    return dict(
        status="OK",
        cost_minor=cost,
        alerts=alerts,
        threshold=-negative,
        captured_minor=value,
        missed_minor=total - value,
    )


def calibration(
    rows: Sequence[Example], scores: Sequence[float], *, probability: bool
) -> dict[str, Any]:
    """Descriptive reliability only. Reserve fitted calibration for stronger samples."""
    if not probability or any(r.stage != "calibration" or r.target is None for r in rows):
        raise ValueError("calibration requires eligible probability rows")
    if len(rows) != len(scores):
        raise ValueError("score length")
    y = [r.target is True for r in rows]
    if min(sum(y), len(y) - sum(y)) < 20 or len(y) < 100:
        return dict(status="INSUFFICIENT_DATA", positive=sum(y), negative=len(y) - sum(y))
    metrics = evaluate(y, scores)
    return dict(
        status="DESCRIPTIVE", bins=metrics["bins"], brier=metrics["brier"], ece=metrics["ece"]
    )
