# Safe local setup and verification

Use Ubuntu WSL2 in the Linux checkout. Normal demo commands remain in the
[live demo guide](live-demo-guide.md). They select Memory and never connect
to PostgreSQL. Run one command group at a time.

## Offline checks

In Ubuntu, verify 1536 MiB available RAM and 2048 MiB free disk on each
system before expensive work. Run this block afresh for each test group.

```bash
cd "$(git rev-parse --show-toplevel)"
admit_autoheal_offline() {
  local -a host
  readarray -t host < <(powershell.exe -NoProfile -NonInteractive -Command '[math]::Floor((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024);[math]::Floor((Get-PSDrive C).Free/1MB)' | tr -d '\r')
  [[ ${host[0]:-} =~ ^[0-9]+$ && ${host[1]:-} =~ ^[0-9]+$ ]] || return 1
  (( host[0] >= 1536 && host[1] >= 2048 )) || return 1
  awk '/MemAvailable:/ {ok=$2>=1572864} END {exit !ok}' /proc/meminfo || return 1
  df -Pm . | awk 'NR==2 {ok=$4>=2048} END {exit !ok}' || return 1
  export WINDOWS_RAM_MIB="${host[0]}" WINDOWS_DISK_MIB="${host[1]}"
  export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
}
admit_autoheal_offline && .venv/bin/alembic heads && .venv/bin/alembic upgrade head --sql
admit_autoheal_offline && .venv/bin/python -m pytest -q tests/unit/test_durable.py tests/unit/test_persistence.py tests/unit/test_release.py::test_sql_checkpoint_replay
```

## PostgreSQL boundary

No live startup command is enabled by the demo launcher. The programmatic
postgres_demo context requires approved in-memory Settings and application
grants from a trusted operator. It accepts only local manual-approval settings,
127.0.0.1 port 55432, user and database autoheal, no PG environment overrides,
and a pool of at most two with zero overflow. The engine uses UTC, pre-ping,
hidden parameters and bounded connection checkout. Keep the context open
while serving and exit it to dispose the engine.

Desktop metadata matched the historical project container, image, network,
volume, memory and binding. The server was stopped. WSL reported NAT.
Windows loopback is not proof of WSL loopback forwarding. After new approval
repeat the allowlisted metadata checks and TCP-only probe. If unreachable,
keep the loopback binding. A reviewed Windows-local broker or a separately
approved transport is required. No DPAPI broker was installed or used.
Never use plaintext files, command arguments, connection URLs, environment
dumps or copied credentials. Existing CLI dummy pipe checks are not broker
authentication.

Before any authenticated test, independently verify cluster identity pinned by the local operator,
PostgreSQL 17.12, database OID 16384, owner and actual revision. The repository
head is p6_backend. A historical p2_initial database cannot serve this mode.
The existing integration harness requires approved test credentials and a
compatible Docker Compose CLI. It creates and drops a database. Do not run
it as part of offline verification. Test its transport and creation safeguards
before approval, then verify all migrations on disposable storage before any
separate development migration decision.

## Step 66 operator sequence
Start with [the storage mode guide](application-startup.md). The latest Docker context was desktop-linux using the Windows Linux engine named pipe. NAT loopback must be tested in both directions of interest independently. The historical development target is expected to remain at p2_initial until fresh authenticated evidence says otherwise. Do not use a normal startup to migrate it.

For the offline two-process application test use the guard function above and run from the root:

```bash
admit_autoheal_offline && .venv/bin/python -m pytest -q tests/unit/test_restarts.py::test_fresh_process_sqlite
```

### Current Linux alternative
Use `.venv/bin/python -I -B -m autoheal.db.broker check` in the pinned Ubuntu checkout for a dummy-only preflight. It uses a fixed signed Windows executable and a private pipe. No user script is loaded. See [operator controls](database-security.md). The older unsigned script is not the operational launch path.
