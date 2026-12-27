# Local fraud inference and model records

The demo answers a narrow question. Can a fitted model score a transaction, retain its
decision, accept a corrected label and reconstruct metrics at an earlier time?
The service does this in one process with a separate synthetic scenario. No original
benchmark model or protected evaluation label participates.

```mermaid
flowchart LR
  T[Transaction] --> API[FastAPI validation and grants]
  API --> S[Service]
  S --> H[Prior history and current event]
  H --> E[Frozen encoder]
  E --> M[Verified NumPy logistic model]
  M --> P[Score and threshold decision]
  P --> J[(Workspace journal)]
  F[Revisioned feedback] --> S
  S --> J
  J --> R[As-of metrics by model]
  X[Run and model records] --> J
```

## Running the demo

Use the existing Linux checkout and virtual environment after host admission. For an
isolated regression check, run `.venv/bin/python -m pytest tests/unit/test_backend.py -q`.
For the optional loopback server, supply fresh Windows values when prompted. Use one
Bash session, keep tracing off and avoid shared shells. No PostgreSQL service is needed.

```bash
set +x
read -r -p 'Available Windows RAM in MiB and C drive free MiB ' ram disk
py=.venv/bin/python
token=$("$py" -c 'import secrets; print(secrets.token_urlsafe(32))')
digest=$(printf %s "$token" | sha256sum | cut -d ' ' -f 1)
"$py" -m autoheal.backend --demo --windows-ram-mib "$ram" \
  --windows-disk-mib "$disk" --token-sha256 "$digest" &
demo_pid=$!
base=http://127.0.0.1:8000
demo_request() {
  printf 'Authorization: Bearer %s\n' "$token" | curl -fsS -H @- "$@"
}
```

After Uvicorn reports startup, verify readiness and inspect the fitted model. If startup
fails, stop here and check that the port belongs to this demo before sending requests.

```bash
curl -fsS "$base/health/ready"
demo_request "$base/api/v1/models"
tx='{"event_id":"case1","account_id":"a1","merchant_id":"m1","category":"retail","amount_minor":92000,"channel":"web","event_at":"2024-01-01T00:00:00Z","arrival_at":"2024-01-01T00:00:00Z"}'
result=$(demo_request --json "$tx" "$base/api/v1/predictions")
printf '%s\n' "$result"
id=$(printf %s "$result" | "$py" -c 'import sys,json; print(json.load(sys.stdin)["prediction_id"])')
demo_request "$base/api/v1/data-quality"
demo_request --json "{\"prediction_id\":\"$id\",\"outcome\":{\"event_id\":\"case1\",\"fraud\":true,\"revision\":1,\"observed_at\":\"2024-01-02T00:00:00Z\",\"available_at\":\"2024-01-03T00:00:00Z\"}}" "$base/api/v1/feedback"
demo_request "$base/api/v1/metrics/summary"
demo_request "$base/api/v1/audit-events"
```

Repeat the prediction to check that the ID and timestamp do not change. Change the
amount with the same ID to trigger 409. Correct feedback with revision 2 and fraud
false. Review the updated confusion matrix. One outcome cannot support a reliable
performance estimate. Stop this session's job with `fg` then Ctrl+C and
`unset token digest`. In-memory history disappears on exit.

## Contract

OpenAPI is served at `/openapi.json`. Public GET /health/live checks process state.
GET /health/ready checks storage and the selected bundle. The remaining paths use
`/api/v1`. Lists use an append-order cursor and a limit of 1 to 100.

| Method | Paths | Grant |
|---|---|---|
| GET | /system/status, /models, /models/champion, /models/{model_id} | read |
| GET | /experiments, /experiments/{run_id}, /experiments/compare?left=ID&right=ID | read |
| GET | /predictions, /predictions/{prediction_id}, /audit-events | read |
| GET | /metrics/summary?at=UTC, /data-quality | read |
| POST | /predictions, /predictions/batch | predict |
| POST | /feedback | feedback |

Batch JSON wraps up to 32 events in a transactions array. Summary time is optional.
The demo token expires after 30 minutes. The factory takes a mutable map of token
digests to scoped grants. Removing a grant revokes subsequent access. Read scope
covers the single workspace. There are no public administrative operations.
The default application has no grants and no active model. A demo selection is visible
on the model record. The champion route returns 503 without a production champion.

## Prediction and outcome semantics

Service.predict reconstructs History in arrival order, uses the existing 193-field
schema and passes the model's selected feature families through Encoder.transform.
History.push excludes the current event from its own historical counts. Demo training
uses the basic feature subset, 120 synthetic training events and 40 later validation
events. The training-only medians, scaling and category order travel with the fitted
coefficients. The demo checks exact pre/post serialization score parity. Its 0.5
threshold is illustrative. The score is uncalibrated. Latency covers feature generation
and scoring after loading and replay, excluding HTTP and storage.

The actor and event ID identify a retry. Changed payloads or another actor using the
same event ID conflict. Sequential batches commit together. A correction uses the same
prediction and event IDs with a new revision. Both ledger receipt and label availability
must be within the reporting cutoff. Only the highest visible revision contributes.
Maturity defaults to seven days from event arrival, so replayed historical transactions
may be mature immediately. Pending labels remain unknown. Metrics are grouped by model
and undefined values remain null. Data quality reports support and maturity only.

## Registry and durability

Run identity binds the training and validation results, recipe, seed, split, dataset,
code, environment, duration and optional minor-unit cost or failure. Service.compare
requires the same dataset and split and reports right minus left. Missing costs remain
null. Exporter defines an optional MLflow boundary. No external tracking service runs.

Model identity also binds version number, parent, rollback reference, threshold, demo
flag and artifact SHA-256. Bundle JSON lives inside the version journal entry. Clients
cannot supply filesystem paths or executable objects. The loader checks trusted
metadata before parsing, then validates the schema, order and dimensions. Only the
existing NumPy linear and prior formats are supported. Lifecycle changes use
ml.lifecycle.transition. Rejection requires a reason and removes the demo selection.
No HTTP route can approve, deploy, roll back or override a rejection.

Memory is for isolated tests and demos. The Postgres adapter checks the pinned target,
serializes writers with a PostgreSQL lock, checks sequence and digest continuity, and
appends in a transaction. The digest chain alone cannot detect a privileged rewrite or
suffix deletion. Access control and an independent trusted checkpoint remain necessary.
The p6_backend migration is unapplied. Live locks, restart recovery, ingestion linkage
and production routing still need separate validation.

The process allows one request at a time, 60 calls per subject and route per minute,
64 KiB bodies, a five-second request deadline, 512 predictions, 32 models and 4096
journal entries. A timeout cannot guarantee cancellation of an already running worker.
Retry with the same event ID. This bounded replay design trades throughput for simple
reconstruction. It is unsuitable for multiple workers or unbounded streams.

## Interview review

- **Why freeze preprocessing?** Refitting on incoming requests changes feature meaning
  and can leak future observations into a decision.
- **Why keep revisions?** A corrected label changes today's evidence. Keeping receipt
  time lets an investigator reproduce yesterday's evidence.
- **Why separate readiness from liveness?** A process can answer HTTP while its model
  or store is unavailable. Routing decisions need the stronger check.
- **Why keep a rejected model?** Its evidence explains the decision and prevents
  accidental reuse. A high score on the tiny demo cannot justify deployment.

## Step 62 operator integration

The [operator factory](database-architecture.md) explicitly selects the
PostgresDemo adapter. The default command still uses Memory. Authenticated
GET /api/v1/feedback pages through revision history. System status identifies
the storage class. For PostgresDemo it also reports the pinned revision, check
time and optional reconciliation totals for one operator-selected ingestion run.
The frontend refuses missing or incompatible PostgreSQL status evidence.
