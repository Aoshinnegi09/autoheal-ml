import csv
from datetime import UTC, datetime, timedelta
from importlib import import_module
from pathlib import Path
from unittest.mock import patch

import pytest

from autoheal.contracts import Outcome, Transaction
from autoheal.core.config import Settings
from autoheal.core.reproducibility import file_checksum
from autoheal.ingestion import Batch, Manifest, ingest
from autoheal.ingestion.gates import validate_batch
from autoheal.ingestion.readers import SourceError, csv_rows
from autoheal.ingestion.records import Reason, Rejection, as_of, fingerprint, nullable_fraud, parse
from autoheal.synthetic import Parameters, batches

T = datetime(2024, 2, 29, 23, 59, 59, 123456, tzinfo=UTC)
TX = Transaction(
    event_id="0001",
    account_id="a001",
    merchant_id="m01",
    category="food",
    channel="web",
    amount_minor=2**53 + 1,
    event_at=T,
    arrival_at=T,
)
LAB = Outcome(event_id="0001", observed_at=T, available_at=T, fraud=False)


def source(
    path: Path, rows: list[dict[str, object]], size: int = 2, *, labels: bool = False
) -> Manifest:
    with path.open("w", newline="", encoding="utf8") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=list((Outcome if labels else Transaction).model_fields)
        )
        writer.writeheader()
        writer.writerows(rows)
    return Manifest(
        kind="outcomes" if labels else "transactions",
        format="csv",
        rows=len(rows),
        batch_size=size,
        checksum=file_checksum(path),
    )


@pytest.mark.parametrize(
    "amount", [0, -1, True, 1.5, None, 2**63, "1.0", "1e2", "+1", " 1", "１２", ""]
)
def test_invalid_money(amount: object) -> None:
    with pytest.raises(Rejection) as e:
        parse(
            "transactions", TX.model_dump() | {"amount_minor": amount}, csv=isinstance(amount, str)
        )
    assert e.value.reason in {Reason.MONEY, Reason.MISSING}


@pytest.mark.parametrize(
    "key,value,reason",
    [
        ("account_id", "ab", Reason.ID),
        ("merchant_id", "m01!", Reason.ID),
        ("event_id", "☃", Reason.ID),
        ("created_at", T, Reason.EXTRA),
        ("currency", "USD", Reason.VALUE),
        ("schema_version", True, Reason.INTEGER),
        ("event_at", T.replace(tzinfo=None), Reason.TIME),
        ("event_at", "2024-02-29T23:59:59.1234567Z", Reason.TIME),
        ("event_at", "2024-02-29T23:59:59-00:00", Reason.TIME),
        ("event_at", "2023-02-29T23:59:59Z", Reason.TIME),
        ("arrival_at", T - timedelta(days=1), Reason.ORDER),
    ],
)
def test_closed_contract(key: str, value: object, reason: Reason) -> None:
    with pytest.raises(Rejection) as e:
        parse("transactions", TX.model_dump() | {key: value})
    assert e.value.reason == reason


def test_exact_and_canonical() -> None:
    data = TX.model_dump()
    assert parse("transactions", data | {"event_at": "2024-03-01T05:29:59.123456+05:30"}) == TX
    assert fingerprint(parse("transactions", TX.model_dump(mode="json"))) == fingerprint(TX)
    assert (
        parse("transactions", data | {"amount_minor": 2**63 - 1}).model_dump()["amount_minor"]
        == 2**63 - 1
    )
    del data["currency"]
    with pytest.raises(Rejection, match="missing_field"):
        parse("transactions", data)


def test_accounting_resume(tmp_path: Path) -> None:
    path = tmp_path / "x"
    a = TX.model_dump(mode="json")
    rows = [
        a,
        a | {"event_id": "0002"},
        a | {"arrival_at": "2024-03-01T05:29:59.123456+05:30"},
        a | {"amount_minor": 1},
        a | {"event_id": 'é, "private"\nline'},
        a | {"event_id": "0003"},
    ]
    m = source(path, rows)
    chunks: list[Batch] = []
    report = ingest(path, m, Settings(), chunks.append)
    assert (report.accepted, report.duplicates, report.rejected) == (3, 1, 2) and not report.clean
    assert [b.checkpoint.processed for b in chunks] == [2, 4, 6]
    assert chunks[1].duplicates == (3,)
    assert [(e.ordinal, e.reason) for b in chunks for e in b.rejected] == [
        (4, Reason.CONFLICT),
        (5, Reason.ID),
    ]
    assert "private" not in repr(chunks[2].rejected)
    assert list(csv_rows(path, "transactions"))[4] == rows[4] | {
        "amount_minor": str(TX.amount_minor),
        "schema_version": "1",
    }
    done: list[Batch] = []

    def interrupt(b: Batch) -> None:
        if done:
            raise InterruptedError
        done.append(b)

    with pytest.raises(InterruptedError):
        ingest(path, m, Settings(), interrupt)
    point = done[0].checkpoint
    assert ingest(path, m, Settings(), done.append, resume=point) == report
    assert done == chunks
    for bad in [
        point.model_copy(update={"processed": 1}),
        point.model_copy(update={"prefix_sha256": "0" * 64}),
    ]:
        with pytest.raises(SourceError, match="checkpoint"):
            ingest(path, m, Settings(), done.append, resume=bad)
    other = m.model_copy(update={"batch_size": 3})
    with pytest.raises(SourceError, match="checkpoint"):
        ingest(path, other, Settings(), done.append, resume=point)
    assert done == chunks
    split: list[Batch] = []
    r = ingest(path, other, Settings(), split.append)
    assert (r.accepted, r.duplicates, r.reasons) == (3, 1, report.reasons)
    assert [x for b in split for x in b.accepted] == [x for b in done for x in b.accepted]
    path.write_bytes(b"changed")
    with pytest.raises(SourceError, match="source_mismatch"):
        ingest(path, m, Settings(), done.append)


def test_outcomes(tmp_path: Path) -> None:
    path = tmp_path / "x"
    d = LAB.model_dump(mode="json")
    newer = Outcome(
        event_id=TX.event_id,
        revision=2,
        observed_at=T,
        available_at=T + timedelta(days=1),
        fraud=True,
    )
    rows = [
        d,
        newer.model_dump(mode="json"),
        d,
        d | {"fraud": True},
        d | {"fraud": ""},
        d | {"fraud": "0"},
        d | {"event_id": "absent"},
        d | {"revision": 0},
        d | {"observed_at": "2020-01-01T00:00:00Z"},
        d | {"available_at": "2020-01-01T00:00:00Z"},
    ]
    m = source(path, rows, labels=True)
    chunks: list[Batch] = []
    with pytest.raises(SourceError, match="lookup"):
        ingest(path, m, Settings(), chunks.append)
    report = ingest(path, m, Settings(), chunks.append, events={TX.event_id: TX})
    assert chunks[0].accepted == (LAB, newer)
    assert (report.accepted, report.duplicates, report.rejected) == (2, 1, 7)
    assert dict(report.reasons) == {
        Reason.CONFLICT: 1,
        Reason.PENDING: 1,
        Reason.FRAUD: 1,
        Reason.LINK: 1,
        Reason.INTEGER: 1,
        Reason.ORDER: 2,
    }
    assert nullable_fraud(None) is None and nullable_fraud(False) is False
    assert as_of(TX, [newer, LAB], T) is False
    assert as_of(TX, [LAB], T - timedelta(seconds=1)) is None
    assert as_of(TX, [newer, LAB], newer.available_at) is True
    with pytest.raises(Rejection, match="conflict"):
        as_of(TX, [LAB, LAB.model_copy(update={"fraud": True})], T)


def test_csv_errors(tmp_path: Path) -> None:
    p = tmp_path / "x"
    m = source(p, [])
    assert not ingest(p, m, Settings(), lambda b: None).clean
    header = p.read_bytes()
    for payload, msg in [
        (b"", "schema"),
        (b"id,id\n", "schema"),
        (header + b'"broken', "framing"),
        (header + b"\xff", "framing"),
        (header + b"x" * 16385, "limit"),
    ]:
        p.write_bytes(payload)
        with pytest.raises(SourceError, match=msg):
            list(csv_rows(p, "transactions"))
    p.write_bytes(header + b"\nshort,row\n")
    m = m.model_copy(update={"checksum": file_checksum(p), "rows": 1})
    assert ingest(p, m, Settings(), lambda b: None).reasons == ((Reason.WIDTH, 1),)
    for count in (0, 2):
        with pytest.raises(SourceError, match="row_count"):
            ingest(p, m.model_copy(update={"rows": count}), Settings(), lambda b: None)
    with pytest.raises(SourceError, match="configured_limit"):
        ingest(p, m, Settings(batch_size=1), lambda b: None)
    with patch("autoheal.ingestion.evaluate") as guard:
        guard.return_value.permitted = False
        with pytest.raises(RuntimeError):
            ingest(p, m, Settings(), lambda b: None)


def test_parquet(tmp_path: Path) -> None:
    a = import_module("pyarrow")
    pq = import_module("pyarrow.parquet")
    p = tmp_path / "x"
    rows = [
        TX.model_dump() | {"event_id": f"{i:04}", "amount_minor": 2**63 - 1 - i} for i in range(13)
    ]
    t = a.Table.from_pylist(rows)
    pq.write_table(t, p, row_group_size=3)
    m = Manifest(
        kind="transactions", format="parquet", rows=13, batch_size=5, checksum=file_checksum(p)
    )
    chunks: list[Batch] = []
    assert ingest(p, m, Settings(), chunks.append).clean
    assert [len(b.accepted) for b in chunks] == [5, 5, 3]
    assert [x.model_dump() for b in chunks for x in b.accepted] == rows
    for table, msg in [
        (t.drop(["channel"]), "schema"),
        (t.set_column(0, "event_id", a.array(range(13))), "dtype"),
        (None, "corrupt"),
    ]:
        if table is None:
            p.write_bytes(b"broken")
        else:
            pq.write_table(table, p)
        with pytest.raises(SourceError, match=msg):
            ingest(
                p, m.model_copy(update={"checksum": file_checksum(p)}), Settings(), chunks.append
            )


def test_generator_and_pandera(tmp_path: Path) -> None:
    events = [e for batch in batches(Parameters(count=12, batch=3)) for e, _ in batch]
    p = tmp_path / "events.csv"
    m = source(p, [e.model_dump(mode="json") for e in events], 4)
    chunks: list[Batch] = []
    assert ingest(p, m, Settings(), chunks.append).accepted == 12
    assert [e for b in chunks for e in b.accepted] == events
    with pytest.raises(SourceError, match="batch_schema"):
        validate_batch([TX, TX])


def test_published_bundle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from autoheal.synthetic.cli import generate

    monkeypatch.setattr("autoheal.core.config.ROOT", tmp_path)
    settings = Settings(project_root=tmp_path)
    folder = generate(settings, Parameters(count=15, batch=5, pending=0))
    m = Manifest.synthetic(folder, "transactions", 4)
    chunks: list[Batch] = []
    assert ingest(folder / "transactions.csv", m, settings, chunks.append).accepted == 15
    lookup = {e.event_id: e for b in chunks for e in b.accepted if isinstance(e, Transaction)}
    labels = Manifest.synthetic(folder, "outcomes", 4)
    assert (
        ingest(folder / "outcomes.csv", labels, settings, chunks.append, events=lookup).accepted
        == 15
    )
    manifest = folder / "manifest.json"
    manifest.write_bytes(manifest.read_bytes().replace(b'"transactions":15', b'"transactions":16'))
    with pytest.raises(SourceError, match="invalid_manifest"):
        Manifest.synthetic(folder, "outcomes", 4)


def test_outcome_parquet_limits(tmp_path: Path) -> None:
    a = import_module("pyarrow")
    pq = import_module("pyarrow.parquet")
    p = tmp_path / "out.parquet"
    t = a.Table.from_pylist([LAB.model_dump(), LAB.model_dump() | {"fraud": None, "revision": 2}])
    pq.write_table(t, p)
    m = Manifest(kind="outcomes", format="parquet", checksum=file_checksum(p), rows=2, batch_size=1)
    lookup = {TX.event_id: TX}
    chunks: list[Batch] = []
    r = ingest(p, m, Settings(), chunks.append, events=lookup)
    assert chunks[0].accepted == (LAB,) and r.reasons == ((Reason.PENDING, 1),)
    with pytest.raises(SourceError, match="parquet_limit"):
        ingest(p, m.model_copy(update={"rows": 1}), Settings(), chunks.append, events=lookup)
    with (
        patch("autoheal.ingestion.readers.MAX_BYTES", 1),
        pytest.raises(SourceError, match="expansion"),
    ):
        ingest(p, m, Settings(), chunks.append, events=lookup)
