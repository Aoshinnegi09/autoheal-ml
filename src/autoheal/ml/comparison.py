"""Sequential, fixed-budget development comparison. Launch under an exclusive lock."""

from datetime import timedelta
from importlib.metadata import version
from pathlib import Path
from tempfile import mkdtemp
from time import perf_counter
from typing import Any, Literal

import numpy as np
import psutil

from autoheal.core.reproducibility import file_checksum, stable_id
from autoheal.features import Config, signature
from autoheal.features.dataset import Example

from .backend import Library, train
from .experiment import save
from .metrics import Costs, calibration, evaluate, select
from .models import Model, Recipe, numeric_names
from .retained import DATASET, SOURCES, guard, restore
from .temporal import Fold, folds, outer
from .uncertainty import paired_ap

Backend = Literal["numpy", "sklearn"]
POLICY = Costs(fp=500, fn=50000, review=200, capacity=32, recall=0.1, max_fpr=0.1)


def recipes() -> dict[str, Recipe]:
    return dict(
        prior=Recipe(),
        logistic=Recipe(algorithm="logistic", iterations=200),
        balanced=Recipe(algorithm="logistic", iterations=200, balanced=True),
        tree=Recipe(algorithm="tree", scale=False),
        forest=Recipe(algorithm="forest", scale=False),
        weighted_forest=Recipe(algorithm="forest", scale=False, balanced=True),
        isolation=Recipe(algorithm="isolation", scale=False, depth=8),
    )


def compact(
    rows: tuple[Example, ...], scores: list[float], prob: bool, threshold: float = 0.5
) -> dict[str, Any]:
    report = evaluate([r.target is True for r in rows], scores, threshold, probability=prob)
    report.pop("curve")
    report["cost_minor"] = (
        report["fp"] * POLICY.fp
        + report["fn"] * POLICY.fn
        + (report["tp"] + report["fp"]) * POLICY.review
    )
    report["range"] = [min(scores), max(scores)]
    return report


def measure(
    f: Fold,
    backend: Backend,
    recipe: Recipe,
    threshold: tuple[Example, ...] = (),
    cal: tuple[Example, ...] = (),
    *,
    positive_weight: float | None = None,
    dataset_id: str | None = None,
) -> dict[str, Any]:
    guard()
    c = Config()
    start = perf_counter()
    model = train(f, c, recipe, backend, positive_weight=positive_weight)
    elapsed = perf_counter() - start
    prob = recipe.algorithm != "isolation"
    spec = dict(
        dataset=dataset_id,
        cohort=stable_id(
            [[r.tx.event_id, r.revision, r.target] for r in (*f.train, *f.validation)]
        ),
        features=signature(c),
        backend=backend,
        positive_weight=positive_weight,
        solver=("lbfgs" if backend == "sklearn" else recipe.solver)
        if recipe.algorithm == "logistic"
        else None,
        recipe=recipe.model_dump(),
        bounds=[v.isoformat() for v in (f.start, f.split, f.end)],
        support=f.support(),
        seed=42,
        threshold_policy=POLICY.model_dump() if threshold else None,
        versions={
            k: version(k)
            for k in ("numpy", "scipy", "scikit-learn", "pandas", "threadpoolctl", "joblib")
        },
    )
    report: dict[str, Any] = dict(
        spec=spec, identity=stable_id(spec), fit_s=elapsed, converged=model.converged
    )
    vectors = [r.vector for r in f.validation]
    start = perf_counter()
    scores = model.score(vectors)
    report.update(predict_s=perf_counter() - start, validation=compact(f.validation, scores, prob))
    fitted = model.score([r.vector for r in f.train])
    report["training"] = compact(f.train, fitted, prob)
    names = numeric_names(c, recipe)
    report["raw"] = len(names) + 3
    report["missing"] = sum(r.vector.values[k] is None for r in f.train for k in names) / (
        len(f.train) * (len(names) + 3)
    )
    if isinstance(model, Library):
        pipe = model.pipeline
        columns = pipe[:-1].get_feature_names_out()
        report.update(
            width=len(columns),
            warnings=model.messages,
            iterations=getattr(pipe[-1], "n_iter_", np.array([])).tolist(),
        )
        if recipe.algorithm in ("logistic", "tree", "forest"):
            weights = (
                pipe[-1].coef_[0]
                if recipe.algorithm == "logistic"
                else pipe[-1].feature_importances_
            )
            report["importance"] = [
                [str(columns[i]), float(weights[i])] for i in np.argsort(-abs(weights))[:6]
            ]
    elif isinstance(model, Model):
        report.update(
            width=len(model.pipeline.names),
            trace=list(map(list, model.trace)),
            iterations=model.steps,
        )
    report["rss_mib"] = psutil.Process().memory_info().rss / 2**20
    if model.converged and threshold:
        if any(r.stage != "threshold" or r.tx.arrival_at < f.end for r in threshold):
            raise ValueError("invalid threshold cohort")
        baseline = [sum(r.target is True for r in f.train) / len(f.train)] * len(scores)
        report["uncertainty"] = paired_ap(f.validation, scores, baseline)
        values = model.score([r.vector for r in threshold])
        policy = select(threshold, values, POLICY, probability=prob)
        report["default"] = compact(threshold, values, prob)
        report["policy"] = policy
        if policy["status"] == "OK":
            report["optimized"] = compact(threshold, values, prob, policy["threshold"])
        if prob and cal:
            report["calibration"] = calibration(
                cal, model.score([r.vector for r in cal]), probability=True
            )
    return report


def compare(root: Path) -> Path:
    start = perf_counter()
    guard()
    data, labels, gate = restore(root)
    folder = Path(mkdtemp(dir=root.parent, prefix="comparison-"))
    b = data.plan.boundaries
    inner = folds(data, labels, [b[0] + timedelta(days=i) for i in (10, 14, 18)])
    validation = outer(data)
    threshold = tuple(r for r in data.rows if r.stage == "threshold" and r.target is not None)
    cal = tuple(r for r in data.rows if r.stage == "calibration" and r.target is not None)
    save(
        folder / "admission.json",
        dict(
            gate=gate,
            dataset=DATASET,
            sources=SOURCES,
            plan=data.plan.model_dump(mode="json"),
            folds=[dict(ready=f.ready(), support=f.support()) for f in [*inner, validation]],
        ),
    )
    variants = recipes()
    for family in ("basic", "account", "merchant"):
        variants[family] = Recipe.model_validate(
            dict(algorithm="logistic", families=family, iterations=200)
        )
    trials = dict(
        weaker_l2=Recipe(algorithm="logistic", l2=0.01, iterations=200),
        shallow=Recipe(algorithm="tree", depth=3, leaf=50, balanced=True, scale=False),
        bag=Recipe(algorithm="forest", trees=20, depth=4, leaf=35, scale=False),
        anomaly=Recipe(algorithm="isolation", trees=20, depth=8, scale=False),
    )
    for j, f in enumerate([*inner, validation]):
        if not f.ready():
            continue
        outer_fold = f is validation
        for key, recipe in (variants if outer_fold else variants | trials).items():
            result = measure(
                f,
                "sklearn",
                recipe,
                threshold if outer_fold and key in recipes() else (),
                cal if outer_fold else (),
                dataset_id=DATASET,
            )
            save(folder / f"{j}-{key}.json", result)
    if validation.ready():
        for key in ("logistic", "balanced"):
            for solver in ("newton", "gradient"):
                recipe = Recipe.model_validate(variants[key].model_dump() | dict(solver=solver))
                save(
                    folder / f"numpy-{key}-{solver}.json",
                    measure(validation, "numpy", recipe, dataset_id=DATASET),
                )
    save(
        folder / "duration.json",
        dict(
            seconds=perf_counter() - start,
            checksums={p.name: file_checksum(p) for p in folder.glob("*.json")},
        ),
    )
    return folder
