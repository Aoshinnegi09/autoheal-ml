# Phase 2 decisions

## Data and schema

- PostgreSQL enforces relationships and transactional writes. SQLAlchemy manages typed rows and bounded connections. Alembic versions the schema so an isolated database can exercise upgrades and reversals with the same definitions.
- A transaction's event ID identifies the payment. Each outcome references that ID and uses `(event_id, revision)` as its key. Corrections can retain earlier labels. Observation and availability times distinguish when evidence arose from when it could be used. Database keys alone cannot prevent updates to history.
- Store INR minor units as positive `BIGINT` values to avoid floating-point rounding. Normalize aware inputs to UTC and persist timezone-aware timestamps. Checks reject invalid domains, identifiers and time order. Index account and merchant histories by event time, arrivals by arrival time and outcomes by availability. Measure query costs after ingestion.

## Local operation and isolation

- On the 8 GB host, run jobs sequentially with one database and optional services off. Keep the 1,536 MiB RAM and 2,048 MiB disk admission thresholds. Use a 384 MiB container limit, 48 MB shared buffers, 2 MB work memory and 16 connections to bound local demand. These settings need separate evaluation for larger workloads.
- Scope resources to the AutoHeal Compose project. Bind PostgreSQL to `127.0.0.1:55432` and attach a named data volume. Restart only the existing container and compare cluster, object and volume identities before and after. Preserve resources on failure and avoid broad Docker cleanup.
- Protect the Git-excluded local credential with Windows current-user DPAPI. Use a temporary process variable for Compose secret delivery or application authentication and clear it in `finally`. PostgreSQL reads a password file. The encrypted XML stays on the host.
- Inspect the local Engine manifest collection because platform inspection sometimes returned the parent index. Compare the recorded repository and OCI index digest separately from the available Linux AMD64 image manifest. This checks local identity only. Publisher signatures were never verified.

## Disposable database safety

- Bind destructive integration checks to the dedicated Compose cluster and the newly created database ID. A matching name alone cannot establish server identity. Keep the original development database outside downgrade tests.
- Inventory names, OIDs and owners before creating a UUID-suffixed database. Require a successful fresh creation, new OID and expected owner name and role OID. Pass the verified connection directly to Alembic. After releasing test connections, recheck cluster, generated name, original exclusions and recorded identity. Refuse deletion on uncertainty. Confirm restoration of the inventory after deletion.
- Exercise upgrade, repeated upgrade, downgrade and re-upgrade on that connection. For each invalid mutation check SQLSTATE, table and constraint or column, then verify rollback in a new transaction. This prevents an unrelated integrity error from satisfying the test.

## Connection security and reproducibility

- Use Compose process secrets and Psycopg connection arguments to keep credentials out of migration URLs.
- Keep outcomes separate and append revisions. A missing row represents pending evidence. A negative requires an explicit confirmed outcome.
- Follow the roadmap's NumPy requirement for seeded spending draws. Use the Phase 1 generators for behavior and labels. CSV keeps file verification simple without Phase 3 dependencies. Store bundles under the existing ignored data/generated tree.
- Fixed anchors and separate runtime observations keep dataset identity repeatable. Never lower reserve thresholds for acceptance testing.
- Publish separate event and outcome CSVs in batches of 500 with seed, parameters, versions and file SHA-256 digests in a canonical manifest. Compare independent runs in separate locations. Rechecking an existing bundle detects changes without establishing a new generation result.

# Phase 1 decisions

- Use a src layout and editable installation to test real imports without changing sys.path. pyproject.toml defines runtime and development extras. pip constraints pin the Windows Python 3.11 resolution, including transitive packages. Use the same constraints for CI. Review pip dry-run output on changes, refresh pins and verify with pip check and the full suite. No extra package manager is needed.
- Use immutable Pydantic Settings with explicit initialization and process variables. Avoid implicit local secret files. Keep settings public and credential-free. Reject paths outside designated trees. ConfigurationError captures policy violations, Pydantic aggregates validation issues and standard exceptions preserve file and type failures.
- Use standard logging with one application handler per component. Drop unknown metadata keys, constrain values and report only exception types. Prefer explicit safe fields over attempting to sanitize arbitrary payloads.
- psutil and disk_usage provide snapshots. A structured denial lets callers defer safely without killing processes. Require RAM and disk for admission. CPU telemetry is informational. Initial 1536/2048 MiB reserves and 512 MiB validation floors need measurement before workloads. Cap dataset settings at 10,000 until scaling is approved.
- Use independent Python generators by default. Use sorted compact UTF-8 JSON and SHA-256 for stable IDs because process-local hash values can vary. Future numerical libraries must register their own seeds and deterministic execution settings.

## Phase 3 local ingestion — 2026-12-24

- Reuse Phase 2 immutable models and canonical SHA-256 helpers. Require the closed source schema before applying model defaults. Decode CSV decimal tokens without floats. Reject unknown offsets and precision beyond microseconds.
- Validate typed records first, then apply non-coercing Pandera checks to accepted batches. Fail the source on broken framing, incompatible schema, checksum/count mismatch or secondary gate failure. Quarantine row errors by source identity, logical ordinal and stable reason without copying raw financial data.
- The first valid key wins within a run. Use event ID for transactions and (event ID, revision) for outcomes. Equivalent payloads are duplicates. Conflicting reuse is rejected. Select the highest available revision at the cutoff.
- Replay the prefix to rebuild the bounded identity map. Bind checkpoints to source checksum, parser, schema, batch size, counts and ordered decisions. This trades replay time for simple deterministic in-memory recovery.

## Day 1 batch 2

Arrival defines the prediction clock. Event-time indices support delayed delivery without
rewriting previous vectors. Preserve source sequence and reject duplicate identities and
ambiguous deliveries. Keep exact monetary arithmetic through aggregation. Version the ordered
dictionary and configuration together. Feedback is opt-in because a serving system must
first guarantee point-in-time availability. Keep supervision separate from inference.

Training admission requires matching accepted-record digests and file checksums for both
training extracts. Outcome ordering is immaterial, transaction ordering determines ties.
Defaults are provisional engineering choices. Require 100 supervised rows, five per class,
80% mature labeled coverage and newest training arrival within seven days of the supplied
clock. Reject any invalid or conflicting rows and duplicate rates above 1%. Positive duplicate
rates up to that limit warn. Missing evidence, stale data or integrity failures block.
Sparse classes or coverage return INSUFFICIENT_DATA. These floors do not establish model validity.

## Local model experiments

Use installed NumPy for transparent CPU-only baselines. Keep runtime dependencies unchanged.
Use expanding inner training prefixes to preserve an untouched outer validation interval.
Resolve labels afresh by cutoff. Apply the same training coverage and support floor on each
prefix. Report unsupported folds individually. Hold calibration, threshold, promotion and
sealed research cohorts apart. Compare converged models by outer AP, inspect fold stability
and treat business feasibility as a separate requirement. No automatic promotion.
The fixed 0.5 cutoff is a diagnostic score boundary for isolation, never a probability.
The business scenario in README was fixed before the second run. Balanced logistic reached
60 iterations in the first run, so the second allowed 200. Keep both failures to converge.
JSON run metadata and parameter bundles are linked by run ID and checksum. Only the current
v2 schema is accepted by the validator. Historical v1 linear records remain comparison evidence.

### Validation follow-up

Resample accounts because repeated transactions from one account can be dependent.
Recompute tied-score AP using multiplicities so each draw retains complete account histories.
Use the fixed prior as a common reference. Keep these exploratory comparisons separate
from threshold selection and promotion. Feature family subsets are explicit recipe options.

## Day 2 batch 1

The Linux editable project and CI use the same pinned ML extra. Preserve NumPy as a
reference, including the original gradient solver. The optional Newton solver uses
a bounded dense Hessian with an unpenalized intercept, backtracking and the original
gradient norm criterion. Recheck convergence after the final allowed update.
Guard variance against cancellation using a floating-point error bound. Numeric medians,
missing masks and categories stay inside each training fold.

The library removes training constants before fitting. This changes the candidate
feature population for random splits. The custom tree splits at the observed left endpoint
and the library can use a midpoint. Compare equivalent partitions on training observations
without assuming identical decisions for unseen values in gaps. Ensemble randomness and
isolation path corrections also differ. Use JSON evidence only for the library backend.
Keep the seven primary configurations fixed, ablate with plain logistic, and restrict
additional complexity and cost-weight trials to the internal fold. Apply review constraints
only on the dedicated threshold period. A feasible threshold is not release approval.

## Day 2 batch 2

Keep p2_initial unchanged. Bind one logical run to a versioned source manifest and explicit
attempt, with short transactions and an expiring owner token. Use constraint-targeted
inserts and compare collisions. Reject different payloads. Preserve every committed ordinal.
Classify conflicts within rejections. Never automatically replay an ambiguous commit.
A retry of a missing-parent rejection is a new attempt. Keep immutable minimal audit
metadata, zero raw quarantine payloads and 30 days of operator quarantine visibility.

Use a shared versioned dictionary and compressed ordered snapshot values. Preserve
integer paise, separate metadata and supervised evidence, and rebuild only from eligible
source history. Historical event snapshots are not sufficient to authorize training.
Append lifecycle evidence without granting release authority. See docs/persistence.md.

### 57A — Separate training evidence

Keep feature snapshots reusable. Bind a training decision to a specific outcome replay,
policy and cutoff. Verify receipts before materializing and recompute evidence on read
so a new outcome revision cannot silently relabel an earlier experiment.

## Prompt 57 FAST — Serving and tracking

Use a closed JSON representation of the existing NumPy encoder and linear model,
with a SHA-256 reference in immutable version metadata. Avoid executable serialization
and caller-provided paths. Keep the local demo in its own memory workspace and expose
no release operations. Evaluate corrections by both recording and availability time.

Use a serialized append-only journal for bounded local workloads. One transaction
covers a whole batch. Replay cost limits this design to a small demonstration.
Keep the nine approved binary API pins and hashes in requirements-api.lock alongside
the original constraints. MLflow remains optional.

## Prompt 58 FAST — Controlled recovery

Use Holm for simultaneous tests under the project specification. Report tied KS
results descriptively. Require two disjoint mature AP and cost breaches before a
training request. Reconstruct evidence from the original journal. Fit only the
existing linear recipe, serialize it as verified JSON, then compare paired outcomes
with account-cluster bootstrap intervals. Preserve a separate post-selection window.

Use the existing journal observation type extension to avoid a schema change.
Run scenario automation in an explicit sequential CLI worker. Only the isolated
service may select a child with a recorded passing comparison. Do not grant production
authority, change the sealed research periods or expose a training POST endpoint.
Align the synthetic control with the original demo training hours after observing
that the noon control had zero recall. Require a supported, operationally useful
reference before freezing it.

## Prompt 59 FAST — Routing and recovery

The current release is the last committed demo journal revision. Verify expected
state under the existing repository lock. Store the map, operation identity,
evidence and incident update together. Preserve the independent comparison and
require further live-like synthetic evidence before selecting a staged child.
Keep all release operations in a CLI worker. No new schema or package is required.

Use 25% and 50% canaries to allow both arms to reach 100 mature examples within
the 512-event cohort bound. Keep smaller percentages configurable and hold if
support is inadequate. After the seed 59 canary failed, evaluated the predeclared
additional seeds 60–62. Use seed 60 for rollback exercises because it was the
first to reach activation. Preserve the unsuccessful results and unchanged gates.

A committed restore and a recovered incident are separate facts. Fail closed on
a bad rollback target or unsatisfactory fresh post-restore evidence.

## Prompt 60 · dashboard evidence boundaries

Use a single sequential fetch client and manual refresh because the demo permits
one request at a time and scenarios finish before startup. The status route returns
only the current grant's scopes and expiration in addition to its prior fields.
A separate recorded view reads the two existing evidence files. Never replace an
unsuccessful live request with archived metrics. Replay uses revision order when
the simulated clock assigns the same timestamp to two decisions.

## Prompt 61A · diagnosing the connection handshake

Keep the existing same-origin routing. Map an actual gateway 502 to an upstream
availability error. Distinguish unexpected media type, invalid JSON and invalid
schema using the successful HTTP response status. Never echo response bodies.
Drop a failed refreshed session and clear old errors on explicit archive selection.
Issue the local grant after demo initialization. Reserve the port before optionally
copying a new credential by stdin. The CLI digest mode remains available.

## Step 61A FAST · responsive dashboard

Keep recorded selection separate from the active session. Service availability
requires a measured response, and API-dependent pages use a single connection
action. Classify outcomes by explicit values to prevent false positives such as
matching healthy inside unhealthy. Show strategy totals and recovery windows
separately. Use container queries for narrow tables and lazy-load Recharts
without increasing Vite warning thresholds. Preserve the raw evidence files.

### Step 61B — isolated dashboard acceptance

Use a separate loopback port pair and disposable in-memory grants to exercise
the production frontend build against real local HTTP. Count archive request
starts independently of in-flight responses. Reject repeated event IDs before
sending a batch and check response cardinality before linking feedback by index.
This prevents ambiguous labels and avoids replaying writes automatically.

### Step 61B final evidence

Keep authenticated replay and disconnected responsive results separate.
The former proves service integration and cutoff behavior. The latter
checks all routes across nine sizes without fetching backend records.

### Step 62 · explicit PostgreSQL demo workspace

Keep memory as the CLI default. Select the database only through the trusted
operator context. A single versioned header in the existing p6 journal captures
selection, scenario and maturity. Never infer initialization from an empty read.
Use a writer lock plus sequence PK and typed replay. Reuse the existing registry
gates and checksum validation. Import completed scenario evidence read-only.
The operator may select one completed ingestion run for independent counts.
No migration or account changes were justified for this bounded design.

### Step 63 · separate synthetic development study

Keep seed-42 evidence and A–M scenarios unchanged. Use new behavior-v1 cohorts
with prespecified seeds 63–65. Reuse the training gate, 193 fields, temporal
folds, sklearn preprocessing, metrics, calibration and operating constraints.
Select by mean inner AP. Use sklearn histogram boosting and a six-trial grid
within the existing lock. Save only non-executable research evidence. No
research run satisfies independent promotion or safe artifact requirements.

### Step 64
Freeze a hashed protocol before new labels. Split the existing last eight days into equal selection and holdout windows and halve review capacity proportionally. Keep the original research untouched. Use fixed synthetic inputs for recorded sensitivity, isolated trigger comparisons and no serving artifacts. Withhold every model. [Evidence](docs/capacity-aware-evaluation.md).

### Step 65
Use the authorized CPU-only distribution in the existing Linux .venv with a separate optional hash lock. Preserve the original research studies and use three fresh seeds with one fit per configuration. Keep early stopping out of the fixed-budget comparison. Present logistic boundary cases separately from native tree explanations. Use no production route. All families failed at least one operating check. Defer PaySim by user choice and prioritize live persistence, security and delivery next.

### Step 66
Preserve loopback-only NAT access because Windows and Ubuntu both reached the existing service. No firewall, proxy, WSL or database changes. Recheck admission after health before authentication. Keep the historical read-only target separate from repository head. Use a fixed Linux broker, signed Windows executable and private pipe after RemoteSigned refused an unsigned UNC launcher. Compare a whole-journal fingerprint for clean recovery. Treat SQLite as offline contract evidence. Rebuild one frozen model to capture fitted transformation and sigmoid, then restore in an independent interpreter against a trusted manifest checksum.

### Step 67 · Local scope and CI isolation

Retain a single synthetic workspace with server-issued scopes. Share a bounded failure budget across invalid credentials to avoid per-token memory growth. Keep sign-out local because multiple clients can share a grant. Keep operator identity pins intact. The separate hosted PostgreSQL service contract uses a disposable database and requires a positive test result. No deployment, shared workflow caches or uploaded test artifacts.

### Final engineering review

Protect all original release candidates with a private content inventory and archive. Compare the privileged checkout path by exact SHA-256 instead of publishing the path. Retain the interpreter and isolated-mode checks. Native Linux can use a hidden credential prompt and a matching Node executable. WSL still requires both host and guest measurements. Bind the Linux installation to per-wheel hashes including its build backend. Maintain the Windows compatibility constraints separately.

### Delivery review

Retain the owner-approved MIT attribution. Keep the authenticated operator's fixed identity boundary. Route any future opt-in test screenshots to ignored unique paths so a missing environment variable cannot overwrite retained release evidence.
