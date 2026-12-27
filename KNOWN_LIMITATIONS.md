# Current limitations

## Resolved historical blockers

Low RAM delayed earlier runs. Later eligible runs verified live PostgreSQL health, memory readings, constraints, migration reversibility, isolated cleanup and controlled restart with schema and revision persistence. Two independent 10,000-event runs agreed. See [test evidence](TEST_RESULTS.md).

## Development environment

- Windows 11, Docker Desktop with WSL2 and the existing Python 3.11.9 environment were exercised. Linux and hosted GitHub Actions remain unverified. The final checks did not repeat a clean isolated installation. Constraints pin application and development versions without locking every build tool or distribution hash.
- The active environment lacks `wheel` for local non-isolated builds. Normal application and test execution works. The earlier isolated editable installation succeeded.
- Windows current-user DPAPI binds local decryption to the user context. Plan separate credential provisioning on other hosts. The local bootstrap role is unsuitable for production.
- On the 8 GB host, keep workloads sequential. Resource checks are point-in-time observations. End-of-run RSS does not measure peak memory. Native thread enforcement and job admission locking belong to future workers.
- Settings assume an editable checkout. Validate paths again when writing to guard against later filesystem changes. Public path names, identifiers and message text must contain no secrets. Redaction cannot detect arbitrary sensitive prose. Generic metadata serialization is for public JSON only.

## Database work across phases

- Verify non-empty transaction and outcome persistence after authorized ingestion. Controlled restart with empty tables leaves unexpected crash recovery, backup restoration, migration failure recovery and concurrent writers untested.
- Revision keys support history. Strict database-enforced append-only behavior remains unverified. Measure index query plans and latency on populated tables.
- Catalog checks and disposable database deletion are separate operations. A privileged administrator could change identity between them. Avoid concurrent administration during the isolated test.

## Data and future implementation

- The monetary contract currently accepts INR only. Verify currency exponent handling at ingestion. Production ingestion, validation gates, APIs and models are future work.
- Synthetic results cannot establish real fraud detection performance. Full statistical leakage and target-proxy analysis and point-in-time feature and label selection remain pending. Larger demonstration and research datasets depend on measured resource headroom.
- Synthetic alternative merchants approximate novelty without full historical features. Target prevalence is a hypothesis. Exact summaries retain bounded arrays. Reproduction assumes matching dependencies.
- Seed control covers Python random and synthetic NumPy draws. Different library versions, floating point behavior or line endings can change results.

## Optional test improvements

- Seven CLI statements remain uncovered. Exercise unexpected event sequence rejection, incomplete generation rejection, successful CLI reporting and the module entry point.
- Statement coverage measures executed lines. It does not establish branch completeness, security or production readiness.

## Phase 3 local ingestion — 2026-12-24

Use immutable local sources. The checksum provides integrity against a trusted manifest, not authentication. Callback side effects cannot be rolled back by this library. The final count or checksum can still fail after callbacks. Resume assumes the same event lookup and an acknowledged prefix. Cross-run deduplication, durable checkpoints and quarantine retention require the database batch. The clean flag is a local summary only. Training authorization still requires separate quality evidence.

One worker, at most 10,000 rows and 1,000 rows per batch subject to settings. Identity tracking grows with distinct keys. File cap 32 MiB, logical CSV record cap 16,384 characters, synthetic manifest cap 64 KiB, Parquet cap 1,024 row groups and 32 MiB declared and observed decoded data. Arrow can allocate before the decoded-byte check. These checks do not make arbitrary hostile compressed inputs safe. The local guard measures Linux resources only.

## Local feature replay

Input must be complete for the claimed history. Novelty means first seen in that input.
Batch ordering costs O(n log n). Each lookup costs O(log h) for h indexed entity records,
plus scans of matching windows and eligible revision lists. Late ordered-list insertion
can cost O(h). One concentrated entity can cause quadratic replay with fixed windows.
Expiry is logical. Retain O(n) indexed references and O(n × feature count) materialized
output. Fail explicitly above 10,000 events or the configured outcome budget (20,000
by default in assembly). Sequential callers own the external outcome index and supply
a stable view for each decision. No disk spill, stream recovery or live parity guarantee.

Training evidence assumes trusted ingestion reports and complete cutoff-specific extracts.
Hashes detect changes but cannot prove upstream completeness or authenticity. The local
manifest is in memory. Persistent registry history, labeled plots, fold-specific purging,
independent promotion controls and operational sealed storage remain future work.
Small-sample associations and floating correlations can be unstable, especially for
nearly equal large amounts. No model performance or production capacity is inferred.

## Baseline ML

The NumPy baselines have fixture and synthetic evidence only. Independent library parity,
formal uncertainty with account clustering, complexity sweeps, family ablations, learning
curves and importance stability remain open. Gini importance can favor high-cardinality
features and split credit between correlated columns. Isolation importance is unavailable.
Weighted scores are uncalibrated. Calibration diagnostics require 100 observations and
20 per class for supported descriptive use. Six positive calibration examples are insufficient.
Delayed outcomes leave few mature evaluation positives. Conditional performance can differ
from performance on all arrivals. The threshold policy covers only mature labeled rows.
No inference or release decision should rely on the current selection-slice costs.

The pilot assumes trusted in-process fold construction, source reports and a host-admitted
single-job launcher. The JSON verifier is a compatibility check, with no registry, signed
provenance or deployment loader. The current experiment identity includes fold and policy
details added after the measured runs. Earlier records preserve the original identity format.
Measured timings include preprocessing, exclude interpreter startup and do not establish
production throughput. Windows readings are user-supplied snapshots, not live monitoring.

The validation AP intervals condition on fixed fitted models and observed mature outcomes.
They omit training variability, shared merchant and time shocks, delayed-label selection
and multiple comparison correction. Only 22 validation positives were available. Broader
uncertainty analysis and independent evaluation remain open.

## Day 2 batch 1

These comparisons supersede earlier pending library and feature-family checks.
One inner fold qualified and the outer validation period was previously examined.
All comparisons are exploratory without multiplicity correction. Neither model selection
nor deployment is justified by these intervals. Only six calibration positives and eight
threshold positives were available. Default alert costs can be lower than constrained
costs when default predictions violate the budget. JSON reports contain metrics and
configuration, without executable library estimators. No untrusted model loading.
The benchmark expects the original private local pilot and externally admitted Linux
launcher. CI definitions were updated, but hosted CI and Windows runtime were not run.

## Day 2 batch 2

Local SQLite contract tests use temporary in-memory tables with PostgreSQL regex checks
adapted to SQLite REGEXP. They cannot prove PostgreSQL row locking, isolation, server
clock behavior, durability across restart or real ambiguous commits. SQL was generated
offline only. No live cluster identity was established. WSL NAT loopback was refused
and Docker Desktop's Linux engine pipe was unavailable. The private input interface
has only dummy evidence. Existing historical Windows connection checks do not transfer.

Rechecking the source checksum per batch and replaying the prefix adds I/O. Domain
writes currently use bounded transactions with per-row statements. Throughput, index
plans, backup recovery and storage remain unmeasured. Quarantine visibility expires in
the CLI while minimal ledger metadata persists. Database roles and physical retention
governance require a separate review. Snapshot paging uses offsets over immutable runs.
No live online parity, supervised persistence, release service or deployment is claimed.

### 57A

Windows RAM 1021 MiB blocks startup. Exit 255 remains unexplained. Retained health
samples predate the last start and logs stop hours before exit. Volume identity does
not prove data integrity. No live cluster, migration or ingestion verification.
Training evidence uses the replay clock and does not establish deployment readiness.

## Prompt 57 FAST — Local backend

Only the synthetic demo can serve predictions. Production fails closed. No approved
champion, live PostgreSQL verification, migration execution, operational training
attestation integration, external tracking, multi-user administration or production
artifact trust service exists. The small generated scenario is deliberately simple.
It does not supersede rejected baselines. The in-memory store resets on exit.
Data-quality reporting covers label support and maturity. Drift and validated recovery
are future work. The local token grant model assumes one trusted workspace.

The sandbox timed out on two synchronous FastAPI route tests. The same in-process
tests passed outside it. Network transport, Windows CI and load behavior are unverified.

## Prompt 58 FAST

Synthetic thresholds are illustrative. The six cases use small, deliberately simple
cohorts and only one seed for reported results. The aligned clock matters. The first
noon control failed to flag any positives. This signals poor extrapolation outside
the demo training hours. No production readiness follows from the midnight replay.
Account resampling has only 20 clusters. Holm does not control repeated looks over
time. No long-run alert-budget calibration, multivariate detector, Page-Hinkley,
SHAP or bias correction is claimed. No direct confirmation of concept drift.

Monitoring is scoped to one bounded journal, model and threshold per comparison.
The isolated workflow supports one attempt and 32 evaluations. The quality layer
uses contract validation, source rejection codes and journal evidence. It lacks
full production quarantine reconciliation and infrastructure incident automation.
Selection is process-local. Requests for rollback do not execute rollback.
Worker leases, durable restart, production release, automated HTTP job submission
and live database or socket verification remain outstanding.

## Prompt 59 FAST

The lab runs one bounded release per isolated workspace. In-memory compare-and-set,
failure injection and acknowledgement replay do not establish database transaction
isolation, persistent process restart, distributed fencing or operational latency.
The release launcher was tested through ASGI and CLI components, without a real
HTTP listener. Synthetic cohorts assume a 35-day history gap and one channel.
Holds stop expansion and require a new controlled run. There is no automatic
production route or public administration API.

The G release passed for two of four recorded traffic seeds. Seed 60 was chosen
for downstream failure injection after 59 failed. Results are conditional on that
choice. The scheduled and evidence-driven strategies share a single admitted fit
at the same cutoff. There is no evidence here that one trigger outperforms the
other. The original early-hour model again produced zero recall outside midnight.
A separate full-day probe improved recall with some additional false positives.
Generalization of the complete recovery workflow across hours remains unverified.

## Prompt 60

Archive files contain aggregate evidence. Detailed monitoring, registry, history
and writes require appropriate backend sessions. Displayed history filters and
ranking operate on the current page. Recovery and incident views share a component.
The console does not reconstruct raw per-transaction explanations, threshold
curves or missing telemetry. Prediction amounts are limited to safe integer paise.
The client checks outer response shapes and relies on the API for nested contracts.
The build bundles the recorded data and charts together. Deployment needs a
separate bundle-size review, access controls and same-origin hosting.

## Prompt 61A

The Windows copy helper is opt-in and intended only for a private local desktop
with clipboard history and sync off. The clipboard transfer itself is excluded
from automated tests. Each demo process owns its own expiring authorization map.
Stopping it makes Vite return 502. The original reason for the earlier server
exit and the exact reason for the first 401 cannot be recovered from the later
HTTP checks.

## Step 61A FAST · dashboard

No new authenticated server or database session was authorized for this batch.
The connected presentation is covered by fixtures and existing contract tests.
The API does not provide actor identity, infrastructure utilization, a registry
integrity probe or full input reconciliation for these dashboard responses.
A digest alone cannot establish activation eligibility. Recorded release cases
have no full feature-level validation history. Audit search and ranking are
page-local. Browser width assertions do not certify screen-reader compatibility,
all zoom levels or every possible backend response. Chart routes load a second
chunk and still download the full plotting library.

### Step 61B — scope of verification

See [dashboard limitations](docs/dashboard-known-limitations.md). The acceptance
runner uses Windows Chrome, node.exe and WSL forwarding. Measurements of Linux
process RSS exclude Windows Chrome. Scenario and writable sessions are separate.
Browser captures contain synthetic data. No PostgreSQL, durable restart, live
production traffic or real monetary benefit is implied by these checks.

The Step 61B browser admission block was resolved. The 135-case sweep used
recorded mode. Authenticated acceptance used desktop Chrome at 1440 × 950.
Browser zoom, comprehensive screen-reader testing and other browser engines
remain unverified.

### Step 62 · live verification pending

The engine metadata was reviewed, but the PostgreSQL container stayed stopped.
WSL reports NAT. No new connection, DPAPI transfer, SQL, schema inspection or
restart occurred on the development database. The last known p2_initial
revision and OID are historical. Live checks require separate authorization.
The PostgreSQL adapter is an operator API. There is no automatic credential
bridge or PostgreSQL CLI startup. Existing unmarked journals require review.
Checkpointed simulations are read-only. The adapter cannot resume a training
worker or an interrupted live rollout. The database does not enforce JSON
business keys for direct SQL writers. See docs/transactional-integrity.md.

### Step 63 · generalization and research tooling

Three synthetic streams cannot establish real-world effectiveness. Costs are
illustrative. Threshold results reuse the selection slice. No external
evaluation, protected evaluation, live research serving or model promotion
was performed. XGBoost, LightGBM, Optuna, SHAP and MLflow remain absent.
Page-Hinkley is an advisory offline replay. No domain classifier, controlled
safeguard removal or independently timed scheduled-policy comparison was run.
The PaySim sample reader lacks real arrival and outcome-availability semantics.

### Step 64
Three synthetic seeds cannot demonstrate external validity. No family passed every operating check. No simulated transaction crossed 0.5. The policy study uses simplified labels and does not verify a release. No real PaySim run, external libraries, live PostgreSQL or production promotion. [Details](docs/research-limitations.md).

### Step 65
The CPU wheel has PyPI checksum and maintainer provenance without a signed Trusted Publishing attestation. Only the native booster is persisted. No standalone transform or calibrator bundle, production approval, real traffic timing or external evidence. Three cohorts and deliberately selected boundary cases limit inference. External evaluation is optional and deferred by user. Existing live database limitations remain.

### Step 66
Docker Desktop and PostgreSQL startup can temporarily exhaust Windows headroom even when pre-start admission passes. Both TCP probes passed but the initial identity attempt stopped before credentials. The live PostgreSQL test harness requires separate approval for disposable lifecycle and secure test-mode provisioning. Journal uniqueness still depends on cooperating writers. Fresh-process SQLite verification cannot establish PostgreSQL crash durability. The CPU bundle is research-only for the pinned package versions and requires point-in-time input vectors. The operator is pinned to the approved local interpreter and checkout.

### Step 67 · Release risks

The demo shares history, uses process-local quotas and does not centrally revoke copied grants at sign-out. INFO events need a trusted sink. Evidence digests are unsigned. Base wheels lack a full hash lock. Review bootstrap setuptools separately and refresh vulnerability data before release. A hosted runner must exercise the CI service, and local 66B still needs separate approval. No license selected. Untracked release files are absent from a fresh clone.

### Final review update

Fresh Linux installations have a binary hash lock and the latest metadata review is in docs/ci-cd.md. The original bootstrap remains unchanged. The privileged database operator checks a path digest tied to the approved machine. Clean-clone acceptance, live PostgreSQL, hosted workflows, signed artifacts and release rights remain separate gates.

The owner subsequently selected MIT and supplied the exact notice in LICENSE. This supersedes earlier license-pending entries. Check third-party terms before distributing built bundles.
