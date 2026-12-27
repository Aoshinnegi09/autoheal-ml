"""Bounded local input. Unrecoverable framing errors abort the source."""

import csv
from collections.abc import Iterator
from importlib import import_module
from pathlib import Path
from typing import TextIO

from .records import MODELS, TIMES, Kind

MAX_BYTES = 32 * 1024 * 1024
MAX_RECORD = 16384
Row = dict[str, object] | None


class SourceError(ValueError):
    """A source-wide failure, never a successful end of input."""


def csv_rows(path: Path, kind: Kind) -> Iterator[Row]:
    remaining = MAX_RECORD

    def lines(stream: TextIO) -> Iterator[str]:
        nonlocal remaining
        while line := stream.readline(remaining + 1):
            remaining -= len(line)
            if remaining < 0:
                raise SourceError("csv_record_limit")
            yield line

    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(lines(stream), strict=True)
            header = next(reader, [])
            if sorted(header) != sorted(MODELS[kind].model_fields):
                raise SourceError("csv_schema")
            remaining = MAX_RECORD
            for values in reader:
                remaining = MAX_RECORD
                if values:
                    yield (
                        dict(zip(header, values, strict=True))
                        if len(values) == len(header)
                        else None
                    )
    except (csv.Error, UnicodeError) as exc:
        raise SourceError("csv_framing") from exc


def parquet_rows(path: Path, kind: Kind, size: int, limit: int) -> Iterator[Row]:
    arrow = import_module("pyarrow")
    pq = import_module("pyarrow.parquet")
    try:
        with pq.ParquetFile(
            path,
            thrift_string_size_limit=1048576,
            thrift_container_size_limit=65536,
            pre_buffer=False,
            page_checksum_verification=True,
        ) as f:
            meta = f.metadata
            if meta.num_rows > limit or meta.num_row_groups > 1024:
                raise SourceError("parquet_limit")
            schema = f.schema_arrow
            if sorted(schema.names) != sorted(MODELS[kind].model_fields):
                raise SourceError("parquet_schema")
            for field in schema:
                k = field.name
                allowed = [arrow.string(), arrow.large_string()]
                if k in TIMES:
                    allowed = [arrow.timestamp("us", tz="UTC")]
                elif k == "amount_minor":
                    allowed = [arrow.int64()]
                elif k in ("schema_version", "revision"):
                    allowed = [arrow.int32(), arrow.int64()]
                elif k == "fraud":
                    allowed = [arrow.bool_()]
                if field.type not in allowed:
                    raise SourceError("parquet_dtype")
            if (
                sum(meta.row_group(i).total_byte_size for i in range(meta.num_row_groups))
                > MAX_BYTES
            ):
                raise SourceError("parquet_expansion")
            decoded = 0
            for batch in f.iter_batches(batch_size=size, use_threads=False):
                decoded += batch.nbytes
                if decoded > MAX_BYTES:
                    raise SourceError("parquet_expansion")
                yield from batch.to_pylist()
    except arrow.ArrowException as exc:
        raise SourceError("parquet_corrupt") from exc
