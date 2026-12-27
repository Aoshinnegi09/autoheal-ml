# Implementation status

See [local verification](TEST_RESULTS.md), [engineering decisions](DECISIONS.md) and [remaining limitations](KNOWN_LIMITATIONS.md). The user formally accepted the Phase 2 implementation and verification scope defined in the [roadmap](PROJECT_SPEC.md). Cross-phase requirements and future verification remain open. Phase 3 database-independent ingestion has started. Live database work remains pending.

| Phase | Deliverable | Status |
|---|---|---|
| P1 | Engineering foundation | Implemented and tested |
| P2 | PostgreSQL and synthetic transactions | PHASE 2 — ACCEPTED AND COMPLETED |
| P3 | Ingestion and delayed outcomes | Partially implemented |
| P4 | EDA and historical features | Partially implemented |
| P5 | Baseline ML and evaluation | Partially implemented |
| P6 | Tracking, registry and inference | Not implemented |
| P7 | Drift and performance monitoring | Not implemented |
| P8 | Investigation and initial dashboard | Not implemented |
| P9 | Automated retraining | Not implemented |
| P10 | Controlled release and rollback | Not implemented |
| P11 | Failure simulation and replay | Not implemented |
| P12 | Advanced ML and optimization | Not implemented |
| P13 | Statistical research and explainability | Not implemented |
| P14 | Professional dashboard | Not implemented |
| P15 | Optional infrastructure integrations | Not implemented |
| P16 | CI/CD and final delivery | Not implemented |

## Phase 2 evidence by deliverable

**IMPLEMENTED AND VERIFIED** on the local development machine

- Dedicated [Compose service](compose.yaml) running PostgreSQL 17.12, local DPAPI credential initialization, authenticated SQLAlchemy connections, pooling, release and reconnection.
- [Pydantic contracts](src/autoheal/contracts/__init__.py) and [SQLAlchemy models](src/autoheal/db/models.py) separate transactions from outcome revisions. Amounts use integer minor units and timestamps carry timezone information.
- [Seeded generation](src/autoheal/synthetic/__init__.py) and [publication](src/autoheal/synthetic/cli.py) produced 10,000 unique events. Independent runs matched on separate transaction and outcome files, manifest identity and SHA-256 checksums.
- Live [initial migration](migrations/versions/p2_initial.py) and metadata comparison passed. The [isolated test](tests/integration/test_postgres.py) verified migration reversibility, 34 invalid records, rollback, delayed and corrected outcomes, and protected cleanup using cluster, inventory, ownership and creation checks.
- One controlled restart preserved the volume, schema and migration metadata. Application reconnection succeeded. Final regression passed 52 unit tests at 98.55% statement coverage, plus Ruff, strict mypy and dependency checks.

| Classification | Scope |
|---|---|
| IMPLEMENTED BUT NOT VERIFIED | Hosted execution of the [CI workflow](.github/workflows/ci.yml) |
| DEFERRED TO LATER PHASE | Durable ingestion, persistent feedback processing and historical feature selection |
| KNOWN LIMITATION | Both permanent tables were empty during restart. Verify populated records after authorized ingestion. |
| BLOCKED | No immediate P2 technical blocker identified. Local builds without isolation lack `wheel`. |

## Phase 3 local ingestion (2026-12-24)

- **Implemented and tested** — CSV and Parquet readers, transaction and outcome parsing, Pandera validation, canonical duplicate handling, quarantine references, source verification, replay checks, count reconciliation and per-event cutoff selection.
- **Not implemented** — durable quarantine, database-wide idempotency, atomic persistence of records and checkpoints, local streaming replay service and complete training quality gates.
- **Blocked** — Linux PostgreSQL integration verification awaits the existing Docker Desktop engine and separately authorized database access.

## Day 1 batch 2

- **Implemented and tested** — in-memory replay and sequential features, optional feedback,
  development profiling, chronological dataset assembly and source-backed training admission.
- **Not implemented** — persistent snapshots, live serving, fitted preprocessing, walk-forward
  fitting, promotion retirement and sealed evaluation. Phase 3 durable ingestion remains open.

## Day 1 batch 3 and Day 2 foundation

- **Implemented and tested** — 10,000-event synthetic validation, maturity-purged expanding
  folds, dense train-only transforms, prior, logistic, classification tree, random forest,
  isolation forest, classification and ranking metrics, review policy and JSON evidence.
- **Partially implemented** — calibration diagnostics, interpretability and experiment tracking.
- **Not implemented** — fitted calibration, external boosting, tuning, deployment or promotion.
  Phase 3 storage and Phase 4 persistence remain open.

- **Implemented and tested** — paired account-cluster validation AP intervals and four
  preprocessing family configurations. Full synthetic family comparisons remain pending.

## Day 2 batch 1

- **Implemented and tested** — four pinned ML dependencies, shared predictor interface,
  seven library baselines, independent numerical fixtures, Newton logistic solver,
  four feature-family comparisons, inner trials, training diagnostics, paired uncertainty
  and threshold feasibility. Sigmoid calibration tested only on sufficient fixtures.
- **Partially implemented** — Phase 5. Reliable model evidence across multiple mature
  folds, production persistence and operational evaluation remain outstanding.

## Day 2 batch 2

- **Implemented and tested** in the database-independent harness — bounded SQLAlchemy
  batches, lineage, idempotency, explicit recovery, outcome selection, snapshot replay,
  development lifecycle rejection, CLI validation and offline PostgreSQL migration SQL.
- **Implemented but untested on PostgreSQL** — the two new revisions, real row locking,
  batch recovery and the extended disposable integration test.
- **Partially implemented** — durable Phase 3 ingestion, Phase 4 feature storage and
  lifecycle evidence. The feature-only manifest cannot authorize supervised training.
- **Blocked** — live verification awaits Desktop availability, secure connectivity
  and explicit authentication and disposable test approval.

### 57A — Partially implemented

Supervision and source reconciliation implemented and tested locally. PostgreSQL
migration and two-session locking test implemented but untested on PostgreSQL.
Read-only Docker inspection completed. Application batch scoped in docs/persistence.md.

## Prompt 57 FAST — Local backend

- **Implemented and tested** — FastAPI ASGI routes, scoped access, isolated logistic
  inference, replay and retry behavior, model records, run comparisons, feedback
  corrections, cutoff summaries and offline migration generation.
- **Partially implemented** — Registry and experiment persistence. PostgreSQL adapter
  tested with a simulated session. Live persistence and deployment authority outstanding.
- **Implemented but untested** — Live Uvicorn transport and actual p6_backend migration.
- **Blocked** — Database startup, authentication and mutations require separate approval.
- **Not implemented** — Production activation, MLflow exporter, automatic recovery and UI.

See [backend usage](docs/backend.md) for the local flow. Prompt 58 can consume
versioned predictions and mature feedback offline. Preserve the release restrictions.

## Prompt 58 FAST — Monitoring and recovery

- **Implemented and tested** — Frozen monitoring reference, bounded arrival windows,
  PSI, KS, Holm, Wasserstein, categorical comparison, cutoff performance, investigation,
  incident timeline, guarded retraining, paired evaluation, local selection, later
  verification, rejection, six isolated scenarios and 15 additional API operations.
- **Partially implemented** — Quality and monitoring cover validated journal data
  and simulated quarantine. Existing journal format supports monitoring observations.
- **Implemented but untested** — Scenario mode of the live Uvicorn launcher.
- **Not implemented** — Operational recovery, distributed locks, automated rollback,
  shadow and canary routing, dashboard and production activation.
- **Blocked** — Live PostgreSQL integration remains outside the authorization boundary.

Next work can build Prompt 59 on the recorded candidate, parent, selection and
verification evidence. See docs/monitoring.md.

## Prompt 59 FAST — Isolated releases

- **Implemented and tested** — Staged candidate admission, paired shadow scoring,
  deterministic account routing, observed exposure, release revisions, canary safety,
  automatic demo rollback, verification, unresolved recovery, incident reconstruction,
  scenarios G–M and 15 read operations. A–F regression tests remain passing.
- **Partially implemented** — What-if comparison shares a scheduled and triggered fit
  with identical cutoffs. Full-day training is a separate generalization experiment.
- **Implemented but untested** — Live socket serving of release scenarios.
- **Not implemented** — React UI, operational release, distributed worker fencing
  and production deployment. Live PostgreSQL remains separately authorized work.

The [dashboard contract](docs/dashboard-api.md) is available for Prompt 60.

## Prompt 60 · reliability console

**Partially implemented.** The React console includes all 15 destinations, a
recorded A–M explorer, connected API client, prediction forms and rollback replay.
**Implemented and tested** in jsdom for the selected flows listed in TEST_RESULTS.
Full authenticated browser operation and visual acceptance require separate evidence.
Production release controls remain unavailable.

## Prompt 61A · local authenticated demo

**Implemented and tested** for connection error classification, grant expiry,
failed refresh, workspace selection, live writable HTTP and Windows Chrome
login, model registry, experiment, prediction, sign-out and archive navigation.
**Partially implemented** verification for the startup helper. The copy operation
was mocked. No browser clipboard access was used. See TEST_RESULTS.md.

## Step 61A FAST · dashboard redesign

**Implemented and tested** for 15 recorded destinations, display formatting,
replay boundaries, scenario selection, cost interpretation, responsive tables,
health semantics, charts and authenticated fixtures. See TEST_RESULTS.md for
browser coverage and bundle measurements. **Partially implemented** for full
live acceptance. No new authenticated session was authorized. The existing
frontend and archived evidence remain usable independently.

### Step 61B — authenticated dashboard integration

**Implemented and tested** for writable Chrome acceptance, duplicate ID
protection, timeout queue release, authenticated loopback verification of
ten scenarios and synthetic feedback corrections. **Partially implemented**
for exhaustive browser accessibility and production integration. See
[verification](docs/end-to-end-verification.md) and TEST_RESULTS.md.

### Step 61B FINAL — Implemented and tested

Authenticated Scenario I Chrome verification and the corrected 135-case
recorded layout sweep passed. See the [screenshot gallery](docs/end-to-end-verification.md#screenshot-gallery).
Production deployment and PostgreSQL verification remain outside this batch.

### Step 62 · PostgreSQL integration

**Implemented and tested offline** for the P6 operator-selected demo store,
transactional replay, registry and decision evidence, feedback pagination,
P7–P11 completed simulation checkpoints and P14 storage-aware views.
P2–P4 ledger and feature implementation reused with optional reconciled totals.

**Partially implemented** for PostgreSQL-backed application operation. The
factory requires injected credentials through an approved local operator.
**Blocked** for live target identity, migration, lock contention and restart
evidence. No changes to the long-term specification, production authorization,
research, optional infrastructure or delivery scope.

### Step 63 · research

**Implemented and tested** for synthetic development-only cohorts, sklearn
histogram boosting, time-ordered search, calibration and constrained threshold
diagnostics, explanations, local JSON tracking, paired inference and a lazy
research panel in Simulation lab. **Partially implemented** for P12–P14.
External tooling and external data evaluation remain open. See the
[44-section, 16-phase matrix](docs/project-spec-traceability.md).

### Step 64
**Implemented and tested** — frozen synthetic holdouts, five matched designs, capacity and sigmoid comparisons, domain controls, bounded sensitivity replay, trigger experiment, research cards and dashboard. **Partially implemented** — PaySim streaming CLI verified on fixtures, recovery comparison isolated from deployment. **Blocked** — external data and optional dependency approval. [Protocol](docs/independent-evaluation.md).

### Step 65
**Implemented and tested** — optional XGBoost CPU fit and early stopping, frozen comparison, six booster round trips, margin explanations, boundary-case replay, 21 cards, dashboard contracts and production build. **Partially implemented** — serving lifecycle verification remains separate. **Optional, deferred by user** — external PaySim. No promotion. [Study](docs/xgboost-integration.md).

### Step 66
**Implemented and tested** — native CPU booster, fitted preprocessing and calibration bundle with independent process verification. Offline application state fingerprint and two-process SQLite test. Docker project metadata, health and dual-loopback reachability. **Partially implemented** — private broker dummy transport and offline identity checks. **Blocked** — authenticated inspection due to post-start memory. **Implemented but untested** — extended disposable PostgreSQL concurrency checks. **Not implemented** — verified live nonempty application and database restart evidence. See [verification ledger](docs/database-integration-results.md).

### Step 67 · Security and delivery

- **Implemented and tested** — HTTP bearer parsing, failure budgets, strict request contracts, frontend health credential minimization, artifact path checks and local automated regression.
- **Partially implemented** — supply-chain review, reproducibility and release inventory. See docs/repository-inventory.md.
- **Implemented but untested** — actual hosted workflow execution including PostgreSQL 17. Offline workflow structure checked.
- **Blocked** — live local database acceptance remains deferred to 66B. Production approval absent.

### Final engineering review

**Implemented and tested** — Linux Python clean installation from a reviewed working-tree copy, isolated HTTP timings, writable Chrome session, 204 backend and 34 UI tests. **Partially implemented** — final delivery, native Linux launcher portability and durable integration. The current [acceptance matrix](docs/final-acceptance.md) supersedes older deferred-check lists.

**Implemented and tested** — separate fresh Linux component installations, byte-identical frontend build, isolated Chrome writable and rollback sessions, 135 recorded layout combinations, interactive research checks and screenshot write protection. **Partially implemented** — exact committed-clone reproduction and delivery. See [final engineering report](FINAL_PROJECT_REPORT.md).
