"""Strict local PaySim sample reader. No invented currency, arrival or availability."""

import csv
import hashlib
import io
import re
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

HEADER = "step,type,amount,nameOrig,oldbalanceOrg,newbalanceOrig,nameDest,oldbalanceDest,newbalanceDest,isFraud,isFlaggedFraud".split(
    ","
)
TYPES = {"CASH_IN", "CASH_OUT", "DEBIT", "PAYMENT", "TRANSFER"}


@dataclass(frozen=True)
class Payment:
    hour: int
    operation: str
    hundredths: int


@dataclass(frozen=True)
class Sample:
    sha256: str
    features: tuple[Payment, ...]
    targets: tuple[bool, ...]


def read_sample(path: Path, expected: str) -> Sample:
    with path.open("rb") as stream:
        raw = stream.read(4_194_305)
    if len(raw) > 4_194_304 or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("size or digest")
    rows = csv.reader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
    if next(rows, None) != HEADER:
        raise ValueError("PaySim schema")
    features: list[Payment] = []
    targets = []
    for row in rows:
        if (
            len(features) >= 10000
            or len(row) != 11
            or not re.fullmatch(r"[1-9][0-9]{0,4}", row[0])
            or row[1] not in TYPES
            or not re.fullmatch(r"[0-9]{1,15}(?:\.[0-9]{1,2})?", row[2])
            or row[9] not in ("0", "1")
        ):
            raise ValueError("invalid payment")
        hour = int(row[0])
        if features and hour < features[-1].hour:
            raise ValueError("out of order")
        features.append(Payment(hour, row[1], int(Decimal(row[2]) * 100)))
        targets.append(row[9] == "1")
    if not features:
        raise ValueError("empty sample")
    return Sample(expected, tuple(features), tuple(targets))
