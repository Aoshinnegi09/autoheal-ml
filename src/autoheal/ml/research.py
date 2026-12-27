"""Small development-only comparison. No artifact loading or registry activation."""

import argparse
import os
import platform
import sys
import time
from collections import Counter
from datetime import timedelta
from importlib import import_module
from importlib.metadata import version
from pathlib import Path
from typing import Any

import numpy as np
import psutil

from autoheal.core.reproducibility import file_checksum, stable_id
from autoheal.features import DEFAULT, definitions, signature
from autoheal.features.dataset import Example
from autoheal.monitoring.recovery import admit
from autoheal.monitoring.stats import Policy, categorical, numeric

from .backend import Library, calibrate, inputs, preprocessor, train
from .cohort import PLAN, START, VERSION, cohort
from .comparison import POLICY, recipes
from .experiment import save
from .metrics import evaluate, select
from .models import Recipe
from .temporal import Fold, folds, outer
from .uncertainty import paired_ap

Report = dict[str, Any]
Rows = tuple[Example, ...]
GRID = (
    (7, 0.06, False),
    (15, 0.06, False),
    (7, 0.12, False),
    (15, 0.12, False),
    (7, 0.06, True),
    (15, 0.06, True),
)


def guard() -> None:
    admit(int(os.environ["WINDOWS_RAM_MIB"]), int(os.environ["WINDOWS_DISK_MIB"]))
    if any(
        os.getenv(k) != "1"
        for k in (
            "OMP_NUM_THREADS",
            "OPENBLAS_NUM_THREADS",
            "MKL_NUM_THREADS",
            "NUMEXPR_NUM_THREADS",
        )
    ):
        raise RuntimeError("single thread required")


def truth(rows: Rows) -> list[bool]:
    if not rows or any(
        r.stage not in ("train", "validation", "threshold", "calibration")
        or r.exclusion
        or r.target is None
        or not r.available
        or PLAN.stage(r.tx.arrival_at) >= 4
        or r.available > PLAN.cutoffs[PLAN.stage(r.tx.arrival_at)]
        or (PLAN.cutoffs[PLAN.stage(r.tx.arrival_at)] - r.tx.arrival_at).total_seconds()
        < PLAN.maturity_s
        for r in rows
    ):
        raise ValueError("development support")
    return [r.target is True for r in rows]


def boost(f: Fold, params: tuple[int, float, bool]) -> Library:
    if (
        not f.ready()
        or params not in GRID
        or f.split > PLAN.boundaries[1]
        or f.end > PLAN.boundaries[2]
    ):
        raise ValueError("invalid fold or grid")
    leaves, rate, weighted = params
    # Recipe configures only the shared, training-only input transformation.
    spec = Recipe(scale=False)
    estimator = import_module("sklearn.ensemble").HistGradientBoostingClassifier(
        max_iter=32,
        max_leaf_nodes=leaves,
        learning_rate=rate,
        max_bins=63,
        min_samples_leaf=20,
        l2_regularization=1,
        early_stopping=False,
        random_state=42,
        class_weight="balanced" if weighted else None,
    )
    pipe = import_module("sklearn.pipeline").Pipeline(
        [("transform", preprocessor(DEFAULT, spec)), ("model", estimator)]
    )
    pipe.fit(inputs([r.vector for r in f.train], DEFAULT, spec), truth(f.train))
    return Library(pipe, DEFAULT, spec, True, [])


def scores(m: Library, rows: Rows) -> list[float]:
    return m.score([r.vector for r in rows])


def search(inner: list[Fold], budget: float = 120) -> Report:
    if len(inner) != 2 or not 0 < budget <= 120:
        raise ValueError("two folds and bounded budget required")
    start = time.perf_counter()
    trials: list[Report] = []
    best = -1.0
    winner = None
    for params in GRID:
        if time.perf_counter() - start >= budget:
            break
        tick = time.perf_counter()
        values: list[float] = []
        trial: Report = dict(params=list(params), fold_ap=values)
        try:
            for f in inner:
                guard()
                if not f.ready() or f.end > PLAN.boundaries[1]:
                    raise ValueError("unsupported inner fold")
                model = boost(f, params)
                values.append(
                    evaluate(truth(f.validation), scores(model, f.validation))["average_precision"]
                )
            mean = sum(values) / len(values)
            trial.update(status="complete", mean_ap=mean)
            if mean > best:
                best, winner = mean, params
        except (ValueError, ArithmeticError) as exc:
            trial.update(status="failed", reason=type(exc).__name__)
        trial["seconds"] = time.perf_counter() - tick
        trials.append(trial)
    return dict(
        trials=trials,
        winner=list(winner) if winner else None,
        stop="grid" if len(trials) == len(GRID) else "budget",
    )


def metrics(rows: Rows, s: list[float], cut: float, prob: bool = True) -> Report:
    y = truth(rows)
    result = evaluate(y, s, cut, probability=prob)
    curve = result.pop("curve")
    step = max(1, len(curve) // 32)
    negatives = len(y) - sum(y)
    tp = fp = 0
    points = []
    values = Counter(s)
    hits = Counter(score for score, t in zip(s, y, strict=True) if t)
    for i, (score, precision, recall) in enumerate(curve):
        tp += hits[score]
        fp += values[score] - hits[score]
        if i % step == 0 or i == len(curve) - 1:
            points.append([score, precision, recall, fp / negatives if negatives else None])
    captured = sum(r.tx.amount_minor for r, v in zip(rows, s, strict=True) if r.target and v >= cut)
    missed = result["fn"] * POLICY.fn
    investigation = result["fp"] * POLICY.fp
    review = (result["tp"] + result["fp"]) * POLICY.review
    result.update(
        n=len(y),
        positives=sum(y),
        points=points,
        threshold=cut,
        captured_minor=captured,
        missed_cost=missed,
        fp_cost=investigation,
        review_cost=review,
        cost_minor=missed + investigation + review,
    )
    return result


def explain(model: Library, rows: Rows, seed: int) -> Report:
    pipe = model.pipeline
    x = inputs([r.vector for r in rows], DEFAULT, model.recipe)
    y = truth(rows)
    est = pipe[-1]
    base = evaluate(y, pipe.predict_proba(x)[:, 1].tolist())["average_precision"]
    rng = np.random.default_rng(seed)
    drops = {}
    for family in sorted({d.family for d in definitions(DEFAULT)}):
        fields = [d.name for d in definitions(DEFAULT) if d.family == family]
        perm = x.copy()
        values = []
        for _ in range(3):
            perm[fields] = x[fields].iloc[rng.permutation(len(x))].to_numpy()
            values.append(
                base - evaluate(y, pipe.predict_proba(perm)[:, 1].tolist())["average_precision"]
            )
        drops[family] = float(np.mean(values))
    out: Report = dict(permutation_ap_loss=drops)
    if hasattr(est, "coef_") or hasattr(est, "feature_importances_"):
        names = pipe[:-1].get_feature_names_out()

        def top(v: Any) -> Report:
            return {str(names[i]): float(v[i]) for i in np.argsort(-np.abs(v))[:8]}

        if hasattr(est, "coef_"):
            w = est.coef_[0]
            terms = pipe[:-1].transform(x.iloc[:1])[0] * w
            logit = float(est.intercept_[0] + terms.sum())
            if abs(float(pipe.decision_function(x.iloc[:1])[0]) - logit) > 1e-8:
                raise ValueError("explanation mismatch")
            out.update(
                coefficients=top(w),
                local=top(terms),
                intercept=float(est.intercept_[0]),
                logit=logit,
            )
        else:
            out["impurity"] = top(est.feature_importances_)
    return out


def calibration_line(rows: Rows, s: list[float]) -> Report:
    y = truth(rows)
    if len(y) < 100 or min(sum(y), len(y) - sum(y)) < 20 or len(set(s)) < 2:
        return dict(status="INSUFFICIENT_DATA")
    p = np.clip(s, 1e-6, 1 - 1e-6)
    fit = (
        import_module("sklearn.linear_model")
        .LogisticRegression(C=1e6, max_iter=200)
        .fit(np.log(p / (1 - p))[:, None], y)
    )
    return dict(intercept=float(fit.intercept_[0]), slope=float(fit.coef_[0, 0]))


def experiment(n: int, seed: int) -> Report:
    guard()
    start = time.perf_counter()
    data, labels, gate = cohort(n, seed, guard)
    outer_fold = outer(data)
    inner = folds(data, labels, [START + timedelta(days=i) for i in (13, 19, 25)])
    code = stable_id(
        {
            str(path.relative_to("src")): file_checksum(path)
            for path in sorted(Path("src/autoheal").rglob("*.py"))
        }
    )
    identity = dict(
        version=VERSION,
        n=n,
        seed=seed,
        dataset=data.manifest["digest"],
        schema=signature(DEFAULT),
        code=code,
        lock=file_checksum(Path("requirements.lock")),
        plan=PLAN.model_dump(mode="json"),
    )
    run = stable_id(identity)
    report: Report = dict(
        **identity,
        experiment="research-63",
        run=run,
        python=sys.version.split()[0],
        machine=platform.machine(),
        libraries={k: version(k) for k in ("numpy", "scipy", "scikit-learn", "pandas")},
        gate=gate,
        policy=POLICY.model_dump(),
        support=outer_fold.support(),
        inner=[f.support() for f in inner],
        eligible=False,
        reasons=["synthetic_research", "no_promotion_evaluation", "no_serving_bundle"],
        periods={
            stage: dict(
                Counter(
                    r.exclusion or ("positive" if r.target else "negative")
                    for r in data.rows
                    if r.stage == stage
                )
            )
            for stage in ("train", "validation", "calibration", "threshold")
        },
    )
    if gate["status"] != "PASS" or not outer_fold.ready():
        return dict(report, status="BLOCKED")
    study = search(inner)
    report["search"] = study
    validation = outer_fold.validation
    later = tuple(r for r in data.rows if r.stage == "threshold" and r.target is not None)
    y = truth(validation)
    reports: dict[str, Report] = {}
    predictions = {}
    designs = recipes()
    designs["basic"] = Recipe(algorithm="logistic", families="basic", iterations=200)
    designs["account"] = Recipe(algorithm="logistic", families="account", iterations=200)
    designs["merchant"] = Recipe(algorithm="logistic", families="merchant", iterations=200)
    configs = {"boost": GRID[0], "weighted_boost": GRID[4]}
    if study["winner"]:
        configs["tuned"] = tuple(study["winner"])
    for name in [*designs, *configs]:
        guard()
        tick = time.perf_counter()
        try:
            m = (
                boost(outer_fold, configs[name])
                if name in configs
                else train(outer_fold, DEFAULT, designs[name], "sklearn")
            )
            if not isinstance(m, Library):
                raise ValueError("backend")
            fit = time.perf_counter() - tick
            tick = time.perf_counter()
            s = scores(m, validation)
            latency = time.perf_counter() - tick
            prob = name != "isolation"
            summary = metrics(validation, s, 0.5, prob)
            if not prob:
                # IsolationForest negative score_samples with the default auto offset.
                summary["semantics"] = "anomaly"
            result: Report = dict(
                status="complete" if m.converged else "nonconverged",
                id=stable_id([run, name]),
                algorithm=type(m.pipeline[-1]).__name__,
                config=m.pipeline[-1].get_params(deep=False),
                fit_s=fit,
                predict_ms=latency * 1000,
                rss_mib=psutil.Process().memory_info().rss / 2**20,
                validation=summary,
                score_digest=stable_id(s),
                train_ap=evaluate(
                    truth(outer_fold.train), scores(m, outer_fold.train), probability=prob
                )["average_precision"],
            )
            reports[name] = result
            predictions[name] = s
            if name in ("logistic", "forest", "tuned"):
                result["explain"] = explain(m, validation, seed)
            if name == "tuned":
                result["later_importance"] = explain(m, later, seed)["permutation_ap_loss"]
                raw = scores(m, later)
                result["later_raw"] = metrics(later, raw, 0.5)
                try:
                    calibrated = calibrate(m, data)
                except ValueError as exc:
                    result["calibration"] = dict(status="deferred", reason=str(exc))
                else:
                    adjusted = scores(calibrated, later)
                    result["calibration"] = dict(
                        status="sigmoid",
                        fixed=metrics(later, adjusted, 0.5),
                        line=calibration_line(later, adjusted),
                        raw_line=calibration_line(later, raw),
                    )
                    result["threshold"] = select(later, adjusted, POLICY)
                    result["tradeoffs"] = [
                        metrics(later, adjusted, t) | {"points": []} for t in (0.1, 0.2, 0.3, 0.5)
                    ]
                    if result["threshold"]["status"] == "OK":
                        result["selected"] = metrics(
                            later, adjusted, result["threshold"]["threshold"]
                        )
                result["drift"] = numeric(s, raw, Policy())
                result["channels"] = categorical(
                    [r.tx.channel for r in validation], [r.tx.channel for r in later]
                )
            if name == "logistic":
                repeats = []
                for _ in range(12):
                    begin = time.perf_counter()
                    m.score([validation[0].vector])
                    repeats.append((time.perf_counter() - begin) * 1000)
                result["warm_single_p50_p95_ms"] = np.percentile(repeats, [50, 95]).tolist()
        except (ValueError, ArithmeticError) as exc:
            reports[name] = dict(status="failed", error=type(exc).__name__, reason=str(exc)[:120])
    report.update(
        models=reports,
        elapsed_s=time.perf_counter() - start,
        comparisons={
            a + "-" + b: paired_ap(validation, predictions[a], predictions[b], draws=300, seed=seed)
            for a, b in (
                ("tuned", "logistic"),
                ("tuned", "boost"),
                ("logistic", "basic"),
                ("balanced", "logistic"),
                ("weighted_forest", "forest"),
            )
            if a in predictions and b in predictions
        },
        prevalence=sum(y) / len(y),
        status="complete"
        if all(r["status"] == "complete" for r in reports.values()) and "tuned" in reports
        else "partial",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("seed", type=int, choices=(63, 64, 65))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("preserve existing run")
    report = experiment(4000, args.seed)
    save(args.output, report)
    print(report["status"], file_checksum(args.output), report["periods"])


if __name__ == "__main__":
    main()
