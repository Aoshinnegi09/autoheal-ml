"""Publish complete, versioned CSV pairs on the same filesystem."""

import argparse
import csv
import json
from collections import Counter
from importlib.metadata import version
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

import psutil
from pydantic import ValidationError

from autoheal.contracts import Outcome, Transaction
from autoheal.core.config import Settings, load_settings
from autoheal.core.logging import configure_logger
from autoheal.core.reproducibility import canonical_json, file_checksum, seed_metadata, stable_id
from autoheal.core.resources import evaluate

from . import Parameters, batches


def check(settings: Settings) -> None:
    decision = evaluate(settings, "dataset")
    if not decision.permitted:
        raise RuntimeError(" ".join(decision.reasons + decision.actions))


def verify(path: Path) -> None:
    """Verify both CSV files and the deterministic manifest identity."""
    info = json.loads((path / "manifest.json").read_text(encoding="utf8"))
    if info.pop("dataset_version") != stable_id(info):
        raise ValueError("Manifest mismatch")
    for name in ("transactions.csv", "outcomes.csv"):
        if file_checksum(path / name) != info["checksums"][name]:
            raise ValueError("CSV mismatch")


def generate(settings: Settings, p: Parameters) -> Path:
    check(settings)
    root = settings.resolve_dir(Path("data/generated/synthetic"))
    root.mkdir(parents=True, exist_ok=True)
    if p.batch > settings.batch_size or p.count > settings.dataset_size:
        raise ValueError("Configured maximum exceeded")
    with TemporaryDirectory(dir=root, prefix=".building-") as temp:
        stage = Path(temp) / "bundle"
        stage.mkdir()
        events = stage / "transactions.csv"
        outcomes = stage / "outcomes.csv"
        accounts: set[str] = set()
        merchants: set[str] = set()
        channels: Counter[str] = Counter()
        categories: Counter[str] = Counter()
        counts: Counter[str] = Counter()
        amounts: list[int] = []
        delays: list[float] = []
        first = last = ""
        with (
            events.open("x", encoding="utf8", newline="") as f,
            outcomes.open("x", encoding="utf8", newline="") as g,
        ):
            tx = csv.DictWriter(f, fieldnames=list(Transaction.model_fields), lineterminator="\n")
            lab = csv.DictWriter(g, fieldnames=list(Outcome.model_fields), lineterminator="\n")
            tx.writeheader()
            lab.writeheader()
            for batch in batches(p):
                check(settings)
                for event, label in batch:
                    if event.event_id != f"s{p.seed}-{len(amounts)}":
                        raise ValueError("Unexpected event sequence")
                    tx.writerow(event.model_dump(mode="json"))
                    accounts.add(event.account_id)
                    merchants.add(event.merchant_id)
                    channels[event.channel] += 1
                    categories[event.category] += 1
                    amounts.append(event.amount_minor)
                    stamp = event.event_at.isoformat(timespec="microseconds")
                    first = min(first or stamp, stamp)
                    last = max(last, stamp)
                    if label is None:
                        counts["pending"] += 1
                    else:
                        label.visible(event, label.available_at)
                        lab.writerow(label.model_dump(mode="json"))
                        counts["fraud" if label.fraud else "legitimate"] += 1
                        delays.append((label.available_at - event.event_at).total_seconds())
        if len(amounts) != p.count or counts.total() != p.count:
            raise ValueError("Incomplete dataset")
        params = p.model_dump(mode="json")
        info: dict[str, object] = {
            "generator_version": "1",
            "schema_version": 1,
            "parameters": params,
            "configuration_checksum": stable_id(params),
            "runtime": seed_metadata(p.seed),
            "dependencies": {
                k: version(k) for k in ("numpy", "pydantic", "pydantic-core", "autoheal-ml")
            },
            "transactions": len(amounts),
            "accounts": len(accounts),
            "merchants": len(merchants),
            "fraud": counts["fraud"],
            "legitimate": counts["legitimate"],
            "pending": counts["pending"],
            "confirmed_fraud_percent": 100 * counts["fraud"] / len(delays) if delays else None,
            "channels": channels,
            "categories": categories,
            "event_range": [first, last],
            "duplicate_ids": 0,
            "missing_required_fields": 0,
            "amount_minor_min_max_mean_median": [
                min(amounts),
                max(amounts),
                sum(amounts) / len(amounts),
                median(amounts),
            ],
            "delay_seconds_min_max_median": [min(delays), max(delays), median(delays)]
            if delays
            else None,
            "checksums": {path.name: file_checksum(path) for path in (events, outcomes)},
        }
        identity = stable_id(info)
        info["dataset_version"] = identity
        (stage / "manifest.json").write_text(canonical_json(info), encoding="utf8")
        verify(stage)
        target = root / identity
        if target.exists() or target.is_symlink():
            raise FileExistsError("Dataset already exists")
        stage.rename(target)
        return target


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--parameters", default="{}", help="JSON object overriding generator parameters"
    )
    args = parser.parse_args()
    s = load_settings()
    try:
        overrides = json.loads(args.parameters)
    except json.JSONDecodeError:
        parser.error("--parameters requires valid JSON")
    if not isinstance(overrides, dict):
        parser.error("--parameters requires a JSON object")
    defaults = {"count": s.dataset_size, "batch": s.batch_size, "seed": s.seed}
    try:
        parameters = Parameters.model_validate(defaults | overrides)
    except ValidationError as exc:
        fields = ", ".join(
            str(error["loc"][0])
            if error["loc"] and error["loc"][0] in Parameters.model_fields
            else "object"
            for error in exc.errors(include_input=False)
        )
        parser.error(f"Invalid generator parameters ({fields})")
    start = perf_counter()
    path = generate(s, parameters)
    configure_logger("synthetic", level=s.log_level).info(
        "Dataset verified", extra={"event": "published"}
    )
    print(
        path.name,
        "seconds",
        round(perf_counter() - start, 3),
        "end RSS bytes",
        psutil.Process().memory_info().rss,
    )


if __name__ == "__main__":
    main()
