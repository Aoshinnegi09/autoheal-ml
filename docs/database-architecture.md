# Database architecture · Step 62

The memory demo keeps its existing launcher. Recorded A–M views still use
local evidence. A separately selected FastAPI factory now supports a single
bounded PostgreSQL demonstration workspace. Live verification is pending.

```mermaid
flowchart LR
  React -->|authenticated API| API[FastAPI]
  React -->|recorded view| Archive[Local JSON]
  API --> Service
  Service -->|default demo| Memory
  Service -->|explicit injection| PG[PostgresDemo]
  PG -->|serialized writes| J[(backend_journal)]
  Files[CSV or Parquet] --> Ingest[Repository]
  Ingest --> L[(Ingestion ledger)]
  Ingest --> T[(Transactions and outcomes)]
  L --> D[Dataset and snapshots]
  T --> D
  D --> E[Training evidence]
  PG -->|optional approved run totals| L
```

## Inventory and decisions

| Area | Before | Step 62 |
|---|---|---|
| Ingestion | Manifest identity, lease, receipts, quality report and resume | Reused. Optional completed-run reconciliation on status |
| Feature storage | Ordered schema, compressed snapshots and source-bound supervised eligibility | Preserved the 64 KiB decode guard. No live serving link to a training snapshot |
| Registry | Typed run, version, bundle and lifecycle entries | Verify lineage, schema and artifact before restoring the demo selection |
| Serving | Postgres journal existed but the service rejected non-memory demos | Dedicated demo adapter and explicit initialization or reopen |
| Monitoring | Reference, evaluation, incident transitions and candidate observations | Checkpoint a completed synthetic journal and recover its history |
| Release | Journal routing but process-local demo context | Restore selected model, maturity and release evidence. Completed simulations are read-only |
| Audit | Journal-derived history | Stable event identity and pseudonymous subject digest, paginated revisions |
| Access | Historical Windows cluster and DPAPI, WSL NAT | Connection remains pending. No credential transfer or default database mode |

The prior p6 journal alone could not restore a running demo. Service selection
and the maturity interval were outside the stored entries. The new first entry
binds these fields and scenario identity. An existing unmarked journal cannot
be silently adopted. Keep any such data intact for separate migration review.

## Data flow

The operator context manager in src/autoheal/backend/durable.py receives
validated Settings, hashed grants and host resource measurements. It reuses
the existing engine context and returns the existing FastAPI application.
Pass an already constructed synthetic Service as initialize only for an empty
journal. Omit initialize for recovery. Scope restriction is applied to
checkpointed simulations. No HTTP route initializes the database.

The optional ingestion_run is operator-selected. The client cannot supply
arbitrary run IDs. Two indexed reads compare the completed run with the
manifest and quality evidence. These independent totals are separate from
the scoring dataset. They do not imply a model was trained on that run.
Full receipt verification remains in the training pipeline.

The application reads at most 4097 entries to reject overflow. Each entry
is limited to 1 MiB and the serialized journal to 16 MiB. Reads request
16-row fetches and writes use chunks of 64 inside one transaction. This is
bounded replay with linear read cost. Parsed objects require more memory.
Existing caps include 512 predictions, 32 models and 32 events per request.
Use indexed projections before moving beyond the small demonstration.

## Step 66
PostgresDemo rechecks the actual session role, UTC and READ COMMITTED isolation on every journal access in addition to the cluster, owner, database ID and revision. The service reconstructs from a single workspace and validates uniqueness of registry IDs and feedback availability. The state fingerprint captures the ordered journal, prediction identities and scores, model and threshold inventory, selection, feedback revisions, transitions and release state. It is diagnostic evidence. Protect an independent copy if detecting a truncated suffix is required.
