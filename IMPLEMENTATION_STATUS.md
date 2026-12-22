# Implementation status

See [local verification](TEST_RESULTS.md), [engineering decisions](DECISIONS.md) and [remaining limitations](KNOWN_LIMITATIONS.md). The user formally accepted the Phase 2 implementation and verification scope defined in the [roadmap](PROJECT_SPEC.md). Cross-phase requirements and future verification remain open. Phase 3 requires separate authorization.

| Phase | Deliverable | Status |
|---|---|---|
| P1 | Engineering foundation | Implemented and tested |
| P2 | PostgreSQL and synthetic transactions | PHASE 2 — ACCEPTED AND COMPLETED |
| P3 | Ingestion and delayed outcomes | NOT STARTED |
| P4 | EDA and historical features | Not implemented |
| P5 | Baseline ML and evaluation | Not implemented |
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
| DEFERRED TO LATER PHASE | Ingestion, durable feedback processing and point-in-time selection |
| KNOWN LIMITATION | Both permanent tables were empty during restart. Verify populated records after authorized ingestion. |
| BLOCKED | No immediate P2 technical blocker identified. Local builds without isolation lack `wheel`. |
