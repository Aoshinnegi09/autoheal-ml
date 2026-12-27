# Schema and migration review

The repository has one Alembic head. Offline SQL generated for the full
PostgreSQL chain contains 12 application tables plus alembic_version.
The database's current revision has not been queried in Step 62.

```text
p2_initial → p3_ingestion → p4_lineage → p4_supervision → p6_backend
```

```mermaid
erDiagram
  transactions ||--o{ outcomes : event
  ingestion_runs ||--o{ ingestion_batches : run
  ingestion_batches ||--o{ ingestion_records : batch
  ingestion_runs ||--o| ingestion_quality_reports : run
  ingestion_runs ||--o{ dataset_manifests : source
  feature_definitions ||--o{ dataset_manifests : version
  dataset_manifests ||--o{ feature_snapshots : dataset
  transactions ||--o{ feature_snapshots : event
  dataset_manifests ||--o{ model_transitions : dataset
  dataset_manifests ||--o{ training_evidence : dataset
  ingestion_runs ||--o{ training_evidence : outcomes
  backend_journal {
    integer sequence PK
    text entry
    varchar digest
  }
```

| Tables | Primary keys and relevant controls |
|---|---|
| transactions, outcomes | event_id and (event_id, revision). Event FK, positive integer paise, INR and UTC time ordering. Account/time, merchant/time, arrival and availability indexes |
| ingestion_runs, ingestion_batches | id and (run_id, sequence). Counts, ownership, status and checkpoint checks. Dataset/source index |
| ingestion_records, ingestion_quality_reports | (run_id, ordinal) and run_id. Batch FK, classification checks, quarantine and event/revision lookup indexes |
| feature_definitions, dataset_manifests | version and id. Manifest references source run and definition |
| feature_snapshots | (dataset_id, event_id). Both FKs and ordered cutoff index |
| model_transitions, training_evidence | (model_id, sequence) and id. Dataset FKs and outcome-run binding. Training dataset/time index |
| backend_journal | Non-generated integer sequence, required JSON text and required 64-character digest column. Typed payload relationships validated by the service |

No historical migration was changed. The demo header is a new typed payload,
so no DDL was needed. A sequence PK prevents duplicate positions. PostgreSQL
does not enforce semantic uniqueness of event IDs embedded in JSON. All writers
must use the locked repository. No redundant indexes were added for the
ordered bounded scan. Timezone-aware SQL columns and UTC JSON timestamps
remain distinct from integer paise.

Generate SQL with the offline commands in [setup](postgresql-setup.md).
Review the actual applied revision and inventory before authorizing an
upgrade. Downgrades drop tables and evidence. Exercise them only in a
separately approved disposable database. Never downgrade development data.
