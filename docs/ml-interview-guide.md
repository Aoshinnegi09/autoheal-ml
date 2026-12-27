# Research interview walkthrough

Run the frontend from the Ubuntu repository root with
`bash local-demo.sh frontend` if it is not already open. Visit
http://127.0.0.1:5173/#/lab and choose **Open research comparison**.
Switch seeds and inspect the [curves](screenshots/research-curves.png).
Expand the trial, reliability and explanation sections. These local results
do not need a bearer token, database or new training run.

**Why is accuracy misleading?** A classifier that always says legitimate
gets about 90% accuracy on the new validation data but catches no fraud.

**Why temporal splits?** Random splitting can let future behavior inform
a past decision. Build history in arrival order and refit preprocessing
inside each training fold. Recheck when each label became available.

**How did you choose a model?** Average precision over two earlier validation
windows selected a histogram configuration. Later comparisons evaluate that
choice. The highest outer AP is descriptive and never triggers promotion.

**Why reject a higher AP model?** It can exceed review capacity, be badly
calibrated, lack a safe artifact or have too little independent evidence.
The new runs have no promotion or sealed results.

**What did tuning prove?** It did not improve mean validation AP here.
Searching six configurations on limited positives can favor sampling noise.

**What does an explanation mean?** Logistic terms add to the modeled log-odds.
Family permutation measures the loss of ranking after disrupting inputs.
Neither proves a transaction was fraudulent or identifies a cause.

**Does drift require retraining?** A changed transaction mix can leave
performance intact. Verify data quality and mature labels, then investigate
persistent practical degradation before training a candidate.

**Why roll back?** An unhealthy candidate can expose customers to errors.
Restore a verified previous route, then wait for evidence of restored health.
If that route is unsafe, request intervention. Case H shows a guarded
response can still cost more than doing nothing.

**What comes next?** Compare the named external boosters under matched
temporal budgets after dependency approval. Freeze a protocol for independent
evaluation before opening any protected cohort.

## Step 64 questions

**Why gradient boosting?** Small sequential trees capture interactions between behavior and amount. Histogram bins limit CPU cost. It had the best mean AP on the new holdouts, but weighted boosting cost less.

**Why avoid accuracy alone?** A classifier can pass most legitimate transactions and miss every fraud. Examine precision and recall at an affordable review budget.

**How does validation differ from testing?** Validation guides choices. A later holdout evaluates choices already fixed. Repeated changes after seeing that result turn it into more validation data.

**Why independent testing?** Choosing a cutoff and quoting cost on the same rows rewards chance. The four later days let us measure misses and capacity violations after selection.

**Why calibrate?** Class weights alter probabilities. A sigmoid fitted on a separate period reduced weighted boosting mean Brier from .1603 to .0975.

**Does attribution establish cause?** No. A term describes the fitted model, and related inputs can share information. SHAP was not run.

**How does a hypothetical work?** Rebuild the same earlier history, change only allowed fields, recompute features and apply the original pipeline. Display precomputed differences without touching stored predictions.

**How do you detect joint drift?** Predict which window produced each example, testing on other accounts. A high AUC could signal changed relationships. Check proxies, individual statistics and eventual performance separately.

**Why can adaptive retraining lose?** Labels arrive late. By the time a trigger fires a brief shift may have ended. Scheduled updates can also have a useful head start.

**When is a model eligible?** Require mature independent performance, calibration, capacity, integrity, governance and release checks. No Step 64 model earned deployment.

**How does rollback protect users?** Stop the failing route, restore a verified previous version and check new outcomes. Repeated commands must preserve the revision and unresolved cases need manual review.

## Step 65 interview practice
**How is XGBoost different from a random forest?** A forest averages trees fitted to randomized samples. Boosting builds trees in sequence. Each tree uses the loss gradient and curvature to correct the current margin. The CPU study limits depth to three and applies small updates over 32 rounds.

**Why weight the rare class?** Most training events are legitimate. Weighting raises the penalty for missing fraud but can distort probabilities. Sigmoid calibration reduced weighted XGBoost mean Brier from .1783 to .0998. Class weighting did not improve its mean AP here.

**Why use time splits?** A historical decision cannot use a future label. A separate selection period makes later queue overruns visible. On 811 the XGBoost cutoff triggered 18 reviews despite a budget of 16.

**Why can ROC-AUC and recall disagree?** AUC measures ranking across cutoffs. Operations use one narrow part of the curve. On 812 histogram boosting found only one of 31 positives at its selected cutoff.

**What did native contributions explain?** They reconstruct the booster margin from a baseline and signed terms. The inverse logit gives the raw probability. A separate calibration model then adjusts risk.

**Why still consider external data?** PaySim has different simulation assumptions. Success there would test another source but could not establish live fraud performance. This optional evaluation was deferred.

**Why was no model promoted?** Every family failed a queue or recall limit on at least one seed. No release, external safety or production authority follows from experimental ranking.
