# Final acceptance checkpoint

Local pre-edit archive and file digests verified against 238 paths at HEAD 61ba029. These are private working-tree snapshots, separate from Git history. The original backup preceded any Git staging. Follow [traceability](project-spec-traceability.md) for section-level evidence.

| Requirement | Implementation and next check | Evidence | State |
|---|---|---|---|
| Protect source | Compare tar to original paths | 238 files agreed | VERIFIED |
| Release | Source, five migrations, screenshot and link review | release-manifest.txt | VERIFIED |
| Regression | Refresh tests after changes | TEST_RESULTS.md | VERIFIED |
| Learning | Six excluded guides including 180 questions | Local only | IMPLEMENTED |
| Live database | Fresh approvals and guarded identity needed | database-integration-results.md | BLOCKED |
| Hosted runs | Require approved publication | ci-cd.md | BLOCKED |
| PaySim | User deferred external acquisition | external-benchmark.md | OPTIONAL |

## Evidence ledger

| Requirement | Evidence and correction | State | Remaining action |
|---|---|---|---|
| Synthetic events and ingestion | test_synthetic, test_ingestion and test_persistence exercised contract and retry behavior | VERIFIED | PostgreSQL semantics separately gated |
| Feature time and leakage | History.push, test_features and frozen chronological protocols | VERIFIED | Retain protected final labels |
| ML evaluation and explanations | Research manifests, CPU comparison and native contribution tests | VERIFIED | No real-world claim |
| Monitoring, candidate rejection and rollback | A–M retained reports, test_monitoring and test_release | VERIFIED | Simulation only |
| Model restoration | test_restarts checks bundle parity and SQLite reconstruction | VERIFIED | Additional recipes outside tested scope |
| Local regression | 204 backend, 34 UI, 93.71% statement coverage, mypy 101, Ruff, TypeScript, Biome and build | VERIFIED | See TEST_RESULTS.md |
| API security | Strict validation, operator relocation refusal, auth and route tests | VERIFIED | Single local operator |
| HTTP and writable browser | frontend/measure.py and acceptance.py write --browser | VERIFIED | Bounded loopback exercise |
| Private Python reconstruction | New venv, exact wheels and 22 overlapping tests | VERIFIED | Working-tree copy only |
| Advisory review | PyPI and npm metadata checked. Original bootstrap flagged | PARTIAL | P2 owner approval for existing venv maintenance |
| Screenshots | 14 retained synthetic views visually inspected. No visible private material identified | VERIFIED | I-status is a loading state |
| History and secrets | Two reachable commits scanned for selected patterns, logging test matched reviewed fixture | VERIFIED | Heuristics cannot rule out all exposure |
| Local PostgreSQL | Historical TCP only. No authenticated acceptance | BLOCKED | P1 host headroom and staged owner authorization |
| Hosted PostgreSQL and CI | YAML structure and job gating reviewed | BLOCKED | P1 owner-approved remote execution |
| Production authorization | No approved champion or deployment path | NOT APPLICABLE | Requires independent governance and real data |

## Release gates and dependencies

| Open gate | Reason and proof needed | Blocks | Approval | Extra capacity | External access |
|---|---|---|---|---|---|
| Clean committed checkout | Candidate assembled from working tree. Reinstall from a reviewed commit and repeat smoke checks | Clone claim | Commit and clean install | Yes | Registries |
| Database identity | Only historical loopback evidence. Verify exact container, cluster, role and schema | Live persistence claim | Startup then separate read-only broker | Yes | Local Docker |
| Durable transactions | Need disposable migrations, concurrency, recovery, restart and cleanup | Database acceptance | Separate DB writes, restart and cleanup | Yes | Local or hosted PostgreSQL |
| Hosted jobs | No push or run authorized. Inspect all job conclusions at the accepted SHA | Hosted CI claim | Repository, push and run | Hosted | GitHub |
| Publication | No approved staged tree or remote. Check staged contents, legal rights and visibility | Public release | Owner | No | GitHub |
| Bootstrap maintenance | Existing venv contains an older package. Approve isolated update and retest | Existing environment maintenance | Package change | Yes | PyPI |
| Production | Synthetic cohorts, single workspace and unsigned artifacts. Require real validation, security and governance | Production only | Independent approvals | Yes | Separate infrastructure |
| Fresh frontend preview | Isolated npm install and five identical files passed. Host gate stopped preview | Combined clean startup claim | Existing approval | Yes | Registries on rebuild |

## Final reconciliation

| Requirement | Evidence | Status |
|---|---|---|
| Required local source and migrations | Manifest includes all five revisions in order. Original p2_initial compared to HEAD | VERIFIED |
| Relative Markdown targets | Local file existence check, excluding external links and heading fragments | VERIFIED |
| MIT attribution | Owner supplied exact name and 2026 notice in LICENSE | IMPLEMENTED |
| Private learning | 20 chapters, codebase guide, 180 questions, resume versions, study plan and revision sheet excluded by runs/ | IMPLEMENTED |
| UI clean build | Fresh npm cache and separate checkout, five identical assets | VERIFIED |
| Authenticated I | Live preview proxy, Chrome, denied prediction and later restored cohort | VERIFIED |
| Git checkpoint and release | Manifest staging approved, commit and publication require separate decisions | BLOCKED |

[Readiness decisions](../FINAL_PROJECT_REPORT.md) distinguish local demonstrations from clean-clone and production claims.

The recorded UI passed 135 route and viewport combinations and the three-width research sweep in real isolated Chrome. Verified the two temporary ports had no listeners afterward. The approved allowlist contains 257 paths including the license, all five migrations and 14 original screenshots. Staging approval covers this inventory only. Git status and any later commit evidence must be checked separately.

The final approved infrastructure probe verified Desktop and the stopped project's pinned metadata. Windows stayed below 1536 MiB after Desktop startup. Live health and TCP were blocked before PostgreSQL startup. A later identity attempt requires fresh resource admission and scoped broker authorization. No local SQL was executed.
