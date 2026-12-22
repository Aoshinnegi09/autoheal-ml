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
