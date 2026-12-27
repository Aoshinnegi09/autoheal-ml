# Contributing locally

Read AGENTS.md, PROJECT_SPEC.md and the latest TEST_RESULTS.md. Work on synthetic fixtures. Preserve sealed labels, negative findings and historical migrations. Require explicit owner approval for packages, credentials, database operations and publication. Read the [MIT license](LICENSE) before contributing.

Use the isolated Python 3.11 environment and project Node toolchain. Confirm at least 1536 MiB available RAM and 2048 MiB free storage on Windows and Ubuntu before each substantial task. Run sequentially. For WSL regression use fresh Windows measurements as described in [build checks](docs/ci-cd.md). Keep Desktop closed for offline tests.

Include a regression for the behavior, update the four engineering records, and review the release manifest and diff for private material. Document failures and skips. Submit only after owner review. Never send code, logs or data to outside scanners.
