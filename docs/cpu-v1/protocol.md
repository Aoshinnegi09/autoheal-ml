# CPU comparison v1
Execution pilot seed 810 at 2000. Independent synthetic behavior-v1 seeds 811,812,813
at 4000 each, no repeats for tuning. Same DEFAULT schema and Step 64 split and
quality checks. Train [0,25), validation support [25,35), sigmoid [35,42),
select [42,46), evaluate [46,50). Six hours maturity plus availability.
Fixed one-fit budget per design. Existing logistic, balanced, forest, GRID 0
and GRID 4 plus XGBoost CPU 3.2.0 histogram binary logistic, seed 42,
32 rounds, depth 3, eta .06, L2 1, min child weight 5, max_bin 63, one
thread. Positive weights 1 or training negatives/positives. Shared training-only
unscaled tree preprocessor. No early stopping for matched fits. Optional early
stopping using validation tested separately. No tuning on these results.
Report AP, ROC, confusion and calibration metrics, runtime, RSS, fixed .5 versus
frozen sigmoid selection with 16 reviews max, recall >= .10, FPR <= .10.
Costs INR 500 per miss, 5 per false alarm and 2 per review. Top 1/5/10/20%
sensitivity only. Compare XGB minus histogram AP by 300 paired account draws.
Summarize all seeds equally. No promotion. No external data. Explain first
eight eligible evaluation cases by raw margin. For sensitivity choose two
eligible cases nearest raw logistic .5 per seed, break ties by arrival.
Recompute same nine input variants as Step 64, unchanged cutoff .5.
20724c074141ec99d3470320e000911c4f530f2304c8e69020d2b3a1423c5587  requirements-xgb.lock
a7233257df4b93368ead4e1aababaf63f0749eaf0fe3d786b0d0b015c5f642e7  src/autoheal/ml/backend.py
9e15d900115b411511b2f81cae1efaab2a6f7b568d62379df304a7da59edcae8  src/autoheal/ml/cohort.py
c65bb85dcfd72fac4f415cdf46bf1ef050b8a07163bb99d741d0d017077e84e6  src/autoheal/ml/comparison.py
1ba486ab60eff36ea2801c88a0023af473dc059b9f86f92003c8656f0b94196d  src/autoheal/ml/models.py
c70fefd677dfbc232dd38b6a620ba79817f12b50980fca13b215fa6065de157e  src/autoheal/ml/research.py
5545051b37ea7e102b0ccdf9870cf5689c0bbd45c86311394da0d660742f0f8c  src/autoheal/ml/holdout.py
6077a2213944379df9b3d42f6c1a68f5acd5ed212af806b8d470e028b614fed8  src/autoheal/ml/metrics.py
2690a4c84b5f64912fdf6816678e34620b660de0b5ac77d20e7eb296118fc3e9  src/autoheal/features/__init__.py
eaf5390c31795068a4dde2075b11ba203760c9f75fd8194a3b0ba828aaf825c4  src/autoheal/features/analysis.py
2c36919cf94630402069662631babd734acbc201f85f39ef8cbf49974813770f  src/autoheal/features/dataset.py
ba728dead7fd250aa27015ec6740d33a81518cbaaa53cb858f5b0dcaec12dc1b  src/autoheal/features/history.py
4f6f3f4b300a05f5430facd8e19b6d38fbb32a834d2e612346671bca72493466  src/autoheal/features/quality.py
