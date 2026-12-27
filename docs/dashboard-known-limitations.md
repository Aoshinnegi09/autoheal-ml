# Acceptance boundaries and troubleshooting

| Symptom | Interpretation and next check |
|---|---|
| Vite loads but Connect reports HTTP 502 | Check the backend terminal and /health/live on port 8000. The archive is independent of FastAPI. |
| HTML or malformed JSON from an API route | Check the same-origin proxy, API prefix and running project version. Do not copy authorization headers into bug reports. |
| 401 or session expiry | Use the grant for this specific process. Restart only your own expired backend and reconnect. |
| 403 or prediction controls absent | The scenario session is read-only for scoring. For predictions use the writable launcher without a scenario letter. |
| 404 for monitoring | A writable session can lack evaluation windows. Use a monitored case. |
| 409 | Check duplicate event identity, feedback revision or experiment compatibility. Inspect history before retrying any write. |
| 422 | Check required identifiers, amount, UTC ordering and revision linkage. |
| 429 or timeout | Stop repeated actions and allow the rate window to clear. Inspect history for a possible committed write. |
| 503 readiness | The service cannot confirm serving safety. L intentionally exercises an invalid fallback. Do not force it into service. |
| Windows cannot reach localhost | Check the WSL listener and Windows localhost forwarding. Do not expose services on all interfaces. |
| Resource check failed | Free memory or disk and retry after admission. Never substitute a stale host reading. |

## What the demo establishes

The memory store is process-local. Restarting loses new predictions, outcomes,
audit entries and simulation state. The archive contains previously generated
synthetic evidence. It is not a durable record of the current session. The
simulation lab selects retained evidence, with no remote training controls.

Durable ingestion and restart-safe prediction, feedback, registry and audit
history need separately authorized PostgreSQL integration, migrations, identity
checks and recovery tests. No such connectivity is assumed. Production routing,
production promotion, real financial savings, generalization to genuine fraud
and calibrated probability claims remain outside the evidence. Live actor
identity, host telemetry and complete input reconciliation are not available
from the displayed contracts. A signed-in system check cannot establish overall
production health. Full screen-reader certification and browser zoom coverage
require dedicated manual testing.
