# A paired trigger experiment

[Protocol](holdout-v1/plan.md) and [observations](holdout-v1/policies.json). The small two-input sign-reversal simulator isolates the trigger from A–M release logic. It has roughly balanced labels and deliberately different economics from rare-event fraud. Every strategy starts from the same logistic fit on 100 observations. At each decision the latest revealed window is one step old, or three for delayed labels. A scheduled opportunity without post-start evidence is skipped. The adaptive policy uses observed past prediction error over 22% with two steps between attempts. Both strategies fit on the first 100 records of a revealed window and require lower cost on the other 100. Threshold 0.5 throughout. A successful challenge changes the simulation pointer only. No release approval or real deployment occurs.

|Scenario|Static ₹|Scheduled ₹|Adaptive ₹|Scheduled fits / rejected|Adaptive fits / rejected|
|---|---:|---:|---:|---:|---:|
|Stationary|53974|48771|53974|12 / 6|0 / 0|
|Brief|85649|191512|147478|12 / 1|6 / 0|
|Gradual|224252|116512|102058|12 / 1|6 / 0|
|Sustained|309240|92941|93647|12 / 0|3 / 0|
|Delayed|309240|188681|156901|9 / 3|6 / 2|
|Repeated|243372|376926|191210|12 / 0|9 / 0|

Mean cost per seed, counts summed across seeds. Static wins the brief change because updating to yesterday's regime is harmful. On sustained shift adaptive accuracy averaged .841 versus scheduled .834, yet scheduled cost less. The loss penalizes misses heavily. Adaptive made zero false triggers across 36 stationary windows. A scheduled fit is not an alert.

Post hoc descriptive timing counts windows from first >22% error to the second consecutive healthy window. For sustained shift both updating policies took two windows across seeds. With longer delays adaptive took four and scheduled five. Static was censored in all three sustained and all three delayed runs. Repeated shift censored all three scheduled runs. At 200 observations per high-error window, repeated-shift exposure totaled 3600 static, 6000 scheduled and 2400 adaptive. This proxy can miss individual errors. First action delay in JSON measures action from injected onset, not verified recovery. Seconds include scoring and candidate work, exclude common initial fit. Scheduled versus adaptive consumed about 15.0 versus 5.8 ms total on sustained shift.

Three seeds are a pilot. No powered comparison, prospective incident matching, universal policy ranking, operational recovery SLA or separate gate ablation. Corruption and rollback remain in the release suite. To reproduce after admission, call autoheal.ml.policies.comparison(seed, scenario) for each seed 707–709 and SCENARIOS value sequentially.
