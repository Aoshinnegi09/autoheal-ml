# AutoHeal ML — Self-Healing Machine Learning and Autonomous Model Recovery Platform

## 1. Project identity

Build a production-style ML and MLOps platform for financial transaction fraud detection. Monitor deployed models, detect degradation, investigate possible root causes, trigger retraining automatically, validate candidates and control deployment or rollback. Demonstrate verifiable engineering skills relevant to ML Engineer, AI Engineer, Data Scientist, MLOps Engineer and Data Engineer roles.

## 2. Mandatory development rules

- Always read PROJECT_SPEC.md before implementing features. Inspect existing code before any change. Preserve working functionality and never overwrite unrelated files.
- Never ship placeholders, hardcode dashboard statistics, fabricate metrics or substitute fake API responses for working functionality. Provide evidence for every success claim.
- Never commit credentials or install Python dependencies globally. Do not automatically commit or push to GitHub.
- Obtain explicit approval before destructive operations, system-wide changes or paid service use. Preserve all Docker resources belonging to other projects.

## 3. Development machine

- Windows 11, AMD Ryzen 5 5625U (6 physical cores, 12 logical threads), AMD Radeon integrated graphics.
- 8 GB installed RAM, 7.34 GiB usable. Initial inspection found about 700 MiB available RAM and 107 GB free disk space. Availability varies.
- Docker Desktop with WSL2 and about 3.5 GiB Docker memory.
- Python 3.11.9 in the existing isolated `.venv`, Node.js 24.15.0 and npm 11.12.1.

## 4. Resource optimization

- Reuse `.venv`. When interpreter selection is uncertain on Windows, run `.\.venv\Scripts\python.exe` explicitly. Avoid unnecessary environment recreation and heavy dependencies. Use CPU-compatible ML libraries. Never install CUDA dependencies.
- Initially limit training to two CPU threads. Train models sequentially, run Optuna trials sequentially and limit other parallel work.
- Start with 10,000 synthetic transactions. Measure memory consumption before scaling up. Use compact data types and batches, prefer Parquet and avoid loading entire large datasets unnecessarily. Compute SHAP values on representative samples.
- Run FastAPI and React locally during development. Use a dedicated project-specific PostgreSQL Docker container. Run MLflow locally where appropriate.
- Keep Kafka, Airflow, Redis, MinIO, Prometheus and Grafana in optional infrastructure profiles. Never start all heavy services together.
- Check available memory before expensive work. Stop safely if resources are insufficient. Obtain permission before changing WSL2 memory settings.

## 5. Mandatory technical scope

Deliver a fully functional lightweight core first. Defer resource-intensive infrastructure without silently dropping any required capability.

- **Data** — batch ingestion, real-time event processing, data validation, feature engineering, point-in-time feature correctness and feature storage.
- **Model lifecycle** — ML algorithms, deep learning extensions, hyperparameter optimization, experiment tracking, model registry, real-time inference and delayed ground-truth feedback.
- **Monitoring** — data and prediction drift detection, concept drift investigation, root cause investigation, explainable AI and a professional monitoring dashboard.
- **Recovery** — automated retraining, champion-challenger comparison, shadow testing, canary deployment and automatic rollback.
- **Investigation and research** — failure simulation laboratory, model time machine, what-if prediction simulator, incident replay and research benchmarking.
- **Delivery** — CI/CD, automated testing, security and technical documentation.

## 6. Machine learning engineering

- Prevent train/test and temporal leakage. Use only features available at prediction time. Fit preprocessing on training data and reuse it at inference. Evaluate chronologically where appropriate. Never tune using final test labels.
- Set reproducible random seeds and track dataset, feature, model and code versions.
- Account for class imbalance. Prioritize fraud metrics such as precision, recall and PR-AUC over accuracy. Report genuine results, including negative findings.
- Data drift alone cannot establish concept drift. Investigate with ground truth when available. Never claim causation from correlation alone.
- Never retrain on critically corrupted data or automatically promote an unvalidated model.

## 7. Software engineering

- Use modular, reusable components. Follow Python coding standards, use meaningful names and type hints, and avoid unnecessary abstractions and complex microservices.
- Use structured logging, meaningful exception handling, external input validation, maintained API schemas and database migrations.
- Support Windows 11 and Linux. Pin compatible dependencies, maintain appropriate lockfiles and separate lightweight core, development and optional heavy dependencies.

## 8. Testing

Include appropriate tests in every implemented phase. Cover unit, integration, regression, end-to-end, ML validation, data leakage, statistical correctness, API, database, security, performance and failure recovery tests where applicable.

Never report unexecuted tests as passed. Never remove meaningful failing tests to obtain a passing result.

## 9. Progress tracking

Once development begins, maintain these records.

- `IMPLEMENTATION_STATUS.md` — classify each phase's deliverables as **Implemented and tested**, **Implemented but untested**, **Partially implemented**, **Not implemented** or **Blocked**.
- `DECISIONS.md` — record engineering choices and rationale.
- `KNOWN_LIMITATIONS.md` — document constraints, gaps and blockers.
- `TEST_RESULTS.md` — record commands, outcomes, failures and skipped checks.

Before each new phase, inspect the actual implementation and previous verification results.

## 10. Development workflow

1. Read AGENTS.md.
2. Read PROJECT_SPEC.md.
3. Inspect existing code and prior verification results.
4. Identify the current development phase.
5. Check available resources.
6. Implement the assigned functionality.
7. Run appropriate tests.
8. Debug and fix errors.
9. Run regression tests.
10. Update documentation and progress records.
11. Report verified results and outstanding gaps.
12. Wait for the next phase when instructed.

## 11. Student learning and interview preparation

The owner is a final-year B.Tech Computer Science student preparing for technical interviews. After every development phase, explain in easy English what was built, why it matters and how it works. Identify created files and important functions, trace the data flow and give run instructions and manual verification steps. Include concepts to study, likely interview questions with answers, common implementation mistakes and remaining limitations.

## 12. Initial instruction setup only

These restrictions apply only to the initial task of populating AGENTS.md. Edit only this file. Leave PROJECT_SPEC.md and .gitignore unchanged. Do not install dependencies, create application files or additional documentation, start Docker services, begin application development or commit anything. Verify file existence, non-empty content, required instructions and Git eligibility. Report size, sections and verification results.
