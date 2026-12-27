"""Descriptive statistics on the training slice, including excluded rows."""

from collections import Counter
from importlib import import_module
from math import sqrt
from statistics import mean, median, stdev, variance
from typing import Any

from autoheal.contracts import Transaction

from . import definitions
from .dataset import Dataset


def distribution(values: list[float]) -> dict[str, Any]:
    if not values:
        return {"n": 0}
    x = sorted(values)
    n = len(x)

    def q(p: int) -> float:
        return x[((n - 1) * p + 50) // 100]

    sd = stdev(x) if n > 1 else None
    centered = [a - x[0] for a in x]
    center = mean(centered)
    return dict(
        n=n,
        min=x[0],
        max=x[-1],
        mean=mean(x),
        median=median(x),
        variance=variance(x) if sd is not None else None,
        std=sd,
        p25=q(25),
        p75=q(75),
        p95=q(95),
        p99=q(99),
        iqr=q(75) - q(25),
        skew=sum(((a - center) / sd) ** 3 for a in centered) / n if sd else None,
    )


def cramers_v(groups: dict[str, Counter[str]]) -> float | None:
    """Binary outcome contingency association with expected counts of at least five."""
    total = sum(g["confirmed"] for g in groups.values())
    if not total or len(groups) < 2:
        return None
    fraction = sum(g["fraud"] for g in groups.values()) / total
    chi = 0.0
    for g in groups.values():
        expected = g["confirmed"] * fraction
        other = g["confirmed"] - expected
        if min(expected, other) < 5:
            return None
        chi += (g["fraud"] - expected) ** 2 * (1 / expected + 1 / other)
    return sqrt(chi / total)


def profile(data: Dataset, high_minor: int = 100000) -> dict[str, Any]:
    if high_minor <= 0:
        raise ValueError("positive threshold required")
    rows = data.training()
    if not rows:
        raise ValueError("empty training slice")
    for r in rows:
        r.vector.validate(data.config)
    tx = [r.tx for r in rows]
    amounts = [t.amount_minor for t in tx]
    accounts = Counter(t.account_id for t in tx)
    merchants = Counter(t.merchant_id for t in tx)
    labels = Counter(
        "fraud" if r.target else "legitimate" if r.target is False else r.exclusion for r in rows
    )
    known = labels["fraud"] + labels["legitimate"]
    n = len(rows)
    diagnostics = {}
    numeric = {}
    for f in definitions(data.config):
        col = [r.vector.values[f.name] for r in rows]
        counts = Counter(col)
        diagnostics[f.name] = dict(
            missing_pct=100 * counts[None] / n,
            cardinality=len(counts) - int(None in counts),
            constant=len(counts) == 1,
            near_constant=0.99 * n <= max(counts.values()) < n,
        )
        if f.dtype in ("float", "int") and len(counts) > 1 and n >= 20:
            numeric[f.name] = col[:500]
    correlations = []
    if numeric:
        frame = import_module("pandas").DataFrame(numeric, dtype=float)
        for method in ("pearson", "spearman"):
            matrix = frame.corr(method=method, min_periods=20)
            for i, a in enumerate(matrix):
                for b, v in matrix[a].iloc[:i].items():
                    if abs(v) >= 0.95:
                        correlations.append([method, a, b, float(v)])
    associations = {}
    segments = {}
    for key in ("hour", "weekday", "category", "channel"):
        groups: dict[str, Counter[str]] = {}
        for r in rows:
            group = groups.setdefault(str(r.vector.values[key]), Counter())
            group["total"] += 1
            group["confirmed"] += int(r.target is not None)
            group["fraud"] += int(r.target is True)
        associations[key] = cramers_v(groups)
        segments[key] = {
            k: dict(g, prevalence=g["fraud"] / g["confirmed"] if g["confirmed"] else None)
            for k, g in groups.items()
        }
    velocity = f"account_{data.config.windows[0]}m_velocity"
    return dict(
        summary=f"{n} training events, {known} supervised, {labels['fraud']} confirmed frauds",
        schema=list(Transaction.model_fields),
        feature_version=rows[0].vector.version,
        source=data.train_sources,
        records=n,
        unique=len({t.event_id for t in tx}),
        accounts=len(accounts),
        merchants=len(merchants),
        period=[tx[0].arrival_at.isoformat(), tx[-1].arrival_at.isoformat()],
        amount=distribution([a for a in amounts]),
        amount_bins_digits=dict(Counter(len(str(a)) for a in amounts)),
        high_minor=high_minor,
        high_fraction=sum(a >= high_minor for a in amounts) / n,
        labels=dict(labels),
        coverage=known / n,
        prevalence=labels["fraud"] / known if known else None,
        neg_per_positive=labels["legitimate"] / labels["fraud"] if labels["fraud"] else None,
        delay_s=distribution(
            [(r.available - r.tx.arrival_at).total_seconds() for r in rows if r.available]
        ),
        revised=sum((r.revision or 0) > 1 for r in rows),
        by_class={
            str(y): distribution([r.tx.amount_minor for r in rows if r.target is y])
            for y in (True, False)
        },
        segments=segments,
        cramers_v=associations,
        correlation_rows=min(n, 500),
        raw_missing={
            field: sum(getattr(t, field) is None for t in tx) for field in Transaction.model_fields
        },
        plan=data.plan.model_dump(mode="json"),
        account_activity=distribution([a for a in accounts.values()]),
        merchant_activity=distribution([a for a in merchants.values()]),
        velocity=distribution(
            [v for r in rows if isinstance(v := r.vector.values[velocity], float)]
        ),
        cold_fraction=sum(r.vector.values["account_new"] is True for r in rows) / n,
        features=diagnostics,
        correlations=correlations,
    )
