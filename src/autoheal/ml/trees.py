"""Exact weighted Gini splits and random isolation splits for the laptop profile."""

from dataclasses import dataclass
from math import sqrt
from typing import Any

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.float64]
Indices = NDArray[np.int64]


@dataclass(frozen=True)
class Node:
    value: float
    feature: int = -1
    cut: float = 0.0
    left: "Node|None" = None
    right: "Node|None" = None

    def predict(self, row: Array) -> float:
        node = self
        while node.left and node.right:
            node = node.left if row[node.feature] <= node.cut else node.right
        return node.value


def path_adjust(n: int) -> float:
    return 2 * sum(1 / i for i in range(1, n)) - 2 * (n - 1) / n


def build(
    x: Array, y: Array, weights: Array, kind: str, count: int, depth: int, leaf: int, minimum: int
) -> tuple[list[Node], list[float], float]:
    rng = np.random.default_rng(42)
    n, width = x.shape
    importance = np.zeros(width)
    isolation = kind == "isolation"
    sample = min(256, n)

    def grow(ids: Indices, level: int) -> Node:
        m = len(ids)
        if isolation:
            terminal = Node(level + path_adjust(m))
            if level >= depth or m < 2:
                return terminal
            cols = np.flatnonzero(np.ptp(x[ids], axis=0) > 0)
            if not len(cols):
                return terminal
            j = int(rng.choice(cols))
            values = x[ids, j]
            cut = float(rng.uniform(values.min(), values.max()))
            if cut >= values.max():
                return terminal
        else:
            pos = float(weights[ids] @ y[ids])
            total = pos + float(weights[ids] @ (1 - y[ids]))
            terminal = Node(pos / total)
            if level >= depth or m < max(minimum, 2 * leaf) or np.ptp(y[ids]) == 0:
                return terminal
            candidates = np.flatnonzero(np.ptp(x[ids], axis=0) > 0)
            if kind == "forest":
                candidates = rng.choice(
                    candidates, min(len(candidates), int(sqrt(width))), replace=False
                )
            best = 1e-10
            j = -1
            cut = 0.0
            for col in candidates:
                ordered = ids[np.argsort(x[ids, col], kind="stable")]
                vals = x[ordered, col]
                splits = np.flatnonzero(vals[:-1] < vals[1:])
                splits = splits[(splits >= leaf - 1) & (splits < m - leaf)]
                if not len(splits):
                    continue
                mass = np.cumsum(weights[ordered])[splits]
                hits = np.cumsum(weights[ordered] * y[ordered])[splits]
                gains = hits**2 / mass + (pos - hits) ** 2 / (total - mass) - pos**2 / total
                i = int(gains.argmax())
                if gains[i] > best:
                    best = float(gains[i])
                    j = int(col)
                    cut = float(vals[splits[i]])
            if j < 0:
                return terminal
            importance[j] += best
        mask = x[ids, j] <= cut
        return Node(terminal.value, j, cut, grow(ids[mask], level + 1), grow(ids[~mask], level + 1))

    trees = []
    for _ in range(1 if kind == "tree" else count):
        ids = (
            np.arange(n)
            if kind == "tree"
            else rng.choice(n, sample if isolation else n, replace=not isolation)
        )
        trees.append(grow(ids, 0))
    return (
        trees,
        (importance / (importance.sum() or 1)).tolist(),
        path_adjust(sample) if isolation else 0.0,
    )


def check_node(node: dict[str, Any], width: int, depth: int) -> None:
    if depth < 0 or not np.isfinite(node["value"]) or not np.isfinite(node["cut"]):
        raise ValueError("invalid node")
    if node["feature"] == -1 and node["left"] is node["right"] is None:
        return
    if type(node["feature"]) is not int or not 0 <= node["feature"] < width:
        raise ValueError("invalid split")
    for side in ("left", "right"):
        check_node(node[side], width, depth - 1)
