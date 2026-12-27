# Calibration and decisions

Only the inner-selected histogram model was calibrated. A frozen estimator feeds a sigmoid trained on the calibration period. The existing minimum is 100 examples and 20 of each class. Isotonic was deferred because support for a flexible step function is limited. Report Brier mean squared loss and count-weighted absolute calibration gaps across ten equal-width probability bins. Only occupied bins are retained. The slope and intercept are a near-unpenalized logistic diagnostic on clipped logits in the later threshold slice.

| Seed | Calibration positives | Later n | Raw Brier | Sigmoid Brier | ECE | Intercept | Slope | Selected cutoff | Alerts | Recall | Fixed cost ₹ | Selected cost ₹ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 63 | 66 | 585 | 0.09626 | 0.09532 | 0.03487 | -0.107 | 0.922 | 0.45233 | 26 | 0.211 | 33083 | 30102 |
| 64 | 65 | 580 | 0.07843 | 0.07701 | 0.03530 | 0.368 | 1.299 | 0.39657 | 32 | 0.292 | 28565 | 23129 |
| 65 | 59 | 593 | 0.09032 | 0.08436 | 0.02886 | 0.130 | 1.141 | 0.43026 | 32 | 0.250 | 29098 | 27134 |

The later window is independent of calibration fitting, but is also used to select the threshold. Its cost reduction is in-sample for that decision. No promotion or final evaluation was performed. The inherited illustrative policy charges ₹500 per miss, ₹5 per false positive and ₹2 per review, with at most 32 reviews per eight-day slice, minimum recall 10% and maximum FPR 10%. Amount captured is reported separately and never added to this cost. Higher thresholds win exact cost and alert-count ties.
