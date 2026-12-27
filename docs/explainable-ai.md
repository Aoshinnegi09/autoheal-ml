# What moved the score?

The logistic model retains eight large absolute coefficients and the eight
largest signed contributions for the first eligible validation observation.
Each contribution is the fitted coefficient times the transformed input.
Adding every contribution to the intercept must reproduce the logit to
1e-8. The displayed eight alone need not sum to the logit. For seed 63,
prior pair count contributed −0.394 log-odds and hour contributed +0.252.
Changing the seed changes the example and fitted model.

For the forest, impurity importance measures accumulated decreases in
training impurity. It can favor features with many possible split points.
For logistic, forest and tuned boosting, permute one input family jointly
three times on validation. Report the mean AP decrease and retain negative
values. For the tuned model, account history produced AP decreases of
0.188, 0.216 and 0.176. On the later threshold window these were 0.221,
0.296 and 0.322. These diagnostics use at most 800 observations per window.
Correlated groups can substitute for one another and permutation can create
implausible rows. No causal interpretation or SHAP attribution is supported.

Open Simulation lab, select Open research comparison, then expand Feature
importance and local explanation. The account data are synthetic. No raw
payment records or account identifiers are displayed.

## Step 64
[What-if sensitivity](what-if-simulator.md) extends fitted logistic explanations to paired input changes. Top six signed terms are truncated for presentation. Full terms reconstruct each logit within 1e-8. These are conditional model calculations. No SHAP library or causal model was used.

## Interpretation boundary

[Native booster contributions](native-feature-contributions.md) add to the uncalibrated margin. The bias term is part of that sum. Applying the sigmoid to each term independently breaks additivity. [What-if exploration](what-if-simulator.md) changes an input while replaying a bounded history with the logistic model. A changed score demonstrates model sensitivity. It cannot establish that changing a payment channel prevents fraud.
