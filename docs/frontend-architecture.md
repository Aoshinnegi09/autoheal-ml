# Dashboard architecture

```mermaid
flowchart LR
  A[Recorded JSON A–M] --> D[domain.ts]
  D --> E[Evidence.tsx]
  U[App.tsx session and routes] --> E
  U --> L[Live.tsx]
  E --> C[api.ts sequential client]
  L --> C
  C --> V[Vite loopback proxy]
  V --> F[FastAPI isolated store]
```

main.tsx mounts HashRouter. App selects a backend snapshot or a named record. Each identity owns a Client with an abort signal, in-flight GET map and one promise queue. A 429 can trigger one GET retry. Writes are never replayed automatically. Route changes discard late component updates. Sign-out aborts the session. Manual refresh remounts views. No polling or persisted bearer credentials.

Authenticated system/status exposes the caller's scopes and expiry. Server checks remain authoritative. The scenario launcher never grants prediction writes. Read-only release evidence comes from simulations. Monitoring summaries, incidents, candidates, transitions, replay, prediction history, audit, inventory and experiment comparison are loaded on demand. Health probes and data quality are separate from release outcomes.

ui.tsx supplies tables, timeline, charts, metric tiles and expandable records. domain.ts derives cohorts from measured arms. A transition describes subsequent routing. A stage measures the preceding route. Replay limits records by revision and avoids a timestamp-only fetch between simultaneous events. Historical display is a UI cutoff over authorized simulation data, not an access-control boundary.

## Step 61A · dashboard presentation

App.tsx separates session state from the visible workspace. Signing in opens
the demo, but selecting a recorded case keeps the session while removing the
client from the displayed route. Lab always browses retained cases. Registry,
experiments, predictions, audit and service checks require the backend workspace.
Only the current authenticated client can submit writes. Expiry and sign-out
clear it. The status view uses queued manual requests, with no polling.

| Evidence | Presentation and source |
| --- | --- |
| A–F | monitoring-results.json supplies aggregate windows, candidate decisions and transitions |
| G–M | release-results-v1.json supplies routing revisions, measured arms, strategy costs and delays |
| Deployment | The configured and observed shares already use percentage points. Segment counts show all events and challenger routing. Shadow scoring alone does not imply exposure. |
| Historical replay | Ordered transition prefix, completed measurements and optional authenticated cutoff endpoint. Final totals appear only at the end. |
| Models and experiments | Authenticated inventory, validation results, lineage, artifact digest and compatible comparison |
| Health | Live process response and model readiness are distinct from monitoring severity and mature labels. No probe means Not checked. Missing evaluation means insufficient evidence. |
| Quality | Window counts and issues are separate from accepted prediction and maturity counts. No forced input reconciliation. |
| Audit | The authenticated endpoint supplies event, time, correlation and optional change. Actor identity is absent. |

### Shared presentation

The semantic palette, spacing, radii and breakpoints are in src/style.css.
Badge uses explicit status values with an icon and text. An unknown value
cannot turn green through substring matching. Table uses container width to
switch from rows to labeled cells so it fits narrow panels too. Matrix keeps
actual classes on rows and decisions on columns. Identifier copies the full
value only on user action. Technical expands structured evidence on demand
with credential-like keys excluded. The audit feed must remain redacted server-side.

domain.ts formats ratios as percentages, reported percentage points directly,
money from paise to INR, simulated delays in elapsed units and instants in UTC.
Raw values remain available for comparisons. Plot.tsx loads Recharts on demand.
Chart data stays available as a table. A chart-heavy first visit still downloads
the chart bundle. The split helps routes without charts and cache reuse.
