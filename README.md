# AutoHeal ML

**Current status** — Phase 2 independent dataset verification passed twice at 10,000 rows. PostgreSQL startup, migrations and persistence verification await approval. See TEST_RESULTS.md for evidence.

An educational fraud monitoring project. A deployed classifier can deteriorate as transaction patterns change. The planned system will collect delayed outcomes, investigate changes and evaluate replacement models before controlled release. No real financial decisions are permitted.

**Phase 1** provides a Python library for validated settings, logging, resource checks and reproducibility. There is no running service. Later phases will connect PostgreSQL and a Python worker to FastAPI and React, then add monitoring, recovery and research. See [progress](IMPLEMENTATION_STATUS.md) and the [roadmap](PROJECT_SPEC.md).

## Local setup

Use Python 3.11 (tested locally on Windows with 3.11.9). Run from the repository root. Reuse the existing .venv. The explicit interpreter avoids shell activation and global installations. Install once or after dependency changes.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -c requirements.lock -e '.[dev]'
```

On Linux use `.venv/bin/python` with the same arguments. For runtime only replace `'.[dev]'` with `.` after `-e`. Use an editable checkout because settings anchor paths to the source tree. Unit tests need no running services. PostgreSQL integration requires Docker Desktop.

## Configure and inspect

Read [.env.example](.env.example) for process variables. Nothing loads a local .env automatically. Set variables before calling load_settings(), for example `$env:AUTOHEAL_MODE='test'` in a new PowerShell session. Close that session to discard overrides. Demo, test and manual-approval are configuration modes only. The default is manual-approval. Invalid values and unknown prefixed names fail startup. Use relative directories below data, artifacts, outputs, logs or tmp. Loading never creates directories.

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

To format intentional changes run `& $py -m ruff format src tests migrations`. See [test evidence](TEST_RESULTS.md), [decisions](DECISIONS.md) and [limitations](KNOWN_LIMITATIONS.md).

## Phase 2 local operations

The CLI writes synthetic files only. The database is independent. No CSV ingestion or feedback pipeline exists. Live PostgreSQL and default-scale generation require separate evidence in TEST_RESULTS.md.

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
