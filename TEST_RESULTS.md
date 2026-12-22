# Phase 2 functional verification

These prior local runs supersede the earlier preflight and skipped checks below. Documentation reconciliation did not rerun tests. Timings describe this machine only. Memory readings are snapshots, with no peak measurements.

## Final regression and quality

- One combined `python -B -m pytest tests/unit -v --cov=autoheal --cov-report=term-missing --cov-fail-under=90 -p no:cacheprovider` run collected and executed 52 tests. All 52 passed, with 0 failed, 0 skipped, 0 deselected and 0 reported warnings. Pytest took 2.86 s and the measured process took 4.120 s. Temporary coverage and fixture artifacts were removed.
- Statement coverage held at 475/482 (98.55%), seven missed, above the 90% threshold. The whole-percent summary rounded to 99%. This measures statements only and cannot establish branch coverage or complete correctness.
- In [synthetic/cli.py](src/autoheal/synthetic/cli.py), lines 72 and 90 defend against unexpected event sequence and incomplete generation. Lines 159–164 cover successful CLI publication, timing and reporting. Line 174 invokes the module entry point.

| Command or comparison | Result | Seconds |
|---|---|---:|
| `ruff check --no-cache src tests migrations` | Passed, 0 violations | 0.206 |
| `ruff format --check --no-cache src tests migrations` | 20 already formatted | 0.167 |
| `mypy --no-incremental --cache-dir=nul` | Strict, 20 files, 0 errors | 11.407 |
| `pip check` | No broken requirements | 0.803 |

All 31 applicable lockfile versions, seven direct runtime declarations and five development declarations matched. This checked the existing editable environment. No fresh install was attempted. The automated sequence including artifact verification took 16.806 s. Available RAM went from 1,947.04 to 1,965.07 MiB.

## Live migration and isolated integration

- PostgreSQL 17.12 authenticated the application on the dedicated cluster. The initial `alembic upgrade p2_initial` ran once in 0.883 s. `alembic current --check-heads` confirmed `p2_initial` and `alembic check` detected no new operations. Both permanent application tables were empty. Reflection matched 17 columns, 12 checks, two primary keys, one foreign key and four explicit indexes.
- `python -B -m pytest tests/integration/test_postgres.py::test_postgres -v -rs -p no:cacheprovider` collected and executed one live test. One passed in 2.01 s with 0 failures and 0 skips. Its sequential assertions verified 34 invalid records. Pytest reported one aggregate result without individual scenario logs.

| Violation | SQLSTATE | Cases |
|---|---|---:|
| Check constraint | `23514` | 14 |
| NOT NULL | `23502` | 17 |
| Primary key | `23505` | 2 |
| Foreign key | `23503` | 1 |

- Only the verified disposable database underwent upgrade, repeated upgrade, downgrade to base and re-upgrade. Both application tables disappeared at base and revision tracking was empty. Metadata matched after each upgrade.
- Valid transactions committed and were retrieved. A pending transaction later received a delayed outcome and a corrected revision. Both fraud values and the original revision survived reconnection. Each invalid write rolled back its companion record. Pool size, release, disposal and reconnection checks passed.
- Protected cleanup restored the original database inventory. Permanent schema, object identities and zero row counts matched. Container memory rose from 49.68 to 62.28 MiB.

## Controlled restart on 2026-12-22 UTC

Exactly one `docker container restart --timeout 30 autoheal-ml-p2-postgres` completed in 0.741 s. Health returned in 6.189 s total. Both start timestamps changed. A fresh application connection and read-only `SELECT 1` took 51.59 ms. The container, volume attachment, cluster, database, owner, table and index identities, schema and `p2_initial` metadata matched. Both permanent tables remained empty. Persistence of populated records remains untested.

# Historical Phase 2 PostgreSQL preflight

- Docker 29.10.1 reported 3,758,911,488 bytes allocated. Compose 5.8.1 validated quietly. No running containers, matching AutoHeal names, listener on 55432 or local postgres:17 image at initial inspection. Initial available RAM 773,419,008 bytes failed the 1536 MiB guard. Capacity fluctuated above and below this limit.
- During eligible intervals, python -m pytest -q tests/unit --cov=autoheal --cov-report=term-missing --cov-fail-under=90 passed 52 with zero failures or skips (98.55%). Ruff lint and format and pip check passed. A standalone test-file mypy invocation lacked source discovery. Configured python -m mypy passed 20 files including the updated integration test.
- Added server identity, database identity, schema, revision, rollback and pool checks. Live execution was pending at this stage and subsequently passed as recorded above.

# Phase 2 independent dataset verification

The later regression inspection rehashed all six existing files and verified both manifests against the original identities below. It found 10,000 transactions, zero duplicate IDs and zero orphan outcomes. The confirmed and pending counts reconciled. This was a preservation check only. Observed class overlap and field inspection leave comprehensive leakage and target-proxy analysis open.

- The existing guard admitted both sequential runs with 1,536 MiB RAM and 2,048 MiB disk thresholds unchanged. First run via python -m autoheal.synthetic.cli took 0.506 s with end RSS 52,682,752 bytes. A fresh interpreter called generate with Parameters() and a verification-only output directory override using the same path validation. Repeat took 0.414 s with end RSS 52,625,408 bytes.
- Under data/generated the synthetic and verification-p2/synthetic trees contain identical bundles. Version 011e7407006fcf0845226be883ef45f5427eb9b85404699f6f6e0446fbf0f22d. Seed 42, batch 500, 30 days starting 2025-01-01 UTC. Verified all 10,000 unique IDs, 300 accounts, 100 merchants, positive integer amounts, contract fields, label linkage, before/at availability semantics and required values. 232 fraud and 9,287 legitimate among 9,519 confirmed (2.43723% fraud). 481 pending. No direct outcome or risk fields in transactions.
- Both runs matched independently computed SHA-256 digests and passed verify. Transactions 832,312 bytes, 63b1a0cc6f58ba43ffd58a99f414c2e3941b98c700eb220fac653cd26a9f9942. Outcomes 655,580 bytes, 5cc2a42e073701c8708db363af63f0e8c6d61da180c8102f76661be863a93a49. Manifest 1,293 bytes, 279a9a0a0952e54b7c8110eb21056f419e0df9c583abc374118d8e263e485746.
- Invalid JSON object input previously produced an uncaught TypeError. CLI argument errors now exit 2 without payload echoes. Added CLI failure, revision and interrupted publication tests. Phase 2 unit subset passed 12. Combined python -m pytest -q tests/unit --cov=autoheal --cov-report=term-missing --cov-fail-under=90 passed 52 in 2.91 s, 475/482 statements (98.55%). Ruff lint and format, strict mypy on 20 files and pip check passed. No Docker or integration runs in this stage.

# Earlier Phase 2 local verification

- Python 3.11.9 imports succeeded. pip check found no broken requirements. Windows sandbox network access initially failed. Authorized pip resolved the pinned additions. A no-build-isolation refresh lacked wheel. Standard isolated editable installation succeeded.
- python -m pytest -q tests/unit --cov=autoheal --cov-report=term-missing --cov-fail-under=90 passed 46 tests in 2.34 s (40 existing, 6 new). 458 of 470 statements covered, 97.45%. Missing CLI entry and error paths. Database unit coverage uses mocks and offline construction only.
- Synthetic tests include 300 deterministic events and two independent 12-row publications with matching CSV hashes and version. These are temporary test fixtures only.
- python -m pytest -q tests/integration -rs skipped one PostgreSQL test because available RAM was below 1536 MiB. No container started. No 10,000-row run, preview or full-scale reproducibility evidence.
- docker compose config --quiet succeeded. Alembic upgrade head --sql and downgrade p2_initial:base --sql rendered offline. No live migration executed.
- Ruff fixed import ordering. python -m ruff check . and python -m ruff format --check . passed. Strict python -m mypy passed 20 files after correcting the scalar Boolean return and heterogeneous fixture annotation.

# Phase 1 verification

Local Windows, CPython 3.11.9, editable autoheal-ml 0.1.0. Commands from the repository root follow.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -m pip check
& $py -c "import autoheal; print(autoheal.__version__)"
& $py -m pytest -q --cov=autoheal --cov-report=term-missing --cov-fail-under=90 --tb=short
& $py -m ruff check .
& $py -m ruff format --check .
& $py -m mypy
```

- pip check reported no broken requirements. Import returned 0.1.0.
- Pytest passed 40 tests in 1.26 seconds. Coverage measured 196 statements, zero missed (100%). Config 55, logging 44, reproducibility 37, resources 59 and package version 1.
- Ruff lint passed. Format check reported 12 files already formatted. Strict mypy found no issues in 10 source files.
- The combined import and live probe used load_settings(), inspect_resources with measure_cpu=True and evaluate for training. It observed 867,950,592 available RAM bytes and 113,427,279,872 free disk bytes. RAM below 1536 MiB blocked eligibility. No job ran.
- The sandbox blocked PyPI. A permitted plain-text pip preview replaced a Windows encoding failure in JSON output. Editable installation succeeded with a setuptools beta configuration warning.
- Ruff fixed eight initial findings. First run passed 39 tests with 99.49% coverage. Added recursive metadata coverage. Strict typing caught a settings test constructor argument and missing optional measurement types. The test now exercises template variables through the public loader and measurements have explicit nullable types. Checks above passed after corrections.
- Hosted GitHub Actions, Linux, independent clean installation and actual training limits were not tested. No later-phase services were started.
