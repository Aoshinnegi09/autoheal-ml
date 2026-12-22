# AutoHeal ML — Project specification

Reconstructed working draft for review. These requirements describe planned behavior, not completed work. Follow AGENTS.md. Review only until implementation is authorized.

## 1. Purpose

Build an educational fraud monitoring platform demonstrating detection, investigation, retraining, evaluation and reversible release. Do not make real lending or payment decisions.

### Evidence of competence

For ML, AI, data science, data engineering, MLOps and backend interviews, trace a decision from source event through features, prediction, delayed evidence and release history. Demonstrate correctness with reproducible commands, measured outcomes and limitations. Keep all scoring educational.

## 2. Scope

Run a local end-to-end demonstration first. Track optional integrations separately. Never report simulated or untested features as operational.

### Delivery tiers

- **Mandatory core (P1–P10)** delivers a lightweight local prediction, monitoring and recovery loop. Ship a working vertical slice before adding heavy services.
- **Required advanced work (P11–P16)** includes simulation, replay, what-if analysis, advanced model comparisons, optimization, explanations, research, dashboard completion, integration profiles and verified delivery. Later scheduling does not waive requirements.
- **Optional extensions** are PaySim, SMOTE/SMOTENC, CPU neural models, Evidently and individual external service integrations. Provide the six infrastructure profiles in §44. Their activation is optional. Track unavailable checks as blocked or untested.

## 3. Architecture

Use a modular Python package, FastAPI, a separate worker CLI, PostgreSQL and React. Keep model training out of request handlers. Document ownership and interfaces.

### Ownership and dependency groups

Keep one modular codebase. The API owns request handling and authorization, the worker owns durable jobs, and React consumes versioned APIs only. PostgreSQL owns operational state. Store immutable datasets and bundles by digest, with explicit retention for replay and rollback.

| Group | Engineering purpose |
|---|---|
| P1 foundation and development | Pydantic validates types, Pydantic Settings resolves environment configuration, Pytest checks behavior, lint and type checks catch regressions. |
| P2–P4 data | NumPy supplies seeded numerical operations, Pandas profiles tables, PyArrow streams Parquet, Pandera enforces batch schemas. SQLAlchemy handles persistence through Psycopg, Alembic evolves PostgreSQL schemas. |
| P4–P7 science | SciPy computes statistical tests and distances, Scikit-learn builds pipelines, models and evaluation metrics. Matplotlib produces reproducible figures and Seaborn summarizes distributions in a separate reporting group. |
| P6 serving and tracking | FastAPI serves typed REST contracts and OpenAPI. Install MLflow for on-demand experiment exploration separately from serving. |
| P8–P14 frontend | Use a separate npm lockfile and the runtime and testing tools in §42. |
| P12–P13 experiments | Separate boosting and Optuna tuning, SHAP explanations, optional CPU PyTorch and optional Evidently reporting. Load only needed libraries in each worker. |
| P1–P16 delivery | GitHub Actions runs CI. Docker isolates services and Docker Compose selects the database and optional profiles. |

Pin compatible dependency groups and preserve lockfiles. Verify fresh installs, imports, migrations, model reload and frontend builds on supported Windows and Linux targets. Record unverified combinations. Never require every group concurrently.

## 4. Resource budget

Reuse Windows Python 3.11 .venv. Limit training to two threads and one job. Check RAM before work; defer heavy jobs if unsafe. No global installs or unrelated Docker changes.

### Execution envelope

Follow AGENTS.md throughout. Target Windows 11, Ryzen 5 5625U (6 cores, 12 threads), 8 GB RAM (7.34 GiB usable), integrated Radeon, CPU-only Python 3.11.9 and Node.js 24.15.0 with npm 11.12.1. Use the existing .venv\Scripts\python.exe when uncertain. No CUDA, unnecessary environment recreation or unauthorized WSL2 changes. Recheck free disk and memory live. Historical 700 MiB free RAM and 107 GB disk are snapshots.

Run local FastAPI with one worker initially and React locally. Use dedicated Docker Desktop/WSL2 PostgreSQL within approximately 3.5 GiB Docker memory. Run MLflow on demand. Enforce two training threads across estimator and native pools, one training job, sequential trials and sampled SHAP. Start with compact types and batches of 500–1,000 as a pilot. Measure peak memory before scaling. Check headroom before and during heavy work, checkpoint safely or defer when insufficient. Never claim production-scale verification on this laptop.

## 5. Configuration

Validate typed settings at startup. Supply .env.example without credentials. Separate demo, test and manual-approval modes; fail closed on invalid settings.

### Configuration contract

Version settings for clocks, seeds, paths, resource reserves, thresholds, window sizes, budgets, retention and approvals. Validate ranges and cross-field invariants. Missing release policy disables release. Store redacted effective settings with each run. Keep secrets outside source and reports. Separate test and demo databases, queues, artifacts and credentials from manual mode. See §37 for approval constraints.

## 6. Database

Use SQLAlchemy and Alembic. Store transactions, predictions, label revisions, feature snapshots, runs, model versions, incidents, actions and routing revisions. Test migrations on isolated PostgreSQL.

### Persistence invariants

Use foreign keys, unique event and idempotency keys, append-only label and audit revisions, job leases and transactional state changes. Persist quarantine, manifests, window evidence and approvals. Index account/event time, transaction/label availability, model/prediction time, incident state, job due time and routing revision. Measure representative query plans and latency before and after indexing. Bound connection pools, statement timeouts and transaction duration. Test fresh and upgraded schemas, migration failure recovery, backup restore and concurrent writers.

## 7. Transaction contract

Require unique event ID, pseudonymous account, UTC event and arrival times, positive amount in minor units, currency, merchant and channel. Version schema; reject invalid units and unknown required fields.

### Validation and retries

Reject missing required or unknown fields under a closed schema, unknown versions, ambiguous timestamps, unsupported currencies and noninteger or overflowing amounts. Validate currency exponent and preserve original currency. Never sum unlike currencies without versioned as-of conversion. Same ID and canonical payload returns the prior result. Conflicting reuse is quarantined or returns HTTP 409.

## 8. Synthetic generator

Generate 10,000 seeded transactions with recurring accounts, seasonality, noisy imbalanced fraud and delayed outcomes. Save seed, parameters and checksum. Verify repeatability; document synthetic limitations.

### Independent dataset purposes

- **Engineering** starts at 10,000 for correctness and integration.
- **Demonstration** targets 25,000–50,000 if measured headroom permits. Disclose synthetic prevalence, injected failures and mature positive counts per decision cohort.
- **Research** grows progressively toward 100,000 or more only when bounded processing, observed positives, confidence interval widths, statistical power and resources justify it. Targets are not guaranteed capacities.

Separate seeds, manifests and permitted uses. Include overlapping class distributions, legitimate high-value and fraudulent low-value transactions, changing behavior, noisy labels and delayed confirmations. Check for deterministic shortcuts and target proxies using field provenance and single-feature diagnostics. Preserve generator version, clock origin and canonical ordering for repeatability.

## 9. External data

Provide an optional PaySim adapter with field mapping and provenance. Exclude post-event fields and target proxies. Never require private data for the demo.

### Adapter acceptance

Document source, usage terms, checksum, units, time mapping, unavailable fields and any synthetic arrival or feedback assumptions. Test mappings with small fixtures. Reject unsupported semantics and audit outcome-derived balances. Report external evaluation separately.

## 10. Batch ingestion

Stream CSV and Parquet in bounded batches. Persist run manifests, accepted and rejected counts. Reprocessing the same batch must not duplicate events.

### Durability and accounting

Bind each manifest to source checksum, parser, schema and batch boundaries. Commit events, counts and checkpoints together. Reconcile input = accepted + duplicates + rejected. Resume from durable boundaries after interruption. Test partition-size independence and cap decompressed input size.

## 11. Streaming

Implement local replay and optional Kafka consumer using the same validation path. Commit offsets after durable writes. Test duplicate, late and out-of-order delivery.

### Replay contract

Retain source order, event time and arrival time. Make replay speed independent of simulated time. Deduplicate by event identity across adapters. In Kafka track partition offsets, advance only through contiguous durable outcomes and test a crash between database commit and offset acknowledgement.

## 12. Quality gates

Use Pandera for schema and batch checks. Quarantine invalid rows with reasons. Block training on critical failures; prove corrupt input cannot replace the active model.

### Severity rules

Version required fields, allowed ranges, missingness limits, duplicate tolerances and freshness checks. Separate row rejection from dataset-wide critical failure. Quarantine with restricted access and bounded retention. Link gate results to dataset digests and recheck at training and release. Treat missing required gate evidence as a block.

## 13. Delayed feedback

Keep labels outside inference inputs. Record event, observation and label availability times. Handle corrected and missing labels; never treat pending labels as negatives.

### Maturity and bias

Store prediction time and revision availability separately. At any cutoff select only the latest revision available then. Define a maturity horizon, eligible denominator and coverage by score band, review status and segment. Investigate selective labeling and delayed confirmations. Report unknown outcomes and corrections separately. Recompute affected metrics as new revisions while retaining prior decision evidence.

## 14. Historical features

Calculate account velocity, recent spend and merchant novelty using only prior available events. Define equal-time ordering and late-event policy. Test that future rows cannot alter past snapshots.

### As-of rules

Use a deterministic replay order by arrival time and source sequence with event ID as tie-breaker. Exclude the current event, later event times and any observation unavailable at prediction. For equal event times accept only earlier visible order. Late arrivals affect future decisions only. Version lookback boundaries, currency rules, cold starts and freshness limits. Test exact boundaries and reordered delivery.

## 15. Feature consistency

Share versioned transformations between training and serving. Compare offline replay and online vectors for identical histories. Store feature definitions and freshness.

### Feature contracts

Store named definitions, units, types, source availability, defaults, version, cutoff and transformation digest with snapshots. Verify historical replay against online output with exact categorical matches and predeclared numeric tolerances. Reject incompatible signatures. Preserve old definitions for historical comparisons.

## 16. Evaluation splits

Use chronological train, validation and sealed final test periods. Respect label availability at each cutoff. Separate threshold tuning from promotion evaluation; never reuse final test for decisions.

### Five non-overlapping chronological periods

- **Training** fits initial transformations and estimators.
- **Temporal validation** uses walk-forward or expanding-window folds for feature choices and hyperparameter tuning. Refit on eligible past rows per fold and purge overlapping outcome horizons where needed.
- **Calibration and threshold selection** uses separate later eligible subperiods for fitting calibration and selecting the decision rule, or temporally valid cross-fitting with out-of-fold scores.
- **Independent promotion evaluation** compares frozen policies on the same later mature outcomes. Retire the cohort after use for decisions.
- **Sealed final research evaluation** opens only after freezing analysis and strategies. Never use it for EDA-driven choices, tuning, calibration, selection or promotion. Keep adaptive policy experiments on separate replay streams. Evaluate frozen outputs on the seal.

Persist boundaries, label availability cutoffs, exclusions and row IDs. Test disjoint outer periods and no future access. If evidence is sparse, collect more eligible data or report insufficient evidence.

### Development-only exploratory data analysis
Profile permitted development data only for modeling. Record schema, duplicates, feature cardinality, class distribution, fraud prevalence by time and segment, label delay and missing-value patterns. Report mean, median, variance, standard deviation, quantiles, interquartile range, skewness, tails and distributions. Investigate outliers without automatically dropping unusual valid transactions.

Use Pearson and Spearman correlations where appropriate, categorical contingency tables and Cramér’s V with suitable count checks. Audit availability and target leakage. For inferential statistics document hypotheses, assumptions, effect sizes, uncertainty and multiplicity. Regenerate labeled plots and tables from a versioned manifest with sample sizes and exclusions.

## 17. Preprocessing

Fit imputation, encoding, scaling and optional resampling only on training folds. Persist the complete pipeline and test unseen categories and missing inputs.

### Imbalance and feature selection

Fit feature selection and all learned transformations inside each training fold. Compare unweighted and class weighting experiments. Optional controlled SMOTE or SMOTENC operates on training folds only with valid feature geometry and sufficient neighbors. Check synthetic rows for impossible combinations. Preserve natural prevalence in evaluation and calibration.

## 18. Baseline models

Compare dummy, logistic regression, decision tree and random forest sequentially on common windows. Record seed, runtime, memory and failures.

### Comparison design

Use Dummy Classifier for a prevalence reference, Logistic Regression for a linear baseline, Decision Tree for interpretable splits and Random Forest for bagged nonlinear estimates. Produce reproducible model comparison reports with identical cutoffs, learning curves over growing histories, complexity sweeps, training versus validation gaps, bias and variance analysis, underfitting and overfitting diagnosis, feature ablation and importance stability across folds.

## 19. Advanced models

Evaluate XGBoost and LightGBM separately. Compare Isolation Forest as an anomaly baseline, not a calibrated fraud probability. Optional CPU PyTorch MLP and autoencoder require separate resource checks.

### Advanced comparisons

Compare XGBoost and LightGBM as separate gradient boosting implementations under matched budgets. Orient Isolation Forest scores consistently for ranking. Never describe anomaly or reconstruction scores as calibrated fraud probabilities. Optional CPU-based PyTorch MLP tests nonlinear supervised learning and an optional autoencoder tests reconstruction anomalies. Record training population, architecture, stopping criteria and resource checks.

## 20. Tuning

Use sequential Optuna with time and trial budgets and temporal validation. Persist trials and compare tuned models against untuned baselines on identical data.

### Search protocol

Use Optuna to persist the search space, sampler seed, objective, fold scores, pruning rules, failures and stop reasons. Pilot 5–10 trials with a five-minute target per family only if safe. Reassess using measured trial duration. Enforce one trial at a time and cap individual fits. Freeze search decisions before later periods.

## 21. Metrics

Report average precision, precision, recall, confusion matrix, calibration, latency and estimated cost using disclosed assumptions. Show positive counts and uncertainty. Mark unsupported metrics unavailable.

### Metric validity

Report accuracy as secondary context, precision, recall, F1-score, F-beta with declared beta, false-positive rate, confusion matrix counts, ROC-AUC, average precision and precision-recall curves. Label any trapezoidal PR area separately. Include recall at fixed review capacity, precision at K with deterministic ties, Brier score and calibration curves for probability outputs. Compare raw and calibrated probabilities on independent eligible data.

Report expected operational cost, training duration, peak memory consumption and inference latency percentiles with hardware, concurrency, warmup and sample counts. Provide confidence intervals with method and level, using paired account clusters or time blocks when observations are dependent. Mark undefined denominators, single-class discrimination, insufficient positive counts, invalid K, inadequate calibration support and unsupported uncertainty unavailable with reasons. Never substitute zero.

## 22. Decision threshold

Choose a threshold on validation data using explicit false-positive and missed-fraud costs and review capacity. Version it with the model. Test boundary scores.

### Decision economics

Minimize disclosed false-positive cost × FP plus missed-fraud cost × FN, optionally including review expense and transaction-specific losses without double counting. Specify currency, review period, capacity, tie handling and score direction. Reject infeasible policies. Record exact threshold inclusivity and test immediately below, at and above it.

## 23. Experiment tracking

Run MLflow locally on demand. Record datasets, feature and code versions, parameters, metrics and artifacts. Reproduce a run from its manifest.

### Reproduction record

Persist dataset and feature digests, code revision or source fingerprint, environment lock, hardware, seeds, split and policy versions, runtime, failures and artifact references even when MLflow is offline. Use MLflow for experiment tracking and artifact exploration. Reconcile by run ID and verify replay within documented tolerances.

## 24. Registry

Track champion, challenger and prior healthy versions. Verify artifact digest against trusted metadata and input signature before loading. Reject tampered or incompatible bundles.

### Release authority

PostgreSQL alone authorizes operational release state. MLflow aliases cannot route requests. Restrict artifact writes and protect trusted metadata separately. Bind immutable model, preprocessing, calibration, threshold, schema, dependencies and digest in a verified bundle. Verify trusted origin and bytes before deserialization, validate compatibility and run a smoke prediction before activation. Retain known-good bundles and test missing files.

## 25. Inference API

Expose health, readiness, prediction and feedback endpoints. Return prediction ID, score, decision, timestamp and model version. Test retries, invalid inputs and unavailable models.

### REST and security contract

Version domain routes under /api/v1. Publish OpenAPI with Pydantic request and response models, examples, role checks and errors. Provide GET /health and /ready, POST /predictions and /feedback and the resources in §42. Include routing revision and score semantics. Health reveals minimal process status. Readiness requires usable storage and a verified active bundle.

Authenticate callers with expiring, revocable credentials. Restrict origins, protect cookie sessions against cross-site requests if used and keep secrets out of source, browser bundles and logs. Scope service identities separately to prediction or feedback. Enforce server-side default-deny permissions and object scope. Viewer reads redacted summaries, analyst investigates and runs bounded analysis, operator manages jobs and permitted simulations, administrator manages roles, configuration and approvals. Grant read inheritance, require explicit write grants and separate requester from approver for manual releases.

Bound bodies, collections, query ranges, concurrent jobs, timeouts and rate limits per identity and endpoint. Use cursor pagination with stable sorting. Bind mutation idempotency keys to actor, operation and payload. Return stable error code, safe message, field details and correlation ID. Test 401/403 denial, 409 conflict, 413 oversized, 422 invalid, 429 throttled and 503 unavailable. Propagate correlation IDs through structured logs, jobs and audit trails with secret redaction.

## 26. Monitoring windows

Define fixed reference and rolling current windows, minimum sample sizes, positive counts, label coverage and freshness. Record insufficient evidence rather than declaring healthy.

### Evidence contract

Version the reference distribution, bins, feature set, model, segment, window clock, stride, label horizon and coverage denominator. Set minimum samples for each detector and minimum mature positive and negative counts for outcome metrics. Define freshness, coverage, missingness and confidence interval requirements before use. Record observed versus required values. Insufficient evidence prevents clearance or promotion.

Distinguish data quality failures (broken contract), data drift (input distribution), prediction drift (score distribution), label prevalence shifts (outcome mix), concept drift (conditional outcome relationship), confirmed performance degradation (mature metric breach) and operational failures (service health). Preserve concurrent signals separately.

## 27. Feature drift

Use PSI, KS and Wasserstein for suitable numerical features; use Jensen-Shannon or chi-square for categories with adequate counts. Freeze reference bins, handle missing values and correct multiple tests.

### Statistical controls

Use Population Stability Index with frozen bins and documented smoothing, Kolmogorov-Smirnov test with tie and dependence checks, and Wasserstein distance in stated units. For categorical data use Jensen-Shannon divergence with declared log base or its square root, Jensen-Shannon distance, labeled distinctly. Use chi-square testing only with adequate expected counts. Track missingness drift and unseen categories explicitly.

Record effect sizes and uncertainty. Define test families and use Holm correction for simultaneous valid p-values. Calibrate repeated monitoring on stable streams including overlapping windows and correlated accounts. Use block resampling where justified, persistence rules and an explicit false-alert budget per unit time. A significant result alone authorizes neither retraining nor promotion.

## 28. Multivariate drift

Evaluate a held-out domain classifier and optional Evidently reports. Exclude identifiers and timestamps that trivially reveal windows. Compare stable controls with injected shifts.

### Validation controls

Balance domain classes or report their priors. Hold out grouped accounts or time blocks against memorization, remove window proxies and report held-out ROC-AUC with uncertainty versus stable controls. Optional Evidently reports supplement reproducible detector outputs. Investigate disagreement.

## 29. Prediction drift

Track score distributions and alert rates by model version and segment. Separate changes in thresholds and traffic mix from changes in scores.

### Attribution

Compare matched traffic slices with fixed thresholds and common model versions. Log assignment, calibration and threshold changes separately. Report counts and suppress unsupported segment conclusions.

## 30. Performance monitoring

Evaluate mature cohorts only. Track recall, average precision and cost with coverage. Apply ADWIN or Page-Hinkley to ordered eligible errors; distinguish data shifts from evidence of degradation.

### Ordered evidence

Choose ADWIN for adaptive-window changes or Page-Hinkley for cumulative deviations. Specify signal, ordering, reset policy and sensitivity. Process one mature eligible error per prediction in deterministic availability order. Replay revisions separately. Require persistent, practically meaningful deterioration against the baseline with adequate coverage. Investigate changes in label selection before attributing concept drift.

## 31. Investigation

Compare affected segments, schema changes, deployments and sampled SHAP explanations. Rank suspected contributors with evidence and counterexamples. Do not assert causation.

### Explainable AI

Use representative sampled global SHAP explanations with mean absolute SHAP contribution rankings and local SHAP explanations for individual predictions. Record background sample, output scale, model, snapshot and baseline. Compare permutation importance, model-specific feature importance, feature ablation and historical explanations on aligned cohorts. Explain model behavior in plain English from actual predictions. Disclose correlated features, uncertainty and unsupported explanations.

Render every self-healing decision deterministically from recorded rule version, observed inputs, thresholds, evidence IDs, reason codes and next permitted action. No LLM is required. Never fabricate explanations or infer causal effects from associations.

## 32. Incident lifecycle

Persist detection, investigation, blocked, retraining, validation, release, recovery and closure states. Log actor, reason, timestamps and evidence. Test restart and duplicate alerts.

### Durable transitions

Detection → evidence collection → investigation → eligible or blocked → candidate training → validation → shadow evaluation → canary release → promotion → recovery verification → closure. Rejection preserves champion. Guardrail failure leads to rollback and verification. Blocked cases resume only on fresh evidence and policy recheck. Operational incidents may recover without training.

Commit each permitted transition with expected prior revision, idempotency key, actor, time, reason and immutable audit event in one transaction. Reject invalid transitions. Deduplicate alerts by signal, deployment and window. Reconcile open jobs on restart. Close only after a declared stable observation window or documented audited disposition.

## 33. Retraining policy

Require persistent degradation, reliable mature labels, healthy inputs and sufficient resources. Configure thresholds before evaluation. Enforce cooldown, retry limits and a database lock; drift alone cannot trigger promotion.

### Eligibility predicate

Require all gates in §12, §26 and §30, active champion identity, frozen policy, available resources, expired cooldown, remaining retry budget and no conflicting job. Record all failed checks. Use a database lock for admission, unique active-job constraint and renewable lease with fencing token for execution. Expired workers cannot commit. Limit retries with backoff, separate transient errors from permanent blocks and escalate exhausted attempts.

## 34. Candidate training

Freeze eligible data and manifest at the decision timestamp. Run a reproducible job outside serving. Preserve champion on failure; test interrupted jobs and retries.

### Crash recovery

Pin label revisions, cohort IDs, feature snapshots, code, seed, settings and champion revision. Stage outputs under an immutable attempt ID. Publish only verified complete artifacts after checking job ownership. On restart reconcile checkpoints and manifests, reuse completed attempts and discard incomplete results from consideration.

## 35. Promotion gates

Compare candidate and champion on the same later mature cohort. Predeclare minimum benefit, recall floor, segment safeguards, latency and uncertainty requirements. Block on missing evidence or regression.

### Paired decision

Freeze thresholds and comparison rules before scoring. Compare paired costs and recall on identical examples with dependence-aware intervals. Require the lower confidence bound for benefit to clear the configured margin and satisfy recall, segment, latency and resource limits. Record rejected, blocked or eligible with reasons. Eligibility allows shadow only. Recheck mature outcomes and current routing revision before promotion.

## 36. Shadow evaluation

Score the same eligible requests with both models without affecting user decisions. Record paired outcomes, errors and overhead. Verify only champion responses are returned.

### Isolation

Preflight dual-model memory. Use bounded shadow queues and timeouts. Log skipped pairs and missing outcomes. Challenger errors cannot alter the returned decision. Gate progression on declared paired coverage, operational overhead and later quality evidence.

## 37. Canary release

Use stable hashed assignment and versioned routing. Increase exposure only after minimum observations and safety checks. Require manual approval outside isolated demo mode.

### Approval matrix

Version a configurable policy that may tighten these minimum controls. All actions require valid identities, evidence and mode isolation.

| Action | Isolated demo | Test | Manual-approval |
|---|---|---|---|
| Detect, collect evidence, investigate | Automatic | Fixture-scoped | Automatic |
| Eligible training and shadow | Automatic within budget | Isolated jobs | Operator or approved policy |
| Increase exposure or promote | Automatic only after all gates | Explicit approval in sandbox only | Explicit independent administrator approval per revision |
| Emergency rollback | Automatic safety rule | Exercise in sandbox | Preauthorized safety rule, notify operator |

Outside isolated demo require explicit authorization bound to candidate digest, policy, current revision, exposure and expiry. Reject stale approvals. Assign pseudonymous accounts with a versioned stable hash and fixed bucket boundaries. Record exposures and segment balance. Require immediate operational guardrails for errors, latency, readiness and saturation plus delayed model-quality guardrails for mature recall, cost, coverage and segment regressions. Freeze expansion on missing evidence.

## 38. Rollback

Restore the prior verified bundle and routing atomically on guardrail breaches. Test service failure and delayed quality regression. Confirm predictions use the restored version and log recovery time.

### Atomic routing and emergency policy

Preload and verify the target and fallback before changing traffic. Commit the complete routing map by comparing the expected PostgreSQL revision and appending a new revision and audit record together. This commit is the switch point. Pin in-flight requests to their recorded bundle. New requests check the committed revision and refuse stale cached routes until synchronized.

On immediate service breach or delayed quality regression, bypass normal promotion approvals only to restore a known healthy revision under the emergency policy. If restoration cannot be verified, stop affected scoring, fail readiness and escalate. On restart reload authoritative routing before readiness. Verify post-switch model IDs, service health and later mature quality. Measure breach-to-restoration time separately from final recovery confirmation.

## 39. Failure simulation lab

Isolate seeded corruption, covariate shift, changed fraud relationships, delayed labels, latency and deployment failure scenarios. Record injection truth separately from detector inputs. Provide reset and stable controls.

### Isolation boundary

Restrict injected scenarios to authorized sandbox namespaces. Store seed, start, severity, expected mechanism and end separately from observations. Reset only owned simulation state with approval for destructive work. Compare matched stable runs and test that scenario metadata never enters features or detector inputs.

## 40. Replay and time machine

Rebuild incident timelines from immutable events and versioned configuration. Compare historical models on the same permitted snapshot. Report missing artifacts explicitly.

### Historical fidelity

Order by recorded event sequence. Reconstruct as-of label revisions, feature availability, policy inputs, routing and artifacts. Show the original decision alongside any recomputation. Flag incompatible versions and never substitute a current model silently.

## 41. What-if simulator

Allow bounded edits to valid inputs, recompute dependent features and compare scores without changing stored history. Label results as sensitivity analysis, not causal advice.

### Read-only semantics

Allowlist editable fields, bound values and scenario count, preserve identity and cutoff, and validate combinations. Show original and revised scores with changed dependencies and model version. Test zero mutations to historical transactions, predictions, labels and routing.

## 42. Dashboard

Use React, TypeScript, Vite and Tailwind with real API data. Show health, drift, model comparisons, incident evidence, release status and research results. Test empty, stale, loading and error states.

### Interaction and implementation

React renders typed TypeScript views. Vite builds the client, Tailwind CSS supplies consistent responsive styling, React Router supports deep links and Recharts is the single interactive visualization library. Provide professional sidebar navigation, consistent typography, accessible light and dark themes, keyboard focus and non-color status indicators. Group related views into tabs. Support search, filtering, date-range and model-version selection, paired comparisons, incident timeline and authorized redacted report exports.

Show source, units, sample counts, update time, simulation status and insufficient evidence. Handle loading, empty, error and stale states. Confirm privileged actions with revision and consequences. Bound polling and point counts, paginate large tables and avoid unnecessary animations. Vitest covers logic, React Testing Library checks accessible behavior and Playwright verifies real browser workflows.

### Dashboard API and permission map
Paths are relative to /api/v1. GET requires the listed minimum read role. Mutations require the indicated grant plus §§25 and 37. Server authorization applies independently of visible controls.

| Page | API resources and interaction | Access |
|---|---|---|
| Executive overview | GET /overview with health and active incidents | Viewer |
| Transaction explorer | GET /transactions with search and prediction details | Analyst |
| Data quality monitoring | GET /quality with rejection reasons and trends | Viewer summaries, analyst details |
| Exploratory data analysis | GET /eda with development profiles | Analyst |
| Model registry | GET /models with lineage and status | Viewer |
| Model comparison | GET /comparisons with paired metrics | Viewer |
| Real-time prediction monitoring | GET /predictions with bounded live aggregates | Viewer summaries, analyst details |
| Data and prediction drift | GET /drift with reference and current distributions | Viewer |
| Model performance monitoring | GET /performance with maturity and coverage | Viewer |
| Explainable AI | GET /explanations with global and prediction evidence | Analyst |
| Incident management | GET /incidents and POST /incidents/actions for timeline actions | Analyst read, operator act |
| Self-healing activity | GET /jobs and POST /jobs for eligible retries | Analyst read, operator act |
| Deployment and rollback | GET /releases, POST /releases/requests, /approvals and /rollback | Viewer read, operator request or restore under policy, administrator approve |
| Failure simulation laboratory | GET /scenarios and POST /simulations | Analyst read, operator sandbox only |
| Model time machine | GET /history and POST /replays for bounded comparisons | Analyst |
| What-if simulator | POST /what-if for sensitivity analysis | Analyst |
| Research benchmarking | GET /benchmarks with strategy and seed filters | Viewer |
| Audit history and configuration | GET /audit and /configuration, PATCH /configuration | Analyst redacted read, administrator change |

## 43. Research benchmark

Compare static, scheduled and policy-driven retraining on identical streams across multiple seeds. Measure recovery time, false alerts, missed incidents, cost and compute. Include ablations, failed recoveries and limitations.

### Experimental protocol

Predeclare hypotheses, schedule, policy, seeds, endpoints, failure matching windows, resource budgets and stopping rules. Compare a static model without retraining, fixed scheduled retraining and intelligent policy-driven retraining with the same initial model, streams, label clocks, evaluation windows and comparable compute. Isolate each strategy. Run stable controls and controlled failure injection. Start with at least three paired seeds as a pilot and justify repetitions by precision and power.

Report false-alert rate per stable exposure time, missed incidents, onset-to-detection delay, onset-to-verified-recovery time, fraud detection performance, expected business cost, computational cost, retraining frequency and failed recovery attempts. Mark unrecovered runs censored at the horizon and report their count. Use paired seed or block confidence intervals and avoid treating repeated events as independent experiments. Ablate gates in offline simulations only. Publish statistical limitations and negative findings without requiring any strategy to win.

## 44. Delivery and acceptance

Use role-based access, redacted logs, bounded requests and audited actions. Run unit, integration, security and end-to-end tests in GitHub Actions. Provide optional Docker profiles for Kafka, Airflow, Redis, MinIO, Prometheus and Grafana. Document setup, architecture, one-command demo, rollback and 100+ interview questions. Maintain the four progress records in AGENTS.md. Demonstrate stable traffic, blocked corrupt training, eligible retraining, candidate rejection or controlled release and rollback with real logs. Report skipped checks. Wait for explicit phase approval before implementation.

### Delivery evidence

GitHub Actions must exercise locked installs, static checks, Windows and Linux compatibility, migration and regression tests, dependency vulnerability scanning and browser workflows. Separate optional integration jobs. Record exceptions, skipped checks and failed runs. Gate release artifacts on verified checks and explicit authorization. No automatic Git pushes.

Use separate Docker Compose profiles for optional Kafka durable ingestion, Airflow workflow orchestration, Redis bounded caching with safe fallback, MinIO verified artifact storage, Prometheus metrics and Grafana dashboards. Test functional behavior and service outages individually where resources allow. Verify the core with profiles disabled. Record blocked infrastructure honestly.

### Documentation and interviews
Produce a professional GitHub README, local installation and troubleshooting guides, reproducibility guide, security documentation, API reference, rollback runbook, model cards and dataset documentation. Include system architecture, database ER, request and recovery sequence, data flow, ML lifecycle and self-healing state machine diagrams. Publish research methodology, results and known limitations. Document one command for the prepared local demo, expected evidence and safe shutdown.

Supply a three-minute interview demonstration script, a ten-minute technical demonstration script and at least 100 project-specific interview questions with answers across basic, intermediate and advanced levels. Tie answers to actual files, tests, decisions and limitations. All documentation must distinguish verified behavior from plans. Update IMPLEMENTATION_STATUS.md, DECISIONS.md, KNOWN_LIMITATIONS.md and TEST_RESULTS.md after each authorized phase with the learning handoff in AGENTS.md.

## Appendix — Implementation roadmap

P1–P3 establish data foundations, P4–P6 deliver working inference, P7–P8 expose investigation and P9–P10 complete core recovery. P11–P16 complete advanced and delivery requirements. Optional extensions never gate the lightweight demo. Require explicit phase approval and inspect previous evidence before work. Each phase runs applicable regression tests and records actual results against its gates.

### P1 — Engineering foundation

- **Dependencies** None. **Sections** 1, 2, 3, 4, 5, 44.
- **Objective, tools and deliverables** — Establish package, settings, logging, resource guards, seeds, progress records and CI skeleton with Python, Pydantic Settings and Pytest.
- **Tests and acceptance** — Test three modes, invalid settings, redaction, deterministic seeds and simulated low RAM. Require import success, zero leaked test secrets and blocked unsafe jobs.
- **Resources** — Existing .venv only, no services.

### P2 — PostgreSQL and synthetic transactions

- **Dependencies** P1. **Sections** 6, 7, 8.
- **Objective, tools and deliverables** — Deliver Compose database, SQLAlchemy models, Alembic migrations, Pydantic contracts and seeded NumPy generator with manifest.
- **Tests and acceptance** — Test migration and invalid inputs. Require 10,000 unique IDs, separate labels and identical canonical checksum on repeat.
- **Resources** — One database container, bounded generation.

### P3 — Ingestion and delayed outcomes

- **Dependencies** P2. **Sections** 10, 11, 12, 13.
- **Objective, tools and deliverables** — Deliver CSV, Parquet and local replay adapters, Pandera gates, quarantine and feedback revisions in PostgreSQL.
- **Tests and acceptance** — Test late, corrupt, duplicate and interrupted streams. Require exact count reconciliation, zero repeat inserts and critical training block.
- **Resources** — One worker, bounded PyArrow batches.

### P4 — EDA and historical features

- **Dependencies** P3. **Sections** 14, 15, 16.
- **Objective, tools and deliverables** — Deliver Pandas profiles, SciPy statistics, plots, versioned feature engine and split manifests.
- **Tests and acceptance** — Test future rows, ties and delayed labels. Require zero historical changes, parity within declared tolerance and disjoint periods.
- **Resources** — Project columns, sample plots.

### P5 — Baseline ML and evaluation

- **Dependencies** P4. **Sections** 16, 17, 18, 21, 22.
- **Objective, tools and deliverables** — Deliver Scikit-learn pipelines, temporal validation, imbalance experiments, calibration, threshold and comparison report.
- **Tests and acceptance** — Test known metrics, fold isolation and threshold boundaries. Account for all four baselines and prove zero sealed rows accessed for selection.
- **Resources** — Two threads, sequential fits.

### P6 — Tracking, registry and inference

- **Dependencies** P5. **Sections** 13, 23, 24, 25.
- **Objective, tools and deliverables** — Deliver MLflow run export, trusted registry, FastAPI scoring, feedback, authentication and OpenAPI.
- **Tests and acceptance** — Test retries, tampering and readiness. Reproduce one run within tolerance, persist a prediction and label revision, reject every tampered fixture.
- **Resources** — One API worker, tracking on demand.

### P7 — Drift and performance monitoring

- **Dependencies** P6. **Sections** 26, 27, 29, 30.
- **Objective, tools and deliverables** — Deliver SciPy detectors, window evidence, ordered error detector and mature metrics.
- **Tests and acceptance** — Test stable controls, injected shifts and sparse outcomes. Match reference calculations within declared tolerance and never clear insufficient evidence.
- **Resources** — Bound windows and retain aggregates.

### P8 — Investigation and initial dashboard

- **Dependencies** P7. **Sections** 31, 32, 39, 42.
- **Objective, tools and deliverables** — Deliver PostgreSQL incidents, segment evidence, seeded shift and React overview with real FastAPI data.
- **Tests and acceptance** — Test duplicate alerts, restart and UI states. Trace one injected incident to persisted evidence after restart with zero duplicate active cases.
- **Resources** — Bound polling, defer heavy explanations.

### P9 — Automated retraining

- **Dependencies** P8. **Sections** 33, 34, 35.
- **Objective, tools and deliverables** — Deliver Python worker, database lease, policy records, frozen candidate and paired comparison.
- **Tests and acceptance** — Race two workers and interrupt jobs. Require at most one active fit, zero corrupt training runs, one eligible path and champion preservation on rejection.
- **Resources** — One resource-gated job.

### P10 — Controlled release and rollback

- **Dependencies** P9. **Sections** 36, 37, 38.
- **Objective, tools and deliverables** — Deliver FastAPI shadow scoring, PostgreSQL routing revisions, approvals and rollback runbook.
- **Tests and acceptance** — Test assignment, denial, stale caches and both breach types. Require zero shadow decisions returned and verified prior version on all new requests after restore.
- **Resources** — Preflight two bundles or block.

### P11 — Failure simulation and replay

- **Dependencies** P10. **Sections** 39, 40, 41.
- **Objective, tools and deliverables** — Deliver Python scenario library, incident replay, historical comparisons and bounded what-if service.
- **Tests and acceptance** — Repeat all six failure classes and stable controls. Verify missing-artifact reporting, no truth leakage and zero history changes from what-if.
- **Resources** — One scenario at a time.

### P12 — Advanced ML and optimization

- **Dependencies** P6, P11. **Sections** 9, 19, 20.
- **Objective, tools and deliverables** — Deliver XGBoost, LightGBM, Isolation Forest and Optuna reports. Optional PaySim, SMOTE and CPU PyTorch extensions have separate records.
- **Tests and acceptance** — Test search cutoffs, budget stops and score semantics. Evaluate all three required models and compare tuned versus untuned on identical windows. Test mappings when enabled.
- **Resources** — Sequential trials, separate neural preflight.

### P13 — Statistical research and explainability

- **Dependencies** P11, P12. **Sections** 28, 31, 43.
- **Objective, tools and deliverables** — Deliver held-out domain classifier, SHAP reports, importance comparison and paired strategy study. Evidently optional.
- **Tests and acceptance** — Test stable controls, pairing and clocks. Compare all three strategies on at least three pilot seeds, document power, failures, uncertainty and ablations.
- **Resources** — Sample explanations, checkpoint runs.

### P14 — Professional dashboard

- **Dependencies** P8–P13. **Sections** 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43.
- **Objective, tools and deliverables** — Deliver §42 routes, charts, permission-aware actions and exports with React, TypeScript and Recharts.
- **Tests and acceptance** — Vitest, React Testing Library and Playwright cover all 18 areas, keyboard use and failure states. Require zero fabricated metrics and backend denial of unauthorized actions.
- **Resources** — Paginate charts and serialize browser tests.

### P15 — Optional infrastructure integrations

- **Dependencies** P3, P6, P10, P14. **Sections** 11, 44.
- **Objective, tools and deliverables** — Deliver six Docker Compose profiles, purpose-specific adapters and operating instructions per §44.
- **Tests and acceptance** — Validate all six definitions and core startup with profiles disabled. Exercise durability, scheduling, cache fallback, integrity and metrics where enabled. Report every blocked check.
- **Resources** — One profile per session, defer unsafe stacks.

### P16 — CI/CD and final delivery

- **Dependencies** P1–P15 status review. **Sections** 1, 2, 44.
- **Objective, tools and deliverables** — Deliver GitHub Actions workflows, benchmark reports, diagrams, documentation, interview materials and one-command demo.
- **Tests and acceptance** — Test clean setup, security, regression and end-to-end flows. Require logs for all §44 scenarios including rollback, 100+ answered questions and 44 evidence entries. Publish missing verification explicitly.
- **Resources** — Serialize heavy suites, reserve scale claims for representative systems.

### Requirements traceability matrix

Apply §44 controls throughout. P16 reviews evidence across every row. During implementation link each row to test results and outstanding limitations.

| Section | Requirement | Responsible phases |
|---:|---|---|
| 1 | Purpose | P1, P16 |
| 2 | Scope | P1, P16 |
| 3 | Architecture | P1 |
| 4 | Resource budget | P1 |
| 5 | Configuration | P1 |
| 6 | Database | P2 |
| 7 | Transaction contract | P2 |
| 8 | Synthetic generator | P2 |
| 9 | External data | P12 |
| 10 | Batch ingestion | P3 |
| 11 | Streaming | P3, P15 |
| 12 | Quality gates | P3 |
| 13 | Delayed feedback | P3, P6 |
| 14 | Historical features | P4 |
| 15 | Feature consistency | P4 |
| 16 | Evaluation splits | P4, P5 |
| 17 | Preprocessing | P5 |
| 18 | Baseline models | P5 |
| 19 | Advanced models | P12 |
| 20 | Tuning | P12 |
| 21 | Metrics | P5 |
| 22 | Decision threshold | P5 |
| 23 | Experiment tracking | P6 |
| 24 | Registry | P6 |
| 25 | Inference API | P6 |
| 26 | Monitoring windows | P7 |
| 27 | Feature drift | P7 |
| 28 | Multivariate drift | P13 |
| 29 | Prediction drift | P7 |
| 30 | Performance monitoring | P7 |
| 31 | Investigation | P8, P13, P14 |
| 32 | Incident lifecycle | P8, P14 |
| 33 | Retraining policy | P9, P14 |
| 34 | Candidate training | P9, P14 |
| 35 | Promotion gates | P9, P14 |
| 36 | Shadow evaluation | P10, P14 |
| 37 | Canary release | P10, P14 |
| 38 | Rollback | P10, P14 |
| 39 | Failure simulation lab | P8, P11, P14 |
| 40 | Replay and time machine | P11, P14 |
| 41 | What-if simulator | P11, P14 |
| 42 | Dashboard | P8, P14 |
| 43 | Research benchmark | P13, P14 |
| 44 | Delivery and acceptance | P1, P15, P16 |
