# Transactional integrity

## Scoring and review

1. FastAPI checks the bearer grant, expiry and operation scope. The correlation
   ID identifies a request attempt. The authenticated subject and event ID
   determine the prediction ID within the demonstration namespace.
2. The repository enters a SQLAlchemy transaction, sets local timeouts,
   checks database identity and locks public.backend_journal in SHARE ROW
   EXCLUSIVE mode before a write. Readers do not acquire that writer lock.
3. Verify contiguous sequence and the digest chain. Compare a duplicate event
   to its original typed transaction and prediction ID. Return the original
   score, timestamp, model version, threshold and decision on identical retry.
   Reject a conflicting retry with 409. The stored fingerprint covers the
   normalized transaction. The model ID links immutable artifact and feature
   schema metadata through the version and run entries.
4. New events use prior history and the fitted bundle. Feature processing
   precedes adding the new event to later history. Predictions do not consult
   future outcomes. The server preserves integer minor currency units.
5. Each feedback record references a prediction and event. Identical revision
   and subject retries are idempotent. Changed content requires a new revision.
   Visibility, availability and maturity are separate conditions.
6. Insert appended entries and commit before returning success. A failed
   batch rolls back all chunks. The journal is also the source of audit
   history. GET /api/v1/feedback returns bounded revision pages. Audit IDs use
   ordinal, correlation, time and subject digest. The digest is pseudonymous,
   not proof of a person's identity. HTTP errors use sanitized responses and
   correlation logs. Failed attempts are not separate durable audit rows.

A connection failure during commit can leave an unknown result. Reconnect,
inspect history and reconcile the original ID and payload. Do not retry an
ambiguous write under a new identifier. This prevents duplicate observable
effects without promising exactly-once execution.

## Ingestion

Each accepted input, duplicate or rejection contributes to exactly one
classification. Conflicts are a subset of rejections. Each batch commits
domain rows, lineage, receipt, counters and checkpoint together. Resume
checks the manifest, committed prefix and ownership lease. A later failure
can leave completed batches intact. A completed source replay verifies its
existing report. See [persistence](persistence.md) for delayed revisions,
quality gates, snapshot integrity and training eligibility.

## Concurrency boundary

The demo expects the default PostgreSQL READ COMMITTED isolation. The lock
serializes cooperating writers across sessions. The API also limits requests
inside one process. Neither the offline SQL harness nor a process mutex proves
PostgreSQL lock behavior. No external writer should edit journal rows. The
hash chain detects inconsistent entries, not privileged rewriting or removal
of an entire suffix. Independent retained checkpoints and restricted database
roles remain future requirements.

## Step 66
In READ COMMITTED the writer locks the table before replaying rows. A waiting writer can see the previous commit on its next statement. Earlier transaction snapshots could make that assumption unsafe, so the demo now rejects unexpected isolation. The prepared disposable PostgreSQL test races two payloads for one ID, two competing corrections for one revision and two identical retries. It checks counts and ordered fingerprints after engine disposal. No database-level business-key index was added. Cooperating writers still enforce these logical keys. A conflicting confirmed revision is never silently replaced. Ambiguous commits require lookup before retry.
