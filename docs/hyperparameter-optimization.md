# Bounded temporal search

Six deterministic configurations per seed vary histogram boosting leaves
(7 or 15), learning rate (0.06 or 0.12), and balanced weights for the two
0.06 configurations. Each fit uses 32 iterations, 63 bins, minimum leaf 20,
L2 of 1, no internal random validation split and model seed 42.
The first configuration is the untuned reference.

Maximize mean average precision over expanding fits ending at days 13 and
19, each evaluated over the next six days. Re-resolve outcomes at each
boundary. Ties keep the first configuration. The search checks a 120-second
budget between trials and resource admission before each fit. The documented
worker command supplies a separate 300-second process limit. Data and
arithmetic failures are recorded. Resource failures stop the run.

All 18 trials completed. Seeds 63 and 64 chose seven leaves at 0.12 without
weighting. Seed 65 chose the reference. Mean tuned validation AP was 0.3372
versus 0.3427 for the reference. Tuning did not improve these later results.
No Optuna, pruning service or external tracking server was used.
