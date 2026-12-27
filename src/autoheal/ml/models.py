"""Bounded dense NumPy baselines. Exact paise enter float64 only at the adapter."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np
from numpy.typing import NDArray
from pydantic import Field

from autoheal.features import Config, Vector, definitions
from autoheal.ingestion import Contract

from .temporal import Fold
from .trees import Node, build

Array = NDArray[np.float64]


class Recipe(Contract):
    algorithm: Literal["prior", "logistic", "tree", "forest", "isolation"] = "prior"
    families: Literal["basic", "account", "merchant", "all"] = "all"
    depth: int = Field(default=5, ge=1, le=10)
    trees: int = Field(default=12, ge=1, le=32)
    leaf: int = Field(default=20, ge=1)
    minimum: int = Field(default=40, ge=2)
    balanced: bool = False
    solver: Literal["gradient", "newton"] = "gradient"
    l2: float = Field(default=0.05, gt=0, allow_inf_nan=False)
    iterations: int = Field(default=60, ge=1, le=200)
    max_rows: int = Field(default=10000, ge=1, le=10000)
    scale: bool = True


def numeric_names(config: Config, recipe: Recipe) -> list[str]:
    allowed = ["current", "calendar", "account", "merchant", "pair"]
    limit = {"basic": 2, "account": 3, "merchant": 4, "all": 5}[recipe.families]
    return [d.name for d in definitions(config) if d.dtype != "str" and d.family in allowed[:limit]]


def raw(vectors: Sequence[Vector], config: Config, recipe: Recipe) -> tuple[Array, list[str]]:
    if not vectors or len(vectors) > recipe.max_rows or config.feedback:
        raise ValueError("unsupported input")
    for v in vectors:
        v.validate(config)
    names = numeric_names(config, recipe)
    x = np.array([[v.values[key] for key in names] for v in vectors], dtype=float)
    return x, names


@dataclass(frozen=True)
class Encoder:
    config: Config
    recipe: Recipe
    medians: Array
    centers: Array
    scales: Array
    categories: dict[str, list[str]]
    names: list[str]
    constants: list[str]

    def transform(self, vectors: Sequence[Vector]) -> Array:
        x, _ = raw(vectors, self.config, self.recipe)
        missing = np.isnan(x)
        x = np.where(missing, self.medians, x)
        if self.recipe.scale:
            x = (x - self.centers) / self.scales
        encoded = [
            [
                float(v.values[key] == level)
                for key, levels in self.categories.items()
                for level in levels
            ]
            for v in vectors
        ]
        output = np.column_stack((x, missing, encoded))
        if not np.isfinite(output).all():
            raise ValueError("nonfinite transformation")
        return output


def encoder(fold: Fold, config: Config, recipe: Recipe) -> Encoder:
    if not fold.ready() or any(
        r.stage != "train"
        or r.target is None
        or not r.available
        or r.available > fold.split
        or r.tx.arrival_at >= fold.split
        for r in fold.train
    ):
        raise ValueError("ineligible training fold")
    vectors = [r.vector for r in fold.train]
    x, names = raw(vectors, config, recipe)
    medians = np.array([np.median(c[~np.isnan(c)]) if np.isfinite(c).any() else 0.0 for c in x.T])
    filled = np.where(np.isnan(x), medians, x)
    std = filled.std(axis=0)
    # Guard against roundoff in the mean creating variance for a constant column.
    eps = np.finfo(float).eps
    nrows = len(filled)
    bound = nrows * eps * std**2 + (nrows * eps * filled.mean(axis=0)) ** 2
    std[std**2 <= bound] = 0.0
    cats = {
        key: sorted({str(v.values[key]) for v in vectors})
        for key in ("currency", "category", "channel")
    }
    order = (
        names
        + [n + "_missing" for n in names]
        + [f"{k}={level}" for k, levels in cats.items() for level in levels]
    )
    return Encoder(
        config,
        recipe,
        medians,
        filled.mean(axis=0),
        np.where(std > 0, std, 1.0),
        cats,
        order,
        [n for n, c in zip(names, filled.T, strict=True) if c.min() == c.max()],
    )


def sigmoid(z: Array) -> Array:
    return np.asarray(1 / (1 + np.exp(-np.clip(z, -700, 700))), dtype=float)


@dataclass(frozen=True)
class Model:
    pipeline: Encoder
    coefficients: Array
    intercept: float
    steps: int
    converged: bool
    trees: tuple[Node, ...] = ()
    adjustment: float = 0.0
    trace: tuple[tuple[float, float], ...] = ()

    def score(self, vectors: Sequence[Vector]) -> list[float]:
        x = self.pipeline.transform(vectors)
        if self.trees:
            values = [sum(tree.predict(row) for tree in self.trees) / len(self.trees) for row in x]
            return [2 ** (-v / self.adjustment) for v in values] if self.adjustment else values
        return list(map(float, sigmoid(x @ self.coefficients + self.intercept)))


def fit(fold: Fold, config: Config, recipe: Recipe) -> Model:
    pipeline = encoder(fold, config, recipe)
    x = pipeline.transform([r.vector for r in fold.train])
    y = np.array([r.target for r in fold.train], dtype=float)
    rate = float(y.mean())
    bias = float(np.log(rate / (1 - rate)))
    w = np.zeros(x.shape[1])
    if recipe.algorithm == "prior":
        if recipe.balanced:
            raise ValueError("prior uses natural prevalence")
        return Model(pipeline, w, bias, 0, True)
    weights = np.where(y == 1, 0.5 / rate, 0.5 / (1 - rate)) if recipe.balanced else np.ones(len(y))

    if recipe.algorithm in ("tree", "forest", "isolation"):
        if recipe.algorithm == "isolation" and recipe.balanced:
            raise ValueError("unsupervised")
        trees, importance, adjustment = build(
            x, y, weights, recipe.algorithm, recipe.trees, recipe.depth, recipe.leaf, recipe.minimum
        )
        return Model(
            pipeline, np.asarray(importance), 0.0, len(trees), True, tuple(trees), adjustment
        )

    if recipe.solver == "newton" and not recipe.scale:
        raise ValueError("Newton requires scaling")
    return optimize(pipeline, x, y, weights, np.append(w, bias))


def objective(x: Array, y: Array, weights: Array, theta: Array, l2: float) -> tuple[float, Array]:
    coef = theta[:-1]
    z = x @ coef + theta[-1]
    value = float(weights @ (np.logaddexp(0, z) - y * z) / len(y) + l2 * (coef @ coef) / 2)
    residual = weights * (sigmoid(z) - y) / len(y)
    return value, np.append(x.T @ residual + l2 * coef, residual.sum())


def optimize(pipeline: Encoder, x: Array, y: Array, weights: Array, theta: Array) -> Model:
    recipe = pipeline.recipe
    trace = []
    step = 1.0
    for i in range(recipe.iterations + 1):
        loss, grad = objective(x, y, weights, theta, recipe.l2)
        norm = float(np.linalg.norm(grad))
        trace.append((loss, norm))
        if norm < 1e-4 or i == recipe.iterations:
            return Model(pipeline, theta[:-1], float(theta[-1]), i, norm < 1e-4, trace=tuple(trace))
        direction = grad
        step *= 1.25
        if recipe.solver == "newton":
            # Block Hessian leaves the intercept unpenalized.
            p = sigmoid(x @ theta[:-1] + theta[-1])
            curvature = weights * p * (1 - p) / len(y)
            h = np.eye(len(theta)) * recipe.l2
            h[:-1, :-1] += x.T @ (curvature[:, None] * x)
            h[-1, :-1] = h[:-1, -1] = x.T @ curvature
            h[-1, -1] = curvature.sum()
            direction = np.asarray(np.linalg.solve(h, grad), dtype=float)
            step = 1.0
        while step > 1e-14:
            new = theta - step * direction
            if objective(x, y, weights, new, recipe.l2)[0] <= loss - 0.25 * step * (
                direction @ grad
            ):
                theta = new
                break
            step /= 2
        else:
            raise ValueError("line search failed")
    raise RuntimeError("unreachable")
