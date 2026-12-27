"""Bounded seed-42 pilot. Requires prior Windows resource admission."""

import csv
from collections import Counter
from datetime import timedelta
from pathlib import Path
from tempfile import mkdtemp
from time import perf_counter
from typing import Any

import psutil

from autoheal.contracts import Outcome, Transaction
from autoheal.core.config import Settings
from autoheal.core.reproducibility import file_checksum
from autoheal.core.resources import evaluate
from autoheal.features.dataset import STAGES, Plan, assemble
from autoheal.features.quality import Evidence, assess
from autoheal.ingestion import Manifest, ingest
from autoheal.synthetic import Parameters, batches

from .experiment import run, save
from .metrics import Costs
from .models import Recipe
from .temporal import folds, outer


def extract(
    path: Path,
    records: list[Transaction] | list[Outcome],
    events: dict[str, Transaction],
    settings: Settings,
    *,
    labels: bool = False,
) -> Evidence:
    with path.open("x", newline="", encoding="utf8") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=list((Outcome if labels else Transaction).model_fields)
        )
        writer.writeheader()
        writer.writerows(r.model_dump(mode="json") for r in records)
    manifest = Manifest(
        kind="outcomes" if labels else "transactions",
        format="csv",
        checksum=file_checksum(path),
        rows=len(records),
        batch_size=settings.batch_size,
    )
    return ingest(path, manifest, settings, lambda batch: None, events=events), path


def pilot(p: Parameters, root: Path) -> Path:
    settings = Settings()
    start = perf_counter()
    proc = psutil.Process()

    def guard() -> None:
        if not evaluate(settings, "training").permitted:
            raise RuntimeError("resource admission failed")

    guard()
    folder = Path(mkdtemp(dir=root, prefix="pilot-"))
    edges = tuple(p.anchor + timedelta(days=i) for i in (0, 18, 22, 24, 26, 28, 31))
    plan = Plan(boundaries=edges, cutoffs=edges[1:-1], maturity_s=43200)
    events: dict[str, Transaction] = {}
    labels: dict[str, list[Outcome]] = {}
    for batch in batches(p):
        guard()
        for tx, outcome in batch:
            if tx.event_id in events:
                raise ValueError("duplicate generated id")
            events[tx.event_id] = tx
            if plan.stage(tx.arrival_at) < 5 and outcome is not None:
                labels[tx.event_id] = [outcome]
    all_tx = list(events.values())
    train = [t for t in all_tx if plan.stage(t.arrival_at) == 0]
    known = [o for t in train for o in labels.get(t.event_id, []) if o.available_at <= edges[1]]
    sources = [
        extract(folder / "events.csv", all_tx, events, settings),
        extract(
            folder / "open.csv",
            [o for seq in labels.values() for o in seq],
            events,
            settings,
            labels=True,
        ),
        extract(folder / "train.csv", train, events, settings),
        extract(folder / "known.csv", known, events, settings, labels=True),
    ]
    if any(not q.clean or q.duplicates for q, _ in sources):
        raise ValueError("source quality")
    info: dict[str, Any] = dict(
        parameters=p.model_dump(mode="json"),
        sources={path.name: q.manifest.model_dump() for q, path in sources},
        accounts=len({t.account_id for t in all_tx}),
        merchants=len({t.merchant_id for t in all_tx}),
    )
    save(folder / "generation.json", info)
    guard()
    then = perf_counter()
    data = assemble(all_tx, labels, plan, guard=guard, timings=info)
    info.update(
        assembly_s=perf_counter() - then,
        features=len(data.rows[0].vector.values),
        sealed=len(data.sealed_ids),
        rss_mib=proc.memory_info().rss / 2**20,
    )
    save(folder / "dataset.json", data.manifest)
    guard()
    gate = assess(data, edges[1], data.config, sources[2], sources[3])
    info["gate"] = gate
    info["periods"] = {
        s: dict(
            Counter(
                r.exclusion or ("positive" if r.target else "negative")
                for r in data.rows
                if r.stage == s
            )
        )
        for s in STAGES[:-1]
    }
    splits = folds(data, labels, [p.anchor + timedelta(days=i) for i in (10, 14, 18)]) + [
        outer(data)
    ]
    info["folds"] = [f.support() for f in splits]
    info["processing_s"] = perf_counter() - start
    save(folder / "support.json", info)
    for f in splits:
        for recipe in (
            Recipe(),
            Recipe(algorithm="logistic"),
            Recipe(algorithm="logistic", balanced=True, iterations=200),
            Recipe(algorithm="tree", scale=False),
            Recipe(algorithm="forest", scale=False),
            Recipe(algorithm="forest", scale=False, balanced=True),
            Recipe(algorithm="isolation", scale=False, depth=8),
        ):
            guard()
            threshold = (
                tuple(r for r in data.rows if r.stage == "threshold" and r.target is not None)
                if f is splits[-1]
                else ()
            )
            run(
                f,
                data.config,
                recipe,
                gate,
                str(data.manifest["digest"]),
                folder,
                threshold=threshold,
                costs=Costs(fp=500, fn=50000, review=200, capacity=32, recall=0.1, max_fpr=0.1),
            )
    save(folder / "duration.json", dict(total_s=perf_counter() - start))
    return folder
