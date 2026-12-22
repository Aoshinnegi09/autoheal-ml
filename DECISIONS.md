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
