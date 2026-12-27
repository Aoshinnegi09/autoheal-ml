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

## 2026-12-24 — Linux Phase 3 local ingestion

- Initial suite passed 81 cases. Added published generator bundle and outcome Parquet limit tests. Final `.venv/bin/python -B -m pytest tests/unit -q --tb=short -p no:cacheprovider --cov=autoheal --cov-report=term-missing --cov-fail-under=90` passed 83 tests in 2.27 s, 814/824 measured statements (98.79%). Coverage output went to /tmp. Ingestion covered 339/342 statements.
- Initial Ruff diagnostics on new code included import ordering, compact statements and generator delegation. Fixed and formatted. Final `ruff check .`, `ruff format --check .` (32 files), `mypy --strict --no-incremental --cache-dir=/dev/null src tests migrations` (25 files), `pip --no-cache-dir check` and `git diff --check` passed. An earlier pip check disabled its unwritable cache automatically.
- Sequential CPU runs with single-thread numerical limits. Linux available RAM was 2,610 MiB before the final tests and 2,607 MiB before static checks. No fresh Windows reading was supplied for this local batch. Hosted CI, PostgreSQL, migrations, durable recovery and production workload tests were not executed.

## Day 1 batch 2 — Linux Python 3.11.18

With the existing .venv interpreter, one numerical thread and temporary coverage output:

- `python -m pytest tests/unit/test_features.py tests/unit/test_ingestion.py -q` passed 41.
- `python -m pytest tests/unit -q --cov=autoheal --cov-report=term-missing --cov-fail-under=90`
  passed 93, up from 83. Statement coverage reached 98.71% (1,222 of 1,238).
- `python -m ruff check .`, `python -m ruff format --check .`,
  `python -m mypy --strict --no-incremental --cache-dir=/dev/null src tests migrations`,
  `python -m pip check` and `git diff --check` passed. Pip disabled an unwritable cache.
- Initial fixture timestamps were rejected. JSON-mode serialization fixed the fixture.
  Resolved strict typing failures in the test guard and assertions. No ingestion rules changed.
- Seed 42 rolling oracle checked 70 deliveries across both entities and all seven windows.
  Tests exercised four gate states, substituted targets, source tampering, revision timing,
  forbidden columns, sealed lookup denial and source-batch invariance.

Bounded temporary smoke used synthetic Parameters(count=500, batch=50), day edges
0/18/21/24/27/31/35 relative to 2025-01-01 UTC, cutoffs at slice ends, 12-hour maturity
and the training end simulation clock. Generation, training CSV evidence ingestion, replay,
admission and profiling took 1.544 s. RSS snapshots 45.68 and 152.68 MiB include library
loading. Linux available RAM was 2,613 MiB and disk 974,162 MiB. No peak or throughput claim.

500 vectors with 193 features each. Training extracts accepted 300 events and 263 outcomes
with zero duplicates or rejections. 161 accounts, 94 merchants, 54% cold accounts by row.
Median 23,948.5 paise, p95 233,559. 29 pending, 10 immature, 259 eligible negatives and
2 eligible positives. Coverage 87%, fraud prevalence 0.766% of eligible rows.
INSUFFICIENT_DATA for positive support below five. No training, live serving, database,
Docker, migration or sealed evaluation tests executed.

## Day 1 batch 3 and Day 2 foundation

Linux CPython 3.11.18, NumPy 2.4.6, x86-64, one numerical thread, sequential jobs.
The 1,500-event pilot peaked at 166.68 MiB. Every evaluation slice lacked class support.
The two primary runs used 10,000 seed-42 events, 300 accounts, 100 merchants, 500-row
batches and 193 features. Both accepted all 10,000 transactions and 8,899 supplied open
outcomes with zero conflicts, duplicates or rejections. Sealed count 652. Dataset digest
`33286b7cf6368e6a93a921711b288604e63cdd41651f8a98ea4974fa5325b29a`.
Training admission PASS with 4,954/5,940 eligible (83.40%).

| Stage | Positive | Negative | Pending after maturity | Immature |
|---|---:|---:|---:|---:|
| Training | 135 | 4819 | 730 | 256 |
| Validation | 22 | 744 | 416 | 190 |
| Calibration | 6 | 247 | 157 | 230 |
| Threshold | 8 | 316 | 208 | 222 |
| Promotion support only | 5 | 247 | 171 | 219 |

| Fold | Train positive/negative/excluded | Evaluation positive/negative/excluded | Status |
|---|---|---|---|
| Day 10 to 14 | 63/2459/723 | 31/699/638 | Insufficient training coverage |
| Day 14 to 18 | 106/3615/892 | 13/672/642 | Evaluated |
| Day 18 to 22 | 135/4819/986 | 22/744/606 | Evaluated |

Run 1 (pilot-_s_56k9w) used 2.387 s for features, 7.662 s through support checks,
12.423 s total and 390.86 MiB peak Linux process RSS. Run 2 (pilot-ogamermb) used
2.466 s, 7.655 s, 21.334 s and 401.08 MiB respectively. Feature time is included in
processing. Linux available RAM at admission was 2,588 and 2,556 MiB respectively.
The prior and plain logistic metrics reproduced exactly across both evaluated folds.
All 20 completed model file checksums matched. The 14 v2 bundles also passed metadata checks.
Balanced logistic failed convergence at both budgets. Its scores are diagnostic only.

Validation at score ≥0.5. B means balanced. Times include transforms. Warm columns
give median/p95 milliseconds over 20 calls after one warmup. Confusion order TN/FP/FN/TP.

| Run | Split day | Model | Accuracy | Precision | Recall | F1 | AP | ROC-AUC | Confusion | Fit s | Full prediction ms | Warm 1 | Warm 64 |
|---|---:|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|
| 1 | 14 | logistic | 0.9810 | — | 0.0000 | 0.0000 | 0.0282 | 0.4716 | 672/0/13/0 | 0.5507 | 45.95 | 0.093/0.112 | 3.755/3.883 |
| 1 | 14 | logistic B | 0.5606 | 0.0200 | 0.4615 | 0.0383 | 0.0342 | 0.5402 | 378/294/7/6 | 0.573 | 46.47 | 0.091/0.115 | 3.769/3.885 |
| 1 | 14 | prior | 0.9810 | — | 0.0000 | 0.0000 | 0.0190 | 0.5000 | 672/0/13/0 | 0.4876 | 51.48 | 0.115/0.168 | 4.081/4.301 |
| 1 | 18 | logistic | 0.9713 | — | 0.0000 | 0.0000 | 0.0397 | 0.6140 | 744/0/22/0 | 0.7221 | 53.9 | 0.093/0.113 | 4.496/6.381 |
| 1 | 18 | logistic B | 0.6736 | 0.0250 | 0.2727 | 0.0458 | 0.0318 | 0.5416 | 510/234/16/6 | 0.8115 | 53.79 | 0.093/0.119 | 3.867/4.031 |
| 1 | 18 | prior | 0.9713 | — | 0.0000 | 0.0000 | 0.0287 | 0.5000 | 744/0/22/0 | 0.7297 | 50.65 | 0.093/0.120 | 3.852/4.176 |
| 2 | 14 | forest | 0.9810 | — | 0.0000 | 0.0000 | 0.0324 | 0.5198 | 672/0/13/0 | 0.9012 | 50.53 | 0.086/0.105 | 4.082/4.349 |
| 2 | 14 | forest B | 0.8015 | 0.0305 | 0.3077 | 0.0556 | 0.0230 | 0.5095 | 545/127/9/4 | 0.8736 | 57.17 | 0.092/0.155 | 4.287/4.710 |
| 2 | 14 | isolation | 0.8380 | 0.0377 | 0.3077 | 0.0672 | 0.0376 | 0.6433 | 570/102/9/4 | 0.5148 | 49.33 | 0.089/0.105 | 5.248/5.741 |
| 2 | 14 | logistic | 0.9810 | — | 0.0000 | 0.0000 | 0.0282 | 0.4716 | 672/0/13/0 | 0.5538 | 45.12 | 0.095/0.118 | 3.742/4.129 |
| 2 | 14 | logistic B | 0.5708 | 0.0205 | 0.4615 | 0.0392 | 0.0337 | 0.5481 | 385/287/7/6 | 0.655 | 45.77 | 0.091/0.113 | 3.667/3.798 |
| 2 | 14 | prior | 0.9810 | — | 0.0000 | 0.0000 | 0.0190 | 0.5000 | 672/0/13/0 | 0.5633 | 43.79 | 0.095/0.132 | 3.718/3.850 |
| 2 | 14 | tree | 0.9810 | — | 0.0000 | 0.0000 | 0.0166 | 0.4187 | 672/0/13/0 | 0.7186 | 49.48 | 0.085/0.120 | 3.910/5.793 |
| 2 | 18 | forest | 0.9713 | — | 0.0000 | 0.0000 | 0.0389 | 0.4758 | 744/0/22/0 | 1.2241 | 58.2 | 0.087/0.111 | 4.398/4.677 |
| 2 | 18 | forest B | 0.9334 | 0.0000 | 0.0000 | 0.0000 | 0.0336 | 0.5780 | 715/29/22/0 | 1.1642 | 63.5 | 0.084/0.098 | 4.085/4.241 |
| 2 | 18 | isolation | 0.8943 | 0.0462 | 0.1364 | 0.0690 | 0.0392 | 0.5905 | 682/62/19/3 | 0.6848 | 57.36 | 0.090/0.102 | 4.363/4.704 |
| 2 | 18 | logistic | 0.9713 | — | 0.0000 | 0.0000 | 0.0397 | 0.6140 | 744/0/22/0 | 0.7712 | 53.76 | 0.092/0.114 | 3.851/4.183 |
| 2 | 18 | logistic B | 0.7010 | 0.0274 | 0.2727 | 0.0498 | 0.0324 | 0.5392 | 531/213/16/6 | 0.9788 | 52.65 | 0.096/0.125 | 3.738/4.111 |
| 2 | 18 | prior | 0.9713 | — | 0.0000 | 0.0000 | 0.0287 | 0.5000 | 744/0/22/0 | 0.6945 | 50.94 | 0.093/0.106 | 3.713/4.043 |
| 2 | 18 | tree | 0.9713 | — | 0.0000 | 0.0000 | 0.0649 | 0.5272 | 744/0/22/0 | 1.0011 | 49.38 | 0.077/0.088 | 4.356/4.733 |

Threshold slice of 324 eligible observations. Plain logistic at 0.044286838787051926
captured 2/8 frauds with 25 alerts (₹3,165 assumed cost). Isolation at 0.49413748638907745
captured 3/8 with 30 alerts (₹2,695). Prior, tree and both forests were infeasible.
Balanced logistic was excluded. No promotion scores or sealed labels were used.

The initial forest fixture exposed a weighted leaf probability just above one.
Computing total mass from the two class masses fixed it. Corrected type annotations
for replay and malformed payload tests. Final verification through the Linux venv:

- `python -m pytest tests/unit/test_ml.py -q` passed 11 tests.
- `python -m pytest tests/unit -q --cov=autoheal --cov-report=term-missing --cov-fail-under=90`
  passed 104 tests with 97.91% coverage (1,731 of 1,768 statements).
- Ruff check and format verification passed. Strict mypy passed 39 files under
  src, tests and migrations. Pip check passed with a cache-permission warning.
  Git whitespace verification passed. No database, Docker or installation work ran.

### Prompt 56 continuation — retained validation replay

Host RAM 1,557 MiB and disk 104,970 MiB were supplied manually. Linux RAM 2,545 MiB
and disk 973,794 MiB before replay. Peak replay process RSS 92.63 MiB. No refitting.
Direct CSV string validation initially rejected integer fields. Reused the ingestion
parser and verified source, dataset, validation vector and model digests. All six
converged outer models reproduced their saved validation metrics exactly.

766 eligible validation rows, 251 accounts, 22 positives. Paired account percentile
bootstrap against prior, 1,000 valid draws each, seed 42. Exploratory 95% intervals.

| Candidate | AP difference | Lower | Upper |
|---|---:|---:|---:|
| Decision tree | 0.036183 | -0.000616 | 0.168656 |
| Random forest | 0.010227 | -0.004206 | 0.084074 |
| Balanced random forest | 0.004890 | -0.000262 | 0.020037 |
| Logistic | 0.010956 | 0.001781 | 0.033779 |
| Isolation | 0.010479 | 0.001451 | 0.043021 |

Retained local output in runs/pilot-ogamermb/validation-ap-account-42.json.
The previous commands passed 16 ML tests and 109 total with 97.87% coverage.
Ruff lint and format, strict mypy (40 files), pip check and git diff --check passed.

## Day 2 batch 1 — independent ML verification

Linux CPython 3.11.18 x86-64 with NumPy 2.4.6. The four release-specific PyPI JSON
responses showed no listed vulnerabilities or yanked selections. This is a point-in-time
check. Verified compatible tags, SHA-256 and ZIP integrity. A no-index dry run constrained
by the existing 39 distributions selected exactly four additions. Offline installation
used --only-binary, --require-hashes and the isolated wheelhouse. Both OpenBLAS pools
and OpenMP reported one thread. All previous versions remained unchanged. Rebuilt
editable metadata in 3.477 s with the previously verified isolated setuptools 84.2.1
wheel and --no-deps. Bootstrap setuptools remained 79.0.1. Final 43 distributions.

Verified Linux wheel pins and SHA-256 digests

```text
scikit-learn==1.8.0 --hash=sha256:ada8121bcb4dac28d930febc791a69f7cb1673c8495e5eee274190b73a4559c1
scipy==1.17.1 --hash=sha256:43af8d1f3bea642559019edfe64e9b11192a8978efbd1539d7bc2aaa23d92de4
joblib==1.5.3 --hash=sha256:5fc3c5039fc5ca8c0276333a188bbd59d6b7ab37fe6632daa76bc7f9ec18e713
threadpoolctl==3.6.0 --hash=sha256:43a0b8fd5a2928500110039e43a5eed8480b918967083ea48dc3ab9f13c4a7fb
```

The first parity test found 58 incorrect scaled values on 29 fixture rows. Constant
weekday sine and cosine had spurious variance. Added a roundoff guard. Scaling parity
uses absolute and relative tolerances 1e-10. Logistic probabilities use 2e-4 absolute
and relative tolerance, centered finite differences 1e-7 absolute and metric comparisons
1e-12 absolute on the fixture. Tree midpoint and left endpoint differed at an unseen
1.25 between training values 1 and 2. Training leaf predictions matched.
A calibration test variable naming conflict was fixed after strict type checking.

The original dataset and source digests matched. Training gate PASS. Inner day 10
coverage remained insufficient. Day 14 had 3,721 training examples and 13/685
validation positives. Day 18 had 4,954 training examples and 22/766 validation positives.
Results in runs/comparison-1uycwemr. All 29 run/admission checksums matched.
Single thread, exclusive lock, Windows RAM 2,636 MiB and disk 104,597 MiB. Linux
RAM 2,553 MiB and disk 973,552 MiB. Total 34.854 s and peak process RSS 496.23 MiB.
Fit and prediction times include transforms. RSS is a process snapshot per trial.
The first library fit includes lazy imports. Solver metadata and cohort identity were
made more explicit after the benchmark. The measured library logistic solver used
L-BFGS throughout. NumPy gradient and Newton runs use 200 steps maximum.

| Split/model | Raw/kept | Missing % | Train AP | Eval AP | ROC-AUC | Precision | Recall | F1 | TN/FP/FN/TP | Fit ms | Predict ms | RSS MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| inner account | 104/143 | 16.18 | 0.07181 | 0.04507 | 0.56788 | — | 0.0 | 0.0 | 672/0/13/0 | 286.89 | 48.42 | 460.64 |
| inner anomaly | 193/269 | 16.17 | 0.03002 | 0.04754 | 0.60199 | 0.02817 | 0.15385 | 0.04762 | 603/69/11/2 | 403.2 | 50.15 | 443.2 |
| inner bag | 193/269 | 16.17 | 0.17118 | 0.02555 | 0.48157 | — | 0.0 | 0.0 | 672/0/13/0 | 395.44 | 49.97 | 443.2 |
| inner balanced | 193/269 | 16.17 | 0.07654 | 0.03272 | 0.55185 | 0.01954 | 0.46154 | 0.0375 | 371/301/7/6 | 367.71 | 52.86 | 464.15 |
| inner basic | 16/19 | 0.0 | 0.04394 | 0.03043 | 0.59581 | — | 0.0 | 0.0 | 672/0/13/0 | 218.88 | 41.61 | 443.08 |
| inner forest | 193/269 | 16.17 | 0.27973 | 0.04346 | 0.52404 | — | 0.0 | 0.0 | 672/0/13/0 | 380.7 | 54.32 | 442.88 |
| inner isolation | 193/269 | 16.17 | 0.03252 | 0.04185 | 0.63055 | 0.02941 | 0.15385 | 0.04938 | 606/66/11/2 | 360.85 | 53.24 | 443.03 |
| inner logistic | 193/269 | 16.17 | 0.08544 | 0.02826 | 0.47138 | — | 0.0 | 0.0 | 672/0/13/0 | 343.12 | 49.82 | 464.08 |
| inner merchant | 190/265 | 16.22 | 0.08491 | 0.0297 | 0.46406 | — | 0.0 | 0.0 | 672/0/13/0 | 528.77 | 67.27 | 464.48 |
| inner prior | 193/269 | 16.17 | 0.02849 | 0.01898 | 0.5 | — | 0.0 | 0.0 | 672/0/13/0 | 994.47 | 48.16 | 461.15 |
| inner shallow | 193/269 | 16.17 | 0.04169 | 0.01766 | 0.42617 | 0.01383 | 0.53846 | 0.02697 | 173/499/6/7 | 476.64 | 49.83 | 443.15 |
| inner tree | 193/269 | 16.17 | 0.10061 | 0.01657 | 0.41867 | — | 0.0 | 0.0 | 672/0/13/0 | 407.5 | 58.22 | 442.75 |
| inner weaker_l2 | 193/269 | 16.17 | 0.10784 | 0.02795 | 0.5364 | — | 0.0 | 0.0 | 672/0/13/0 | 432.65 | 68.74 | 454.12 |
| inner weighted_forest | 193/269 | 16.17 | 0.26758 | 0.09278 | 0.43527 | 0.01031 | 0.07692 | 0.01818 | 576/96/12/1 | 389.27 | 54.72 | 442.88 |
| outer account | 104/143 | 15.73 | 0.05977 | 0.03893 | 0.58144 | — | 0.0 | 0.0 | 744/0/22/0 | 395.3 | 54.27 | 466.99 |
| outer balanced | 193/269 | 15.81 | 0.07296 | 0.03341 | 0.5515 | 0.03333 | 0.36364 | 0.06107 | 512/232/14/8 | 564.22 | 54.02 | 460.03 |
| outer basic | 16/19 | 0.0 | 0.04456 | 0.05888 | 0.63942 | — | 0.0 | 0.0 | 744/0/22/0 | 268.93 | 45.44 | 443.59 |
| outer forest | 193/269 | 15.81 | 0.17282 | 0.04297 | 0.54787 | — | 0.0 | 0.0 | 744/0/22/0 | 466.19 | 53.88 | 443.53 |
| outer isolation | 193/269 | 15.81 | 0.03278 | 0.03767 | 0.60099 | 0.04082 | 0.18182 | 0.06667 | 650/94/18/4 | 411.6 | 59.09 | 443.54 |
| outer logistic | 193/269 | 15.81 | 0.07428 | 0.03959 | 0.61351 | — | 0.0 | 0.0 | 744/0/22/0 | 477.88 | 59.92 | 460.02 |
| outer merchant | 190/265 | 15.87 | 0.0746 | 0.03834 | 0.60429 | — | 0.0 | 0.0 | 744/0/22/0 | 445.17 | 54.34 | 459.94 |
| outer prior | 193/269 | 15.81 | 0.02725 | 0.02872 | 0.5 | — | 0.0 | 0.0 | 744/0/22/0 | 414.39 | 55.09 | 459.71 |
| outer tree | 193/269 | 15.81 | 0.1022 | 0.0649 | 0.52725 | — | 0.0 | 0.0 | 744/0/22/0 | 555.86 | 56.78 | 443.53 |
| outer weighted_forest | 193/269 | 15.81 | 0.27334 | 0.02866 | 0.48418 | 0.0 | 0.0 | 0.0 | 722/22/22/0 | 505.49 | 63.24 | 443.54 |
| numpy-balanced-gradient | 193/388 | 15.81 | 0.07122 | 0.03245 | 0.53916 | 0.0274 | 0.27273 | 0.04979 | 531/213/16/6 | 1181.5 | 48.47 | 470.25 |
| numpy-balanced-newton | 193/388 | 15.81 | 0.07296 | 0.03341 | 0.5515 | 0.03333 | 0.36364 | 0.06107 | 512/232/14/8 | 830.94 | 49.63 | 470.25 |
| numpy-logistic-gradient | 193/388 | 15.81 | 0.0742 | 0.03968 | 0.614 | — | 0.0 | 0.0 | 744/0/22/0 | 873.08 | 47.65 | 470.25 |
| numpy-logistic-newton | 193/388 | 15.81 | 0.07428 | 0.03959 | 0.61351 | — | 0.0 | 0.0 | 744/0/22/0 | 800.05 | 49.09 | 470.23 |

Default score cutoff 0.5. Dash means no predicted positives. Inner variants used
L2 0.01, balanced depth 3 with leaf 50, 20 forest trees with depth 4 and leaf 35,
or 20 isolation trees. The extra 100× positive-weight logistic inner trial converged
with AP 0.03417 and matrix 173/499/2/11. No outer tuning. Balanced NumPy gradient
ended at loss 0.632972 and norm 0.01287 (unconverged). Newton reached 0.623893 and
0.00000261 in five updates. L-BFGS took 95 iterations. Both converged implementations
had AP 0.03341 and ROC-AUC 0.55150.

Threshold slice, eight positives and 316 negatives. No alerts cost ₹4,000 and violate
minimum recall. Same costs and constraints as Day 1. Prior, tree and balanced forest
infeasible. Balanced logistic and isolation defaults exceed capacity.

| Model | Default cost INR | Selected cutoff | Selected matrix TN/FP/FN/TP | Selected cost INR |
|---|---:|---:|---|---:|
| Logistic | 4000 | 0.044199 | 293/23/6/2 | 3165 |
| Balanced logistic | 2715 | 0.744973 | 310/6/7/1 | 3544 |
| Forest | 4000 | 0.043845 | 288/28/7/1 | 3698 |
| Isolation | 3375 | 0.595597 | 309/7/7/1 | 3551 |

Diagnostics in runs/diagnostic-_mcjffm9 took 10.66 s and peaked at 481.02 MiB.
Two constants, two near constants, 30 columns over 50% missing, 278 highly correlated
pairs and no direct numeric target or complement matches. In training, 12.02% of rows
had a prior account event in five minutes, versus 12.76% in validation. Night prevalence
among known mature labels was 36/966 versus 99/3988 outside night. Calendar, amount and
behavior are incomplete proxies for randomized generator mechanisms. No hidden inputs
were supplied. Three account-family shuffles increased validation AP by 0.0033–0.0201.
No causal conclusion follows. Review raw fold records for uncertainty and coefficients.

Linux venv verification passed 28 ML tests and 121 total unit tests with 94.96% coverage.
Ruff check and format, strict mypy (44 files), pip check and Git whitespace passed.

## Day 2 batch 2 — offline and in-memory persistence

- `python -m pytest tests/unit/test_persistence.py -q` passed 17 tests. The harness uses
  SQLite in memory and SQLAlchemy. It exercises identical and conflicting keys, retries
  after missing parents, reverse-order revisions, UTC cutoffs, multiline CSV, cross-row-group
  Parquet, stale leases, lost ownership, interrupted resume, acknowledgement loss, rollback
  after lineage insertion, corrupt receipts, changed sources, snapshot parity, exclusion
  of promotion and sealed members, invalid lifecycle transitions and dummy private input.
- The first failure injection exposed an autoflush during the status change. Reading
  database time before changing ownership fixed the transient constraint violation.
  A later snapshot test caught checksum variable reuse across pages. Source and payload
  digests now have separate variables.
- `python -m alembic history` and `heads` reported one linear head p4_lineage.
  `upgrade p2_initial:head --sql` emitted eight new tables and four indexes. Reviewed
  foreign keys, checks, timezone types and revision changes. No Phase 2 table alteration
  or cascade. `downgrade head:p2_initial --sql` emitted eight reverse-order drops without
  executing them. Original migration unchanged. Integration tests were extended, not run.
- The Linux unit suite passed 138 tests at 94.65% statement coverage (2,616/2,764).
  Ruff lint and format, strict mypy over 52 files, pip check and Git whitespace passed.
  Pip reported an unwritable cache. Numerical threads were limited to one.
- Read-only discovery found WSL NAT, Windows Docker CLI 29.10.1, unavailable Linux
  engine pipe and TCP refusal on WSL 127.0.0.1 port 55432. No credentials, authenticated
  SQL, new databases on a server, service starts, persistent writes or ML runs.

### 57A — Offline verification and read-only diagnostics

- .venv/bin/python -m pytest tests/unit -q --tb=short -p no:cacheprovider --cov=autoheal --cov-report=term --cov-fail-under=90
  yielded 141 passes in 25.70 s and 94.66% coverage. Focused persistence run before
  the final shared verifier change yielded 20 passes.
- .venv/bin/python -m mypy --strict --no-incremental --cache-dir=/dev/null src tests migrations
  passed for 54 files. No PostgreSQL integration tests or live migrations executed.
- Docker Desktop 29.10.1 linux/amd64 restored. Dedicated container, image index,
  manifest, project, mount, bridge and loopback mapping matched expected identifiers.
  Windows listener count on 55432 was zero. Last 60 log lines included 13 NOT NULL
  errors, no fatal or panic markers, and ended at 10:47:11 UTC on 2026-12-22.
  Docker recorded exit 255 at 16:49:46 UTC with OOMKilled false. Cause unknown.

## Prompt 57 FAST — Linux Python 3.11.18

Windows host readings supplied before installation were 1673 MiB available RAM and
101474 MiB free disk. Linux reported 2283 MiB RAM and 973565 MiB free disk before
acquisition and 2215 MiB RAM and 973571 MiB free disk before regression.
All numerical workers were limited to one thread.

- Verified nine official universal wheels against metadata, disk SHA-256, ZIP integrity,
  names, versions and applicable dependency requirements. Offline pip dry run and install
  used --no-index --no-deps --require-hashes --only-binary=:all: with the retained
  /tmp/autoheal-api-ESdx5D0z wheel directory. Installation reports matched local origins.
  Inventory comparison found only the nine additions. pip check found no broken requirements.
- First focused ASGI suite inside the sandbox yielded 3 passes and 2 timeout failures.
  Outside it the identical suite passed 5/5. Added recovery, journal and launcher tests.
- .venv/bin/python -m pytest tests/unit -q --tb=short -p no:cacheprovider --cov=autoheal --cov-report=term-missing --cov-fail-under=90
  passed 149 tests in 15.26 seconds outside the sandbox. Statement coverage was
  94.74% (3520 statements, 185 missed). No integration suite ran.
- .venv/bin/python -m mypy --cache-dir=/tmp/ah57-mypy src tests migrations
  passed strict project settings for 63 files. Ruff check and format check passed
  across the repository (71 formatted files). git diff --check passed.
- Alembic heads reported only p6_backend. Unit tests generated offline SQL in both
  directions. The PostgreSQL journal test used a mock session only.
- In-process lifespan, OpenAPI (16 paths, 17 operations) and Uvicorn argument binding
  succeeded. No server listener started. The runbook transaction scored
  0.6697628074417593 and was flagged at 0.5. On 40 synthetic validation examples
  the demo measured AP 1.0, ROC-AUC 1.0 and Brier 0.094689. These values describe
  a small amount-driven fixture and provide no evidence of production suitability.

## Prompt 58 FAST — Isolated simulation and regression

Windows supplied 2140 MiB available RAM and 101470 MiB free disk. Linux showed
2271 MiB available and 973571 MiB free at the final simulation command group.
Used one numerical thread, Python 3.11.18, seed 58 and no live services.

- Initial noon C run yielded reference recall 0, AP 1.0 and cost 296.875 paise/event.
  Current AP dropped to 0.183437 but cost reached only 312.5. The 50-paise increase
  gate correctly prevented retraining. Rebuilt the controlled fixture at midnight
  within the existing demo training hours. No gate was relaxed. Later required
  acceptable baseline recall and FPR, channel support and a recall interval.
- /usr/bin/time -f 'rss %M elapsed %e' .venv/bin/python -m autoheal.monitoring --demo --windows-ram-mib 2140 --windows-disk-mib 101470
  ran six scenarios in 7.92 seconds. Peak process RSS 156752 KiB. See
  [measured summaries](docs/monitoring-results.json). The first aligned comparison
  rejected F on six gates. Final comparison rejected F on eight after adding
  channel and recall-interval gates. C passed all 15.
- A no alert. B channel JS 1 bit, no retraining. C recovered. D quarantined seven
  invalid amounts per affected window and blocked. E had 64 pending per window.
  F retained the incumbent. Five incidents, one verification success, one rejection,
  one blocked recovery, no alerts on A and no unnecessary training on controls.
- C AP 1.0 to 0.183437 to 1.0. Recall 0.894737 to 0 to 0.838710. Cost per event
  31.25 to 339.0625 to 50 paise. Paired 100-event holdout cost 336 versus 10.
  Later verification used another 100 events. Simulated detection delay 5400 s,
  initial investigation delay 0 s, recovery 2419200 s. Training 13.40 ms and
  candidate evaluation 175.60 ms wall time.
- Focused non-HTTP run passed 10 tests. First full run passed 160 at 94.32%.
  Added CLI, invalid-reference, stale, immature and interrupted-training checks.
  Final run used WINDOWS_RAM_MIB=2140 WINDOWS_DISK_MIB=101470 with
  .venv/bin/python -m pytest tests/unit -q --tb=short -p no:cacheprovider --cov=autoheal --cov-report=term-missing --cov-fail-under=90
  outside the sandbox for ASGI support. 163 passed in 54.78 seconds. 95.08%
  statement coverage (4210 statements, 207 missed).
- Ruff check and format check passed (82 files). Strict mypy passed for 72 files.
  pip check passed, all 49 applicable lock constraints matched, git diff --check
  passed and OpenAPI showed 32 operations on 31 paths. No integration suite,
  network service, Docker command, database access or migration execution.

## Prompt 59 FAST — Release lab v1

Fresh Windows RAM 1917 MiB and C drive 101464 MiB. Linux RAM 2250 MiB and free
disk 973562 MiB before the final scenario run. Single-thread numerical processing
and sequential cohorts. [Recorded release evidence](docs/release-results-v1.json).

- Seed 59 passed shadow but spent 58.82 paise/event on the first canary, above
  56.25. Additional fixed G seeds 60 and 62 verified recovery. Seed 61 failed
  shadow at 58.33 paise/event. Retained all four results. No gate was relaxed.
- /usr/bin/time -f 'Peak %M KiB elapsed %e' .venv/bin/python -m autoheal.release --demo --windows-ram-mib 1917 --windows-disk-mib 101464
  measured 24.12 s and 159116 KiB peak process RSS across G–M, default seed 60.
  G verified activation, H aborted canary, I verified rollback, J rejected the
  corrupted challenger, K held, L stopped with manual intervention and M verified
  one rollback after two injected interruptions. I exposed 120 events, restored
  in 12.11 ms wall time, then verified 120 later outcomes. Cost decreased from
  328.33 to 33.33 paise/event across these two cohorts.
- Initial focused tests had one wrong assertion that treated 120 failed shadow
  attempts as zero attempts. The corrected test requires 120 attempts, zero valid
  challenger scores, zero child exposure and all 120 incumbent outcomes. A second
  test retained an unsuitable fallback and verified the unresolved state. Both passed.
- WINDOWS_RAM_MIB=1917 WINDOWS_DISK_MIB=101464 .venv/bin/python -m pytest tests/unit -q --tb=short -p no:cacheprovider --cov=autoheal --cov-report=term-missing --cov-fail-under=90
  passed 174 tests including A–M in 108.05 s under the working ASGI test conditions
  outside the sandbox. Statement coverage 95.20% (4830 statements, 232 missed).
- Ruff check and format check passed across 92 files. Strict mypy passed 80 files.
  pip check passed and 49 applicable lock pins matched. OpenAPI showed 47 operations
  across 46 paths. git diff --check passed. docs/monitoring-results.json retained
  SHA-256 b4f2c6111c85cef1dd1580479406bbb7c4572b0f6b86079f16293959c2d43562.
  No integration database, network service, Docker startup or migration execution.

## Prompt 60 · frontend

- Node 24.24.0 Linux x64 matched the official SHA-256. npm 11.21.3 resolved 20
  direct pins under strict engines and peers. Lock v3 had 213 registry entries
  with SHA-512 and six nested dependencies bundled in the optional WASM archive.
  The optional fsevents install hook is Darwin-only. npm audit reported 0 issues.
  npm ci --ignore-scripts --no-audit added 147 packages. npm ls --all passed.
- Initial tsc found optional gate keys and a recursive validator annotation.
  Initial Vitest had 7 passes and 3 failures. Added a test-only jsdom dialog
  shim and disambiguated repeated state text. Corrected button types, form
  association, hook stability and CSS import syntax.
- In frontend, npm run check passed. npm test passed 10/10 in 3.05 s with one
  worker (278020 KiB maximum RSS). Tests cover recorded navigation, canary and
  cutoff evidence, empty events, drawer interaction, numeric and money handling,
  401 cancellation, deduplication, write retry prevention, malformed responses,
  payload limits and an authenticated read-only fixture. npm run build passed in
  1.23 s (401560 KiB maximum RSS). Client JS 851.63 kB, gzip 237.75 kB. Vite
  reported module directive warnings. These checks do not establish visual fidelity.
- Biome check --write src vite.config.ts completed with zero errors, six warnings
  and 32 informational findings. The separate npm run lint invocation was blocked
  by the host guard. git diff --check passed. Monitoring JSON retained SHA-256
  b4f2c6111c85cef1dd1580479406bbb7c4572b0f6b86079f16293959c2d43562.
- Windows available RAM dropped to 1085 MiB and later 1227 MiB. The guarded
  regression command stopped before pytest, Ruff, mypy and pip check. No live
  sockets, Chrome inspection or screenshots. The previous 174 tests and 95.20%
  coverage are historical. The new authenticated status assertions remain unrun.

## Prompt 61A · connection diagnosis

With the user's existing 5173 listener, 8000 refused connections and Vite
returned HTTP 502 text/plain on /health/live, /health/ready, /api/v1/system/status
and /api/v1/simulations. The first request in connect is system/status.
The old client mapped 502 and invalid JSON to the same display string.

A separate real Uvicorn demo with disposable in-memory grants passed direct
and proxied health, readiness, status, models, experiments, simulations,
predictions, metrics summary and data quality. Missing, invalid and expired
credentials returned 401 on both ports. A POST through Vite was visible in
direct prediction history. The writable demo returned expected 404 JSON for
monitoring summary and performance before evaluation. Existing Windows Chrome
in a disposable profile connected through Vite, displayed incumbent and experiment,
scored a synthetic transaction, signed out and switched back to recorded I.
The temporary service shut down after the checks. No clipboard access.

The first backend run was interrupted after seven passes because the CLI
test mocked the previous Uvicorn entry point. Updated the mock and isolated
socket binding and copy delivery. Final verification passed 8/8 with
`python -m pytest -q tests/unit/test_backend.py --tb=short`, Ruff and strict
mypy on the two changed Python files. In frontend, `npm run check`, `npm test`
(13/13), `npm run build` passed. Biome checked the three changed TS files.
The launcher passed bash syntax and occupied-port refusal checks. Existing
Vite returned 200 HTML at its root after tests. The separate monitored
scenario launch was deferred at 1352 MiB Windows RAM.

## Step 61A FAST · dashboard redesign

- Frontend verification in frontend used the existing Node 24.24.0 toolchain.
  The first pass found a JSX syntax error in the monitoring view and an
  unsupported ARIA label. The next found missing optional health metadata
  on loading and disconnected branches. Both were corrected. Reordered CSS
  rules to resolve descending specificity warnings.
- Final `npm run check` passed. `npm test` passed 26 of 26 in 6.08 s across
  two sequential, isolated files with maxWorkers 1. Peak RSS 338304 KiB.
  `node_modules/.bin/biome check --write --max-diagnostics=100 src vite.config.ts layout.cjs`
  reported no errors or warnings and 41 informational suggestions.
- `npm run build` passed in 696 ms, peak RSS 452844 KiB. Previous entry size
  was 852.54 kB (238.05 gzip). New entry 441.22 kB (123.09 gzip), lazy chart
  chunk 429.05 kB (120.56 gzip), CSS 19.48 kB (5.25 gzip). No chunk-size
  warning. Four module directive notices remain from React Router and Lucide.
  Both are client libraries in this browser-only SPA. No thresholds changed.
- `python -m pytest -q tests/unit/test_backend.py --tb=short -p no:cacheprovider`
  passed 8/8 in 3.19 s, peak RSS 113404 KiB. No coverage run in this batch.
  git diff --check passed. The two evidence SHA-256 digests remained unchanged.
  Monitoring b4f2c6111c85cef1dd1580479406bbb7c4572b0f6b86079f16293959c2d43562.
  Release 0818463b4108e28919ee2ca09c9e725df05dfc735abc0842e68984350d726f85.
- Existing Windows Chrome, disposable profile, Vite 5173, backend traffic
  blocked. Initial recorded browser pass exercised all 15 routes at 1920×1080,
  1536×864, 1440×900, 1366×768, 1280×720, 1024×768, 768×1024, 390×844 and
  360×800. Zero page/table overflows above one CSS pixel, render errors or
  API attempts. Toggled both themes and navigation, dismissed Connect with
  Escape. Reviewed desktop and mobile screenshots. Refined mobile chart ticks,
  focus handling, health card accents and lifecycle labels after this pass.
- Guards used fresh Windows and Linux checks. Windows headroom fluctuated
  below admission on multiple attempts, which stopped before execution.
  Final frontend run admitted at 1570 MiB Windows, 2011 MiB Linux and
  102214 / 972636 MiB disk respectively. Backend contracts ran separately.
- The expanded layout.cjs rerun after the final refinements was deferred at
  1468 MiB available Windows RAM. The additional A–M loop and replay jumps
  in that script do not have a browser pass in this batch. Scenario availability
  and cutoff protections were tested in Vitest.

### Step 61B — dashboard integration

- Frontend npm run check, npm test (one worker), npm run build passed. Vitest
  ran 28 tests in two files in 7.57 s, peak 335388 KiB. Bundle build 643 ms,
  peak 465280 KiB, with dependency module directive warnings. Biome checked
  15 files after formatting, 42 informational findings. No frontend coverage
  percentage measured.
- Real HTTP on temporary FastAPI port 18000 passed write and A–F, H, I, L, M.
  Peak Linux process RSS for the grouped scenario run was 165088 KiB. See
  docs/end-to-end-verification.md for scope and measurements. Authentication
  expiry and timeout checks used automated fixtures, not a 30-minute live wait.
- Real Windows Chrome via Vite preview 15173 passed the writable workflow at
  1440 × 950. Early attempts timed out and a response-count assertion was
  sensitive to outstanding traffic. Fixed the diagnostic click helper and
  measured request starts. The runner stopped before launching Chrome for I
  when Windows fell below the RAM minimum. No global host memory peak measured.
- git diff --check passed. sha256sum docs/*results*.json unchanged
  (monitoring b4f2c6111c85cef1dd1580479406bbb7c4572b0f6b86079f16293959c2d43562,
  release 0818463b4108e28919ee2ca09c9e725df05dfc735abc0842e68984350d726f85).

Backend verification resumed after admission at Windows 1687 / 101792 MiB
and Ubuntu 2522 / 972617 MiB (available RAM / free disk). With one numerical
thread, python -m pytest tests/unit -q --cov=autoheal --cov-fail-under=90
passed 174 tests with no skips or failures in 275.06 s, 369072 KiB peak RSS.
Statement coverage was 95.22% (232 missed of 4849). Ruff check and format
--check passed for src, tests, migrations and frontend/acceptance.py (81 files).
mypy --strict src tests migrations passed 80 files. pip check, npm ls --all
and git diff --check passed. No live database tests were run.

After the backend suite, Windows RAM was 1170, 1199 and 1066 MiB.
Final cleanup check showed Windows 1091 / 101758 MiB and Ubuntu 2549 /
972584 MiB. Ports 15173 and 18000 were clear. Scenario I Chrome and the
corrected responsive sweep remained blocked at this checkpoint. See
docs/end-to-end-verification.md for the partial recorded sweep.

### Step 61B FINAL — previous RAM block resolved

Sequential runs using .venv/bin/python frontend/acceptance.py with the
following arguments. Measurements in MiB give available RAM / free disk.

| Arguments | Windows | Ubuntu | Peak Linux RSS | Result |
|---|---|---|---|---|
| --browser I (backend admission) | 1950 / 101772 | 2574 / 972582 | 164856 KiB for complete run | PASS |
| --browser I (Chrome admission) | 1841 / 101772 | 2466 / 972582 | included above | PASS |
| layout | 1781 / 101772 | 2586 / 972581 | 137060 KiB | PASS |

Both commands exited zero. Chrome verified authenticated I replay and
read-only restrictions. The recorded sweep reported zero findings across
135 combinations. Temporary ports 15173 and 18000 were clear afterward.
Recorded SHA-256 values matched the earlier entries. Prior regression
results were retained. No full suite rerun or database access.

### Step 62 · offline verification

All expensive checks ran sequentially under Windows and Ubuntu admission
with numerical threads limited to one. Measurements below are MiB available
RAM / free disk. Peak RSS is the Linux process measurement from /usr/bin/time.

| Operation | Windows | Ubuntu | Evidence |
|---|---|---|---|
| Alembic SQL and API subset | 1631 / 101736 | 2186 / 972573 | alembic heads, history, upgrade head --sql, 8 backend tests passed |
| Journal contract subset | 1999 / 101721 | 2467 / 972572 | 3 passed before adding the chunk interruption case |
| Frontend | 1928 / 101720 | 2424 / 972572 | npm run check, npm test -- --maxWorkers=1, npm run build passed |
| Scenario I offline SQL checkpoint | 1619 / 101719 | 2314 / 972571 | 1 passed in 15.33 s |
| Final offline regression | 1583 / 101719 | 2313 / 972571 | 179 passed, 0 failed, 0 skipped |

- python -m pytest tests/unit -q --tb=short -p no:cacheprovider --cov=autoheal
  --cov-report=term --cov-fail-under=90 completed in 251.48 s, 389536 KiB.
  Coverage 95.05% with 248 missed statements of 5011. Offline contract
  coverage includes the interrupted second insert chunk and empty-store retry,
  conflict rollback, decision replay, corrections, corruption and release checks.
- Vitest passed 30 tests across two files, 0 failed and 0 skipped in 11.22 s,
  342000 KiB. Build took 1.22 s with 470916 KiB peak RSS and four dependency
  directive warnings. Biome formatted four changed source files with 19
  informational findings. The PostgreSQL frontend contract used test responses.
- Ruff check and format --check passed across 83 files including the browser
  runner. mypy --strict src tests migrations passed 82 files. pip check,
  npm ls --all, git diff --check and retained evidence digest comparisons passed.
  The setup command block passed bash -n. No new browser run.
- Alembic generated SQL for 12 application tables plus its version table.
  One head p6_backend. The existing offline migration tests reviewed upgrade
  and downgrade SQL. No migration was executed against PostgreSQL.
- Docker Desktop started after approval at 1938 MiB available Windows RAM.
  Only allowlisted metadata was inspected. The container matched the historical
  ID, postgres:17 image, Compose project, network, volume, 384 MiB limit and
  127.0.0.1:55432 binding. Windows then reported 721 MiB, so no container
  startup or TCP probe occurred. The owner closed Desktop. Additional admission
  blocks at 1318 and 1519 MiB deferred checks until later passing readings.
- SQLite substituted identity and lock statements for contract tests. No live
  PostgreSQL tests, real credentials, disposable database, concurrent database
  race, application process restart or container restart were exercised.
  Focused subsets are included in the full count and are not added again.

### Step 63 · research and verification

- Seed 63 pilot of 1500 events passed training admission with 720 eligible
  rows and 67 positives, 6.57 seconds and 174428 KiB peak process RSS.
  Windows / Ubuntu available RAM was 1974 / 2443 MiB.
- Each command used flock -n runs/autoheal.lock timeout 300 python -m
  autoheal.ml.research SEED runs/research-SEED.json. Each generated 4000
  development-only events. No original benchmark or protected data was loaded.
  Windows readings 1515 and 1410 MiB blocked early attempts. Admitted runs
  used Windows / Ubuntu RAM of 1576 / 2437, 2619 / 2556 and 2039 / 2542 MiB.
  Times were 16.29, 17.94 and 16.44 s with peak RSS 364500, 363168 and
  364192 KiB. All 18 inner trials and 39 outer designs completed.
- Strict mypy initially flagged two type annotations. Corrected both and
  verified an exact fixed-boost validation score digest on seed 63 after
  regeneration. See docs/research-v1/SHA256SUMS and docs/model-comparison.md.
- python -m pytest tests/unit -q --cov=autoheal --cov-fail-under=90 passed
  185 tests, zero failures and skips, 123.04 s, 453576 KiB peak RSS. Statement
  coverage 95.04% with 266 missed of 5364. Admission Windows 2153 / 101028
  and Ubuntu 2530 / 972562 MiB available RAM / disk. Ruff check and format
  passed 88 files. Strict mypy passed 87 files. pip check and npm ls passed.
- npm run check passed. npm test -- --maxWorkers=1 passed 31 tests, zero
  failures and skips, 5.54 s, 348232 KiB peak RSS. npm run build passed in
  611 ms, 469052 KiB peak RSS. Research chunk 65.85 kB gzip. Biome formatted
  changed TS files with three informational findings. Windows 2071 / 100996,
  Ubuntu 2519 / 972556 MiB available RAM / disk.
- Disposable Chrome with Vite preview port 15173 and layout.cjs --preview
  --research passed seed switching and chart checks at widths 1440, 768
  and 390. No backend requests. Windows 1960 / 100996, Ubuntu 2516 / 972551
  MiB available RAM / disk. No repeat of the full 135-case acceptance sweep.

### Step 64 · frozen evaluation
- Guarded single-thread flock and timeout 300, python -m autoheal.ml.holdout SEED runs/h64-SEED.json. Pilot 706 exposed validation-only bootstrap guard. Extracted a stage-specific helper and preserved validation checks. Pilot rerun 6.94 s / 298128 KiB. Seeds 707–709 completed in 7.70 / 7.60 / 9.95 s with 361764 / 361872 / 358236 KiB peak RSS. Windows RAM 2050 / 1911 / 1913 MiB, Ubuntu 2471 / 2467 / 2456 MiB. See docs/holdout-v1. All 18 paired scenario/seed sets executed sequentially.
- python -m pytest tests/unit/test_holdout.py tests/unit/test_release.py::test_rollback_replay -q passed 6 in 10.26 s. After annotation corrections mypy passed 92 files, Ruff check and format passed 92. pip check passed. python -m pytest tests/unit -q --cov=autoheal --cov-fail-under=90 passed 190 in 133.54 s, 94.94% coverage (286 missed of 5651), peak RSS 454700 KiB. Windows RAM/disk 2101/100995, Ubuntu 2451/972544 MiB. Additional stable, injected-shift and feature order assertions subsequently passed in the focused domain test, with strict mypy and changed-file Ruff verification.
- Fixed implicit bin types. npm run check and npm ls passed. npm test -- --maxWorkers=1 passed 32 tests in 4.85 s. npm run build passed in 563 ms with directive warnings. Biome checked four files with two informational diagnostics. Windows RAM/disk 1848/100995, Ubuntu 2446/972542 MiB.
- Disposable Windows Chrome, layout.cjs --preview --research with loopback port 15173 passed production preview and Vite dev. Windows RAM 1632 / 1644 MiB and Ubuntu 2407 / 2448 MiB, both disks above 100000 MiB. Three widths × three seed selections per server, hypothetical edit/reset, charts, overflow and no API calls. No repeat of unrelated full sweep. No live database.
- SHA256SUMS checks passed for both research directories, git diff --check clean. No external dataset run or additional packages.

### Step 65 · CPU comparison v1
- CPU-only PyPI 3.2.0, hash checked against requirements-xgb.lock. Offline dependency dry run and installation from the reviewed wheel. Inventory 52 → 53, only xgboost-cpu added, installed RECORD validation, pip check, CPU fit and one-thread smoke checks passed. Installation Windows/Ubuntu available RAM 1966/2502 MiB, free disks 100559/972522 MiB.
- Guarded flock and timeout 300 python -m autoheal.ml.cpu_study SEED runs/xgb65/sSEED. Pilot 810, 8.72 s, 311232 KiB. Seeds 811–813 took 8.76/9.02/11.30 s, peak RSS 373300/373564/373272 KiB. Windows available RAM 1858/1694/1688 and Ubuntu 2470/2469/2464 MiB. All 21 complete, no promotion. Six UBJSON checksums verified, eight restored scores each. Three evidence manifests and CPU protocol hash verified.
- python -m pytest tests/unit/test_cpu_study.py -q passed 4 in 7.02 s. python -m pytest tests/unit -q --cov=autoheal --cov-fail-under=90 passed 194 in 140.94 s, 94.85% coverage (300 missed / 5823), 473456 KiB peak. Windows 1914/100526 and Ubuntu 2438/972501 MiB available RAM/disk. Strict mypy and Ruff check/format passed 95 files.
- Fixed malformed JSX option attribute caught by Biome and strict TypeScript. npm run check and npm ls passed. npm test -- --maxWorkers=1 passed 33 in 5.05 s. npm run build passed in 668 ms with dependency directive warnings. Research chunk 134.92 kB gzip. Biome two informational findings. Windows 1740/100526 and Ubuntu 2426/972498 MiB. Chrome admission first blocked at 1329 MiB Windows. No database, Docker or external benchmark execution.
- Fresh retry admitted at Windows 1554/100526 and Ubuntu 2457/972497 MiB RAM/disk. Windows headless Chrome against temporary production preview 127.0.0.1:15173 passed layout.cjs --preview --research at widths 1440/768/390. Checked CPU cohorts, native contributions, hypothetical input editing, previous holdouts, reset, charts, no page overflow or API access. Temporary preview released. Git whitespace check passed.

### Step 66 · offline and loopback checks
- Offline Alembic heads/history/upgrade head --sql passed. Windows 2073/100474 and Ubuntu 2460/972496 MiB available RAM/disk. No migration executed. Historical baseline limits in docs/database-integration-results.md.
- Refit seed 811 once for portable export, 10.22 seconds, peak 359884 KiB. Native artifact matched. Export admission Windows 1951/100474 Ubuntu 2462/972496 MiB. Verification initially deferred at Windows 1449. Fresh process admitted at Windows 1642/100475 Ubuntu 2456/972495 MiB. Eight rows, all errors zero and one flag, exact threshold match.
- Nine targeted restart, durable SQL and Scenario I checkpoint tests passed in 20.80 s. Full python -m pytest tests/unit -q --cov=autoheal --cov-fail-under=90 passed 198 in 207.02 s, 94.34% (341 missed / 6021), peak 474928 KiB. Windows 1877/100473 Ubuntu 2459/972495 MiB. Strict mypy and Ruff passed 98 files at this stage, pip check passed. This run preceded the new Linux broker. No live PostgreSQL integration test was run.
- npm run check and npm test -- --maxWorkers=1 passed all 33 tests in 9.07 s, Windows 1871/100470 Ubuntu 2464/972498 MiB. Mocked PostgreSQL dashboard contract and ASGI offline coverage only. Frontend unchanged, no large build or browser sweep.
- All three research manifests, original A–M results and git diff --check verified. The Windows share blocked an unsigned .ps1 under RemoteSigned. Retired that draft without policy changes. Linux dummy input passed. A separate PowerShell dummy byte pipe passed. The Linux broker initially refused, then after moving heavy imports out of the preflight, exact python -I -B -m autoheal.db.broker check passed with Windows 1661/100058 Ubuntu 2098/972498 MiB. Subsequent type check flagged the test's indirect admit import. Corrected to import directly from operator.
- Live Docker metadata, separate Windows and Ubuntu TCP probes and owned cleanup passed after temporary admission block. See docs/database-integration-results.md.
- After the broker extension, mypy and Ruff check/format passed 99 files. pytest tests/unit/test_restarts.py -k 'broker or identity or secret' passed 3 with 2 deselected in 3.12 s. Windows RAM/disk 1702/100048 and Ubuntu 2343/972496 MiB. Two of these tests were in the previous 198. The new broker boundary test was added after the full run. No second full run is included in these counts.
- Read-only startup at 1552 MiB Windows, healthy and both loopback checks passed. Admission then blocked before credential access at 738 MiB Windows. Stopped the owned project container.

### Step 67 · Local regression

- WSL single-thread Python 3.11.18, Windows RAM/disk 1558/101149 MiB, Ubuntu 2276/972490. `python -m pytest tests/unit -q --cov=autoheal --cov-fail-under=90` passed 203, failed 0, skipped 0, deselected 0 in 208.88 seconds. 6137 statements, 386 missed, 93.71%. Includes SQLite child reconstruction, model corruption and replay, auth failure budget, strict types, scope and redaction. Two separate live integration cases excluded.
- Windows 2064/100065 MiB, Ubuntu 2389/972492. Frontend check, lint, npm ls, single-worker Vitest and build passed. 34 passed, 0 failed, skipped or deselected. Biome emitted 40 informational diagnostics. Build emitted module directive and chunk warnings. npm ls --all subsequently passed.
- Ruff check and format on src, tests and migrations passed. Strict mypy 101 files passed. pip check passed. First inventory counted the editable source egg-info and installed dist-info twice. Checked matching project versions and restricted duplicate checks to venv site-packages. 53 unique distributions and 10231 RECORD hashes verified. Research, holdout and CPU manifests plus both plan hashes passed.
- Initial YAML parse rejected the unquoted binary selector. Corrected it. System PyYAML structural verification passed. Hosted and local live PostgreSQL tests not executed.
- Live timing runner stopped before startup. Windows available RAM 1215, 1331 and 1341 MiB across bounded attempts. Private temporary rebuild and isolated Chrome check deferred by owner. See docs/performance-results.md. No new live latency or browser claims.
- `python3 tools/release_review.py`, Git whitespace review and sampled ignore checks passed with manual review flags recorded in docs/repository-inventory.md. No credential contents accessed. Optional helper Ruff check and format passed. The final YAML structure check included the TCP health probe.

### Final master verification

- Initial static admission Windows and Ubuntu 2246 and 2340 MiB RAM, disks 101145 and 972486 MiB. Ruff check and format on src, tests, migrations, tools and frontend/measure.py passed. Strict mypy passed 101 files. pip check, 53 distributions, 10231 installed RECORD hashes, two frozen plans and three evidence manifests passed.
- npm ls --all, npm run check, npm run lint, npm test -- --maxWorkers=1 and npm run build passed with 1695 and 2268 MiB available. 34 passed in 8.77 seconds. Vite 771 ms. Existing directive and chunk warnings retained.
- Backend admission first stopped below threshold. After recovery 1856 and 2249 MiB RAM, disks 101142 and 972485 MiB. python -m pytest tests/unit -q --cov=autoheal --cov-fail-under=90 passed 204 in 212.46 seconds, 6138 statements, 386 missed, 93.71%. No failures, skips or deselections across either executed suite. Both live PostgreSQL tests remained outside collection.
- python frontend/measure.py passed. AUTOHEAL_NO_CAPTURE=1 python frontend/acceptance.py write --browser passed via direct HTTP, preview proxy and disposable Chrome. One synthetic prediction scored 0.6697628074 at 0.5. After corrections there was one mature outcome and two pending decisions. The browser exercised 12 distinct paths including status, predictions, feedback, model and experiment history, audit and sign-out. A later digest review found that Windows Node did not inherit the screenshot flag. See the corrective entry below.
- Private Python checkout copied reviewed paths from the working-tree manifest. A fresh venv without bundled pip used the host installer with --python to bootstrap exact hashes into that venv. Dependency downloads disabled cache and required binary wheels. Editable install used the pinned backend offline. Import origin, XGBoost, PyArrow and sklearn imports and pip check passed. The security, backend and feature subset passed 22 tests in 4.59 seconds. These overlap unit regression and are not added to the total. Windows fell to 944 MiB before npm. The temporary checkout was released.
- Fresh frontend verification resumed separately with a new private working-tree copy, isolated npm cache, lifecycle scripts disabled and no global installs. npm ci, TypeScript and the production build passed. The 809 ms build yielded five output files with identical names and SHA-256 values to the active build. The subsequent fresh preview gate failed at 738 MiB Windows RAM after retries. The temporary copy was released. This does not establish joint service startup from one clean clone.
- Scenario I passed direct loopback API, preview proxy and isolated Windows Chrome after resource recovery. The authenticated read-only grant refused a prediction. The release progressed through shadow, 25%, 50%, active and restored cohorts with realized exposure 0%, 28.33%, 51.67%, 100% and 0%. Five active health gates failed and all five passed on the later 120 restored cases. Confusion counts TN 84, FP 0, FN 4, TP 32. This is a synthetic rollback exercise. Browser capture was disabled.
- Screenshot correction. The original WSL environment flag failed to reach the Windows Node process. Twelve authenticated captures changed. Preserved the new copies privately, restored all affected gallery images from the verified pre-edit backup and matched all 14 original SHA-256 digests. The harness now defaults to no capture and requires an explicit Node argument to write unique files outside the gallery.
- Both updated browser harnesses passed Node syntax checks. The standalone Node capture policy regression and offline workflow structural validator passed. These additional checks do not change the Vitest total.
- Direct layout admission initially stopped at 1010 MiB Windows free. The independent research attempt also stopped at 1427 MiB. After recovery the current production preview passed a fresh real Chrome layout sweep. 15 routes at 1920×1080, 1536×864, 1440×900, 1366×768, 1280×720, 1024×768, 768×1024, 390×844 and 360×800 gave 135 route and viewport combinations with zero harness findings. Synthetic recorded replay controls, reduced motion and keyboard interactions passed. The additional Chrome research sweep passed at 1440, 768 and 390 including seed changes, contribution diagnostics and what-if inputs. The runner prohibited recorded-mode health and API requests. Both isolated ports were free afterward. The 14 original screenshot hashes still matched. These checks do not count as additional unit tests.
- Final Docker check admitted at 1631 MiB Windows and 2596 MiB Ubuntu available, disks 99217 and 972470 MiB. Desktop Linux 29.10.1 and pinned metadata verified. Windows post-start available RAM was 724, 796, 822, 824, 761, 754 and 774 MiB. The guard stopped before project container startup. No current health, TCP, authenticated access or SQL. Docker Desktop shutdown remains under owner control.
