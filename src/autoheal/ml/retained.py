"""Validate the frozen seed-42 snapshot and rebuild development slices only."""

import csv
import json
from collections import defaultdict
from pathlib import Path

from autoheal.contracts import Outcome, Transaction
from autoheal.core.config import Settings
from autoheal.core.reproducibility import stable_id
from autoheal.core.resources import evaluate
from autoheal.features import Config
from autoheal.features.dataset import Dataset, Plan, assemble, audit
from autoheal.features.quality import Evidence, assess
from autoheal.ingestion import Manifest, ingest
from autoheal.ingestion.records import parse

DATASET = "33286b7cf6368e6a93a921711b288604e63cdd41651f8a98ea4974fa5325b29a"
SOURCES = "ee845ca25f91a7e9d5a3d2671997ae6953f2bc8b74d881b7bbee4c86d0c4b058"


def guard() -> None:
    if not evaluate(Settings(), "training").permitted:
        raise RuntimeError("resource admission")


def restore(root: Path) -> tuple[Dataset, dict[str, list[Outcome]], dict[str, object]]:
    guard()
    manifest = json.loads((root / "dataset.json").read_text())
    sources = json.loads((root / "support.json").read_text())["sources"]
    if (
        manifest.pop("digest") != DATASET
        or stable_id(manifest) != DATASET
        or stable_id(sources) != SOURCES
    ):
        raise ValueError("snapshot mismatch")
    plan = Plan.model_validate_json(json.dumps(manifest["plan"]))
    files = {name: Manifest.model_validate(item) for name, item in sources.items()}
    for name, m in files.items():
        m.verify(root / name)
    events: dict[str, Transaction] = {}
    labels: dict[str, list[Outcome]] = defaultdict(list)
    with (root / "events.csv").open() as stream:
        for row in csv.DictReader(stream):
            t = parse("transactions", row, csv=True)
            if isinstance(t, Transaction) and plan.stage(t.arrival_at) < 4:
                events[t.event_id] = t
    with (root / "open.csv").open() as stream:
        for row in csv.DictReader(stream):
            if row["event_id"] in events:
                o = parse("outcomes", row, csv=True)
                if isinstance(o, Outcome):
                    labels[o.event_id].append(o)
    data = assemble(list(events.values()), labels, plan, guard=guard)
    # Removing promotion deliveries renumbers source positions, preserving relative order.
    expected = [
        a for a in manifest["rows"] if a[1] in {"train", "validation", "calibration", "threshold"}
    ]
    for r, a in zip(data.rows, expected, strict=True):
        actual = audit(r)
        if actual[:7] != a[:7] or actual[8:] != a[8:]:
            raise ValueError("development mismatch")

    def evidence(name: str) -> Evidence:
        path = root / name
        return ingest(path, files[name], Settings(), lambda _: None, events=events), path

    guard()
    gate = assess(data, plan.cutoffs[0], Config(), evidence("train.csv"), evidence("known.csv"))
    if gate["status"] != "PASS":
        raise ValueError("quality gate failed")
    return data, labels, gate
