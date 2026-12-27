# React integration contract for the release lab

## Local workflow

Follow [backend.md](backend.md) to generate a local token and digest. Add
`--scenario I` to the backend launcher command. It evaluates a bounded worker
before serving; allow time for startup. G–M tokens carry read scope only and expire
after 30 minutes. The service is bound to 127.0.0.1:8000. Keep the bearer token in
memory. Never put it in URLs, browser storage, logs or a compiled bundle. Use a
same-origin development proxy. Separate origins require a permitted factory
configuration. No frontend is included in this batch.

Inspect /openapi.json for schemas. Start with /health/live and /health/ready.
A 503 from readiness in L is expected. Continue reading the release endpoint to
show manual intervention. Do not retry an unsafe mutation. No release, promotion
or rollback mutation route exists. Run a separate CLI rehearsal for new evidence.

All paths in the table start with /api/v1 and use GET.

| Paths | Dashboard use |
|---|---|
| /releases, /releases/current, /releases/history | Latest map and ordered revisions |
| /releases/{release_id}, /releases/{release_id}/timeline | Identity, fingerprints, transition times and evidence |
| /deployment/summary, /deployment/routing | Current state, active model and allocation |
| /deployment/shadow, /deployment/canary | Completed stage records with actual traffic, support, errors and cost |
| /rollback/status, /rollback/history | Current map and restoration sequence |
| /recovery/replay/{incident_id}?at=UTC | Historical routing, decisions, maturity and ordered evidence |
| /simulations, /simulations/{simulation_id}/results | Scenario, timings, gates, comparison and optional temporal probe |
| /comparisons/strategies | Common cohort identity, static, scheduled and intelligent results |

Continue using [existing operations](backend.md) for models, experiments, audit and
prediction history and [monitoring operations](monitoring.md) for reference drift,
mature metrics and incident investigation. The standard history contains the
pre-release prefix. Later traffic is represented by stage and replay summaries.

List responses contain records and next_cursor. Start with cursor=0 and limit=10.
Use up to 20 per request and stop when next_cursor is null. The per-release timeline
is a bounded array. Scenario workers finish before HTTP startup. Fetch these
snapshots once and refresh on demand. If polling, use a single in-flight request
every five seconds or slower, pause on hidden tabs and stop on terminal states.
Keep below 60 requests per identity and route per minute.

The frozen map after each transition describes the next route. Its evidence describes
the cohort just measured. Plot evidence.configured_pct and evidence.observed_pct
together. Show the effective arm cost once. Challenger-only shadow scores must never
be added to total charges. Cost is in paise, latency in milliseconds and simulated
delay in seconds. A null metric is unavailable. Display sample counts and eligibility
alongside ratios. Distinguish 0% exposure from missing evidence.

The error envelope contains code and correlation_id. Preserve X-Request-ID for
support. Handle 401 by requesting a fresh local session, 403 as scope denial,
404 as absent evidence, 409 as a conflict, 422 as invalid input, 429 with backoff
and 503 as unavailable. The replay cutoff must include a timezone. Use the
simulation clock rather than the wall clock and URL-encode the timestamp.

The [versioned evidence](release-results-v1.json) contains real response payloads
for simulation results. The following commands use the helper from backend.md.

```bash
demo_request "$base/api/v1/releases/current"
demo_request "$base/api/v1/deployment/canary?cursor=0&limit=10"
demo_request "$base/api/v1/rollback/history"
demo_request "$base/api/v1/comparisons/strategies"
```

### Measured response excerpts

For scenario I, the release-results-v1 simulation results endpoint includes these
fields. The active model is the previously verified incumbent. The current route
uses zero challenger allocation.

```json
{
  "scenario": "I",
  "state": "ROLLBACK_VERIFIED",
  "rollback_count": 1,
  "exposed_after_failure": 120,
  "detection_s": 4500.0,
  "verification_delay_s": 3024000.0
}
```

The first completed canary revision includes these fields in its evidence object.

```json
{
  "stage": "CANARY",
  "configured_pct": 25,
  "observed_pct": 28.333333333333332,
  "n": 480,
  "supported": true,
  "passed": true
}
```

Use the simulation ID plus the workspace identity when caching. Release IDs are
deterministic for the same validated bundle, dataset and policy across case runs.
Never join unrelated sessions using release ID alone.
