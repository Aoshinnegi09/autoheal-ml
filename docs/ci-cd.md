# Build, dependency and CI runbook

CI automatically checks a proposed change. CD would package or deploy an approved revision. This project has local checks and a proposed CI workflow only. Nothing deploys. There is no hosted pass evidence yet.

## GitHub Actions

The workflow runs on push or pull request with read-only contents, no saved checkout credentials, no repository secrets, no cache sharing or artifact uploads, bounded jobs and superseded-run cancellation. Checkout, setup-python and setup-node use full commit references resolved from their official v6 refs. Recheck upstream ownership and release provenance before updating a ref.

- Ubuntu uses Python 3.11.18 and Windows uses 3.11.9. Both use exact binary requirements, the hash-locked API overlay and editable project. Ruff, strict mypy, pip check, offline database contracts, restart fixtures and pytest with at least 90% coverage gate the backend. Linux also requires the CPU-only XGBoost overlay, evidence hashes and zero unit skips. Windows omits the optional Linux wheel. Only the CPU artifact, CPU pilot and serving bundle tests may skip there. Native test runners pass measured available RAM and workspace disk to the research guard. WSL also requires fresh Windows readings.
- Ubuntu uses Node 24.24.0 and npm ci with scripts disabled. Require a consistent dependency tree, TypeScript, Biome, Vitest and the production build.
- The [PostgreSQL service job](https://docs.github.com/en/actions/tutorials/use-containerized-services/create-postgresql-service-containers) uses a dedicated hosted Linux runner and PostgreSQL 17. The service receives a random initial password through a kernel file. Health probes are bounded. Only the named hosted test runs. JUnit must contain exactly that passing case. Empty selection, skip or failure breaks the job.

The test checks hosted context, exact service container ID, image, health, non-Compose identity and random mapped port. It excludes development ports, checks the service's local socket cluster and rejects the known local cluster. Inside this disposable service it rotates the CI-only password over stdin and creates a random test database. It checks cluster, database, owner, session role, OID, major version, timezone and isolation before migrations. It reuses schema, downgrade, duplicate, concurrent write, rollback and pool checks. The CI journal verifies the migrated head. A new interpreter receives the disposable password over a pipe and compares ordered state after pool disposal. Runner teardown removes the service. The bootstrap role is privileged inside this disposable container. The job does not prove production least privilege. Never run the hosted harness on a workstation or simulate hosted environment variables. Local identity checks and the Windows broker remain separate.

## Reproduction

A fresh machine needs a complete reviewed source snapshot, Python 3.11.18, a private venv, Node 24.24.0 with npm 11.21.3 and the pinned Linux CPU wheels for all optional tests. Follow the ordered install commands in .github/workflows/ci.yml only with installation and network authorization. Resolve the build backend setuptools 84.2.1 separately for isolation. The WSL launcher additionally expects the ignored Node directory under frontend/.tools, PowerShell interoperability and clip.exe. Browser acceptance uses Windows Chrome and node.exe. A fresh checkout cannot reproduce the local operator's path or interpreter pin. Keep that privileged path disabled.

For an already provisioned WSL checkout use the following from the repository root, checking both systems before each substantial group. The measurement exports also enable the WSL simulation fixture. Use a fresh shell with no project secrets.

```bash
set -e
export PATH="$PWD/.venv/bin:$PWD/frontend/.tools/node-v24.24.0-linux-x64/bin:$PATH"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 GOMAXPROCS=1 RAYON_NUM_THREADS=1
admit_release() {
  WINDOWS_RAM_MIB=$(powershell.exe -NoProfile -Command '[math]::Floor((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024)' | tr -d '\r')
  WINDOWS_DISK_MIB=$(powershell.exe -NoProfile -Command '[math]::Floor((Get-PSDrive C).Free/1MB)' | tr -d '\r')
  export WINDOWS_RAM_MIB WINDOWS_DISK_MIB
  (( WINDOWS_RAM_MIB>=1536 && WINDOWS_DISK_MIB>=2048 ))
  awk '/MemAvailable:/{exit ($2<1572864)}' /proc/meminfo
  df -Pm . | awk 'NR==2{exit ($4<2048)}'
}
admit_release
ruff check src tests migrations
ruff format --check src tests migrations
mypy
python -m pip check
python tools/check_packages.py
admit_release
python -m pytest tests/unit -q --cov=autoheal --cov-fail-under=90
admit_release
(cd frontend && npm ls --all && npm run check && npm run lint && npm test -- --maxWorkers=1)
admit_release
(cd frontend && npm run build)
sha256sum -c docs/{holdout-v1,cpu-v1}/PLAN.sha256
for d in docs/{research,holdout,cpu}-v1; do (cd "$d" && sha256sum -c SHA256SUMS); done
/usr/bin/python3 tools/verify_workflow.py
python tools/release_review.py
git diff --check
```

System PyYAML is used for offline structure only. Do not disable Python assertions. A structural pass cannot confirm hosted runner compatibility, image bootstrap or job behavior.

## Supply chain

requirements.lock pins versions including the Windows marker. The API and CPU overlays add wheel SHA-256 pins. npm lock v3 has 213 registry entries with SHA-512 integrity and six bundled WASI children covered by the parent. Ignore lifecycle scripts. Local RECORD checks cover hashed files for the dependency locks. Both RECORD and package files are writable by the same owner. These controls cannot independently authenticate provenance or identify vulnerable versions.

Bootstrap setuptools 79.0.1 remains separate from the isolated build requirement. Review [the Windows advisory](https://github.com/advisories/GHSA-xmj3-9gf7-h52w) and refresh advisory data before approving maintenance. Package consistency is a separate check. Runner images, postgres:17 and Windows base wheel selection still vary. Record verified image digests and wheel hashes, then repeat from a clean environment before claiming full reproducibility.

## Final review update

Linux CI now uses requirements-bootstrap.lock and requirements-linux.lock with the two overlay locks. All 52 Linux pins, including pip and the isolated build backend, have SHA-256 entries chosen from matching non-yanked public wheels. Windows retains the base version constraints. Do not use the Linux wheel list on other platforms.

The final metadata check supersedes the earlier pending scan. npm bulk advisory lookup returned no matching advisories for the 217 submitted dependency names and locked versions. PyPI version metadata flagged the separate installed bootstrap setuptools 79.0.1 with PYSEC-2026-3447, [GHSA-h35f-9h28-mq5c](https://github.com/advisories/GHSA-h35f-9h28-mq5c) and [GHSA-xmj3-9gf7-h52w](https://github.com/advisories/GHSA-xmj3-9gf7-h52w). Advisory records can overlap. The new clean Linux pins use 84.2.1. No other non-withdrawn findings were returned by this lookup. This does not cover the operating system, container, Node runtime or future disclosures. The original environment remains unchanged.

Run `node capture.test.cjs` in frontend with the approved Node executable to check screenshot policy. It performs assertions without launching a browser. The frontend CI job includes this check separately from Vitest.
