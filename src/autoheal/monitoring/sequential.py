"""Advisory one-sided Page-Hinkley replay. No retraining authority."""

from collections.abc import Sequence
from datetime import datetime, timedelta
from math import isfinite

from autoheal.contracts import utc
from autoheal.features.dataset import Example


def error_changes(
    rows: Sequence[Example],
    decisions: Sequence[bool],
    *,
    cutoff: datetime,
    maturity: timedelta,
    tolerance: float = 0.005,
    limit: float = 8,
) -> list[int]:
    """Return one-based alarm positions in eligible-time order. Replay corrections anew."""
    end = utc(cutoff)
    if (
        len(rows) > 10000
        or len(rows) != len(decisions)
        or not 0 <= tolerance < 1
        or not isfinite(limit)
        or limit <= 0
        or maturity < timedelta(0)
    ):
        raise ValueError("invalid detector input")
    errors = []
    seen = set()
    for row, predicted in zip(rows, decisions, strict=True):
        if (
            row.stage not in ("validation", "threshold")
            or row.target is None
            or row.exclusion
            or not row.available
            or row.available < row.tx.arrival_at
            or type(predicted) is not bool
            or row.tx.event_id in seen
        ):
            raise ValueError("unique resolved development labels required")
        eligible = max(row.tx.arrival_at + maturity, row.available)
        if eligible > end:
            raise ValueError("unavailable outcome")
        seen.add(row.tx.event_id)
        errors.append((eligible, row.tx.event_id, int(row.target != predicted)))
    alarms = []
    count = 0
    mean = total = low = 0.0
    for index, (_, _, error) in enumerate(sorted(errors), 1):
        count += 1
        mean += (error - mean) / count
        total += error - mean - tolerance
        low = min(low, total)
        if count >= 30 and total - low > limit:
            alarms.append(index)
            count = 0
            mean = total = low = 0.0
    return alarms
