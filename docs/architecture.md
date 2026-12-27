# System architecture

Read the solid paths as local execution. Dashed edges show separately gated integrations. All release transitions below are simulations. See [source and checks](project-spec-traceability.md).

## 1. Local boundaries

```mermaid
flowchart LR
  Browser --> Vite --> Archive[Recorded JSON]
  Vite --> API[FastAPI] --> S[Service] --> Memory
  S -. separate adapter .-> PG[(PostgreSQL)]
  Worker[Simulation worker] --> S
```

## 2. Research pipeline

```mermaid
flowchart LR
  Stream --> Replay --> Split[Chronological split]
  Split --> Fit[Fit transforms and model]
  Fit --> Calibration --> Threshold --> Holdout --> Cards
  Holdout -->|Budget failed| Withhold
```

## 3. Intervention

```mermaid
flowchart TD
  Window --> Quality{Healthy input?}
  Quality -->|No| Block
  Quality -->|Yes| Labels{Mature support?}
  Labels -->|No| Wait
  Labels -->|Yes| Breach{Repeated performance loss?}
  Breach -->|No| Observe[Observe or investigate drift]
  Breach -->|Yes| Claim[Claim one bounded attempt]
```

## 4. Ingestion

```mermaid
flowchart LR
  File --> Manifest --> Batch --> Validation
  Validation -->|Invalid| Quarantine
  Validation -->|Known identical| Duplicate
  Validation -->|New| Accepted
  Accepted --> Ledger
  Duplicate --> Ledger
  Quarantine --> Ledger
  Ledger --> Checkpoint
```

## 5. History

```mermaid
flowchart LR
  Arrival --> Order{New ID and ordered delivery?}
  Order -->|No| Reject
  Order -->|Yes| Filter[Eligible prior events]
  Filter --> Vector --> Append[Update bounded indices]
```

## 6. Outcomes

```mermaid
flowchart LR
  Decision --> Link[Link event and prediction]
  Link --> Version[Choose latest visible revision]
  Version --> Time{Available and mature?}
  Time -->|Yes| Metrics
  Time -->|No| Pending[Pending or immature]
```

## 7. Challenger gates

```mermaid
flowchart LR
  Training --> Validation --> Independent[Independent paired cohort]
  Parent --> Independent
  Independent --> Gates{All checks pass?}
  Gates -->|No| Reject
  Gates -->|Yes| Eligible
```

## 8. Simulated exposure

```mermaid
flowchart TD
  Shadow --> C25[25 percent] --> C50[50 percent] --> Active
  Shadow -->|Bad artifact| Reject
  C25 -->|Insufficient| Hold
  C50 -->|Unhealthy| Halt
  Active --> Later[Later cohort verification]
```

## 9. Rollback

```mermaid
flowchart LR
  Breach --> Freeze --> Verify{Safe parent?}
  Verify -->|No| Manual
  Verify -->|Yes| Restore[Commit fenced restoration]
  Restore --> Fresh{New cohort healthy?}
  Fresh -->|Yes| Verified
  Fresh -->|No| Unresolved
```

## 10. Database relationships

Logical view. The event foreign key links outcomes. The other associations describe lineage by identifier. The backend journal stores typed payloads rather than one table per model.

```mermaid
erDiagram
  transactions ||--o{ outcomes : revisions
  ingestion_runs ||..o{ ingestion_batches : checkpoints
  ingestion_batches ||..o{ ingestion_records : dispositions
  ingestion_runs ||..o{ ingestion_quality_reports : quality
  feature_definitions ||..o{ feature_snapshots : schema
  dataset_manifests ||..o{ feature_snapshots : dataset
  backend_journal {
    int sequence
    text entry
    string digest
  }
```

## 11. Prediction

```mermaid
sequenceDiagram
  participant UI
  participant API
  participant Service
  participant Journal
  UI->>API: POST prediction
  API->>Service: Validated event and actor
  Service->>Journal: Read prior decisions
  alt Identical retry
    Service-->>API: Existing decision
  else New event
    Service->>Service: Reconstruct features and score
    Service->>Journal: Append decision
    Service-->>API: Result
  end
  API-->>UI: JSON and correlation ID
```

## 12. Access

```mermaid
flowchart LR
  Header --> Digest{Valid and current?}
  Digest -->|No| Challenge[401 or throttled 429]
  Digest -->|Yes| Limit{Within quota?}
  Limit -->|No| Busy[429]
  Limit -->|Yes| Scope{Permitted?}
  Scope -->|No| Denial[403]
  Scope -->|Yes| Route
```

## 13. Artifacts

```mermaid
flowchart LR
  Run --> Version --> Digest --> Schema
  Schema -->|Compatible| Selection[Demo selection]
  Schema -->|Mismatch| Refuse
  CPU[Research booster] --> Bundle --> Parity[Research parity only]
```

## 14. Proposed hosted CI

```mermaid
flowchart TD
  Change --> Backend[Linux and Windows quality]
  Change --> Frontend[Node build and tests]
  Change --> Disposable[Hosted PostgreSQL service]
  Disposable --> Contract[Migration and restart contract]
  Backend --> Review
  Frontend --> Review
  Contract --> Review
```

## 15. Research evidence

```mermaid
flowchart LR
  Protocol --> Seeds --> Cohorts --> Reports
  Protocol --> Pin[Protocol digest]
  Reports --> Checksums --> Verify
  Pin --> Verify
  Verify -->|Match| Review
  Verify -->|Mismatch| Stop
```
