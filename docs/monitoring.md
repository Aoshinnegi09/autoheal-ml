# Monitoring and isolated recovery

## Quick demonstration

Use the README command with fresh Windows readings. The worker runs locally with no
database, socket or external dataset. Each case creates its own in-memory service.
The worker checks RAM and disk before substantial stages and uses single-thread
numerical libraries. The run requires the existing ML extra. To inspect only one
outcome, substitute `--case C` or `--case F` and optionally specify `--seed 58`.

```mermaid
flowchart TD
  P[Predictions and revisioned feedback] --> W[Arrival window at an explicit cutoff]
  R[Frozen reference] --> M[Distribution and mature outcome comparison]
  W --> M
  M --> D{Investigation}
  D -->|Corruption| B[Quarantine and block]
  D -->|Pending outcomes| L[Wait for evidence]
  D -->|Shift alone| I[Investigate]
  D -->|Persistent AP and cost breach| T[Freeze mature training rows]
  T --> V[Fit and validate logistic model]
  V --> E[Later paired evaluation]
  E -->|Failed gates| X[Reject and retain incumbent]
  E -->|Eligible| S[Select in demo memory]
  S --> H[Observe a new mature cohort]
  H -->|Pass| C[Verified recovery]
  H -->|Fail| U[Request rollback]
```

## Reading the evidence

A window covers arrival times in [start, end). Entries must already be recorded by
the cutoff. The highest available revision wins. An unknown outcome never becomes
a negative. A one-hour synthetic maturity horizon applies only inside the scenarios.
The default backend horizon remains seven days. The count limit selects the last
observations after replaying the full prior history. Overlapping windows cannot add
to the persistence streak. Keep reference and current model, schema, policy,
maturity and threshold identical. The reference is locked once in each workspace.

Each dataset digest binds the selected predictions, transaction content and eligible
outcomes. Window identity also includes the time boundaries and policy. The reference
retains feature samples internally. Every comparison refits the same quantile edges
from those frozen values only. No endpoint exports per-transaction monitoring rows.

- **PSI** measures redistribution across bins. Compute five reference quantiles,
  collapse repeated cuts, reserve separate underflow, overflow and missing cells.
  Equal-to-cut values enter the right bin. A constant reference has one interior cell.
  For each population with n samples and k cells use (count + 0.5)/(n + 0.5k).
  Sum (current − reference) × ln(current/reference). The response includes counts
  and each contribution. Below 0.10 is low, 0.10 to under 0.25 prompts investigation,
  and 0.25 or higher denotes substantial shift. These are demo heuristics.
- **KS** is the largest gap between the two empirical cumulative distributions.
  Compare against a practical gap of 0.20. Use SciPy and Holm correction at 0.05
  across monitored features and score, conservatively counting suppressed tests.
  Ties and unsupported samples suppress KS inference. Dependence between repeated
  accounts and repeated looks limits interpretation even after correction.
- **Wasserstein** measures displacement in the feature's units. Categorical features
  use Jensen–Shannon divergence in bits, unseen rate and a chi-square test only when
  every expected count reaches five. Categorical severity uses the same illustrative
  cut points. Empty or unsupported measurements remain distinguishable from zero.
- **Investigations** rank associations, never causal proof. The monitored subset
  covers amount, recent account count, velocity and mean, merchant count, hour,
  channel and category. Scores are uncalibrated. A score shift can arise without
  performance loss and performance can collapse with stable scores.

## Decisions and cohort isolation

A 64-event baseline and two later 64-event windows feed the policy. Each window
requires 50 mature examples, five per class, 90% label coverage and freshness
within 24 hours after maturity. Missing or biased labels limit interpretation.
The reference also needs recall of at least 0.75 and FPR at most 0.20. A breach
requires both an AP loss of at least max(0.15, 20% of reference AP) and a cost
increase of at least 50 paise per event. The illustrative cost assigns 100 paise
per false positive and 1000 per false negative. It excludes other operating costs.

Two non-overlapping breaches request retraining. Each incident records its ID,
investigation, reason, state sequence and synthetic timestamp. Repeated evaluation
of the same window returns the stored evidence. A process lock, one-day cooldown
and one attempt per workspace prevent repeated training. Corruption blocks the
worker. Training failures leave the original model selected.

Fit the existing NumPy logistic recipe on the 128 mature degraded examples using
training-only preprocessing. A later 50-event validation cohort checks eligibility
and serialized score parity. The next 100 events compare both artifacts once,
without threshold tuning. Require convergence, matching schema, SHA-256 checks,
chronology, class support, at least 0.10 AP improvement, recall ≥ 0.75, FPR ≤ 0.20,
non-regression of recall, precision, FPR and Brier, adequate channel support and
mean batch scoring time ≤ 25 ms/event. Use 300 seeded paired account bootstrap
draws for percentile intervals. The cost saving lower bound must be positive
and the recall gain lower bound nonnegative. Twenty account clusters give limited
precision. These intervals do not establish real-world performance.

An eligible child retains its parent and rollback ID. Only the in-memory selection
changes. A later unseen 100-event cohort must have adequate support, recall and FPR,
AP within 0.075 of baseline and cost no more than 25 paise/event above baseline.
A failure requests rollback. Execution is deferred. The original production lifecycle
and sealed research periods remain untouched.

## Scenarios, clocks and API

Seed 58 uses a separate stratified amount distribution. A preserves the relationship,
B changes the channel, C flips fraud from high amounts to low amounts, D submits
invalid amounts, E withholds feedback and F restores the original relationship on
the independent comparison cohort. The simulation generator alone knows the case.
The detector sees ordinary decisions and recorded outcomes. Each new cohort arrives
a week later at the same hour and weekday. The first observation occurs at midnight
UTC. The monitoring window closes after 30 minutes and evaluation runs an hour later.
Thus the first alert occurs 90 simulated minutes after onset. The incident clock
advances four weeks to recovery in C. Runtime is measured separately. Run IDs, model
IDs and timings can change between runs. Compare dataset digests and metrics.

For the dashboard, the [backend launcher](backend.md) accepts `--scenario C` in
addition to its usual flags. This runs the worker before serving the completed replay.
The scenario token has read and monitor grants only. No HTTP request starts training.
Use the worker CLI for new scenarios. The original demonstration remains available
without a scenario. Read the result from GET /api/v1/recovery/status, then follow
its simulation and incident IDs. The following paths are relative to /api/v1.

| Method | Paths |
|---|---|
| GET | /monitoring/summary, /monitoring/features, /monitoring/predictions |
| GET | /monitoring/performance, /monitoring/quality, /monitoring/history |
| GET | /incidents, /incidents/{incident_id}, /incidents/{incident_id}/timeline |
| GET | /recovery/status, /recovery/history, /recovery/candidates |
| GET | /recovery/candidates/{candidate_id}, /simulations/{simulation_id} |
| POST | /monitoring/evaluate |

The POST requires monitor access, a demo workspace and a frozen reference. Supply
start, end and at as timezone-aware timestamps and optional limit from 1 to 512.
Replaying identical bounds and evidence returns the original report. For scenario C,
try the following with the helper from the backend guide.

```bash
demo_request "$base/api/v1/recovery/status"
demo_request --json '{"start":"2025-01-15T00:00:00Z","end":"2025-01-15T00:30:00Z","at":"2025-01-15T01:30:00Z"}' "$base/api/v1/monitoring/evaluate"
```

Monitoring summary describes the most recent incumbent comparison. Recovery status
and the incident timeline contain the later selection and verification. The journal
uses existing p6_backend entries. The demo remains ephemeral. There is no live DB
concurrency, restart, shadow, canary or automatic rollback verification.

## Interview checkpoints

- **Why did stable scores hide a failure?** In C, the amount distribution remained
  stable while the relationship with fraud reversed. Inputs and scores alone could
  not reveal the loss of recall.
- **Why separate evaluation and verification?** A candidate can win on a single
  cohort. Another later cohort checks performance after switching the demo route.
- **Why group bootstrap samples?** Repeated transactions on one account can depend
  on each other. Keeping account records together preserves their pairing.
- **What mistake causes leakage?** Applying a correction before its receipt time
  changes historical evidence. The monitor checks receipt, availability and maturity.

For local WSL regression runs supply fresh host values to the unit process, for example
`WINDOWS_RAM_MIB="$ram" WINDOWS_DISK_MIB="$disk" .venv/bin/python -m pytest tests/unit/test_monitoring.py -q`.
