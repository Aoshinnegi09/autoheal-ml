from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pytest

from autoheal.contracts import Outcome, Transaction
from autoheal.core.reproducibility import stable_id
from autoheal.features import Config
from autoheal.features.dataset import Dataset, Plan, assemble
from autoheal.ml.experiment import bundle, run, save, verify
from autoheal.ml.metrics import Costs, evaluate, select
from autoheal.ml.models import Recipe, fit
from autoheal.ml.temporal import folds, outer

T = datetime(2025, 1, 1, tzinfo=UTC)


def time_at(i: int) -> datetime:
    return T + timedelta(minutes=i)


@pytest.fixture(scope="module")
def sample() -> tuple[Dataset, dict[str, list[Outcome]]]:
    events = []
    labels = {}
    for i in range(240):
        t = time_at(i)
        events.append(
            Transaction(
                event_id=str(i),
                account_id=f"a{i}",
                merchant_id=f"m{i}",
                amount_minor=10000 if i % 2 else 2,
                category="food" if i < 150 else "retail",
                channel="web",
                event_at=t,
                arrival_at=t,
            )
        )
        labels[str(i)] = [
            Outcome(event_id=str(i), fraud=bool(i % 2), observed_at=t, available_at=t)
        ]
    labels["0"].append(
        Outcome(event_id="0", revision=2, fraud=True, observed_at=T, available_at=time_at(135))
    )
    dates = tuple(map(time_at, (0, 150, 180, 200, 220, 230, 240)))
    return assemble(
        events, labels, Plan(boundaries=dates, cutoffs=dates[1:-1], maturity_s=120)
    ), labels


@pytest.mark.parametrize(
    "recipe",
    [
        Recipe(),
        Recipe(algorithm="logistic", balanced=True),
        Recipe(algorithm="tree", scale=False),
        Recipe(algorithm="forest", balanced=True, trees=4),
        Recipe(algorithm="isolation", trees=3),
    ],
)
def test_estimator(
    sample: tuple[Dataset, dict[str, list[Outcome]]], recipe: Recipe, tmp_path: Path
) -> None:
    data, _ = sample
    f = outer(data)
    m = fit(f, data.config, recipe)
    e = m.pipeline
    assert "category=retail" not in e.names and "account_5m_mean" in e.constants
    vectors = [r.vector for r in f.validation]
    matrix = e.transform(vectors)
    assert matrix[0, e.names.index("account_5m_mean_missing")] == 1
    assert matrix[0, e.names.index("category=food")] == 0
    assert np.isfinite(matrix).all()
    scores = m.score(vectors)
    assert scores == fit(f, data.config, recipe).score(vectors)
    assert min(scores) >= 0 and max(scores) <= 1
    if recipe.algorithm == "prior":
        assert scores[0] == pytest.approx(75 / 149)
    elif recipe.algorithm != "isolation":
        assert scores[1] > scores[0]
    else:
        lengths = [sum(t.predict(row) for t in m.trees) for row in matrix]
        assert scores[int(np.argmin(lengths))] == max(scores)
    payload = bundle(m)
    digest = stable_id(payload)
    with pytest.raises(ValueError):
        verify(payload, digest, data.config, e.names)
    verify(payload, digest, data.config, e.names, trusted_local=True)
    bad: dict[str, object]
    for bad in [
        payload | {"numpy": "bad"},
        payload | {"weights": []},
        payload | {"names": []},
        payload | {"signature": "bad"},
    ]:
        with pytest.raises(ValueError):
            verify(bad, stable_id(bad), data.config, e.names, trusted_local=True)
    record = run(f, data.config, recipe, {"status": "PASS"}, "fixture", tmp_path)
    assert record["status"] == "COMPLETED"
    with pytest.raises(FileExistsError):
        save(tmp_path / (record["run_id"] + ".json"), {})


def test_folds(sample: tuple[Dataset, dict[str, list[Outcome]]]) -> None:
    data, labels = sample
    f = folds(data, labels, [time_at(120), time_at(150)])[0]
    assert f.ready() and f.train[0].target is False and outer(data).train[0].target is True
    assert f.excluded_train == 1 and f.excluded_validation == 1
    assert not replace(f, validation=f.train).ready()
    with pytest.raises(ValueError):
        folds(data, labels, [time_at(120), time_at(180)])
    with pytest.raises(ValueError):
        fit(replace(f, train=f.train[:20]), Config(), Recipe())
    with pytest.raises(ValueError):
        fit(f, Config(), Recipe(max_rows=10))


def test_metrics() -> None:
    m = evaluate([True, False, True, False], [0.9, 0.8, 0.3, 0.1], k=2)
    assert m["confusion"] == [[1, 1], [1, 1]] and m["precision"] == m["recall"] == 0.5
    assert m["average_precision"] == pytest.approx(5 / 6) and m["pr_auc"] == pytest.approx(19 / 24)
    assert m["roc_auc"] == 0.75 and m["precision_at_k"] == 0.5
    assert evaluate([True, False], [0.5, 0.5])["roc_auc"] == 0.5
    s = evaluate([False], [0.1])
    assert s["average_precision"] is s["precision"] is s["recall"] is None
    assert "brier" not in evaluate([True, False], [-2.0, 1.0], probability=False)
    for bad in (float("inf"), float("nan"), 1.1):
        with pytest.raises(ValueError):
            evaluate([True], [bad])


def test_cost(sample: tuple[Dataset, dict[str, list[Outcome]]]) -> None:
    data, _ = sample
    rows = [r for r in data.rows if r.stage == "threshold" and r.target is not None]
    costs = Costs(fp=100, fn=200, review=5, capacity=10)
    scores = [float(r.target is True) for r in rows]
    choice = select(rows, scores, costs)
    assert choice["cost_minor"] == 45 and choice["captured_minor"] == 90000
    assert select(rows, [0.5] * len(rows), costs)["status"] == "INFEASIBLE"
    assert select(rows[:4], scores[:4], costs)["status"] == "INSUFFICIENT_DATA"
    with pytest.raises(ValueError):
        select(data.rows, [], costs)


def test_unavailable(sample: tuple[Dataset, dict[str, list[Outcome]]], tmp_path: Path) -> None:
    from autoheal.ml.metrics import calibration

    data, _ = sample
    f = outer(data)
    assert run(f, data.config, Recipe(), {}, "unit", tmp_path)["status"] == "BLOCKED"
    assert (
        run(f, data.config, Recipe(balanced=True), {"status": "PASS"}, "unit", tmp_path)["status"]
        == "FAILED"
    )
    with pytest.raises(ValueError):
        fit(f, data.config, Recipe(algorithm="isolation", balanced=True))
    rows = [r for r in data.rows if r.stage == "calibration" and r.target is not None]
    assert calibration(rows, [0.5] * len(rows), probability=True)["status"] == "INSUFFICIENT_DATA"
    with pytest.raises(ValueError):
        calibration(rows, [0.5] * len(rows), probability=False)
    whole = [replace(r, stage="calibration") for r in f.train]
    assert calibration(whole, [0.5] * len(whole), probability=True)["status"] == "DESCRIPTIVE"
    threshold = tuple(r for r in data.rows if r.stage == "threshold" and r.target is not None)
    record = run(
        f,
        data.config,
        Recipe(),
        {"status": "PASS"},
        "unit",
        tmp_path,
        threshold=threshold,
        costs=Costs(fp=100, fn=200, review=5, capacity=10),
    )
    assert record["policy"]["status"] == "INFEASIBLE"


def test_pilot(tmp_path: Path) -> None:
    import json

    from autoheal.ml.pilot import pilot
    from autoheal.synthetic import Parameters

    folder = pilot(Parameters(count=150, batch=30), tmp_path)
    assert (
        json.loads((folder / "support.json").read_text())["gate"]["status"] == "INSUFFICIENT_DATA"
    )
    assert not list(folder.glob("*.model.json"))


def test_threshold_ties(sample: tuple[Dataset, dict[str, list[Outcome]]]) -> None:
    data, _ = sample
    rows = [r for r in data.rows if r.stage == "threshold" and r.target is not None]
    scores = [1.0 if r.target else 0.25 for r in rows]
    assert select(rows, scores, Costs(fp=0, fn=0, review=0, capacity=100))["threshold"] == 1
    y = [True, False, True]
    m = evaluate(y, [0.499999, 0.5, 0.500001])
    assert m["confusion"] == [[0, 1], [1, 1]]


@pytest.mark.parametrize(
    ("family", "count"), [("basic", 13), ("account", 101), ("merchant", 187), ("all", 190)]
)
def test_families(
    sample: tuple[Dataset, dict[str, list[Outcome]]], family: str, count: int
) -> None:
    data, _ = sample
    recipe = Recipe.model_validate({"families": family})
    m = fit(outer(data), data.config, recipe)
    assert len(m.pipeline.medians) == count
    payload = bundle(m)
    verify(payload, stable_id(payload), data.config, m.pipeline.names, trusted_local=True)


def test_paired(sample: tuple[Dataset, dict[str, list[Outcome]]]) -> None:
    from autoheal.ml.uncertainty import paired_ap

    data, _ = sample
    f = outer(data)
    y = [r.target is True for r in f.validation]
    scores = [float(v) for v in y]
    base = [0.2] * len(y)
    result = paired_ap(f.validation, scores, base, draws=100)
    assert result == paired_ap(f.validation, scores, base, draws=100)
    assert result["delta"] == pytest.approx(1 - sum(y) / len(y))
    assert paired_ap(f.validation, scores, scores, draws=100)["interval"] == [0.0, 0.0]
    assert paired_ap(f.validation[:7], scores[:7], base[:7])["status"] == "INSUFFICIENT_DATA"
    with pytest.raises(ValueError):
        paired_ap(f.train[: len(y)], scores, base)
    with pytest.raises(ValueError):
        paired_ap(f.validation, scores, [])
    with pytest.raises(ValueError):
        paired_ap(f.validation, scores, [float("nan")] * len(y))


@pytest.mark.parametrize("algorithm", ["prior", "logistic", "tree", "forest", "isolation"])
def test_library(sample: tuple[Dataset, dict[str, list[Outcome]]], algorithm: str) -> None:
    from autoheal.ml.backend import Library, inputs, train

    data, _ = sample
    f = outer(data)
    recipe = Recipe.model_validate(
        dict(algorithm=algorithm, trees=5, iterations=200, scale=algorithm == "logistic")
    )
    m = train(f, data.config, recipe, "sklearn")
    assert isinstance(m, Library) and m.converged
    vectors = [r.vector for r in f.validation]
    x = inputs(vectors, data.config, recipe)
    custom = fit(f, data.config, recipe)
    transformed = m.pipeline[0].transform(x)
    np.testing.assert_allclose(
        transformed, custom.pipeline.transform(vectors), atol=1e-10, rtol=1e-10
    )
    assert np.isfinite(transformed).all() and "category=retail" not in custom.pipeline.names
    scores = m.score(vectors)
    assert all(0 <= s <= 1 for s in scores)
    if algorithm == "prior":
        np.testing.assert_allclose(scores, custom.score(vectors), atol=1e-12)
    if algorithm == "isolation":
        np.testing.assert_allclose(scores, -m.pipeline.score_samples(x))
    if algorithm == "forest":
        z = m.pipeline[:-1].transform(x)
        np.testing.assert_allclose(
            scores, np.mean([t.predict_proba(z)[:, 1] for t in m.pipeline[-1].estimators_], axis=0)
        )
        np.testing.assert_allclose(
            custom.score(vectors),
            np.mean([[t.predict(row) for row in transformed] for t in custom.trees], axis=0),
        )
    with pytest.raises(ValueError):
        m.score([replace(vectors[0], version="invalid")])
    with pytest.raises(ValueError):
        train(replace(f, validation=f.train), data.config, recipe, "sklearn")


@pytest.mark.parametrize("balanced", [False, True])
def test_independent_logistic(
    sample: tuple[Dataset, dict[str, list[Outcome]]], balanced: bool
) -> None:
    from importlib import import_module

    from autoheal.ml.backend import train
    from autoheal.ml.models import objective

    data, _ = sample
    f = outer(data)
    recipe = Recipe(algorithm="logistic", iterations=200, balanced=balanced)
    other = train(f, data.config, recipe, "sklearn")
    m = fit(f, data.config, Recipe(algorithm="logistic", solver="newton", balanced=balanced))
    assert m.converged and other.converged and m.trace[0][0] > m.trace[-1][0]
    vectors = [r.vector for r in f.validation]
    np.testing.assert_allclose(m.score(vectors), other.score(vectors), atol=2e-4, rtol=2e-4)
    x = m.pipeline.transform([r.vector for r in f.train])
    y = np.asarray([r.target for r in f.train], dtype=float)
    weights = import_module("sklearn.utils.class_weight").compute_sample_weight(
        "balanced" if balanced else None, y
    )
    theta = np.append(m.coefficients, m.intercept)
    value, g = objective(x, y, weights, theta, 0.05)
    reference = import_module("sklearn.metrics").log_loss(
        y, m.score([r.vector for r in f.train]), sample_weight=weights
    )
    assert value == pytest.approx(reference + 0.025 * (theta[:-1] @ theta[:-1]), abs=1e-10)
    for j in (0, 1, -1):
        h = np.zeros_like(theta)
        h[j] = 1e-5
        delta = (
            objective(x, y, weights, theta + h, 0.05)[0]
            - objective(x, y, weights, theta - h, 0.05)[0]
        )
        assert g[j] == pytest.approx(delta / 2e-5, abs=1e-7)


def test_independent_metrics() -> None:
    from importlib import import_module

    m = import_module("sklearn.metrics")
    y = [True, False, True, True, False, False]
    scores = [0.75, 0.75, 0.3, 0.8, 0.2, 0.6]
    ours = evaluate(y, scores)
    pred = [s >= 0.5 for s in scores]
    for name, fn in [
        ("precision", m.precision_score),
        ("recall", m.recall_score),
        ("f1", m.f1_score),
    ]:
        assert ours[name] == pytest.approx(fn(y, pred), abs=1e-12)
    for name, fn in [
        ("average_precision", m.average_precision_score),
        ("roc_auc", m.roc_auc_score),
        ("brier", m.brier_score_loss),
        ("log_loss", m.log_loss),
    ]:
        assert ours[name] == pytest.approx(fn(y, scores), abs=1e-12)
    assert ours["confusion"] == m.confusion_matrix(y, pred).tolist()


def test_tree_split() -> None:
    from importlib import import_module

    from autoheal.ml.trees import build

    x = np.arange(6, dtype=float).reshape(-1, 1)
    y = np.array([0.0, 0.0, 1.0, 1.0, 0.0, 1.0])
    library = (
        import_module("sklearn.tree").DecisionTreeClassifier(max_depth=1, random_state=42).fit(x, y)
    )
    nodes, _, _ = build(x, y, np.ones(6), "tree", 1, 1, 1, 2)
    t = nodes[0]
    assert t.cut == 1 and library.tree_.threshold[0] == 1.5
    assert 2 * t.value * (1 - t.value) == pytest.approx(library.tree_.impurity[0])
    np.testing.assert_allclose([t.predict(row) for row in x], library.predict_proba(x)[:, 1])
    assert t.predict(np.array([1.25])) != library.predict_proba([[1.25]])[0, 1]


def test_backend_guards(sample: tuple[Dataset, dict[str, list[Outcome]]], tmp_path: Path) -> None:
    from autoheal.ml.backend import Library, calibrate, train
    from autoheal.ml.retained import restore

    data, _ = sample
    f = outer(data)
    for recipe in (
        Recipe(algorithm="logistic", balanced=True),
        Recipe(algorithm="isolation"),
        Recipe(),
    ):
        with pytest.raises(ValueError):
            train(f, data.config, recipe, "sklearn", positive_weight=10.0)
    model = train(f, data.config, Recipe(), "sklearn")
    assert isinstance(model, Library)
    with pytest.raises(ValueError, match="insufficient calibration support"):
        calibrate(model, data)
    save(tmp_path / "support.json", {"sources": {}})
    save(tmp_path / "dataset.json", {"digest": "wrong"})
    with pytest.raises(ValueError, match="snapshot mismatch"):
        restore(tmp_path)


def test_comparison(sample: tuple[Dataset, dict[str, list[Outcome]]]) -> None:
    from autoheal.ml.comparison import measure, recipes
    from autoheal.ml.diagnostics import diagnose

    data, _ = sample
    f = outer(data)
    choice = recipes()["tree"]
    rows = tuple(r for r in data.rows if r.stage == "threshold" and r.target is not None)
    report = measure(f, "sklearn", choice, rows)
    assert report["policy"]["status"] == "OK"
    assert report["optimized"]["cost_minor"] == report["policy"]["cost_minor"]
    custom = measure(f, "numpy", choice)
    assert report["identity"] != custom["identity"]
    assert report["training"]["average_precision"] == custom["training"]["average_precision"]
    assert diagnose(f)["features"]["currency"]["constant"]
    with pytest.raises(ValueError):
        measure(f, "sklearn", choice, f.validation)


def test_calibration_frozen(sample: tuple[Dataset, dict[str, list[Outcome]]]) -> None:
    from autoheal.ml.backend import Library, calibrate, train

    data, labels = sample
    events = [r.tx for r in data.rows if r.stage in ("train", "validation")]
    for i in range(180, 300):
        t = time_at(i)
        tx = events[i % 2].model_copy(update=dict(event_id=str(i), event_at=t, arrival_at=t))
        events.append(tx)
    ledger = dict(labels)
    for event in events[180:]:
        ledger[event.event_id] = [
            Outcome(
                event_id=event.event_id,
                fraud=bool(int(event.event_id) % 2),
                observed_at=event.arrival_at,
                available_at=event.arrival_at,
            )
        ]
    b = tuple(time_at(i) for i in (0, 150, 180, 300, 320, 340, 360))
    cohort = assemble(events, ledger, Plan(boundaries=b, cutoffs=b[1:-1], maturity_s=120))
    model = train(outer(cohort), data.config, Recipe(algorithm="tree"), "sklearn")
    assert isinstance(model, Library)
    before = model.pipeline[0].transformers_[0][1][0].statistics_.copy()
    calibrated = calibrate(model, cohort)
    np.testing.assert_array_equal(before, model.pipeline[0].transformers_[0][1][0].statistics_)
    assert all(
        0 <= v <= 1
        for v in calibrated.score([events_row.vector for events_row in outer(cohort).validation])
    )
