"""Optional CPU-only research estimator. Restore trusted, local boosters only."""

from hashlib import sha256
from importlib import import_module, metadata
from pathlib import Path
from typing import Any

import numpy as np

from autoheal.features import DEFAULT, signature

from .backend import Library, inputs, preprocessor
from .cohort import PLAN
from .models import Recipe
from .research import Report, Rows, truth
from .temporal import Fold

VERSION = "3.2.0"


def cpu() -> Any:
    try:
        metadata.version("xgboost")
    except metadata.PackageNotFoundError:
        if metadata.version("xgboost-cpu") == VERSION:
            module = import_module("xgboost")
            build = module.build_info()
            if (
                module.__version__ == VERSION
                and not build["USE_CUDA"]
                and not build["USE_NCCL"]
                and build["USE_OPENMP"]
            ):
                return module
    raise RuntimeError("requires exclusive xgboost-cpu 3.2.0")


def fit(fold: Fold, weighted: bool, *, early: bool = False) -> Library:
    if not fold.ready() or (fold.start, fold.split, fold.end) != PLAN.boundaries[:3]:
        raise ValueError("chronological fold")
    recipe = Recipe(scale=False)
    transform = preprocessor(DEFAULT, recipe).set_output(transform="pandas")
    y = truth(fold.train)
    frame = inputs([r.vector for r in fold.train], DEFAULT, recipe)
    x = transform.fit_transform(frame)
    params = dict(
        objective="binary:logistic",
        device="cpu",
        tree_method="hist",
        random_state=42,
        n_jobs=1,
        n_estimators=32,
        max_depth=3,
        learning_rate=0.06,
        reg_lambda=1,
        min_child_weight=5,
        max_bin=63,
        eval_metric="logloss",
        scale_pos_weight=(len(y) - sum(y)) / sum(y) if weighted else 1,
    )
    options: Report = {}
    if early:
        val = inputs([r.vector for r in fold.validation], DEFAULT, recipe)
        options["eval_set"] = [(transform.transform(val), truth(fold.validation))]
        params["early_stopping_rounds"] = 5
    model = cpu().XGBClassifier(**params)
    model.fit(x, y, verbose=False, **options)
    pipe = import_module("sklearn.pipeline").Pipeline([("transform", transform), ("model", model)])
    return Library(pipe, DEFAULT, recipe, True, [])


def restore(blob: bytes, expected: Report, names: list[str]) -> Any:
    if (
        not 0 < len(blob) <= 2**20
        or sha256(blob).hexdigest() != expected["sha256"]
        or expected["schema"] != signature(DEFAULT)
        or expected["version"] != VERSION
        or expected["columns"] != names
    ):
        raise ValueError("artifact mismatch")
    model = cpu().Booster(params={"nthread": 1, "device": "cpu"})
    model.load_model(bytearray(blob))
    model.set_param({"nthread": 1, "device": "cpu"})
    if model.feature_names != names or model.attr("research_id") != expected["id"]:
        raise ValueError("model identity")
    return model


def audit(m: Library, rows: Rows, identity: str, path: Path) -> Report:
    pipe = m.pipeline
    est = pipe[-1]
    booster = est.get_booster()
    count = getattr(est, "best_iteration", booster.num_boosted_rounds() - 1) + 1
    booster.set_attr(research_id=identity)
    blob = bytes(booster.save_raw(raw_format="ubj"))
    names = list(pipe[0].get_feature_names_out())
    meta = dict(
        id=identity,
        schema=signature(DEFAULT),
        columns=names,
        version=VERSION,
        sha256=sha256(blob).hexdigest(),
        size=len(blob),
        rounds=count,
    )
    with path.open("xb") as dest:
        dest.write(blob)
    recovered = restore(path.read_bytes(), meta, names)
    sample = [r.vector for r in rows[:8]]
    frame = pipe[0].transform(inputs(sample, DEFAULT, m.recipe))
    if list(frame.columns) != names:
        raise ValueError("feature order")
    matrix = cpu().DMatrix(frame, nthread=1)

    def predict(**opts: bool) -> Any:
        return recovered.predict(matrix, iteration_range=(0, count), **opts)

    raw = predict()
    margin = predict(output_margin=True)
    contributions = predict(pred_contribs=True, approx_contribs=False)
    if contributions.shape != (len(sample), len(names) + 1) or not np.array_equal(
        raw, m.score(sample)
    ):
        raise ValueError("prediction restoration")
    err = float(np.max(np.abs(contributions.sum(axis=1) - margin)))
    if not err < 1e-5 or not np.allclose(raw, 1 / (1 + np.exp(-margin)), atol=1e-6, rtol=0):
        raise ValueError("margin reconstruction")
    terms = contributions[:, :-1]

    def top(v: Any) -> Report:
        return {names[i]: float(v[i]) for i in np.argsort(-np.abs(v))[:8]}

    return dict(
        **meta,
        max_error=err,
        restored=len(sample),
        mean_abs=top(np.abs(terms).mean(axis=0)),
        local=top(terms[0]),
        bias=float(contributions[0, -1]),
        margin=float(margin[0]),
        probability=float(raw[0]),
        other=float(terms[0].sum()) - sum(top(terms[0]).values()),
    )
