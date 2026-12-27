# PostgreSQL persistence and recovery

## Verification boundary

Local contract tests cover persistence. Recheck offline SQL generation for the new head.
There is no live verification for these revisions. The existing cluster is the only intended
development target. Treat its previous identity and empty tables as historical observations.
Do not run startup, authentication, migration, ingestion or cleanup commands from a prior
runbook without separate approval. Keep the Windows fallback checkout unchanged.

## Database relationships

```mermaid
erDiagram
    transactions ||--o{ outcomes : "event_id"
    ingestion_runs ||--o{ ingestion_batches : commits
    ingestion_batches ||--o{ ingestion_records : reconciles
    ingestion_runs ||--o| ingestion_quality_reports : concludes
    ingestion_runs ||--o{ dataset_manifests : supplies
    feature_definitions ||--o{ dataset_manifests : versions
    dataset_manifests ||--o{ feature_snapshots : contains
    dataset_manifests ||--o{ training_evidence : assesses
    ingestion_runs ||--o{ training_evidence : supplies_outcomes
    transactions ||--o{ feature_snapshots : identifies
    dataset_manifests ||--o{ model_transitions : contextualizes
```

Ingestion records hold logical references to event IDs and outcome revisions. A rejected
record can lack a valid parent or identity. These references therefore have no domain
foreign key. Every line has a composite foreign key to its batch. Conflicts are a subset
of rejected records. Input always equals accepted plus duplicates plus rejected.
A receipt exists only for a committed batch. Input count is last minus first plus one.
The digest chain binds source order, reason, classification, identity and canonical content.
For invalid rows without a canonical record, the digest binds source checksum, ordinal
and reason. Database creation times do not participate in domain equality.

## Offline commands

From the repository root, use the project interpreter.

```bash
.venv/bin/python -m autoheal.db.cli --help
.venv/bin/python -m alembic history
.venv/bin/python -m alembic upgrade p2_initial:head --sql
.venv/bin/python -m alembic downgrade head:p2_initial --sql
.venv/bin/python -m pytest tests/unit/test_persistence.py -q
```

For an already approved local CSV or Parquet development extract, create a job using the
ingestion Manifest and db.ingest.Job contracts. Serialize with job.model_dump_json().
Required fields are dataset (the 64-character original source dataset digest) and manifest
(kind, format, file checksum, logical row count and batch size). Parser v1, schema 1,
strict-v1, replay and attempt zero are defaults. Bind related event and outcome extracts
to the same dataset digest. Keep files immutable. Do not give this adapter protected
evaluation inputs or mixed-role label files. It has no authority to open a sealed cohort.

```bash
.venv/bin/python -m autoheal.db.cli validate --job "$JOB" --source "$SOURCE" --json
```

Validation reads only the supplied source and job. It verifies framing, checksum, counts,
resource limits and typed parsing. A valid source can still have missing parents or
conflicts in the database. Exit 0 indicates successful execution, 1 indicates invalid
records or operational failure, 2 indicates argument errors and 3 indicates admission
or permission refusal. Inspect the quality decision independently of the exit code.

## Future operator interface

The following are argument examples for a separately approved trusted launcher. They
require real authentication and are outside the offline workflow. The launcher must
verify environment identity before providing a secret. Command flags do not grant approval.

| Operation | Arguments after the module name |
|---|---|
| New logical run | `start --job JOB --source SOURCE --authorized --write --json` |
| Resume only the matching run | `resume --id RUN --job JOB --source SOURCE --authorized --write` |
| Inspect status or report | `status --id RUN --authorized` or `quality --id RUN --authorized` |
| Page through evidence | `batches --id RUN --after 0 --authorized` or `quarantine --id RUN --after 0 --authorized` |
| Dataset inspection | `dataset --id DATASET --authorized` or `eligibility --id DATASET --authorized` |
| Lifecycle | `model --id MODEL --authorized` |

IDs are lowercase SHA-256 hex. Pages contain at most 100 rows. Use the last returned
sequence or ordinal for the next page. Inspection transactions explicitly request
read-only mode. Quarantine returns only ordinal, reason and retryability for the last
30 days. Raw rejected rows have zero retention. Minimal audit rows and counts remain
for checkpoint verification. This window controls application retrieval only. There
is no physical deletion of historical evidence. Limit database access to trusted operators.

## Batch and crash protocol

1. Verify the immutable file checksum and resource limits. Hash the manifest, dataset,
   mode, policy and attempt to derive the run key. Use attempt zero for first delivery.
   An explicitly incremented attempt gets its own evidence, including parent retries.
2. Insert the run if absent and lock it. A fresh worker token owns a two-minute lease.
   Each batch locks the row and checks its owner and prior position. An expired worker
   cannot continue after takeover. Transactions also have a statement timeout.
3. Read logical CSV records or bounded Parquet batches, default 500. Quoted newlines
   belong to one record. Insert with targeted PostgreSQL conflict handling. On a key
   collision compare persisted business fields to the parsed record. The first valid
   content wins. Different payloads never replace prior facts. Missing parents are
   retryable rejections. Pandera checks newly inserted typed rows before commit.
4. Flush the receipt, lineage, counters and checkpoint in the same transaction as the
   domain changes. SQL errors roll back that batch. Earlier commits survive. Batch times
   are application observations of database time just before commit, not WAL timestamps.
5. On failure inspect the locked ledger from a new session. A lost acknowledgement can
   leave an advanced checkpoint. If inspection itself fails, restore connectivity and
   inspect before explicitly resuming. A killed owner leaves a lease to expire. Never
   steal a live lease or infer failure solely from a client timeout.
6. Resume checks the full file, reconstructs committed prefixes and reconciles each
   batch digest and count. Changed identities and corrupted evidence fail closed.
   Completed replay checks the existing quality report without writing new domain rows.
   A final source or count failure can leave earlier batch commits. Incomplete runs
   cannot supply datasets. This provides idempotent observable effects, not exactly-once
   execution. Keep input files write-protected during processing.
7. The ingestion report blocks any rejection, over 1% duplicates or zero new records.
   Training requires a separate, complete supervised dataset assessment.

## Clocks and persistent features

Event time describes the transaction. Arrival is its inference decision time. Observation
describes when a label was determined. Availability describes when that revision became
usable. Processing is the database worker clock. All are UTC. Replay uses simulated
availability and completed source lineage. Live reads also require receipt and run completion
by cutoff. The highest eligible revision wins even for out-of-order delivery. A confirmed
negative is false. No eligible revision is unknown. Earlier rows are never rewritten.
This is a run-completion visibility policy, without a guarantee of exact WAL commit time.

Only a complete, clean, duplicate-free transaction replay can supply the current feature
store. A version links an ordered definition schema and codec. A dataset binds source,
run, checkpoint, feature signature and chronological plan including maturity and cutoffs.
Database rows are read in arrival/ordinal order through the threshold period. Prior model
inputs enter the history only after calculation. Feedback stays disabled. Incomplete
materializations remain building. Resume reconstructs history and verifies existing members.
The feature-only status cannot authorize training. In an approved transaction,
`supervision.attest(session, dataset_id, outcome_run, config)` binds a replay to one
outcome run from the same dataset. Both receipt chains must reconcile. Only the
training interval contributes targets. The latest available revision at the first
cutoff wins. Unknown and immature records stay in the coverage denominator.
Use `eligibility --id EVIDENCE_ID --authorized` only after database access approval.
It recomputes the evidence and checks its digest. A bare dataset stays ineligible.
A pass concerns training support only. Promotion requires independent evaluation.

Storing all feature names per row duplicates the same dictionary. A wide SQL table
requires column migrations on definition changes. The chosen snapshot uses compressed
ordered JSON values in BYTEA, a shared schema, typed event references and UTC cutoffs.
Python integer decoding preserves paise above 2^53, null preserves missing history and
finite float values round-trip. Decode is bounded at 64 KiB and checked against the
snapshot digest and schema. This favors point retrieval over ad hoc feature SQL scans.
Storage grows with source rows, batches and retained dataset versions. Page retrieval
is bounded and history retains at most the configured event limit. Measure real table
and index sizes before scaling.

## Lifecycle and release authority

The transition log is append-only through the repository. Record training followed by
evaluation or rejection. Evaluation can lead to rejection or candidate consideration.
The domain graph describes later approval, deployment, retirement and rollback. The
current persistence boundary permits only TRAINED, EVALUATED and REJECTED on feature-only
datasets. Missing class support, convergence, leakage checks, checksum, schema, quality,
cost, calibration, independent evaluation or approval prevent release. Even an asserted
approval boolean cannot activate a model. A future registry can supply evidence while
PostgreSQL routing and the approval service remain the intended activation authority.
No current baseline was registered or deployed.

## Connectivity and credentials

WSL reported NAT. The Desktop Linux engine was restored during 57A. Container metadata matched. No native Linux Docker socket was found. The WSL loopback TCP check
was refused. A Windows loopback binding does not prove a route from WSL under NAT.

Before an authorized start after any infrastructure change, recheck engine availability and the exact project
container, Compose labels, loopback binding and volume without inspecting secret fields.
Do not start a stopped container without approval. Compare the full container ID against
`the locally pinned container ID`,
project autoheal-ml-p2, name autoheal-ml-p2-postgres and volume autoheal-ml-p2_pgdata.
After separate authentication approval, check database and role autoheal, PostgreSQL
17.12, cluster identity pinned by the local operator, revision and current row counts read-only.
Historical revision p2_initial must be assessed before any migration. The operational
CLI requires p6_backend. Test the entire chain on a newly created disposable database
under the existing identity-bound integration harness before seeking development approval.

If Windows loopback remains isolated, prefer a separately reviewed same-host loopback
transport. A narrowly scoped Windows broker could keep DPAPI and authentication entirely
on Windows, but requires a reviewed private RPC interface. Mirrored networking would
change host-wide behavior and requires separate approval. Do not expose the database
on the LAN or forward to an unverified gateway. The CLI has a future bounded secret
input path (private pipe, one newline-terminated value, 512 bytes maximum). Dummy input
was tested only with a mocked connection. No DPAPI bridge is authorized or implemented.
Never send real secrets through chat, terminal arguments, files, logs or environment dumps.
Do not transfer the Windows credential to Linux under this authorization.

## Backend journal

The unapplied p6_backend revision follows p4_supervision. The [backend](backend.md)
uses a separate append-only journal to retain run, version, lifecycle, prediction and
feedback evidence. This does not automatically import training evidence, migrate the
development database or confer promotion authority. The existing training evidence
and model transition tables retain their original roles.

## Step 62 update

Offline SQL generation confirms p6_backend as the single repository head.
See [architecture](database-architecture.md), [schema](database-schema.md),
[transaction rules](transactional-integrity.md) and [recovery](database-recovery.md).
PostgresDemo adds a versioned typed workspace marker to the existing journal.
Live PostgreSQL identity, migration, concurrency and restart testing remain pending.
