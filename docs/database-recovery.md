# Recovery and verification runbook

## What can be checked offline

Run the focused suite in [setup](postgresql-setup.md). The SQLite harness
replaces PostgreSQL-specific identity, timeout and lock statements with
test fixtures. Real SQL inserts and rollbacks run on an in-memory connection.
A fresh adapter replays the same store. A second-chunk failure exercises
rollback of previously executed inserts. This does not test process death,
PostgreSQL WAL, power loss, container restart or backup restoration.

## Operator procedure after separate authorization

1. Verify the selected cluster, owner, database name, OID, PostgreSQL build,
   migration head, storage volume and available resources. Use the isolated
   database first. Never initialize an unknown or partially populated journal.
2. Record the pre-stop model ID and artifact digest, last audit ID, decision
   ID, threshold, feedback revisions, mature counts and release revision.
   Keep these synthetic and exclude credentials.
3. Shut down only the authorized application gracefully. Dispose its engine.
   Open a fresh application using the same verified target and fresh grants,
   omitting initialize. Check readiness, registry, decisions, feedback, audit,
   monitoring and routing against the recorded identifiers.
4. Retry one identical prediction and feedback. Confirm counts are unchanged.
   Send a conflicting payload in the disposable test only. Confirm 409 and no
   extra rows. The disposable harness also stages a two-writer race with a
   two-connection pool. Confirm a single winner.
5. Only with explicit container restart approval, repeat the identity checks
   after a graceful restart and verify the same named volume and evidence.
   Never crash the development server. Preserve mismatches for investigation.

## Release safety

The checkpoint imports completed demonstration observations, including
references, evaluations, incident and candidate evidence, stage allocations,
exposures and release revisions. Reopen verifies bundle and route identities,
revision order, legal transitions, selected target and rollback evidence.
An unavailable fallback must not be presented as ready. A verified rollback
requires the previous target and a passing final evaluation. Jumping to an
earlier replay cutoff must still hide later evidence.

Imported scenarios are read-only. The checkpoint does not continuously
persist a running training worker, resume a partially executed simulation,
restore job queues or authorize production routing. Existing interruption
simulations and duplicate rollback checks exercise the controller independently.
If initialization is interrupted, reopen first. A missing workspace requires
operator investigation and separate write authorization before initialization.

## Step 66 offline process check
Run the test_fresh_process_sqlite test in tests/unit/test_restarts.py after admission. One Python process creates a private temporary SQL file, opens the application, records a prediction and two label revisions, retries the prediction, then exits. A second Python process reconnects without initialization, revalidates the registry, checks FastAPI readiness and retries again. It compares the state fingerprint. The test substitutes PostgreSQL-specific statements and cannot establish PostgreSQL locks, context identity or WAL durability. Scenario I uses a separate offline SQL test in a single process. No crash was injected.
