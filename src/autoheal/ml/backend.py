"""Comparable NumPy and scikit-learn predictors on audited temporal folds."""

import warnings
from collections.abc import Sequence
from dataclasses import dataclass
from importlib import import_module
from typing import Any, Literal, Protocol

import numpy as np

from autoheal.features import Config, Vector
from autoheal.features.dataset import Dataset

from .models import Recipe, fit, numeric_names, raw
from .temporal import Fold


class Predictor(Protocol):
    @property
    def converged(self) -> bool: ...
    def score(self, vectors: Sequence[Vector]) -> list[float]: ...


def inputs(vectors: Sequence[Vector], config: Config, recipe: Recipe) -> Any:
    x, names = raw(vectors, config, recipe)
    frame = import_module("pandas").DataFrame(x, columns=names)
    for key in ("currency", "category", "channel"):
        frame[key] = [v.values[key] for v in vectors]
    return frame


@dataclass
class Library:
    pipeline: Any
    config: Config
    recipe: Recipe
    converged: bool
    messages: list[str]

    def score(self, vectors: Sequence[Vector]) -> list[float]:
        frame = inputs(vectors, self.config, self.recipe)
        if self.recipe.algorithm == "isolation":
            scores = -self.pipeline.score_samples(frame)
        else:
            pos = list(self.pipeline.classes_).index(True)
            scores = self.pipeline.predict_proba(frame)[:, pos]
            if np.any((scores < 0) | (scores > 1)):
                raise ValueError("invalid probability")
        if not np.isfinite(scores).all():
            raise ValueError("nonfinite output")
        return list(map(float, scores))


def preprocessor(config: Config, recipe: Recipe) -> Any:
    pipeline = import_module("sklearn.pipeline").Pipeline
    pre = import_module("sklearn.preprocessing")
    impute = import_module("sklearn.impute")
    numeric = numeric_names(config, recipe)
    return import_module("sklearn.compose").ColumnTransformer(
        [
            (
                "numeric",
                pipeline(
                    [
                        (
                            "median",
                            impute.SimpleImputer(strategy="median", keep_empty_features=True),
                        ),
                        ("scale", pre.StandardScaler() if recipe.scale else "passthrough"),
                    ]
                ),
                numeric,
            ),
            ("missing", impute.MissingIndicator(features="all"), numeric),
            (
                "category",
                pre.OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                ["currency", "category", "channel"],
            ),
        ],
        n_jobs=1,
    )


def train(
    fold: Fold,
    config: Config,
    recipe: Recipe,
    backend: Literal["numpy", "sklearn"],
    *,
    positive_weight: float | None = None,
) -> Predictor:
    if positive_weight is not None and (
        backend != "sklearn" or recipe.balanced or not 0 < positive_weight <= 1000
    ):
        raise ValueError("invalid or overlapping weight policies")
    if backend == "numpy":
        return fit(fold, config, recipe)
    if backend != "sklearn" or not fold.ready() or recipe.solver != "gradient":
        raise ValueError("unsupported backend or fold")
    pipeline = import_module("sklearn.pipeline").Pipeline
    ensemble = import_module("sklearn.ensemble")
    transform = preprocessor(config, recipe)
    weight = (
        {False: 1.0, True: positive_weight}
        if positive_weight is not None
        else "balanced"
        if recipe.balanced
        else None
    )
    tree_options = dict(
        max_depth=recipe.depth,
        min_samples_leaf=recipe.leaf,
        min_samples_split=recipe.minimum,
        class_weight=weight,
        random_state=42,
    )
    if recipe.algorithm in ("prior", "isolation") and weight:
        raise ValueError("unsupported class weighting")
    estimator: Any
    match recipe.algorithm:
        case "prior":
            estimator = import_module("sklearn.dummy").DummyClassifier(strategy="prior")
        case "logistic":
            estimator = import_module("sklearn.linear_model").LogisticRegression(
                C=1 / (len(fold.train) * recipe.l2),
                class_weight=weight,
                solver="lbfgs",
                max_iter=recipe.iterations,
                tol=1e-8,
                random_state=42,
            )
        case "tree":
            estimator = import_module("sklearn.tree").DecisionTreeClassifier(**tree_options)
        case "forest":
            estimator = ensemble.RandomForestClassifier(
                n_estimators=recipe.trees, n_jobs=1, max_features="sqrt", **tree_options
            )
        case "isolation":
            estimator = ensemble.IsolationForest(
                n_estimators=recipe.trees,
                max_samples=min(256, len(fold.train)),
                n_jobs=1,
                random_state=42,
            )
    pipe = pipeline(
        [
            ("transform", transform),
            ("select", import_module("sklearn.feature_selection").VarianceThreshold()),
            ("model", estimator),
        ]
    )
    x = inputs([r.vector for r in fold.train], config, recipe)
    y = np.asarray([r.target for r in fold.train])
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        pipe.fit(x, None if recipe.algorithm == "isolation" else y)
    for w in caught:
        warnings.warn(w.message, stacklevel=2)
    converged = not any(
        issubclass(w.category, import_module("sklearn.exceptions").ConvergenceWarning)
        for w in caught
    )
    return Library(pipe, config, recipe, converged, [str(w.message) for w in caught])


def calibrate(model: Library, data: Dataset) -> Library:
    """Fit sigmoid only on the authorized, mature calibration slice."""
    from .metrics import calibration

    if not model.converged or model.recipe.algorithm == "isolation" or data.config != model.config:
        raise ValueError("calibration unavailable")
    rows = [
        r
        for r in data.rows
        if r.stage == "calibration"
        and data.plan.stage(r.tx.arrival_at) == 2
        and r.target is not None
    ]
    if not rows or any(
        r.exclusion
        or not r.available
        or r.available > data.plan.cutoffs[2]
        or (data.plan.cutoffs[2] - r.tx.arrival_at).total_seconds() < data.plan.maturity_s
        for r in rows
    ):
        raise ValueError("ineligible calibration")
    vectors = [r.vector for r in rows]
    if calibration(rows, model.score(vectors), probability=True)["status"] != "DESCRIPTIVE":
        raise ValueError("insufficient calibration support")
    frozen = import_module("sklearn.frozen").FrozenEstimator(model.pipeline)
    fitted = import_module("sklearn.calibration").CalibratedClassifierCV(
        frozen, method="sigmoid", n_jobs=1
    )
    fitted.fit(inputs(vectors, model.config, model.recipe), np.array([r.target for r in rows]))
    return Library(fitted, model.config, model.recipe, True, [])
