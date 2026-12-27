# Failure scenarios

Read [A–F](monitoring-results.json) at seed 58 and [G–M](release-results-v1.json) at seed 60. These are retained synthetic experiments. The detector sees transactions and outcomes. Only the generator knows the scenario.

| Case | Intervention | Observed state or action | Interpretation |
|---|---|---|---|
| A | Stable relationship | OBSERVE | Avoid needless work |
| B | Channel shift | WAITING_FOR_EVIDENCE | Investigate shift without training |
| C | Fraud relationship reverses | RECOVERED | Fit on mature degraded cohorts and verify separately |
| D | Invalid amounts | RETRAINING_BLOCKED | Quarantine and block training |
| E | Missing outcomes | WAITING_FOR_EVIDENCE | Wait for mature evidence |
| F | Original pattern returns during independent evaluation | CANDIDATE_REJECTED | Keep incumbent |
| G | Eligible child persists | RECOVERY_VERIFIED | Verify later cohort |
| H | Failure in canary | CANARY_FAILED | Halt expansion |
| I | Failure after activation | ROLLBACK_VERIFIED | Freeze child and verify restored parent |
| J | Invalid child artifact | REJECTED | Reject before exposure |
| K | Only 40 observations | HOLD | Await adequate support |
| L | Unsafe rollback target | MANUAL_INTERVENTION | Require a human operator |
| M | Interrupted rollback and retries | ROLLBACK_VERIFIED | Reconcile committed state and verify once |
