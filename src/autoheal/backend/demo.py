"""Explicit, isolated fixture for checking serving parity. No promotion path."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from platform import machine
from random import Random
from time import perf_counter

from autoheal.contracts import Transaction
from autoheal.core.reproducibility import file_checksum, stable_id
from autoheal.features import DEFAULT, signature
from autoheal.features.dataset import Example
from autoheal.features.history import History
from autoheal.ml.metrics import evaluate
from autoheal.ml.models import Recipe, fit
from autoheal.ml.temporal import Fold

from .registry import Run, Version, load, pack
from .service import Service
from .store import Memory


def scenario() -> tuple[Run, Version, bytes]:
    rng = Random(57)
    start = datetime(2020, 1, 1, tzinfo=UTC)
    history = History()
    rows = []
    for i in range(160):
        t = start + timedelta(minutes=i)
        amount = rng.randrange(100, 100000)
        tx = Transaction(
            event_id=f"demo{i}",
            account_id=f"a{i}",
            merchant_id=f"m{i}",
            category="retail",
            amount_minor=amount,
            channel="web",
            event_at=t,
            arrival_at=t,
        )
        fraud = (amount > 69000) != (rng.random() < 0.1)
        rows.append(
            Example(
                tx,
                history.push(tx, i),
                "train" if i < 120 else "validation",
                fraud,
                None,
                1,
                t + timedelta(seconds=30),
            )
        )
    split = start + timedelta(minutes=120)
    fold = Fold(
        start, split, start + timedelta(minutes=160), tuple(rows[:120]), tuple(rows[120:]), 0, 0
    )
    recipe = Recipe(algorithm="logistic", families="basic", solver="newton")
    begin = perf_counter()
    model = fit(fold, DEFAULT, recipe)
    ms = (perf_counter() - begin) * 1000
    raw = pack(model)

    def metrics(data: tuple[Example, ...]) -> dict[str, float]:
        scores = model.score([r.vector for r in data])
        m = evaluate([bool(r.target) for r in data], scores)
        return {k: float(m[k]) for k in ("average_precision", "roc_auc", "brier")}

    root = Path(__file__).resolve().parents[3]
    run = Run(
        experiment="demo-amount-v1",
        dataset=stable_id([[r.tx.model_dump(mode="json"), r.target] for r in rows]),
        features=signature(DEFAULT),
        code=stable_id([file_checksum(p) for p in sorted((root / "src/autoheal").rglob("*.py"))]),
        environment=stable_id(
            [file_checksum(root / p) for p in ("requirements.lock", "requirements-api.lock")]
        ),
        split=stable_id([start.isoformat(), split.isoformat(), fold.end.isoformat()]),
        hardware=machine(),
        seed=57,
        trained=datetime.now(UTC),
        duration_ms=ms,
        parameters=recipe,
        training=metrics(fold.train),
        validation=metrics(fold.validation),
        calibration="none",
        artifact=sha256(raw).hexdigest(),
    )
    version = Version(
        run_id=run.run_id, version=1, threshold=0.5, artifact=sha256(raw).hexdigest(), demo=True
    )
    check = [r.vector for r in fold.validation]
    if load(raw, version, run).score(check) != model.score(check):
        raise ValueError("serving parity")
    return run, version, raw


def demo() -> Service:
    service = Service(Memory(demo=True))
    run, v, raw = scenario()
    service.register(run, v, raw)
    service.select_demo(v.model_id)
    return service
