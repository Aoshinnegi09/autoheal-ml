"""Offline trigger experiment. No access to release or serving state."""

from importlib import import_module
from time import perf_counter
from typing import Any

import numpy as np

from .comparison import POLICY
from .research import Report

SCENARIOS = ("stationary", "brief", "sustained", "repeated", "gradual", "delayed")


def comparison(seed: int, scenario: str) -> Report:
    if scenario not in SCENARIOS:
        raise ValueError("scenario")
    rng = np.random.default_rng(seed)
    x = rng.normal(size=(13, 200, 2))
    noise = rng.normal(scale=0.35, size=(13, 200))
    shift = np.array(
        [
            dict(
                stationary=0,
                brief=int(i == 5),
                sustained=int(i >= 5),
                delayed=int(i >= 5),
                repeated=int(i in (3, 4, 5, 9, 10, 11)),
                gradual=min(1, max(0, (i - 4) / 6)),
            )[scenario]
            for i in range(13)
        ]
    )
    y = (1 - 2 * shift[:, None]) * x[:, :, 0] + 0.4 * x[:, :, 1] + noise > 0
    delay = 3 if scenario == "delayed" else 1

    def fit(i: int) -> Any:
        return (
            import_module("sklearn.linear_model").LogisticRegression().fit(x[i, :100], y[i, :100])
        )

    def cost(p: Any, t: Any) -> int:
        return int(
            (p & ~t).sum() * POLICY.fp + (~p & t).sum() * POLICY.fn + p.sum() * POLICY.review
        )

    initial = fit(0)
    out: Report = {}
    for policy in ("static", "scheduled", "adaptive"):
        start = perf_counter()
        model = initial
        errors: dict[int, float] = {}
        attempts: list[int] = []
        accepted = []
        reviews = total = 0
        for i in range(1, 13):
            known = i - delay
            due = policy == "scheduled" and i % 3 == 0
            if (
                policy == "adaptive"
                and errors.get(known, 0) > 0.22
                and (not attempts or i - attempts[-1] >= 2)
            ):
                due = True
            if due and known >= 1:
                attempts.append(i)
                candidate = fit(known)

                def challenge(m: Any, window: int = known) -> int:
                    return cost(m.predict(x[window, 100:]), y[window, 100:])

                if challenge(candidate) < challenge(model):
                    model = candidate
                    accepted.append(i)
            p = model.predict(x[i])
            errors[i] = float(np.mean(p != y[i]))
            total += cost(p, y[i])
            reviews += int(p.sum())
        changes = [i for i in errors if shift[i] > 0 and shift[i - 1] == 0]
        first = changes[0] if changes else 13
        out[policy] = dict(
            cost_minor=total,
            reviews=reviews,
            accuracy=1 - sum(errors.values()) / 12,
            attempts=attempts,
            accepted=accepted,
            rejected=len(attempts) - len(accepted),
            unchanged_attempts=sum(bool(shift[i - delay] == 0) for i in attempts),
            first_action_delay=next((i - first for i in attempts if i >= first), None),
            exposed=sum(200 for e in errors.values() if e > 0.22),
            errors=list(errors.values()),
            seconds=perf_counter() - start,
        )
    return out
