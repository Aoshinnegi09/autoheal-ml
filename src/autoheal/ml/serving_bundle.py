"""Local research-only portable scoring from validated 193-feature vectors."""

import json
import sys
from datetime import datetime
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from typing import Any, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from autoheal.core.reproducibility import canonical_json, file_checksum
from autoheal.features import DEFAULT, Vector, definitions, signature

from . import xgb
from .backend import calibrate, inputs
from .cohort import cohort
from .holdout import split
from .models import Recipe, numeric_names
from .research import Report, guard
from .temporal import outer


def versions() -> dict[str, str]:
    return {name: version(name) for name in ("xgboost-cpu", "scikit-learn", "numpy", "pandas")}


class Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    format: Literal["research-cpu-v1"]
    eligible: Literal[False]
    libraries: dict[str, str]
    dataset: str = Field(pattern="^[a-f0-9]{64}$")
    training: str = Field(pattern="^[a-f0-9]{64}$")
    config: dict[str, Any]
    artifact: dict[str, Any]
    names: list[str]
    numeric: list[str]
    medians: list[float]
    categories: list[list[str]]
    missing: Literal["median+indicator"]
    unknown: Literal["ignore"]
    sigmoid: list[float] = Field(min_length=2, max_length=2)
    threshold: float = Field(ge=0, le=1)
    cases_sha256: str


def bounded(path: Path, digest: str) -> bytes:
    if (
        ".." in path.parts
        or any(part.is_symlink() for part in (path, *path.parents))
        or not path.is_file()
    ):
        raise ValueError("artifact path")
    with path.open("rb") as stream:
        data = stream.read(1048577)
    if len(data) > 1048576 or sha256(data).hexdigest() != digest:
        raise ValueError("bundle digest")
    return data


def load(root: Path, pin: str) -> tuple[Manifest, Any]:
    m = Manifest.model_validate_json(bounded(root / "manifest.json", pin))
    if (
        m.libraries != versions()
        or m.names != [d.name for d in definitions(DEFAULT)]
        or m.numeric != numeric_names(DEFAULT, Recipe(scale=False))
        or len(m.medians) != len(m.numeric)
        or len(m.categories) != 3
        or m.artifact["schema"] != signature(DEFAULT)
        or m.config["device"] != "cpu"
        or m.config["n_jobs"] != 1
    ):
        raise ValueError("incompatible bundle")
    columns = (
        ["numeric__" + k for k in m.numeric]
        + ["missing__missingindicator_" + k for k in m.numeric]
        + [
            "category__" + k + "_" + v
            for k, values in zip(("currency", "category", "channel"), m.categories, strict=True)
            for v in values
        ]
    )
    blob = bounded(root / "model.ubj", m.artifact["sha256"])
    return m, xgb.restore(blob, m.artifact, columns)


def predict(m: Manifest, booster: Any, vectors: list[Vector]) -> Report:
    if not 1 <= len(vectors) <= 32:
        raise ValueError("batch")
    for v in vectors:
        v.validate(DEFAULT)
    values = np.array([[v.values[k] for k in m.numeric] for v in vectors], dtype=float)
    missing = np.isnan(values)
    categorical = [
        [
            float(v.values[k] == value)
            for k, cats in zip(("currency", "category", "channel"), m.categories, strict=True)
            for value in cats
        ]
        for v in vectors
    ]
    x = np.column_stack((np.where(missing, m.medians, values), missing, categorical))
    matrix = xgb.cpu().DMatrix(x, feature_names=m.artifact["columns"], nthread=1)
    raw = booster.predict(matrix)
    margin = booster.predict(matrix, output_margin=True)
    terms = booster.predict(matrix, pred_contribs=True)
    a, b = m.sigmoid
    calibrated = 1 / (1 + np.exp(a * raw.astype(float) + b))
    if not np.allclose(terms.sum(axis=1), margin, atol=1e-5, rtol=0):
        raise ValueError("contributions")
    return dict(
        raw=raw.tolist(),
        margin=margin.tolist(),
        terms=terms.tolist(),
        calibrated=calibrated.tolist(),
        threshold=m.threshold,
        decisions=(calibrated >= m.threshold).tolist(),
    )


def verify(root: Path, pin: str) -> Report:
    m, booster = load(root, pin)
    cases = json.loads(bounded(root / "cases.json", m.cases_sha256))
    vectors = [
        Vector(
            row["id"],
            row["sequence"],
            datetime.fromisoformat(row["event"]),
            datetime.fromisoformat(row["arrival"]),
            signature(DEFAULT),
            dict(zip(m.names, row["values"], strict=True)),
        )
        for row in cases["vectors"]
    ]
    actual = predict(m, booster, vectors)
    expected = cases["expected"]
    errors = {
        k: float(np.max(np.abs(np.array(actual[k]) - expected[k])))
        for k in ("raw", "margin", "terms", "calibrated")
    }
    if (
        not max(errors.values()) < 1e-6
        or actual["decisions"] != expected["decisions"]
        or actual["threshold"] != expected["threshold"]
    ):
        raise ValueError("restoration")
    return dict(
        rows=len(vectors),
        errors=errors,
        threshold=m.threshold,
        flags=sum(actual["decisions"]),
        eligible=False,
    )


def export(root: Path) -> str:
    guard()
    study = json.loads(Path("docs/cpu-v1/811.json").read_text())
    data, _, gate = cohort(4000, 811, guard)
    f = outer(data)
    if gate["status"] != "PASS" or data.manifest["digest"] != study["dataset"]:
        raise ValueError("dataset")
    raw = xgb.fit(f, False)
    model = calibrate(raw, data)
    frame = raw.pipeline[0]
    record = study["models"]["xgb"]
    threshold = record["choice"]["threshold"]
    root.mkdir(exist_ok=False)
    late = split(data.rows)[1]
    vectors = [r.vector for r in late[:8]]
    audit = xgb.audit(raw, late, record["id"], root / "model.ubj")
    if audit["sha256"] != record["artifact"]["sha256"]:
        raise ValueError("booster changed")
    x = frame.transform(inputs(vectors, DEFAULT, raw.recipe))
    matrix = xgb.cpu().DMatrix(x, nthread=1)
    booster = raw.pipeline[-1].get_booster()
    score = model.score(vectors)
    cases = dict(
        vectors=[
            dict(
                id=v.event_id,
                sequence=v.sequence,
                event=v.event_at.isoformat(),
                arrival=v.decision_at.isoformat(),
                values=list(v.values.values()),
            )
            for v in vectors
        ],
        expected=dict(
            raw=raw.score(vectors),
            calibrated=score,
            decisions=[s >= threshold for s in score],
            threshold=threshold,
            margin=booster.predict(matrix, output_margin=True).tolist(),
            terms=booster.predict(matrix, pred_contribs=True).tolist(),
        ),
    )
    (root / "cases.json").write_text(canonical_json(cases))
    sigmoid = model.pipeline.calibrated_classifiers_[0].calibrators[0]
    manifest = Manifest(
        format="research-cpu-v1",
        eligible=False,
        libraries=versions(),
        dataset=study["dataset"],
        training=study["run"],
        config=record["config"],
        artifact=audit,
        names=[d.name for d in definitions(DEFAULT)],
        numeric=numeric_names(DEFAULT, raw.recipe),
        medians=frame.named_transformers_["numeric"][0].statistics_.tolist(),
        categories=[c.tolist() for c in frame.named_transformers_["category"].categories_],
        missing="median+indicator",
        unknown="ignore",
        sigmoid=[float(sigmoid.a_), float(sigmoid.b_)],
        threshold=threshold,
        cases_sha256=file_checksum(root / "cases.json"),
    )
    (root / "manifest.json").write_text(manifest.model_dump_json())
    return file_checksum(root / "manifest.json")


if __name__ == "__main__":
    guard()
    if sys.argv[1] == "export":
        print(export(Path(sys.argv[2])))
    elif sys.argv[1] == "verify":
        print(json.dumps(verify(Path(sys.argv[2]), sys.argv[3])))
    else:
        raise SystemExit(2)
