# Synthetic model comparison

Equal-weight means over seeds 63, 64 and 65. These are validation results for behavior-v1 only. Full confusion matrices and diagnostics are in [the JSON records](research-v1/). The fixed cutoff is inclusive at 0.5, even for the anomaly baseline, where the number has no probability interpretation. Batch prediction times include feature-frame conversion.

| Design | Train AP | Validation AP | ROC-AUC | Recall | Review share | Mean fit ms | Batch ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| account | 0.3219 | 0.2962 | 0.7513 | 0.0235 | 0.0040 | 159.3 | 54.5 |
| balanced | 0.3619 | 0.3181 | 0.7529 | 0.6433 | 0.3123 | 196.5 | 54.3 |
| basic | 0.2017 | 0.1881 | 0.6479 | 0.0000 | 0.0000 | 112.4 | 44.0 |
| boost | 0.6090 | 0.3427 | 0.7718 | 0.0139 | 0.0022 | 353.7 | 63.4 |
| forest | 0.4956 | 0.3112 | 0.7578 | 0.0000 | 0.0000 | 189.5 | 52.7 |
| isolation | 0.1473 | 0.1633 | 0.6572 | 0.2475 | 0.1380 | 177.3 | 57.8 |
| logistic | 0.3785 | 0.3097 | 0.7550 | 0.0620 | 0.0125 | 200.2 | 57.4 |
| merchant | 0.3546 | 0.2919 | 0.7402 | 0.0424 | 0.0067 | 190.8 | 64.5 |
| prior | 0.1022 | 0.0995 | 0.5000 | 0.0000 | 0.0000 | 170.1 | 57.9 |
| tree | 0.4586 | 0.2275 | 0.6835 | 0.1217 | 0.0309 | 206.7 | 56.0 |
| tuned | 0.6828 | 0.3372 | 0.7707 | 0.0355 | 0.0072 | 307.4 | 53.0 |
| weighted_boost | 0.5280 | 0.3445 | 0.7738 | 0.6183 | 0.2920 | 351.4 | 60.4 |
| weighted_forest | 0.5255 | 0.2993 | 0.7381 | 0.4957 | 0.1916 | 184.3 | 62.8 |

AP is the precision-weighted sum of recall increases. The separate pr_auc field uses trapezoids over recall, starting at precision 1. Tied scores enter together. Top ten review metrics break ties by stable arrival order. Null marks undefined divisions. Accuracy is secondary. A prior classifier misses all positives despite about 90% accuracy.

The prior estimates prevalence. Logistic regression tests linear additivity. Trees expose interactions but can overfit. Random forests average trees at extra memory cost. Isolation Forest ranks unusual transactions without labels. Histogram boosting adds small trees sequentially to reduce classification loss. Its balanced variant ranked highest on average but flagged about three in ten transactions. These comparisons confer no release eligibility.
