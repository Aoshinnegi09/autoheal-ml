"""Local JSON-only model bundles. No executable deserialization."""

import json
from dataclasses import asdict
from pathlib import Path
from statistics import median
from sys import version
from time import perf_counter
from typing import Any
from uuid import uuid4

import numpy as np

from autoheal.core.reproducibility import stable_id
from autoheal.features import Config, signature
from autoheal.features.dataset import Example

from .metrics import Costs, evaluate, select
from .models import Model, Recipe, fit, numeric_names
from .temporal import Fold
from .trees import check_node


def bundle(model: Model) -> dict[str, Any]:
    e = model.pipeline
    return dict(
        format="numpy-v2",
        recipe=e.recipe.model_dump(),
        config=e.config.model_dump(mode="json"),
        signature=signature(e.config),
        names=e.names,
        categories=e.categories,
        median=e.medians.tolist(),
        center=e.centers.tolist(),
        scale=e.scales.tolist(),
        weights=model.coefficients.tolist(),
        bias=model.intercept,
        trees=[asdict(t) for t in model.trees],
        adjustment=model.adjustment,
        numpy=np.__version__,
        python=version.split()[0],
    )


def verify(
    payload: dict[str, Any],
    checksum: str,
    config: Config,
    names: list[str],
    *,
    trusted_local: bool = False,
) -> None:
    if (
        not trusted_local
        or stable_id(payload) != checksum
        or payload.get("format") != "numpy-v2"
        or payload.get("numpy") != np.__version__
        or payload.get("python") != version.split()[0]
        or payload.get("signature") != signature(config)
        or payload.get("names") != names
        or payload.get("config") != config.model_dump(mode="json")
    ):
        raise ValueError("incompatible or untrusted")
    required = {
        "recipe",
        "median",
        "center",
        "scale",
        "weights",
        "bias",
        "trees",
        "adjustment",
        "categories",
    }
    if not required.issubset(payload):
        raise ValueError("incomplete artifact")
    recipe = Recipe.model_validate(payload["recipe"])
    numeric = numeric_names(config, recipe)
    cats = payload["categories"]
    if not isinstance(cats, dict) or set(cats) != {"currency", "category", "channel"}:
        raise ValueError("invalid categories")
    order = (
        numeric
        + [n + "_missing" for n in numeric]
        + [f"{k}={v}" for k in ("currency", "category", "channel") for v in cats[k]]
    )
    if order != names or len(set(order)) != len(order):
        raise ValueError("incompatible order")
    count = {"tree": 1, "forest": recipe.trees, "isolation": recipe.trees}.get(recipe.algorithm, 0)
    if (
        len(payload["trees"]) != count
        or not np.isfinite(payload["adjustment"])
        or (payload["adjustment"] > 0) != (recipe.algorithm == "isolation")
    ):
        raise ValueError("incompatible forest")
    for tree in payload["trees"]:
        check_node(tree, len(names), recipe.depth)
    n = sum(name.endswith("_missing") for name in names)
    for key in ("median", "center", "scale", "weights"):
        a = np.asarray(payload[key], dtype=float)
        if (
            a.shape != (len(names) if key == "weights" else n,)
            or not np.isfinite(a).all()
            or (key == "scale" and np.any(a <= 0))
        ):
            raise ValueError("invalid parameters")
    if not np.isfinite(payload["bias"]) or not isinstance(payload["categories"], dict):
        raise ValueError("invalid model")


def save(path: Path, record: dict[str, Any]) -> None:
    encoded = json.dumps(record, allow_nan=False, sort_keys=True)
    with path.open("x", encoding="utf8") as stream:
        stream.write(encoded)


def run(
    fold: Fold,
    config: Config,
    recipe: Recipe,
    gate: dict[str, Any],
    dataset: str,
    folder: Path,
    *,
    threshold: tuple[Example, ...] = (),
    costs: Costs | None = None,
) -> dict[str, Any]:
    run_id = uuid4().hex
    spec = dict(
        recipe=recipe.model_dump(),
        seed=42,
        dataset=dataset,
        signature=signature(config),
        bounds=[t.isoformat() for t in (fold.start, fold.split, fold.end)],
        version="numpy-v2",
        support=fold.support(),
        fold_digest=stable_id(
            [
                [
                    r.tx.event_id,
                    r.target,
                    r.revision,
                    r.available.isoformat() if r.available else None,
                ]
                for r in (*fold.train, *fold.validation)
            ]
        ),
        policy=costs.model_dump() if costs and threshold else None,
        numpy=np.__version__,
        python=version.split()[0],
    )
    record: dict[str, Any] = dict(
        run_id=run_id, identity=stable_id(spec), spec=spec, gate=gate, status="INSUFFICIENT_DATA"
    )
    if gate.get("status") != "PASS":
        record["status"] = "BLOCKED"
    elif fold.ready():
        try:
            start = perf_counter()
            model = fit(fold, config, recipe)
            record["fit_s"] = perf_counter() - start
            vectors = [r.vector for r in fold.validation]
            y = [r.target is True for r in fold.validation]
            start = perf_counter()
            scores = model.score(vectors)
            record["predict_s"] = perf_counter() - start
            for size in (1, min(64, len(vectors))):
                samples = []
                for _ in range(21):
                    start = perf_counter()
                    model.score(vectors[:size])
                    samples.append(1000 * (perf_counter() - start))
                record[f"warm_ms_{size}"] = [median(samples[1:]), sorted(samples[1:])[18]]
            payload = bundle(model)
            digest = stable_id(payload)
            verify(payload, digest, config, model.pipeline.names, trusted_local=True)
            save(folder / (run_id + ".model.json"), payload)
            record.update(
                status="COMPLETED",
                steps=model.steps,
                converged=model.converged,
                checksum=digest,
                metrics=evaluate(y, scores, probability=recipe.algorithm != "isolation"),
                importance=sorted(
                    zip(model.pipeline.names, model.coefficients.tolist(), strict=True),
                    key=lambda p: abs(p[1]),
                    reverse=True,
                )[:10],
                decision=0.5,
                calibration=None,
                constants=model.pipeline.constants,
            )
            if costs and model.converged and threshold:
                if any(r.tx.arrival_at < fold.end or r.stage != "threshold" for r in threshold):
                    raise ValueError("threshold overlap")
                record["assumptions"] = costs.model_dump()
                record["policy"] = select(
                    threshold,
                    model.score([r.vector for r in threshold]),
                    costs,
                    probability=recipe.algorithm != "isolation",
                )
        except (ValueError, ArithmeticError, MemoryError) as exc:
            record.update(status="FAILED", reason=type(exc).__name__)
    save(folder / (run_id + ".json"), record)
    return record
