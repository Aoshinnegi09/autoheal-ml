# API reference

FastAPI binds to loopback. Vite forwards the same paths. See [access rules and error codes](security-review.md). POST requires application/json. Send the temporary grant in one Authorization header using the Bearer scheme. Never put it in a URL.

| Method | Path | Grant |
|---|---|---|
| GET | `/health/live` | public |
| GET | `/health/ready` | public |
| GET | `/api/v1/system/status` | read |
| GET | `/api/v1/models/champion` | read |
| GET | `/api/v1/models/{model_id}` | read |
| GET | `/api/v1/experiments/compare` | read |
| GET | `/api/v1/experiments/{run_id}` | read |
| GET | `/api/v1/models` | read |
| GET | `/api/v1/experiments` | read |
| GET | `/api/v1/predictions` | read |
| GET | `/api/v1/feedback` | read |
| GET | `/api/v1/audit-events` | read |
| GET | `/api/v1/predictions/{prediction_id}` | read |
| GET | `/api/v1/metrics/summary` | read |
| GET | `/api/v1/data-quality` | read |
| POST | `/api/v1/predictions` | predict |
| POST | `/api/v1/predictions/batch` | predict |
| POST | `/api/v1/feedback` | feedback |
| GET | `/api/v1/monitoring/summary` | read |
| GET | `/api/v1/monitoring/features` | read |
| GET | `/api/v1/monitoring/predictions` | read |
| GET | `/api/v1/monitoring/performance` | read |
| GET | `/api/v1/monitoring/quality` | read |
| GET | `/api/v1/monitoring/history` | read |
| GET | `/api/v1/recovery/history` | read |
| GET | `/api/v1/recovery/candidates` | read |
| GET | `/api/v1/incidents` | read |
| GET | `/api/v1/incidents/{incident_id}` | read |
| GET | `/api/v1/incidents/{incident_id}/timeline` | read |
| GET | `/api/v1/recovery/status` | read |
| GET | `/api/v1/recovery/candidates/{candidate_id}` | read |
| GET | `/api/v1/simulations/{simulation_id}` | read |
| POST | `/api/v1/monitoring/evaluate` | monitor |
| GET | `/api/v1/releases` | read |
| GET | `/api/v1/releases/history` | read |
| GET | `/api/v1/rollback/history` | read |
| GET | `/api/v1/deployment/shadow` | read |
| GET | `/api/v1/deployment/canary` | read |
| GET | `/api/v1/simulations` | read |
| GET | `/api/v1/releases/current` | read |
| GET | `/api/v1/deployment/routing` | read |
| GET | `/api/v1/deployment/summary` | read |
| GET | `/api/v1/rollback/status` | read |
| GET | `/api/v1/releases/{release_id}` | read |
| GET | `/api/v1/releases/{release_id}/timeline` | read |
| GET | `/api/v1/recovery/replay/{incident_id}` | read |
| GET | `/api/v1/simulations/{simulation_id}/results` | read |
| GET | `/api/v1/comparisons/strategies` | read |

## Score a synthetic event

POST /api/v1/predictions with this body in the writable demo. The result carries prediction ID, model, score, threshold and decision. For a batch wrap one to 32 events under transactions. A retry with identical identity and content returns the same decision. An altered event with the same ID yields 409.

```json
{"event_id":"tx7","account_id":"a1","merchant_id":"m2","amount_minor":12500,"category":"food","channel":"web","event_at":"2024-01-01T00:00:00Z","arrival_at":"2024-01-01T00:01:00Z"}
```

Submit a feedback object with prediction_id from the response and an outcome containing event_id, revision, fraud, observed_at, available_at and source. Corrections advance the revision. List responses use records and next_cursor where paginated. Error bodies carry code and correlation_id. See [executable examples](../frontend/acceptance.py) and [replay parameters](dashboard-api.md).
