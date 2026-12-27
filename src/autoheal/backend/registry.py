"""Closed JSON bundle format for the existing NumPy logistic model."""

from hashlib import sha256
from typing import Annotated, Literal, Protocol

import numpy as np
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, FiniteFloat

from autoheal.core.reproducibility import stable_id
from autoheal.features import DEFAULT, signature
from autoheal.ml.models import Encoder, Model, Recipe, numeric_names

Digest = Annotated[str, Field(pattern="^[0-9a-f]{64}$")]
Name = Annotated[str, Field(pattern="^[a-zA-Z0-9_.-]{1,80}$")]
Probability = Annotated[FiniteFloat, Field(ge=0, le=1)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class Run(Record):
    experiment: Name
    dataset: Digest
    features: Digest
    code: Digest
    environment: Digest
    split: Digest
    hardware: Name
    seed: int = Field(ge=0, lt=2**32)
    trained: AwareDatetime
    duration_ms: FiniteFloat = Field(ge=0)
    parameters: Recipe
    training: dict[Name, FiniteFloat]
    validation: dict[Name, FiniteFloat]
    cost_minor: int | None = Field(default=None, ge=0)
    calibration: Name
    artifact: Digest | None
    failure: Literal["fit", "evaluation", "artifact"] | None = None

    @property
    def run_id(self) -> str:
        return stable_id(self.model_dump(mode="json"))


class Exporter(Protocol):
    """Optional external tracking sink. Never controls routing."""

    def publish(self, run_id: str, run: Run) -> None: ...


class Version(Record):
    run_id: Digest
    version: int = Field(gt=0)
    parent: Digest | None = None
    rollback_to: Digest | None = None
    threshold: Probability
    artifact: Digest
    demo: bool

    @property
    def model_id(self) -> str:
        return stable_id(self.model_dump(mode="json"))


class Bundle(Record):
    format: Literal["numpy-linear-v1"]
    features: Digest
    recipe: Recipe
    medians: list[FiniteFloat]
    centers: list[FiniteFloat]
    scales: list[FiniteFloat]
    categories: dict[str, list[Name]]
    names: list[str]
    constants: list[Name]
    coefficients: list[FiniteFloat]
    intercept: FiniteFloat
    steps: int = Field(ge=0, le=200)


def pack(model: Model) -> bytes:
    p = model.pipeline
    if model.trees or not model.converged or p.config != DEFAULT:
        raise ValueError("unsupported model")
    return (
        Bundle(
            format="numpy-linear-v1",
            features=signature(p.config),
            recipe=p.recipe,
            medians=p.medians.tolist(),
            centers=p.centers.tolist(),
            scales=p.scales.tolist(),
            categories=p.categories,
            names=p.names,
            constants=p.constants,
            coefficients=model.coefficients.tolist(),
            intercept=model.intercept,
            steps=model.steps,
        )
        .model_dump_json()
        .encode()
    )


def load(raw: bytes, v: Version, run: Run) -> Model:
    if (
        len(raw) > 262144
        or sha256(raw).hexdigest() != v.artifact
        or v.artifact != run.artifact
        or v.run_id != run.run_id
        or run.failure
        or run.features != signature(DEFAULT)
    ):
        raise ValueError("untrusted artifact")
    b = Bundle.model_validate_json(raw)
    keys = ("currency", "category", "channel")
    if (
        b.features != run.features
        or b.recipe != run.parameters
        or b.recipe.algorithm not in ("prior", "logistic")
        or set(b.categories) != set(keys)
    ):
        raise ValueError("incompatible bundle")
    cats = {k: b.categories[k] for k in keys}
    numeric = numeric_names(DEFAULT, b.recipe)
    order = (
        numeric + [n + "_missing" for n in numeric] + [f"{k}={x}" for k in keys for x in cats[k]]
    )
    if (
        order != b.names
        or len(b.coefficients) != len(order)
        or any(len(a) != len(numeric) for a in (b.medians, b.centers, b.scales))
        or min(b.scales) <= 0
        or any(not levels or levels != sorted(set(levels)) for levels in cats.values())
    ):
        raise ValueError("invalid dimensions")
    encoder = Encoder(
        DEFAULT,
        b.recipe,
        np.array(b.medians),
        np.array(b.centers),
        np.array(b.scales),
        cats,
        b.names,
        b.constants,
    )
    return Model(encoder, np.array(b.coefficients), b.intercept, b.steps, True)
