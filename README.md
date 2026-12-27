# AutoHeal ML

### Self-Healing Machine Learning & Model Monitoring Platform

A fraud model can keep answering requests while its decisions get worse. AutoHeal ML follows a synthetic transaction from ingestion to prediction, waits for reliable feedback, and uses that evidence to decide when to investigate, retrain or restore an earlier model.

**Try the [recorded demonstration](docs/quick-start.md) · [Browse the gallery](docs/dashboard-gallery.md) · [Review acceptance evidence](docs/final-acceptance.md)**

![Scenario I showing the restored model and release timeline on synthetic traffic](docs/screenshots/I-overview.png)

The preview shows one deliberately constructed recovery cohort. Its percentages describe that cohort alone. All financial amounts are simulated.

## What happens when a model fails?

| Evidence | Decision | Example |
|---|---|---|
| Input distribution changes | Investigate and wait for performance evidence | B |
| Data is corrupt or feedback is late | Block training or wait for labels | D, E |
| Mature performance repeatedly deteriorates | Fit and independently compare a challenger | C, F |
| A staged release becomes unhealthy | Halt expansion or restore the verified parent | H, I |
| The fallback fails integrity checks | Freeze unsafe scoring and request human intervention | L |

[Thirteen controlled scenarios](docs/failure-scenarios.md) cover normal operation, rejection, recovery and interrupted rollback. In I the simulation committed one rollback and checked the restored model on a later population. In M retries also resulted in one committed rollback.

## Architecture

```mermaid
flowchart LR
  T[CSV or Parquet] --> V[Validation and quarantine]
  V --> H[Point-in-time features]
  H --> M[Model evaluation]
  M --> R[Registry]
  R --> P[FastAPI scoring]
  P --> O[Delayed outcomes]
  O --> D[Drift and performance]
  D --> C[Controlled recovery lab]
  C -->|Demo only| R
  U[React console] --> P
  U --> E[Recorded evidence]
```

Python 3.11, NumPy, pandas, PyArrow, Pandera and scikit-learn support the pipeline. CPU XGBoost is an optional research backend. FastAPI serves the authenticated memory demo. SQLAlchemy, Alembic and PostgreSQL support a separate persistence path awaiting live acceptance. React, TypeScript and Vite provide the dashboard.

## Evidence worth inspecting

- **193 default features** use historical activity available at scoring time. Training folds own imputation, encoding and scaling. [Feature rules](docs/feature-engineering-guide.md)
- **Seven CPU comparison configurations** across three synthetic cohorts. Mean average precision was 0.3737 for weighted histogram boosting and 0.3517 for unweighted XGBoost. No model qualified for production. [Research summary](docs/research-summary.md)
- **Recovery has explicit stop conditions.** Drift alone cannot authorize retraining. A challenger must satisfy independent quality gates. [Decision flow](docs/self-healing-architecture.md)
- **Quality gates** include strict typing, regression, 90% minimum statement coverage and hash checks. [Measured results](TEST_RESULTS.md) · [Hosted CI design](docs/ci-cd.md)

## Run the demonstration

From a provisioned Ubuntu WSL checkout, run these commands in separate terminals. For recorded evidence use only the first. Disable clipboard history and sync before opting into the second.

```bash
bash local-demo.sh frontend
```

```bash
bash local-demo.sh backend-copy
```

Open [the local dashboard](http://127.0.0.1:5173). Select **Connect**, paste the temporary token once, start the session, clear the clipboard and select the backend workspace. Use synthetic data only.

[Fresh installation and native Linux](docs/quick-start.md) · [Interview walkthrough](docs/demo-walkthrough.md) · [API reference](docs/api-reference.md)

## Explore the repository

| Directory | Start here |
|---|---|
| src/autoheal | [Architecture and data flow](docs/architecture.md) |
| frontend | [Console architecture](docs/frontend-architecture.md) |
| migrations | [Database design](docs/database-architecture.md) |
| tests and tools | [Contribution guide](CONTRIBUTING.md) |
| docs | [Documentation index](docs/README.md) |

[Security](SECURITY.md) · [Technical decisions](DECISIONS.md) · [Original specification](PROJECT_SPEC.md) · [Final report](FINAL_PROJECT_REPORT.md)

## Scope and next checks

One local operator, bounded synthetic data and simulated releases. No production banking integration or real-world benefit is claimed. Live database recovery, hosted CI and independent release provenance remain open. [Known limitations](KNOWN_LIMITATIONS.md)

[MIT License](LICENSE) · Copyright (c) 2026 Aoshin Negi. Third-party components retain their own licenses.
