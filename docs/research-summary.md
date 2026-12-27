# Research summary

Question — Does a more complex learner improve fraud ranking under a fixed review budget? Use synthetic chronological cohorts. Fit on earlier observations, calibrate separately, select the cutoff before holdout and report later workload. The original sealed evaluation remains protected.

| Experiment | Evidence | Interpretation |
|---|---|---|
| Independent 707–709 | 275, 275 and 272 eligible examples with 35, 36 and 34 positives | Only one paired weighted boost versus logistic interval excluded zero. Sparse seeds and dependence limit inference. |
| CPU 811–813 | Mean AP 0.3499 logistic, 0.3737 weighted histogram, 0.3517 XGBoost and 0.3192 weighted XGBoost | Model family and weighting affect ranking. These means do not establish a universal winner. |
| Calibration | Weighted histogram Brier 0.1725 raw and 0.0969 after sigmoid | Lower squared probability error can coexist with low recall at the selected operating point. |
| Capacity | Mean unweighted XGBoost top 5% precision 0.454 and recall 0.165 | A retrospective batch ranking needs all scores. Online threshold workloads can drift. |

The controlled flip in scenario C is deliberately simple. Its later AP of 1.0 is unsuitable as a general benchmark. All monetary figures are modeled. No production model was selected.

[Protocols and paired uncertainty](independent-evaluation.md) · [CPU protocol](cpu-v1/protocol.md) · [All model results](capacity-aware-evaluation.md) · [Model cards](model-cards.md) · [Limitations](research-limitations.md)
