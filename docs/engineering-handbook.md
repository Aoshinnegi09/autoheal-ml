# Engineering handbook

Historical development commands. Use [quick start](quick-start.md) for the current demo. Database operations require separate approval.


**Current status** — The [release lab](releases.md) extends the [monitoring and recovery replay](monitoring.md) to 13 isolated scenarios, including shadow scoring, sticky canaries, automatic rollback and verification. [Dashboard integration guide](dashboard-api.md). Production release and live PostgreSQL verification remain pending.

An educational fraud monitoring project. A deployed classifier can deteriorate as transaction patterns change. The planned system will collect delayed outcomes, investigate changes and evaluate replacement models before controlled release. No real financial decisions are permitted.

**Phase 1** provides a Python library for validated settings, logging, resource checks and reproducibility. The API starts only on explicit request. See [progress](../IMPLEMENTATION_STATUS.md) and the [roadmap](../PROJECT_SPEC.md).

## Local setup

Use Python 3.11 (tested locally on Windows with 3.11.9). Run from the repository root. Reuse the existing .venv. The explicit interpreter avoids shell activation and global installations. Install once or after dependency changes.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install --only-binary=:all: --no-deps --require-hashes -r requirements-api.lock
& $py -m pip install -c requirements.lock -e '.[dev,ingestion,ml,api]'
```

On Linux use `.venv/bin/python` with the same arguments. For runtime only replace `'.[dev,ingestion,ml,api]'` with `.` after `-e`. Use an editable checkout because settings anchor paths to the source tree. Unit tests need no running services. PostgreSQL integration requires Docker Desktop.

## Configure and inspect

Read [.env.example](../.env.example) for process variables. Nothing loads a local .env automatically. Set variables before calling load_settings(), for example `$env:AUTOHEAL_MODE='test'` in a new PowerShell session. Close that session to discard overrides. Demo, test and manual-approval are configuration modes only. The default is manual-approval. Invalid values and unknown prefixed names fail startup. Use relative directories below data, artifacts, outputs, logs or tmp. Loading never creates directories.

```powershell
& $py -c "from autoheal.core.config import load_settings; from autoheal.core.resources import inspect_resources,evaluate,thread_environment; s=load_settings(); d=evaluate(s,'training',inspect_resources(s,measure_cpu=True)); print(d.permitted,d,thread_environment(s))"
& $py -c "from autoheal.core.logging import configure_logger; configure_logger('demo').info('Checked',extra={'event':'check','correlation_id':'c-1','metadata':{'status':'ok','password':'discard-me'}})"
& $py -c "from autoheal.core.config import load_settings; from autoheal.core.reproducibility import canonical_json,stable_id,file_checksum,seeded_rng,seed_metadata; from pathlib import Path; s=load_settings(); c=s.public_config(); print(canonical_json(c),stable_id(c),file_checksum(Path('requirements.lock')),seed_metadata(s.seed),seeded_rng(s.seed).random())"
```

The first command reads host measurements and eligibility without training. False is expected if free RAM is below 1536 MiB or disk below 2048 MiB or either reading is missing. These pilot thresholds are assumptions. Check reasons and defer work when blocked. The two-thread and one-job settings describe limits. Future workers must enforce job locking, pass thread_environment overrides before native imports, configure estimator threads and recheck memory during work.

The second command emits one JSON event. Check the UTC offset, correlation ID and status. The password field should be absent. Pass structured=False for readable logs and level=s.log_level for configured severity. Supply trusted messages and public identifiers only. Metadata is allowlisted and nested depth is bounded. Never pass bodies, credentials or exception text as messages.

Repeat the third command with unchanged inputs and compare outputs. Public configuration omits the checkout root. Use JSON primitives, string-key dictionaries and lists with finite numbers for canonical_json. File digests cover exact bytes. seeded_rng isolates callers, while seed_python deliberately resets shared Python state. Record seed_metadata with future experiments.

## Verify

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -m pip check
& $py -c "import autoheal; print(autoheal.__version__)"
& $py -m pytest -q --cov=autoheal --cov-report=term-missing --cov-fail-under=90 --tb=short
& $py -m ruff check .
& $py -m ruff format --check .
& $py -m mypy
```

To format intentional changes run `& $py -m ruff format src tests migrations`. See [test evidence](../TEST_RESULTS.md), [decisions](../DECISIONS.md) and [limitations](../KNOWN_LIMITATIONS.md).

## Phase 2 local operations
**Historical setup only.** The existing Windows development cluster must be preserved. Do not rerun initialization or apply the new head without separate approval. See [persistence and recovery](persistence.md).

The CLI writes synthetic files only. The database is independent. The Phase 3 library below reads local files. Database feedback persistence remains pending. Live PostgreSQL and default-scale generation require separate evidence in TEST_RESULTS.md.

### Resource and credential preflight

Use the Python interpreter above in a new PowerShell session. The following guard checks the configured RAM and disk reserves before expensive steps. Recheck when host load changes. Never lower reserves to get a pass.

```powershell
function Assert-AutoHealCapacity {
    & $py -c "from autoheal.core.config import load_settings; from autoheal.core.resources import evaluate; d=evaluate(load_settings(),'dataset'); print(d); raise SystemExit(int(not d.permitted))"
    if ($LASTEXITCODE -ne 0) { throw 'Insufficient or unknown capacity' }
}
docker compose config --quiet
Assert-AutoHealCapacity
$env:AUTOHEAL_DB_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Local AutoHeal password (16+ characters)' -AsSecureString)).Password
& $py -c "from autoheal.core.config import load_settings; from autoheal.db import engine_for; engine_for(load_settings()).dispose()"
if ($LASTEXITCODE -ne 0) { throw 'Check settings' }
Assert-AutoHealCapacity
docker compose up -d --wait postgres
docker compose ps postgres
```

Supply a unique strong password from a password manager. Keep it for later sessions. No secret file is required. The Compose secret supplies POSTGRES_PASSWORD_FILE at initialization. The client passes the same process secret to Psycopg outside the URL. Avoid environment dumps and debug output. The bootstrap user has administrative privileges for this isolated exercise only. Never point these commands at a shared database.

Docker project autoheal-ml-p2 owns autoheal-ml-p2-postgres, its default network and pgdata volume. PostgreSQL 17 publishes only on loopback port 55432. If occupied, select an unused AUTOHEAL_DB_PORT before creating the service. Initial settings use a 384 MiB container cap, 48 MB shared buffers, 2 MB work memory and 16 connections. Neither this cap nor the host guard guarantees sufficient memory.

### Schema management and testing

The integration test requires the default local endpoint 127.0.0.1 port 55432, autoheal database and user, and access to the project's Docker Compose service. It compares the PostgreSQL cluster identifier from inside the container to the application connection before creating a disposable database. It checks the new database name and internal ID before migrations and rechecks identity before cleanup. A mismatch blocks the operation. Investigate rather than disabling these checks.

Run with the same process password. Use manual-approval mode for development. Resolve a failed readiness check with compose ps and credential/port checks before migrating. Changing initialization variables does not rotate credentials on an existing volume.

```powershell
Assert-AutoHealCapacity
& $py -c "from autoheal.core.config import load_settings; from autoheal.db import engine_for,healthy; engine=engine_for(load_settings()); print(healthy(engine)); engine.dispose()"
& $py -m alembic upgrade head
& $py -m alembic current
Assert-AutoHealCapacity
$env:AUTOHEAL_MODE = 'test'
try { & $py -m pytest -q tests/integration -rs } finally { Remove-Item Env:AUTOHEAL_MODE }
docker compose stop postgres
Remove-Item Env:AUTOHEAL_DB_PASSWORD
```

Only proceed after a True health result. The integration test creates a fresh database named from AUTOHEAL_DB_TEST_NAME plus a random suffix using the local bootstrap connection. It migrates only the new database, compares metadata, downgrades and re-upgrades, exercises constraints and rollback, then drops only the database it created. Do not downgrade development. Review offline SQL with `python -m alembic upgrade head --sql` and `python -m alembic downgrade p2_initial:base --sql` using the project interpreter. Alembic tracks revisions in alembic_version.

```mermaid
erDiagram
    transactions ||--o{ outcomes : "has revisions"
    transactions {
        varchar event_id PK
        varchar account_id
        varchar merchant_id
        varchar category
        bigint amount_minor
        varchar currency
        varchar channel
        int schema_version
        timestamptz event_at
        timestamptz arrival_at
        timestamptz created_at
    }
    outcomes {
        varchar event_id PK,FK
        int revision PK
        boolean fraud
        varchar source
        timestamptz observed_at
        timestamptz available_at
    }
```

Event IDs identify synthetic events within a dataset. Keep different datasets isolated. Account and merchant IDs are synthetic aliases. Category describes merchant activity, channel records web/mobile/pos, and schema version identifies layout 1. Store INR paise as positive signed 64-bit integers (25050 means ₹250.50). Event, arrival and database insertion times are distinct. Use timezone-aware inputs normalized to UTC. The account/time and merchant/time indexes support histories, arrival time supports ordering and the event key handles uniqueness.

An outcome records a Boolean determination, synthetic or review source, observation and later availability. Append revisions rather than overwriting. The composite key supports event lookup and prevents duplicate revisions. Availability index supports cutoff queries. For a historical cutoff consider only revisions available then and select the highest eligible revision per event. Outcome.visible validates one pair and returns None before availability. Missing rows remain pending. Pydantic checks payloads and cross-record chronology through visible. PostgreSQL independently checks row validity and foreign keys. Cross-table time ordering must be checked by callers.

The database context owns the engine. SQLAlchemy sends SQL through Psycopg with bounded timeouts, pre-ping and a two-connection pool without overflow. Use sessions(engine).begin() as a context manager for commit, rollback and close. Engine disposal releases idle connections.

### Generate and verify

```powershell
Assert-AutoHealCapacity
& $py -m autoheal.synthetic.cli
```

Use --parameters with a JSON object to customize count, seed, batch, accounts, merchants, UTC anchor, days, prevalence, pending, noise, slow_fraction and delay_days. Defaults are 10,000 rows, seed 42, batch 500, 300 accounts, 100 merchants and 30 days starting 2025-01-01 UTC. Configured limits still apply. Generation checks the guard before publication work and at each batch.

```mermaid
flowchart LR
    Settings --> Guard --> Generator
    Generator --> Transaction --> EventsCSV
    Generator --> Outcome --> LabelsCSV
    EventsCSV --> Checksums
    LabelsCSV --> Checksums
    Checksums --> Manifest --> Verification --> Published
    Settings --> Engine --> Psycopg --> PostgreSQL
    Alembic --> PostgreSQL
```

Seeded Python draws select skewed account frequencies, shopping sessions, repeat bursts, weekday and hour effects, habitual and alternative merchants and channels. NumPy supplies lognormal spending variation around account baselines with occasional large purchases. A separate Python stream samples risk using weak signals from bursts, time, nonpreferred merchant, channel and spending multiplier. The 2% input scales risk. It is not a quota. Labels flip with 0.2% probability. Around 5% are pending by design. The delay mixture samples 1–720 minutes or 2–7 days after arrival, then adds 0–59 minutes before availability. Hidden signals stay outside transaction records. Simulated behavior cannot establish real fraud accuracy.

Under data/generated/synthetic the CLI stages transactions.csv, outcomes.csv and manifest.json. Each manifest includes versions, parameters, counts, ranges, distributions, runtime versions and SHA-256 digests. Its deterministic identity excludes elapsed time and RSS. Records stream in batches. Exact medians and distinct counts retain small numeric arrays and sets bounded by the 10,000-row cap. Revisit them before scaling. Only verified bundles are renamed to their version. Existing versions raise FileExistsError. Ignore any interrupted .building- directories. Verify a published folder with the following command after replacing VERSION with the printed identifier.

```powershell
& $py -c "from pathlib import Path; from autoheal.synthetic.cli import verify; verify(Path('data/generated/synthetic/VERSION'))"
```

Verification detects accidental changes, without authenticating authorship. Stop on checksum failure. Use a fresh output location for independent reproducibility tests. Do not delete previous evidence.

## Phase 3 local ingestion

Use the existing environment with the ingestion extra. Run the focused suite from the checkout with
`.venv/bin/python -B -m pytest tests/unit/test_ingestion.py -q`.
The bundle test calls the real generator under a private test path. No running services are needed.

For a previously verified synthetic bundle, run the following in Python with `folder` set to its content-addressed directory as a `pathlib.Path`.

```python
from autoheal.core.config import load_settings
from autoheal.ingestion import Manifest, ingest

settings = load_settings()
manifest = Manifest.synthetic(folder, "transactions", settings.batch_size)
report = ingest(
    folder / "transactions.csv",
    manifest,
    settings,
    lambda batch: print(batch.checkpoint.processed, len(batch.rejected)),
)
print(report.accepted, report.duplicates, report.rejected)
```

The example discards each batch after printing counts. A consumer can index accepted transactions by event ID and supply this mapping as `events=` for a subsequent outcomes run. Use `records.as_of` from `autoheal.ingestion` with revisions for one event and an aware cutoff. No eligible revision returns `None`.

For other immutable files construct `Manifest(kind=..., format=..., checksum=..., rows=..., batch_size=...)` using independently supplied SHA-256 and logical row count. Kinds are `transactions` and `outcomes`. Formats are `csv` and `parquet`. Supply exactly the Phase 2 model fields, including defaults, excluding database-generated columns. CSV requires a UTF-8 header, uses one-based logical ordinals, skips empty physical records and preserves quoted newlines. Use unsigned ASCII decimal minor units, INR only, True or False and offset-aware ISO timestamps with at most six fractional digits. Missing labels belong in the analytical view. A submitted outcome requires an actual Boolean. Parquet requires UTF-8 text, signed int64 amounts, int32 or int64 revisions and versions, Boolean outcomes and UTC microsecond timestamps.

The callback receives accepted records, duplicate ordinals, quarantine references and a cumulative checkpoint. Acknowledge only complete batches. Serialize the checkpoint with `model_dump_json()` and restore with `Checkpoint.model_validate_json()`. Supply `resume=` to replay and check the prefix before forwarding the remainder. Final report counts cover the entire source. Verify accepted + duplicates + rejected equals manifest rows. Treat a raised error or missing final report as an incomplete run even if earlier callbacks succeeded.

## Phase 4 local feature replay

Use validated ingestion records in their original source order. For an executable example run
`.venv/bin/python -m pytest -q tests/unit/test_features.py`. The tests demonstrate both interfaces
without any services. Use `autoheal.features.definitions(Config())` for the ordered dictionary
with types, units, window lengths and nullability. Use `signature(config)` to check compatibility.

1. Pass transactions to `features.history.replay` or send one at a time to `History.push(tx, sequence)`.
   Decision, observation and feedback cutoff equal arrival in UTC. Batch replay sorts by arrival,
   original position and ID. Streaming requires increasing arrival/sequence pairs. Ties require
   real source order. Never sort IDs to infer causality. Insert only after vector validation.
   Each index selects prior deliveries with event time in the closed interval
   [current event time minus lookback, current event time]. Late events affect later decisions only.
2. Use `features.dataset.Plan` with seven increasing UTC edges and five supervision cutoffs.
   Half-open arrival periods are training, validation, calibration/threshold selection (two
   adjacent slices), promotion and sealed research. Each open cutoff lies within its slice
   including the right edge. Pass an explicit maturity horizon in seconds from arrival.
   `assemble(events, labels_by_id, plan)` excludes sealed IDs from replay and outcome lookup.
   The highest revision available by each cutoff wins. Unknown and immature rows receive
   separate exclusion reasons. Only eligible training predictors enter `Dataset.fit_train`.
   Keep the manifest private since it contains development targets and row identities.
3. Run `features.analysis.profile(dataset)` for a training-only dictionary and summary.
   Amount bins count decimal digits in paise. Quantiles use nearest sample index with ties up.
   Correlations use the first 500 training rows, at least 20 paired values and absolute
   Pearson or Spearman coefficient ≥0.95. Near constants have ≥99% identical values.
   Cramér’s V requires at least two groups and expected cell counts ≥5. Associations are
   descriptive. Schema, forbidden columns and range failures raise before profiling.
4. Run `features.quality.assess(dataset, clock, expected_config, transactions, outcomes)`.
   Supply each evidence pair as (ingestion QualityReport, verified file path) from training
   extracts only. Preserve transaction source order and include all linked revisions available
   by the training cutoff. Use the simulated decision clock for synthetic runs. Read source
   rejection, conflict and duplicate statistics alongside the profile. Check eligibility before fitting.

### Feature dictionary

| Names or expansion | Meaning |
|---|---|
| amount_minor, log_amount, category, channel, currency, arrival_delay_s | Exact INR paise, log1p, validated attributes and delivery delay |
| hour, weekday, weekend, month, day, night, hour_sin, hour_cos, weekday_sin, weekday_cos | UTC calendar, Monday zero, default night [22,06), circular hour and weekday |
| `{entity}_{minutes}m_{stat}` | entity = account or merchant. Minutes = 5, 15, 60, 360, 1440, 10080, 43200. Stats = count, sum, min, max, counterparties, categories, channels, mean, std, velocity, spend_velocity |
| `{entity}_{metric}` | new, previous_s, history_s, mean_ratio, max_ratio, deviation, unusual, activity_ratio, burst |
| pair_count, pair_previous_s, pair_new, category_seen, channel_seen | Prior account/merchant relationships and account familiarity |
| Optional `{entity}_{feedback}` | frauds, legitimate, known, rate, coverage, last_fraud_s |

The default 193 predictors exclude feedback. Enabling it adds 12 longest-window fields.
Only prior eligible events can contribute outcomes. The last fraud age uses event time.
Novelty and recency use all supplied visible history. Rates are per hour. Counterparties,
categories and channels count distinct values. Activity compares shortest and longest rates.
Burst requires three prior events in the shortest window by default. Amount ratios and signed
sample z scores use the longest window. Unusual means absolute z above three by default.
Empty counts and totals are zero. Empty extrema, means, missing durations, unsupported ratios
and absent baselines are null. Sample deviation needs two events. A z score needs nonzero
spread and three events by default. Feedback rates need three known outcomes by default.
Python integers preserve totals, centered numerators and sums of squares before floating
division. Logs, means, rates, deviations and descriptive correlations are approximate.

## Local baseline experiments

Run `.venv/bin/python -m pytest tests/unit/test_ml.py -q` for small correctness tests.
The bounded Linux pilot requires current host and Linux admission, a single job and
one native thread. After admission, from the project root run

```bash
mkdir -p runs
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
flock -n runs/autoheal.lock .venv/bin/python -c 'from pathlib import Path; from autoheal.ml.pilot import Parameters, pilot; print(pilot(Parameters(), Path("runs")))'
```

Inspect generation.json, dataset.json, support.json, duration.json and the run-ID JSON
records in the unique ignored output directory. Restrict these files to trusted local use.
Verify the recorded signature, dependency versions and digest before using any model data.
JSON bundles contain numeric parameters and preprocessing state. No pickle loader is used.

- `ml.pilot` validates generated CSVs and training extracts, assembles history, checks
  training admission and runs sequential baselines. Synthetic seed 42 and the original
  30-day generator are fixed for comparison. The synthetic generator creates outcome
  objects internally. The pilot discards sealed outcomes before inspecting their fields.
- `ml.temporal` uses Jan 1 2025 UTC plus day edges 0, 18, 22, 24, 26, 28, 31.
  Two expanding folds within training split at days 10 and 14 and end at days 14 and 18.
  The outer fit uses all eligible training rows. Each side uses its own end cutoff,
  highest visible revision and a 12-hour maturity purge. Coverage must reach 80% on the
  training side with at least 100 examples. Both sides need five of each class.
- `ml.models` fits medians, constant diagnostics, category vocabularies and optional
  population standardization on each eligible training prefix. Null numeric columns
  retain a zero fallback with a separate missing indicator. Unknown valid categories
  map to all-zero indicators. Missing mandatory categories fail validation.
  Money stays exact until conversion to float64, which can round integers above 2^53.
- The prior predicts the training fraud fraction. Logistic regression minimizes weighted
  mean log loss with unpenalized intercept and L2 coefficient 0.05 by backtracking.
  Balanced weights are n/(2 × class count). No resampling is applied.
  `ml.trees` uses weighted Gini splits, depth 5, minimum split 40 and leaf 20.
  Forests bootstrap 12 trees and sample up to the square root of feature count per node.
  Isolation uses 12 random trees, 256 sampled eligible training rows each and depth 8.
  Both classes enter this unsupervised population. Shorter adjusted paths mean higher risk.
- `ml.metrics` treats fraud as positive. Use outer average precision (AP) for descriptive
  ranking with inner-fold evidence as a stability check. Exclude nonconverged fits from
  selection. No automatic champion selection. AP sums precision times recall increments.
  Trapezoidal PR area linearly interpolates points starting at recall 0 and precision 1.
  Tied scores enter together. Top K uses chronological order to break ties.
  Undefined ratios and single-class discrimination return null. F-beta defaults to beta 2.
  Probability diagnostics use ten equal-width bins and log-loss floor 1e-15.
- Thresholds are inclusive. Search unique scores on the threshold slice only. Require
  recall ≥10%, FPR ≤10% and at most 32 alerts across the slice. Minimize ₹5 per false
  positive plus ₹500 per miss plus ₹2 per alert. Break ties by fewer alerts then higher
  threshold. Report captured and missed values separately. These costs are assumptions.
  Threshold results are in-sample estimates and cannot select a model or prove savings.

### Validation uncertainty and feature comparisons

Use `Recipe(families="basic")` for transaction and calendar columns, `account` to add
account behavior, `merchant` to add merchant behavior as well, or the default `all`
to include pair history. Each transform still validates the full input signature.
The recipe and transformed order are checked together during bundle verification.

Call `autoheal.ml.uncertainty.paired_ap(rows, candidate, reference)` with eligible
validation examples and scores aligned in the same order. It reports candidate minus
reference AP and a paired 95% percentile interval. Default draws resample whole accounts
1,000 times with seed 42. Keep scores fixed and use the same account weights for both
models. Require five accounts per class and at least 95% valid draws.

## Day 2 independent benchmark

Use the optional `ml` extra with the existing development and ingestion extras.
After host admission, run the following from this Linux checkout with the retained
seed-42 pilot present. Each run creates a fresh ignored comparison directory.

```bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
flock -n runs/autoheal.lock .venv/bin/python -B -c 'from pathlib import Path; from autoheal.ml.comparison import compare; print(compare(Path("runs/pilot-ogamermb")))'
```

`retained.restore` verifies the original manifest and source identities, verifies CSV
checksums, filters outcomes by development ID and rebuilds the first four slices through
threshold selection. Removing promotion rows renumbers positions. All other audit fields
must match. Recheck both training extracts and the original admission policy.
`comparison.compare` reports split support in admission.json. Files starting with 1
cover the eligible inner fold and 2 the previously examined outer validation fold.
The extra four search configurations run only inside training. Compare converged AP,
inspect training gaps, stability and feasibility, and retain failures. No automatic winner.

`backend.train` produces a predictor with a shared score interface. The library pipeline
fits median imputation, missing indicators, optional scaling, unknown-safe one-hot encoding
and zero-variance removal on the current training prefix. Tree models skip scaling.
NumPy retains constant columns. The library logistic solver is L-BFGS. The recipe solver
field controls the NumPy implementation. The library fit uses C = 1/(n × L2) for unit
or balanced weights, matching the penalized mean-loss objective. A separate optional
positive weight excludes simultaneous balancing. Isolation uses the negative library
score_samples output and has no probability interpretation. For calibration use
`backend.calibrate` only on eligible supervised data with enough evidence. It freezes
the original fitted pipeline before sigmoid fitting.

`diagnostics.diagnose` reports training-only missingness, variance, constant features,
direct target matches and absolute Pearson correlations ≥0.95 with ≥100 paired values.
It measures group permutation effects on development AP with three seeded shuffles.
See TEST_RESULTS.md for measured comparisons, assumptions, and numerical tolerances.

## Day 2 durable ingestion and recovery

Read the [database architecture, Mermaid diagram and operator guide](persistence.md)
before using the database tools. The offline revision chain is
`p2_initial → p3_ingestion → p4_lineage → p4_supervision → p6_backend`. No new revision has been applied to development.
Use `.venv/bin/python -m autoheal.db.cli --help` for the command reference and
`.venv/bin/python -m pytest tests/unit/test_persistence.py -q` for the isolated harness.
Live authentication, disposable PostgreSQL testing, development migrations and
persistent ingestion remain separate approval boundaries.

## Demonstrate monitoring and recovery

From the Linux checkout with the existing ML and API dependencies, enter fresh host
measurements. Keep Docker and PostgreSQL stopped. Each scenario runs sequentially.

```bash
read -r -p 'Windows available RAM and C drive free space in MiB ' ram disk
.venv/bin/python -m autoheal.monitoring --demo --windows-ram-mib "$ram" \
  --windows-disk-mib "$disk" --case all
```

Each JSON line contains actual evaluations, a timeline, any comparison and the final
outcome. Use C for degradation and verification or F for rejection. See the
[technical walkthrough](monitoring.md) and [recorded results](monitoring-results.json).

## Rehearse a model release

Use fresh host measurements in the existing Linux checkout. The release lab uses
the same admitted CPU-only environment and runs without Docker or live SQL.

```bash
read -r -p 'Windows available RAM and C drive free MiB ' ram disk
.venv/bin/python -m autoheal.release --demo --case I --seed 60 \
  --windows-ram-mib "$ram" --windows-disk-mib "$disk"
```

Inspect the ordered revisions, the unhealthy active cohort, the restored route and
the later verification cohort. Try L to see a failed safety check or M to exercise
interrupted rollback. See [versioned evidence](release-results-v1.json).

## AutoHeal ML reliability console

Use the [WSL launch guide](local-demo.md) for the React dashboard. Start with
recorded scenario I, inspect the canary cohorts, then step through failure, restoration
and delayed verification. Connect to a local authenticated FastAPI worker for live
evidence. [Presentation guide](dashboard-guide.md) · [Dependencies and checks](frontend.md) · [Data flow](frontend-architecture.md).

### Connected dashboard walkthrough

Follow the [WSL demo guide](live-demo-guide.md) for the writable prediction
session and separate read-only rollback session. See the [presentation script](dashboard-demo-script.md),
[acceptance evidence](end-to-end-verification.md) and
[known limitations](dashboard-known-limitations.md). Use synthetic data only.

### Step 62 · durable demo integration

The standard dashboard remains a memory demo. The explicit PostgreSQL
adapter has offline contract coverage. Live database verification is pending.

- [Architecture](database-architecture.md) and [schema](database-schema.md)
- [Safe setup](postgresql-setup.md) and [transaction boundaries](transactional-integrity.md)
- [Recovery](database-recovery.md) and [troubleshooting](database-troubleshooting.md)
- [Interview guide](postgresql-interview-guide.md)

### Step 63 · synthetic ML research

See the [research architecture](ml-architecture.md), [measured model comparison](model-comparison.md)
and [specification matrix](project-spec-traceability.md). In the existing
Simulation lab, select **Open research comparison** to inspect three development
cohorts without backend access. The results are isolated from serving.

### Step 64 · independent synthetic holdouts
[Evaluation and reproduction](independent-evaluation.md) · [What-if walkthrough](what-if-simulator.md) · [Model cards](model-cards.md) · [External benchmark](external-benchmark.md). Open the recorded Simulation lab, choose Open research comparison and expand Independent holdout & what-if lab. No database or token required.

### Step 65 · CPU comparison and boundary cases
From Ubuntu run `bash local-demo.sh frontend` in the repository root. Open [Simulation lab](http://127.0.0.1:5173/#/lab) → Open research comparison → Independent holdout & what-if lab. Choose 811, 812 or 813. Expand Native XGBoost contributions for uncalibrated margin explanations. In the separate logistic what-if panel, try 811 example one and change web to pos at the same amount. Reset inputs to restore the original. Recorded evidence needs no backend or optional Python extension.

[CPU setup and protocol](xgboost-integration.md) · [Capacity results](capacity-aware-evaluation.md) · [Model cards](model-cards.md) · [Native explanations](native-feature-contributions.md). External evaluation deferred by user. No model authorized for financial decisions.

### Step 66 · persistence and restoration
[Storage modes](application-startup.md) · [Verification ledger](database-integration-results.md) · [Operator security](database-security.md) · [Research serving bundle](model-serving-bundle.md). PostgreSQL requires separate live acceptance. Recorded and memory demonstrations remain available. The two-process SQLite check exercises application reconstruction only.

## Release candidate checks

Use the [WSL demo guide](live-demo-guide.md) for a loopback-only synthetic session. The recorded workspace needs no grant. For the writable session run `bash local-demo.sh frontend` and `bash local-demo.sh backend-copy` in separate provisioned WSL terminals. Disable clipboard history and sync first. Open http://127.0.0.1:5173, select Connect, paste once, start the session, clear the clipboard and choose the backend workspace.

Read the [security policy](../SECURITY.md), [threat model and permission matrix](security-review.md), [CI and build runbook](ci-cd.md) and [release inventory](repository-inventory.md). Hosted checks and live local PostgreSQL acceptance remain open. The release candidate has no production deployment.
