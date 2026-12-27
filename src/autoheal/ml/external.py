"""Local PaySim fixed-stride evaluation. No remote access."""

import csv
import hashlib
import re
import sys
from decimal import Decimal
from importlib import import_module
from pathlib import Path
from typing import Any

from .experiment import save
from .metrics import evaluate
from .paysim import HEADER, TYPES, Payment, Sample
from .research import guard


def stream_sample(path: Path, expected: str, stride: int = 700) -> Sample:
    if not path.is_file() or not 1 <= stride <= 700 or not re.fullmatch("[a-f0-9]{64}", expected):
        raise ValueError("source")
    digest = hashlib.sha256()
    seen: set[tuple[str, ...]] = set()
    features = []
    targets = []
    previous = 0
    with path.open("rb") as stream:
        header = stream.readline(1025)
        if header.decode("utf-8-sig").strip().split(",") != HEADER:
            raise ValueError("schema")
        digest.update(header)
        for i in range(7000001):
            line = stream.readline(1025)
            if not line:
                break
            if i >= 7000000 or len(line) > 1024 or stream.tell() > 1024**3:
                raise ValueError("file limits")
            digest.update(line)
            row = next(csv.reader([line.decode("ascii")], strict=True))
            if (
                len(row) != 11
                or not re.fullmatch("[1-9][0-9]{0,4}", row[0])
                or int(row[0]) < previous
                or row[1] not in TYPES
                or not re.fullmatch("C[0-9]{1,20}", row[3])
                or not re.fullmatch("[CM][0-9]{1,20}", row[6])
                or any(
                    not re.fullmatch(r"[0-9]{1,15}(?:\.[0-9]{1,2})?", row[j])
                    for j in (2, 4, 5, 7, 8)
                )
                or any(v not in ("0", "1") for v in row[9:])
            ):
                raise ValueError("invalid payment")
            previous = int(row[0])
            if i % stride:
                continue
            key = tuple(row[:4] + [row[6]])
            if key in seen or len(seen) >= 10000:
                raise ValueError("duplicate or limit")
            seen.add(key)
            features.append(Payment(previous, row[1], int(Decimal(row[2]) * 100)))
            targets.append(row[9] == "1")
    if not features or digest.hexdigest() != expected:
        raise ValueError("digest")
    return Sample(expected, tuple(features), tuple(targets))


def benchmark(sample: Sample) -> dict[str, Any]:
    split = sample.features[-1].hour * 7 // 10
    n = sum(t.hour <= split for t in sample.features)
    x = [
        [float(t.hundredths) / 1e6, *[float(t.operation == op) for op in sorted(TYPES)]]
        for t in sample.features
    ]
    y = sample.targets
    if any(min(sum(g), len(g) - sum(g)) < 5 for g in (y[:n], y[n:])):
        raise ValueError("insufficient support")
    m = import_module("sklearn.linear_model").LogisticRegression(max_iter=300)
    m.fit(x[:n], y[:n])
    if m.n_iter_[0] >= 300:
        raise ValueError("convergence")
    result = evaluate(y[n:], m.predict_proba(x[n:])[:, 1].tolist())
    result.pop("curve")
    return dict(
        source="Kaggle/ealaxi/paysim1",
        sha256=sample.sha256,
        split_hour=split,
        train=n,
        evaluation=len(y) - n,
        metrics=result,
    )


if __name__ == "__main__":
    guard()
    save(
        Path(sys.argv[3]),
        dict(benchmark(stream_sample(Path(sys.argv[1]), sys.argv[2])), stride=700),
    )
