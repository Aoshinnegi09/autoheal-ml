# Step 63 · research architecture

```mermaid
flowchart LR
  S[behavior-v1 stream] --> H[Arrival-ordered history]
  S --> L[Separate outcome ledger]
  H --> F[Versioned 193 features]
  F --> Q[Training admission]
  L --> Q
  Q --> I[Expanding folds]
  I --> M[Refit on training]
  M --> V[Temporal validation]
  M --> C[Frozen estimator + sigmoid]
  C --> T[Threshold policy study]
  V --> R[Evaluation-only JSON]
  T --> R
  R --> D[Simulation lab research comparison]
```

The original benchmark, A–M recovery scenarios, new behavior-v1 study and
optional PaySim reader have separate identities. No new experiment loads
the original promotion or sealed records. No new estimator enters serving.
The existing NumPy baselines and JSON bundle checks are preserved.

The new cohort starts 2025-01-01 UTC. Half-open day intervals are training
[0,25), validation [25,35), calibration [35,42) and threshold [42,50).
The plan reserves [50,55) and [55,60) but generates no events there.
Resolve the latest eligible revision at the respective end and require
six hours of age. This removes recent events near every boundary. There is
no additional embargo. The original benchmark retains its own clock and
maturity assumptions. All preprocessing fits before the evaluated period.

Read [source diagnosis](dataset-quality.md), [features](feature-engineering.md),
[models](model-comparison.md), [tuning](hyperparameter-optimization.md),
[calibration](model-calibration.md), [explanations](explainable-ai.md),
[tracking](experiment-tracking.md), [uncertainty](statistical-evaluation.md),
[ablations](ablation-studies.md), [monitoring](advanced-monitoring.md) and
[traceability](project-spec-traceability.md). See [interview notes](ml-interview-guide.md).
