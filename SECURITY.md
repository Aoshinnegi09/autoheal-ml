# Security policy

AutoHeal is a single-operator synthetic research demonstration. Use loopback only and keep the database and production deployment disabled. Never process customer data. A connected local workspace has no tenant boundary.

Report suspected issues privately to the repository owner through an existing trusted channel. Include version, component, expected behavior and minimal synthetic reproduction. Omit real records, secrets, environment dumps, screenshots of credentials and private paths. Avoid public issues containing security details. No public disclosure channel or guaranteed support window is established.

If a grant leaks, stop the affected demo you own, clear clipboard history and start a new session. If database exposure is suspected, stop use, retain redacted timing and correlation IDs, and coordinate credential rotation with the owner. Preserve evidence. Do not rerun migrations or delete data.

See [controls and risks](docs/security-review.md), [database boundary](docs/database-security.md) and [release checks](docs/ci-cd.md).

## Installation review

Use the hash-locked Linux installation in [quick start](docs/quick-start.md) for new checkouts. The original development environment has a separate older bootstrap with [reported advisories](docs/ci-cd.md). Keep privileged operator functions disabled on unverified machines. Never use personal credentials to test a demonstration grant.
