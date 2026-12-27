"""Training diagnostics plus bounded development-only group permutation."""

from collections import Counter
from typing import Any

import numpy as np

from autoheal.features import Config, definitions

from .backend import Library, inputs, train
from .metrics import evaluate
from .models import Recipe
from .temporal import Fold


def diagnose(f: Fold) -> dict[str, Any]:
    if not f.ready():
        raise ValueError("insufficient support")
    c = Config()
    fields = definitions(c)
    train_rows = [r.vector for r in f.train]
    report: dict[str, Any] = {}
    for field in fields:
        values = [r.values[field.name] for r in train_rows]
        counts = Counter(values)
        report[field.name] = dict(
            family=field.family,
            missing=counts[None] / len(values),
            constant=len(counts) == 1,
            near_constant=len(counts) > 1 and max(counts.values()) >= 0.99 * len(values),
        )
    recipe = Recipe(algorithm="logistic", iterations=200)
    frame = inputs(train_rows, c, recipe)
    numeric = frame.select_dtypes(include="number")
    variance = numeric.var(ddof=0)
    corr = numeric.corr(min_periods=100)
    pairs = []
    for i, key in enumerate(corr):
        report[key]["variance"] = float(variance[key]) if np.isfinite(variance[key]) else None
        for other, v in corr[key].iloc[:i].items():
            if abs(v) >= 0.95:
                pairs.append([key, other, float(v)])
    target = np.asarray([r.target for r in f.train], dtype=float)
    proxies = [
        key
        for key in numeric
        if np.array_equal(numeric[key], target) or np.array_equal(numeric[key], 1 - target)
    ]
    model = train(f, c, recipe, "sklearn")
    if not isinstance(model, Library) or not model.converged:
        raise ValueError("logistic diagnostic unavailable")
    val = inputs([r.vector for r in f.validation], c, recipe)
    y = [r.target is True for r in f.validation]

    def ap(x: Any) -> float:
        return float(
            evaluate(y, model.pipeline.predict_proba(x)[:, 1].tolist())["average_precision"]
        )

    base = ap(val)
    rng = np.random.default_rng(42)
    permutations = [rng.permutation(len(val)) for _ in range(3)]
    drops: dict[str, list[float]] = {}
    for family in sorted({field.family for field in fields}):
        cols = [field.name for field in fields if field.family == family]
        drops[family] = []
        for order in permutations:
            changed = val.copy()
            changed[cols] = val[cols].iloc[order].reset_index(drop=True)
            drops[family].append(base - ap(changed))
    return dict(
        features=report,
        high_correlation=pairs,
        direct_matches=proxies,
        ap=base,
        permutation_drop=drops,
    )
