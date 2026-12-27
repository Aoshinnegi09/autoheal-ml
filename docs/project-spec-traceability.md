# PROJECT_SPEC traceability · Final review

T = fully implemented and tested for the stated local scope. P = implemented but partially verified. D = demonstration only. M = missing. B = blocked by resources or authorization. O = optional. The original specification controls acceptance.

| Section | Requirement | Phases | Status | Evidence or gap |
|---|---|---|---|---|
| 1 | Purpose | P1, P16 | P | Core functional, full delivery open |
| 2 | Scope | P1, P16 | P | Advanced scope incomplete |
| 3 | Architecture | P1 | P | Modular local architecture |
| 4 | Resource budget | P1 | T | Resource admission tests |
| 5 | Configuration | P1 | T | Settings validation tests |
| 6 | Database | P2 | B | Engine metadata matched, live database unverified |
| 7 | Transaction contract | P2 | T | Contract and timestamp tests |
| 8 | Synthetic generator | P2 | T | Seeded generation tests |
| 9 | External data | P12 | P | Streaming CLI fixture-tested, external data deferred by user |
| 10 | Batch ingestion | P3 | P | Offline ledger, live SQL pending |
| 11 | Streaming | P3, P15 | M | Continuous broker and stream recovery |
| 12 | Quality gates | P3 | P | Ingestion gates, live validation pending |
| 13 | Delayed feedback | P3, P6 | P | Revision tests, live persistence pending |
| 14 | Historical features | P4 | T | Point-in-time history tests |
| 15 | Feature consistency | P4 | P | Fresh-process CPU research bundle verified on eight cases |
| 16 | Evaluation splits | P4, P5 | P | Development boundaries verified, final protocol unopened |
| 17 | Preprocessing | P5 | P | Train-only transforms, research estimators evaluation only |
| 18 | Baseline models | P5 | T | Seven original sklearn designs retained |
| 19 | Advanced models | P12 | P | CPU XGBoost verified, LightGBM deferred |
| 20 | Tuning | P12 | P | Small grid, no Optuna |
| 21 | Metrics | P5 | P | Development metrics only |
| 22 | Decision threshold | P5 | P | Constrained threshold slice, no promotion result |
| 23 | Experiment tracking | P6 | P | Local JSON, MLflow missing |
| 24 | Registry | P6 | D | Controlled selection and recovery only |
| 25 | Inference API | P6 | D | Authenticated synthetic scoring |
| 26 | Monitoring windows | P7 | D | Bounded replay windows |
| 27 | Feature drift | P7 | D | PSI, KS, Wasserstein and categorical tests |
| 28 | Multivariate drift | P13 | P | Account-held-out domain classifier, stable and shift controls |
| 29 | Prediction drift | P7 | D | Score shift reports |
| 30 | Performance monitoring | P7 | P | Mature labels, streaming detector evaluation incomplete |
| 31 | Investigation | P8, P13, P14 | P | Explanations and suspected causes, native booster terms only |
| 32 | Incident lifecycle | P8, P14 | D | Synthetic incident timeline |
| 33 | Retraining policy | P9, P14 | D | Eligibility and cooldown tests |
| 34 | Candidate training | P9, P14 | D | Synthetic retraining |
| 35 | Promotion gates | P9, P14 | D | Gates retained, no production approval |
| 36 | Shadow evaluation | P10, P14 | D | Paired shadow scores |
| 37 | Canary release | P10, P14 | D | Sticky allocation |
| 38 | Rollback | P10, P14 | D | Synthetic rollback and verification |
| 39 | Failure simulation lab | P8, P11, P14 | D | A–M cases |
| 40 | Replay and time machine | P11, P14 | P | Cutoff replay, no general historical restoration |
| 41 | What-if simulator | P11, P14 | D | Bounded logistic history replay and sensitivity controls |
| 42 | Dashboard | P8, P14 | P | Dashboard functional, broader spec pending |
| 43 | Research benchmark | P13, P14 | P | Independent synthetic holdout and paired trigger pilot |
| 44 | Delivery and acceptance | P1, P15, P16 | P | Local verification, release acceptance pending |

## Phase rollup

| Phase | Status | Evidence or gap |
|---|---|---|
| P1 | P | Settings, admission, tooling |
| P2 | B | Synthetic generation works, live database pending |
| P3 | P | Ingestion ledger, streaming open |
| P4 | P | Feature replay and development EDA |
| P5 | P | Baseline comparison, promotion withheld |
| P6 | P | JSON records, offline registry, demo API |
| P7 | D | Monitoring windows and statistical tests |
| P8 | D | Incident replay and dashboard |
| P9 | D | Retraining, rejection and cooldown |
| P10 | D | Shadow, canary and rollback |
| P11 | P | Simulations and replay, bounded synthetic what-if |
| P12 | P | CPU XGBoost and grid verified, LightGBM and Optuna deferred |
| P13 | P | Paired AP and explanations, domain classifier and native booster contributions tested, standalone SHAP deferred |
| P14 | P | Dashboard plus research evidence |
| P15 | O | Optional infrastructure deferred |
| P16 | P | Offline security and regression checked, hosted CI and deployment verification pending |

Optional CPU neural networks, resampling, Evidently and optional infrastructure remain deferred. See [test evidence](../TEST_RESULTS.md), [research design](ml-architecture.md), [database limitations](database-recovery.md) and [release scope](releases.md).

## Implementation and validation crosswalk

Source paths start under src/autoheal and test names under tests/unit. Status in the section table is scoped to the cited evidence. A passing unit does not certify every requirement in its row.

| Sections | Implementation | Evidence | Remaining action |
|---|---|---|---|
| 1–5 | core/config.py, core/resources.py, core/logging.py | test_config.py, test_resources.py, test_logging.py | P1 verify clean installation and host portability |
| 6–8 | db/models.py, contracts, synthetic | test_database.py, test_synthetic.py | P1 live database identity and schema verification |
| 9 | ml/paysim.py | test_holdout.py | P3 external benchmark deferred by user |
| 10–13 | ingestion, db/ingest.py, db/supervision.py | test_ingestion.py, test_persistence.py | P1 verify real transactions and restart. P2 continuous streaming |
| 14–17 | features/history.py, features/dataset.py, ml/backend.py | test_features.py, test_ml.py | P2 extend bundle parity beyond reviewed recipe |
| 18–22 | ml/models.py, ml/trees.py, ml/holdout.py, ml/cpu_study.py | test_ml.py, test_holdout.py, test_cpu_study.py | P2 independent replication and broader advanced experiments |
| 23–25 | backend/registry.py, backend/service.py, backend/http.py | test_backend.py, test_security.py | P1 persistent application verification. P2 external tracking |
| 26–31 | monitoring/stats.py, monitoring/windows.py, ml/diagnostics.py | test_monitoring.py, test_research.py | P2 continuous detectors and independent attribution evaluation |
| 32–35 | monitoring/engine.py, monitoring/recovery.py | test_monitoring.py | P2 interruption tests across worker restarts |
| 36–40 | release, monitoring/simulation.py | test_release.py | P2 broaden replay periods and durable release ownership |
| 41–43 | frontend/src, ml/holdout.py, ml/xgb.py | frontend/src/App.test.tsx, test_cpu_study.py | P1 live UI acceptance. P2 broaden sensitivity validation |
| 44 | .github/workflows/ci.yml, tools | verify_workflow.py, integration/test_ci_postgres.py pending | P1 actual clean delivery, hosted checks and release authorization |
