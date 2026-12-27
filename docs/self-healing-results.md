# Self-healing results

The incident clock measures synthetic time. The release execution measurements use a local performance counter. Separate windows prevent a model from certifying itself on the training cohort.

| Case | Before AP | Later AP | Detection hours | Recovery days | Execution seconds |
|---|---|---|---|---|---|
| A | 1.0000 | — | — | — | 0.5624 |
| B | 1.0000 | — | 1.5000 | — | 0.5434 |
| C | 0.1834 | 1.0000 | 1.5000 | 28.0000 | 2.5326 |
| D | 1.0000 | — | 1.5000 | — | 0.6095 |
| E | — | — | 1.5000 | — | 0.4452 |
| F | 0.1834 | — | 1.5000 | — | 1.6404 |

| Case | State | Committed rollbacks | Rollback path ms |
|---|---|---|---|
| G | RECOVERY_VERIFIED | 0 | — |
| H | CANARY_FAILED | 0 | — |
| I | ROLLBACK_VERIFIED | 1 | 12.1077 |
| J | REJECTED | 0 | — |
| K | HOLD | 0 | — |
| L | MANUAL_INTERVENTION | 0 | 12.8436 |
| M | ROLLBACK_VERIFIED | 1 | 37.1033 |

A dash indicates no measurement. L spent time checking the target and committed no rollback. M recovered with one commit despite retries. The scheduled and evidence-driven strategies shared a fit on day 21, so this fixture cannot identify a superior schedule. Costs are simulated. Consult the [case matrix](failure-scenarios.md) and [protocol](releases.md).

## Fresh Scenario I cross-check

The current loopback run reached ROLLBACK_VERIFIED. The active model failed recall, false positive rate, AP, modeled cost and web-channel checks. Following rollback all five passed in the later cohort, with 84 true negatives, zero false positives, four missed positives and 32 true positives. The current run measured about 10.85 ms on the rollback path. The table above retains the original run. Both refer to simulated controls, not an operational service-level guarantee.
