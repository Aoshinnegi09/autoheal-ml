# Learnability and source boundaries

## Earlier benchmark

The original seed-42 evidence remains in [TEST_RESULTS](../TEST_RESULTS.md).
Of 5,940 training arrivals, 4,954 were usable, including 135 positives.
Validation had 22 positives and 744 negatives, with 416 pending and 190
immature. The prevalence baseline AP was 0.02872, full logistic 0.03959,
basic logistic 0.05888 and the weighted forest 0.02866. The latter reached
0.27334 on training. This gap is consistent with high variance. Six
calibration positives did not meet the 20-per-class gate. Eight threshold
positives make recall jump by 12.5 percentage points for one additional hit.

The generator uses a low base rate, hidden burst and multiplier variables,
account-specific merchant and channel preferences, a night effect, random
draws and a 0.2% default label flip. Current amounts do not reveal a hidden
multiplier. Sparse histories across 300 accounts and 100 merchants make
preferences noisy to estimate. Repeated entities also reduce effective
independence. Slow labels and a 5% pending mechanism reduce support near
cutoffs. Training and validation eligible prevalences were 2.73% and 2.87%.
That small difference alone cannot establish concept drift. Prior family
permutation sometimes improved AP, consistent with noisy features. These
are plausible explanations, not identified causes. The original data files
and final outcomes were not opened by the new study.

## behavior-v1

A separate 50-day stream uses 100 accounts, 30 merchants, regular spacing
and a 0–44 second arrival lag. A repeat-account mechanism, merchant affinity,
relative lognormal spend, time, channel interactions, gradual mobile risk
and a merchant shift from day 35 enter a stochastic logistic rule. A separate
random stream draws labels with a 0.7% flip, a 1–18 hour delay plus 15 minutes,
and 3% missing outcomes. Latent baselines, random flags and probabilities
never enter the model. Regular spacing and high prevalence make this a
controlled learnability test, unsuitable for claims about real fraud.

| Seed | Train eligible / positive | Validation | Calibration | Threshold |
|---|---:|---:|---:|---:|
| 63 | 1902 / 206 | 746 / 67 | 506 / 66 | 585 / 76 |
| 64 | 1909 / 207 | 745 / 80 | 517 / 65 | 580 / 65 |
| 65 | 1905 / 171 | 741 / 75 | 504 / 59 | 593 / 72 |

## Optional external sample

[PaySim](https://github.com/EdgarLopezPhD/PaySim) simulates mobile money.
Check [the dataset listing](https://www.kaggle.com/datasets/ealaxi/paysim1)
and retain the exact version, attribution and license terms for any acquired
copy. Check redistribution and share-alike obligations before publishing
derivatives. No sample was downloaded or distributed. Use an independently
authorized UTF-8 CSV extract of at most 10,000 records and 4 MiB, with a
trusted SHA-256. Keep its acquisition manifest outside source control.

```python
from pathlib import Path
from autoheal.ml.paysim import read_sample
sample = read_sample(Path("data/local/paysim-sample.csv"), trusted_sha256)
```

The exact header is in ml/paysim.py. Step is a positive integer relative
hour. Preserve file order within equal hours and keep ties in one time slice.
Type is a five-value operation class. Amount is parsed into exact hundredths
of source units, never relabeled INR. isFraud is a separate binary target.
nameOrig, nameDest, all four balance fields and isFlaggedFraud are discarded.
Missing or invalid required fields, reordered columns, backwards time and
digest mismatch fail closed. No authentic arrival time, currency or label
availability can be recovered. This sample reader has fixture coverage only.
It does not authorize an external model evaluation.
