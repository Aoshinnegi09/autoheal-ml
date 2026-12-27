# Development ablations

The logistic variants add feature families cumulatively. Mean validation AP
rose from 0.1881 with current and calendar inputs to 0.2962 with account
history. Adding merchant history gave 0.2919 and the full set including
pair history gave 0.3097. In seed 65 the paired full-minus-basic interval
included zero. These changes measure the pipeline under correlated inputs.
They do not identify independent causal effects.

Balanced logistic increased mean recall from 0.0620 to 0.6433 but review
share rose from 0.0125 to 0.3123. Weighted boosting likewise flagged 29.2%
at 0.5. Forest weighting lowered mean AP and the effect varied by seed.
Oversampling, SMOTE and validation resampling were excluded. Review
[calibration](model-calibration.md) and the [intervals](statistical-evaluation.md)
before interpreting any single best row.

## Separate retained recovery comparison

Illustrative INR from release-results-v1.json. Compare policies only inside
one row because stopping times differ.

| Case | Static | Scheduled | Intelligent |
|---|---:|---:|---:|
| G | 4421 | 3099 | 3099 |
| H | 1564 | 1965 | 1965 |
| I | 4089 | 3493 | 3493 |
| J | 1364 | 1364 | 1364 |
| K | 1495 | 1460 | 1460 |
| L | 4049 | 3453 | 3453 |
| M | 4089 | 3493 | 3493 |

Case H cost ₹401 more than static. The scheduled and intelligent triggers
coincided and shared an execution. These ties cannot establish that one
schedule is superior. Cases D, E, F, H, L and M test distinct safeguards.
They are not randomized leave-one-safeguard-out estimates. No safety gate
was disabled. Economic and operational success are separate questions.
