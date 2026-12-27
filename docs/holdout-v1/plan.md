# Frozen synthetic holdout v1
Pilot 706 at 2000 events for execution checks only. Report every seed 707,708,709
with 4000 behavior-v1 events each. No retuning, no original data.
Reuse DEFAULT features and sklearn train preprocessing from the hashed sources.
Days [0,25) train, [25,35) support check only, [35,42) frozen sigmoid,
[42,46) calibrated threshold selection using existing select with 16 reviews
(32 per eight days), [46,50) independent evaluation. Six hours maturity and
known outcomes by each end. Require existing quality, convergence and support gates.
One fit each of recipes logistic, balanced, forest and boost GRID 0 and 4.
Compare raw and sigmoid fixed .5, selected if feasible, and retrospective top
1/5/10/20 percent by calibrated score with arrival tie breaks, rounded down.
Costs ₹500 miss, ₹5 false alarm, ₹2 per review. Report per seed, no promotion.
Domain diagnostic uses transaction amount, channel and category only with
disjoint accounts. Hypotheticals use raw logistic and .5, first two eligible examples.
Separate policy simulation seeds 707–709. Logistic on two normal inputs,
12 windows of 200 events. Static, scheduled every third window and adaptive
after observed error exceeds .22 with two-window cooldown. Compare stationary,
brief (window 5), sustained (5 onward), repeated (3–5 and 9–11), gradual
and delayed sustained sign reversals. Train on latest revealed half-window,
challenge on second half with strictly lower cost required. No deployment.
a7233257df4b93368ead4e1aababaf63f0749eaf0fe3d786b0d0b015c5f642e7  src/autoheal/ml/backend.py
c65bb85dcfd72fac4f415cdf46bf1ef050b8a07163bb99d741d0d017077e84e6  src/autoheal/ml/comparison.py
1ba486ab60eff36ea2801c88a0023af473dc059b9f86f92003c8656f0b94196d  src/autoheal/ml/models.py
6077a2213944379df9b3d42f6c1a68f5acd5ed212af806b8d470e028b614fed8  src/autoheal/ml/metrics.py
9e15d900115b411511b2f81cae1efaab2a6f7b568d62379df304a7da59edcae8  src/autoheal/ml/cohort.py
c70fefd677dfbc232dd38b6a620ba79817f12b50980fca13b215fa6065de157e  src/autoheal/ml/research.py
2690a4c84b5f64912fdf6816678e34620b660de0b5ac77d20e7eb296118fc3e9  src/autoheal/features/__init__.py
eaf5390c31795068a4dde2075b11ba203760c9f75fd8194a3b0ba828aaf825c4  src/autoheal/features/analysis.py
2c36919cf94630402069662631babd734acbc201f85f39ef8cbf49974813770f  src/autoheal/features/dataset.py
ba728dead7fd250aa27015ec6740d33a81518cbaaa53cb858f5b0dcaec12dc1b  src/autoheal/features/history.py
4f6f3f4b300a05f5430facd8e19b6d38fbb32a834d2e612346671bca72493466  src/autoheal/features/quality.py
