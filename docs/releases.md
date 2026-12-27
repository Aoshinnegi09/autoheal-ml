# Release lab v1

The release lab extends the existing synthetic recovery workflow. The initial
transaction stream, two performance breaches, training, validation and independent
15-gate comparison are the [monitoring workflow](monitoring.md). Staged evaluation
leaves the incumbent in place. The original A–F worker retains its existing behavior.

## Run locally

Use the existing Linux virtual environment with the API and ML extras. After fresh
Windows measurements, run from the project root with Docker and PostgreSQL stopped.

```bash
read -r -p 'Windows available RAM and C drive free MiB ' ram disk
.venv/bin/python -m autoheal.release --demo --windows-ram-mib "$ram" \
  --windows-disk-mib "$disk" --case all --seed 60
```

The CLI prints one JSON object per scenario. Choose a single letter G through M
to run just that workflow. For G also try seeds 59, 61 and 62. Seed changes the
later traffic stream, leaving the fitted candidate and release policy fixed.
Use the [dashboard guide](dashboard-api.md) to expose an isolated replay locally.
No new package or migration is required.

## Authority and flow

```mermaid
flowchart TD
  A[Eligible staged candidate] --> S[Shadow]
  S -->|Paired health passes| C[Canary]
  C -->|Both arms supported and healthy| X[Expand canary]
  X -->|Final stage passes| D[Demo active]
  S -->|Failed gate| F[Stop expansion]
  C -->|Failed gate| F
  C -->|Insufficient support| H[Hold on incumbent]
  D -->|New mature cohort passes| V[Recovery verified]
  D -->|Health breach| P[Rollback pending / scoring frozen]
  P -->|Verified target| R[Rolled back]
  P -->|Unsafe target| M[Manual intervention]
  R -->|Fresh cohort passes| B[Rollback verified]
  R -->|Fresh cohort fails| U[Unresolved / scoring frozen]
```

The last committed release event contains the complete route, including incumbent
and child identities, thresholds, preprocessing fingerprints and artifact hashes.
SHADOW means that the independent validation already passed. An eligible canary
revision can lead to another CANARY revision at the next configured percentage.
Only the demo service reads these maps. Production still has no champion.

The existing p6_backend journal carries release observations. Under the memory
adapter lock the writer compares the entire expected snapshot, appends the
transition, relevant incident record and evidence, and commits them together.
A rollback operation hashes the pending event ID with the restore action.
A retry after a lost acknowledgement returns the prior result. Stale workers
cannot overwrite a newer revision. The initial rollback-pending revision routes
no traffic until the fallback artifact and frozen metadata validate again.
Previous healthy performance cannot guarantee future suitability.

```mermaid
sequenceDiagram
  participant W as CLI worker
  participant S as Prediction service
  participant J as Demo journal
  participant P as Release policy
  W->>J: Pin verified route revision
  W->>S: Submit bounded cohort in batches
  S->>S: Build one vector per event and route
  S->>S: Shadow scores share the vector
  W->>S: Record delayed outcomes once
  W->>P: Evaluate at maturity
  P->>J: Compare revision and commit route with evidence
  alt Unhealthy active child
    P->>J: Freeze route and verify fallback
    P->>J: Commit restoration or manual intervention
    W->>S: New observations only if restoration succeeded
    P->>J: Verify or mark unresolved
  end
```

## Statistical design

The worker assigns each account using the first 64 bits of SHA-256 over canonical
JSON containing release identity, routing salt and account ID. A fixed bucket
below the allocation receives the child. Increasing the percentage preserves
all prior child assignments. No labels enter routing. Routing keys are scoped
to the isolated workspace. The same artifact and validation cohort intentionally
reproduce the same bucket map across experiments.

Shadow traffic uses paired scores on one shared point-in-time vector. Only the
incumbent score affects the decision. During canary, each request receives one
score. The arms contain different accounts and can have different prevalence.
The default allocations are 0%, 25%, 50%, 100%. Five and ten percent are
supported by Strategy but usually cannot meet 100 mature observations per arm
in one bounded cohort. A hold ends the run with no automatic expansion.

Each stage uses a new memory snapshot and independent transaction IDs. The 35-day
gap exceeds the longest 30-day feature lookback. The deployed recipe uses basic
features. Do not reuse this history reset for a model requiring longer state.
Each snapshot processes at most 512 transactions in groups of at most 32.
The parent retains compact pseudonymous decision and outcome evidence and routing
revisions. A retry within a cohort returns the recorded decision. A stale cohort
cannot commit. There is no cross-process idempotency service.

Health requires at least 100 mature observations per relevant arm, five per class
and 90% coverage. Recall must reach 0.75, FPR must stay at or below 0.20, AP
must be within 0.075 of the trusted reference and cost cannot exceed reference
plus 25 paise per event. In comparative stages require at least 0.10 AP gain,
lower cost and no Brier or recall regression. Also enforce channel support,
recall and FPR. Mean scoring plus shadow time is limited to 25 ms per event.
Errors block progression. The Wilson interval for recall is descriptive.
Only one channel is represented in this fixture. No traffic-arm significance
or production SLO claim follows from these synthetic samples.

## Experiments and interpretation

G attempts an improved release. H changes the relationship during canary. I
restores the original fraud relationship after promotion. J corrupts only an
in-memory child copy. K supplies only 40 observations. L corrupts the fallback
copy before safety validation. M injects an interruption before commit and one
after commit, then retries twice. The release policy sees model identities,
health and revisions. It never receives the scenario letter.

Static scoring replays exactly the same later transactions with the frozen parent.
The common prefix includes the reference, degradation, validation and comparison
cohorts. The scheduled strategy has one opportunity on day 21. In this experiment
it coincides with the evidence-driven fit. They share that execution, including
all subsequent gates. The comparison refuses a different cutoff. It cannot estimate
an advantage over another schedule. Costs are illustrative paise. Compare costs
within a scenario because stopping points differ between scenarios.

The time-of-day probe fits a separate full-day model on 240 examples, with a
later validation cohort. It compares both models using the same 120 fresh amounts
at midnight, 06:00, noon and 18:00 UTC. The reported cyclic contribution sums the
encoded hour sine and cosine terms times their fitted coefficients in logit units.
This is a model contribution, not proof of causation. The probe never changes
the registered models. It does not verify full recovery outside the controlled hour.

## Interview questions

- **Why wait after retraining?** Independent results can fail to generalize. Shadow
  checks decision differences before exposure, then canary limits actual exposure.
- **How do retries avoid duplicates?** Actor and event identity bind a prediction
  to its payload. Rollback uses the fenced pending revision as its operation key.
- **How do loops stop?** One admitted training attempt, a cooldown, terminal release
  states and a frozen release identity prevent automatic reselection of a failed child.
- **When does rollback trigger?** An operational failure or an unacceptable mature
  verification cohort freezes the active child. Restoration requires a verified target.
- **What if the parent is also bad?** Missing integrity evidence requires manual
  intervention. Failed post-restore quality leaves recovery unresolved.
- **How do we avoid future labels?** Replay checks prediction, receipt, availability
  and maturity timestamps. Verification uses a separate later cohort.
- **Why no production activation?** The experiment lacks operational approvals,
  persistent release ownership, live concurrency evidence and real-world validation.
