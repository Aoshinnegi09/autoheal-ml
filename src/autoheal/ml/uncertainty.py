"""Paired account-cluster percentile intervals for validation AP differences."""

from collections import defaultdict
from collections.abc import Sequence
from math import isfinite
from random import Random
from typing import Any

import numpy as np

from autoheal.features.dataset import Example


def paired_ap(
    rows: Sequence[Example],
    candidate: Sequence[float],
    reference: Sequence[float],
    *,
    draws: int = 1000,
    seed: int = 42,
) -> dict[str, Any]:
    return cluster_interval(rows, candidate, reference, draws=draws, seed=seed, stage="validation")


def cluster_interval(
    rows: Sequence[Example],
    candidate: Sequence[float],
    reference: Sequence[float],
    *,
    stage: str,
    draws: int = 1000,
    seed: int = 42,
) -> dict[str, Any]:
    if (
        not 100 <= draws <= 2000
        or not 0 < len(rows) <= 10000
        or len(rows) != len(candidate)
        or len(rows) != len(reference)
    ):
        raise ValueError("invalid sample size")
    if any(not isfinite(s) for scores in (candidate, reference) for s in scores):
        raise ValueError("invalid scores")
    groups: dict[str, list[int]] = defaultdict(list)
    seen = set()
    for i, r in enumerate(rows):
        if (
            stage not in ("threshold", "validation")
            or r.stage != stage
            or r.target is None
            or r.exclusion
            or r.tx.event_id in seen
        ):
            raise ValueError("unique supervised validation rows required")
        seen.add(r.tx.event_id)
        groups[r.tx.account_id].append(i)
    y = np.asarray([r.target for r in rows], dtype=np.int64)
    clusters = list(groups.values())
    meta = dict(
        accounts=len(groups), draws=draws, seed=seed, level=0.95, method="paired_account_percentile"
    )
    if any(sum(any(y[i] == label for i in group) for group in clusters) < 5 for label in (0, 1)):
        return dict(**meta, status="INSUFFICIENT_DATA", reason="class_cluster_support")

    def ranks(scores: Sequence[float]) -> tuple[np.ndarray[Any, Any], np.ndarray[Any, Any]]:
        s = np.asarray(scores, dtype=float)
        order = np.argsort(-s, kind="stable")
        ends = np.flatnonzero(np.r_[np.diff(s[order]) != 0, True])
        return order, ends

    ranked = [ranks(scores) for scores in (candidate, reference)]

    def difference(weights: np.ndarray[Any, Any]) -> float | None:
        hits = y * weights
        total = hits.sum()
        if not total or total == weights.sum():
            return None
        values = []
        for order, ends in ranked:
            tp = np.cumsum(hits[order])[ends]
            alerts = np.cumsum(weights[order])[ends]
            values.append(
                float((np.diff(tp, prepend=0) * (tp / np.maximum(alerts, 1))).sum() / total)
            )
        return values[0] - values[1]

    rng = Random(seed)
    # Assign the same draw multiplicity to every row of each sampled account.
    membership = np.empty(len(rows), dtype=np.int64)
    for j, indices in enumerate(clusters):
        membership[indices] = j
    samples = []
    for _ in range(draws):
        counts = np.bincount(rng.choices(range(len(groups)), k=len(groups)), minlength=len(groups))
        delta = difference(counts[membership])
        if delta is not None:
            samples.append(delta)
    if len(samples) < 0.95 * draws:
        return dict(
            **meta, status="INSUFFICIENT_DATA", reason="degenerate_draws", valid=len(samples)
        )
    return dict(
        **meta,
        status="OK",
        valid=len(samples),
        delta=difference(np.ones(len(rows), dtype=int)),
        interval=np.quantile(samples, [0.025, 0.975]).tolist(),
    )
