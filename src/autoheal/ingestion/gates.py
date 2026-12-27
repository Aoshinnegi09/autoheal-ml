"""Non-coercing secondary checks on typed, deduplicated batches."""

from importlib import import_module

from autoheal.contracts import Transaction

from .readers import SourceError
from .records import TIMES, Record


def validate_batch(records: list[Record]) -> None:
    if not records:
        return
    pd = import_module("pandas")
    pa = import_module("pandera.pandas")
    c = pa.Column
    check = pa.Check
    first = records[0]
    columns = {k: c(pd.StringDtype()) for k in type(first).model_fields}
    for k in TIMES & columns.keys():
        columns[k] = c(pd.DatetimeTZDtype(unit="us", tz="UTC"))
    columns["event_id"] = c(pd.StringDtype(), check.str_matches("^[a-zA-Z0-9_-]{1,64}$"))
    keys = ["event_id"]
    if isinstance(first, Transaction):
        columns.update(
            amount_minor=c("int64", check.gt(0)),
            currency=c(pd.StringDtype(), check.eq("INR")),
            schema_version=c("int64", check.eq(1)),
        )
        order = check(lambda d: d.arrival_at >= d.event_at)
    else:
        keys.append("revision")
        columns.update(revision=c("int64", check.gt(0)), fraud=c("bool"))
        order = check(lambda d: d.available_at >= d.observed_at)
    frame = pd.DataFrame([x.model_dump() for x in records])
    for k in columns:
        if k not in TIMES | {"amount_minor", "schema_version", "revision", "fraud"}:
            frame[k] = pd.array(frame[k], dtype="string")
    schema = pa.DataFrameSchema(columns, strict=True, coerce=False, unique=keys, checks=order)
    try:
        schema.validate(frame, lazy=True)
    except pa.errors.SchemaErrors as exc:
        raise SourceError("batch_schema") from exc
