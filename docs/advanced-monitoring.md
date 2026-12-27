# Monitoring boundaries

Existing monitors retain smoothed reference-bin PSI, KS statistic with
tie and sample checks, Wasserstein distance, categorical Jensen–Shannon
divergence in bits, supported chi-square tests, unseen categories, missingness,
score drift and mature-label performance. Holm corrections and practical
effect gates remain unchanged. The new study describes tuned validation to
later score PSI of 0.0169, 0.0055 and 0.0242. No retraining decision follows
from these numbers. A shift in the input mix, positive rate, conditional
fraud relationship, score distribution and data validity are different claims.

monitoring/sequential.py adds an advisory one-sided Page-Hinkley replay
on incorrect decisions. Supply one resolved eligible example per event and
a frozen binary decision. Order by the later of availability and maturity,
then event ID. Accumulate error minus running mean minus 0.005 and signal
when the rise above the running minimum exceeds 8 after at least 30 examples.
Reset after signaling. Corrections require replay rather than an extra error
for the same event. Tests use controlled errors. Sensitivity has not been
validated on production streams. This function cannot retrain or promote.

A domain classifier would need time-aware cross-fitting and a check for
trivial timestamp or ID separation. It remains missing. ADWIN and Evidently
were not added. Existing A–M cases cover stable operation, shift, insufficient
labels, degradation, bad input, rejection, staged rollout and recovery.
See [monitoring](monitoring.md) and [release controls](releases.md). Research
JSON is not valid lifecycle Evidence. A deployment candidate also requires
a verified serving format, independent evaluation and release authority.
