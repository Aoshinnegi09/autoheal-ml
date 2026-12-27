# AutoHeal ML · Engineering report

AutoHeal ML investigates degradation in a synthetic transaction stream and demonstrates bounded retraining, staged exposure, rejection and rollback. It targets a reproducible local engineering demonstration. The code does not authorize real financial decisions.

## Requirements and evidence

[Section-by-section reconciliation](docs/project-spec-traceability.md) · [Open checks](docs/final-acceptance.md) · [Architecture](docs/architecture.md) · [Documentation index](docs/README.md)

The system preserves integer money and separates event, arrival and label availability times. Batch validation handles duplicate identities and quarantine. A 193-feature history contract excludes the current transaction and unavailable events. Training data owns the transforms. Earlier calibration and threshold selection precede chronological evaluation. The protected original final evaluation remains sealed.

The comparison includes priors, logistic regression, class weighting, decision trees, random forests, isolation forests, histogram boosting and CPU XGBoost across distinct studies. See [measured AP, Brier and workload](docs/research-summary.md). A stronger ranking need not meet review capacity. Native booster terms reconstruct an uncalibrated margin. The bounded what-if tool explores sensitivity without causal claims.

PSI, KS, categorical comparisons and mature-label performance drive investigation. The [A–M matrix](docs/failure-scenarios.md) and [measured outcomes](docs/self-healing-results.md) retain blocked, rejected and manual paths alongside successful recovery. Active and restored cohorts differ. Simulated elapsed time and execution time are separately labeled.

## Delivery boundary

The API authenticates short-lived grants and enforces server scopes. The console separates static evidence and live memory state. SQLAlchemy repositories and five Alembic revisions support a separately gated PostgreSQL path. SQLite process reconstruction is local evidence only. No development migration, production model, hosted CI result or public GitHub repository is implied. The owner approved the [MIT license](LICENSE).

[Demo steps](docs/quick-start.md) · [Dashboard inventory](docs/dashboard-gallery.md) · [Security and risks](docs/security-review.md) · [Performance](docs/performance-results.md) · [Reviewed paths](docs/release-manifest.txt) · [Tests](TEST_RESULTS.md)

## Study route

Read the data and ML sections of the documentation index, trace a prediction in the API, then explain why scenarios B, F and L require different decisions. Review the [ML](docs/ml-interview-guide.md) and [database](docs/postgresql-interview-guide.md) questions. Personal learning notes and career drafts stay outside the public release.

## Engineering results

| Check | Starting record | Final local result |
|---|---|---|
| Backend unit regression | 203 passed | 204 passed in 212.46 s |
| Frontend Vitest | 34 passed | 34 passed in 8.77 s |
| Statement coverage | 93.71% | 93.71% across 6138 statements with 386 missed |
| Strict mypy | 101 files | 101 files passed |
| Installed environment | 53 distributions | 53 reconciled and 10231 RECORD hashes matched |
| Evidence | Three research manifests | Three manifests and two protocol pins matched |

The 238 executed unit cases had zero failures, skips or deselections. Two separate live PostgreSQL cases were outside that suite. Ruff checks and formatting, TypeScript, Biome, npm dependency checks and pip check passed. Biome reported 40 informational findings. The research chunk exceeds the default size warning. The installed environment remains separate from the isolated test copies.

## Corrections and release notes

- The original handoff relied on untracked source and later migrations. A file-level manifest and content-verified private backup protect the local state. Only an authorized Git checkpoint can make the candidate cloneable.
- Personal checkout references were removed from four public guides. The operator still requires the same checkout and interpreter. An additional regression checks rejection after relocation.
- The launcher detects missing prerequisites and supports a compatible Node executable and hidden native Linux credential input. Standard Linux without WSL has not been independently exercised.
- Linux dependencies and bootstrap packages now have exact wheel hashes. Public registry checks reported three advisory records for the older local setuptools 79.0.1. The clean checkout uses 84.2.1. npm reported no matches for the submitted package versions. See [limits and advisory references](docs/ci-cd.md).
- The original detailed development instructions remain available in the [engineering handbook](docs/engineering-handbook.md). The new overview, 15 diagrams, 14 historical gallery views and route reference distinguish synthetic evidence, live services and unverified integrations.

## Clean installation and local acceptance

A private manifest copy used a fresh Python environment and downloaded binary wheels. Editable project installation, native imports, dependency checks and 22 focused tests passed. These tests overlap the regression total. A separate private copy completed npm ci, type checking and build with five byte-identical assets. Both runs reused the installed language runtimes. Neither depended on the active application packages. Clean preview startup was blocked by memory. A committed clean clone remains unverified.

The provisioned environment completed direct Uvicorn HTTP, proxy and authenticated Chrome write tests. The workflow exercised prediction, batch, idempotency, feedback corrections, model and experiment views, archive isolation, audit and sign-out. Serial localhost median and 95th percentile timings were 11.095 and 17.178 ms per single prediction and 25.626 and 38.489 ms per two-event batch. Twenty timed requests per route followed two warmups. These are local end-to-end latencies, not throughput estimates.

## Research and recovery evidence

CPU cohorts 811–813 produced mean AP 0.3737 for weighted histogram boosting, 0.3517 for XGBoost and 0.3192 for weighted XGBoost. A separate independent comparison on 707–709 had only one of three paired intervals excluding zero. No candidate met the complete standard for production. Scenario C improved AP from 0.1834 to 1.0 under a deliberately reversed synthetic rule. The retained replay spans 28 simulated days and 2.53 seconds of execution. Scenario F rejects the replacement. I and M each commit one rollback. L requests human intervention. These results support a demonstration of the control logic. They cannot establish commercial impact.

## Remaining engineering risks

The single-process quota, shared demonstration history, local unsigned evidence and synthetic data constrain transfer to production. Optional infrastructure and PaySim remain deferred. A database reviewer must verify the isolated service and development identity separately, then migration behavior, concurrency and real restart durability. Hosted runner results must be attached to a reviewed commit. The workflow includes Linux and Windows backend checks, frontend checks and a hosted PostgreSQL 17 contract. No deployment job exists.

The release excludes local secrets, personal study files, backups, environment directories, data stores, model binaries, logs and temporary builds. The review found a known synthetic redaction fixture in the two reachable historical commits. No additional selected secret pattern was flagged. This is a bounded heuristic check. See the [inventory](docs/repository-inventory.md) for release categories, rights and limitations.

## Acceptance decision by area

| Area | Verdict | Evidence or condition |
|---|---|---|
| Engineering | READY WITH EXPLICIT LIMITATIONS | Local regression and scoped release simulation passed. Durable PostgreSQL acceptance remains open. |
| Local demonstration | READY WITH EXPLICIT LIMITATIONS | Authenticated write and I passed in isolated Chrome. Use recorded evidence on low-memory days. |
| Recruiter reproduction | NOT VERIFIED | Component installations passed separately. Joint startup from a clean commit remains untested. |
| Publication | BLOCKED | Explicit Git checkpoint, review of actual committed content and publication authorization required. |
| Resume | READY WITH EXPLICIT LIMITATIONS | 193 features, 13 simulated scenarios, 238 tests and measured synthetic results are defensible. |
| Interview preparation | READY WITH EXPLICIT LIMITATIONS | Study materials exist. The owner still needs to practice the walkthrough and explain contributions. |
| Hosted verification | NOT VERIFIED | No remote workflow dispatch or hosted result. |
| Production | NOT READY | Real validation, resilient infrastructure, signed artifacts, tenant boundaries and authorization are absent. |

No confirmed P0 issue emerged from the scoped checks. P1 gaps include reproducibility from a real Git checkout, hosted execution and the unverified PostgreSQL durability path. The latter blocks persistence claims without preventing a synthetic in-memory demonstration. The [acceptance ledger](docs/final-acceptance.md) records owners, external dependencies and approval boundaries. Future priorities are to verify an exact committed tree, reproduce the browser checks from a clean clone, exercise disposable PostgreSQL migrations and restart and review the original environment's bootstrap. Publication requires a separate decision.

## Browser evidence and correction

An authenticated Scenario I run verified read-only access, an unhealthy active cohort, one rollback and a subsequent 120-event assessment. The restored cohort had 32 true positives, four false negatives, zero false positives and 84 true negatives. This replay showed 88.89% recall. The comparison uses distinct synthetic windows.

A WSL environment opt-out failed to suppress Windows screenshot writes. Twelve captures were saved separately and all original gallery checksums were restored from the protected backup. The corrected test harness requires explicit capture, uses unique filenames outside the gallery and passed a separate Node assertion script. This script is excluded from the 238 unit-test count. See the [security review](docs/security-review.md).

## Local release inventory and demonstration

The original branch was master at 61ba029. Before local staging, 35 tracked paths including 13 modifications plus 222 untracked candidates formed the 257-file review set. All five migrations are included, with p2_initial unchanged. Git staging was separately authorized for this exact list. No remote was configured at review. Use the actual Git tree to verify any subsequent checkpoint. The original source backup and personal study materials stay private.

Real Chrome verified the recorded preview across 15 routes and nine viewports with zero harness findings. A second sweep covered research seeds, native contributions and what-if inputs at three widths. The private browser grant stayed in the loopback test. The gallery was checked again against all original hashes. These checks establish local behavior within the exercised paths. Independent installation on another machine, a long-duration memory test and hosted deployment remain open.

For a presentation, start with the [recorded gallery](docs/dashboard-gallery.md), use [the live guide](docs/live-demo-guide.md) for predictions and reviewed outcomes, then replay I. Explain F and L before claiming recovery. The [technical walkthrough](docs/demo-walkthrough.md) has four timed versions.

The latest Docker assessment verified the stopped container's expected metadata. Host memory was insufficient for PostgreSQL startup. The historical TCP result is separate. No new PostgreSQL authentication, migrations, writes or restart verification took place.
