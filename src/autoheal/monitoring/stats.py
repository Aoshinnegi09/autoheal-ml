"""Frozen quantile bins and simultaneous distribution comparisons."""

from collections import Counter
from math import isfinite
from typing import Any, Self

import numpy as np
from pydantic import Field, model_validator
from scipy import stats  # type: ignore[import-untyped]
from scipy.spatial.distance import jensenshannon  # type: ignore[import-untyped]

from autoheal.backend.registry import Probability, Record
from autoheal.features import DEFAULT, definitions

Report = dict[str, Any]
FIELDS = {d.name: d for d in definitions(DEFAULT)}


class Policy(Record):
    version: str = "demo-policy-v1"
    features: tuple[str, ...] = (
        "amount_minor",
        "account_60m_count",
        "account_60m_velocity",
        "account_60m_mean",
        "merchant_60m_count",
        "hour",
        "channel",
        "category",
    )
    bins: int = Field(default=5, ge=2, le=20)
    samples: int = Field(default=50, ge=30)
    per_class: int = Field(default=5, ge=5)
    coverage: Probability = Field(default=0.9, ge=0.8)
    alpha: Probability = 0.05
    effect: Probability = 0.20
    investigate: float = Field(default=0.10, gt=0)
    substantial: float = Field(default=0.25, gt=0)
    ap_drop: Probability = 0.15
    relative_drop: Probability = 0.2
    cost_rise: float = Field(default=50, gt=0)
    consecutive: int = Field(default=2, ge=2)
    cooldown_s: int = Field(default=86400, ge=1)
    freshness_s: int = Field(default=86400, ge=1)
    improvement: Probability = 0.1
    recall_floor: Probability = 0.75
    max_fpr: Probability = 0.2
    latency_ms: float = Field(default=25, gt=0)
    fp_minor: int = Field(default=100, gt=0)
    fn_minor: int = Field(default=1000, gt=0)

    @model_validator(mode="after")
    def validate_fields(self) -> Self:
        if (
            not 1 <= len(set(self.features)) == len(self.features) <= 24
            or set(self.features) - FIELDS.keys()
            or self.investigate >= self.substantial
        ):
            raise ValueError("invalid monitoring configuration")
        return self


def holm(values: dict[str, float], family_size: int | None = None) -> dict[str, float]:
    adjusted = {}
    prev = 0.0
    for i, (k, p) in enumerate(sorted(values.items(), key=lambda pair: pair[1])):
        prev = max(prev, min(1.0, p * ((family_size or len(values)) - i)))
        adjusted[k] = prev
    return adjusted


def numeric(a: list[Any], b: list[Any], policy: Policy) -> Report:
    def clean(values: list[Any]) -> list[float]:
        return [float(x) for x in values if x is not None and isfinite(x)]

    x, y = clean(a), clean(b)
    out: Report = dict(
        n=[len(x), len(y)],
        missing=[len(a) - len(x), len(b) - len(y)],
        mean=[sum(v) / len(v) if v else None for v in (x, y)],
        psi=None,
        ks=None,
        p=None,
        wasserstein=None,
    )
    if not x or not y:
        return out
    lo, hi = min(x), max(x)
    cuts = sorted(
        {float(q) for q in np.quantile(x, np.linspace(0, 1, policy.bins + 1)) if lo < q < hi}
    )

    def counts(v: list[float], n: int) -> list[int]:
        inside = [t for t in v if lo <= t <= hi]
        return [
            sum(t < lo for t in v),
            *np.bincount(
                np.searchsorted(cuts, inside, side="right"), minlength=len(cuts) + 1
            ).tolist(),
            sum(t > hi for t in v),
            n - len(v),
        ]

    ref, cur = counts(x, len(a)), counts(y, len(b))
    left, right = [(np.array(z) + 0.5) / (sum(z) + 0.5 * len(z)) for z in (ref, cur)]
    parts = (right - left) * np.log(right / left)
    ks = stats.ks_2samp(x, y, method="exact" if min(len(x), len(y)) < 5 else "asymp")
    tied = len(set(x + y)) < len(x + y)
    out.update(
        edges=[lo, *cuts, hi],
        counts=[ref, cur],
        contributions=parts.tolist(),
        psi=float(parts.sum()),
        outside_rate=(cur[0] + cur[-2]) / len(y),
        ks=float(ks.statistic),
        p=float(ks.pvalue)
        if min(len(x), len(y)) >= policy.samples and not tied and isfinite(ks.pvalue)
        else None,
        ties=tied,
        wasserstein=float(stats.wasserstein_distance(x, y)),
    )
    return out


def categorical(a: list[Any], b: list[Any]) -> Report:
    x, y = Counter(a), Counter(b)
    keys = sorted(x.keys() | y.keys(), key=str)
    out: Report = dict(
        n=[len(a) - x[None], len(b) - y[None]],
        missing=[x[None], y[None]],
        p=None,
        js_bits=None,
        chi2=None,
    )
    if not a or not b:
        return out
    table = np.array([[c[k] for k in keys] for c in (x, y)])
    out.update(
        categories=keys,
        counts=table.tolist(),
        unseen_rate=sum(y[k] for k in y.keys() - x.keys() if k is not None) / len(b),
        js_bits=float(jensenshannon(*table, base=2) ** 2),
    )
    if len(keys) > 1:
        result = stats.chi2_contingency(table, correction=False)
        if result.expected_freq.min() >= 5:
            out.update(p=float(result.pvalue), chi2=float(result.statistic))
    return out


def compare(a: list[Report], b: list[Report], policy: Policy) -> dict[str, Report]:
    reports = {}
    for name in (*policy.features, "score"):
        cat = name != "score" and FIELDS[name].dtype == "str"
        x, y = ([t[name] for t in group] for group in (a, b))
        r = categorical(x, y) if cat else numeric(x, y, policy)
        r["missing_delta"] = (
            r["missing"][1] / len(b) - r["missing"][0] / len(a) if a and b else None
        )
        r["units"] = "score" if name == "score" else FIELDS[name].description
        r["supported"] = min(r["n"]) >= policy.samples
        reports[name] = r
    adj = holm(
        {k: r["p"] for k, r in reports.items() if r["p"] is not None and r["supported"]},
        len(reports),
    )
    for k, r in reports.items():
        effect = r.get("ks", r.get("js_bits"))
        practical = effect is not None and effect >= policy.effect
        significant = k in adj and adj[k] <= policy.alpha
        index = r.get("psi", effect)
        severity = "insufficient"
        if r["supported"] and index is not None:
            severity = (
                "substantial"
                if index >= policy.substantial
                else "investigate"
                if index >= policy.investigate or (practical and significant)
                else "low"
            )
        r.update(
            adjusted_p=adj.get(k),
            practical=practical,
            significant=significant if k in adj else None,
            severity=severity,
            confidence="adjusted" if k in adj else "descriptive",
        )
    return reports
