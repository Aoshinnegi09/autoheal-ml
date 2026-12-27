# CPU-only optional research backend
The Ubuntu .venv inventory before installation is private under runs/xgb65/before.txt.
Rollback after approval uses .venv/bin/python -m pip uninstall xgboost-cpu alone,
then compare pip list --format=freeze with that snapshot and run pip check.
Do not uninstall shared NumPy or SciPy. The core application must keep working without XGBoost.

## Step 65 verification

[Upstream installation instructions](https://xgboost.readthedocs.io/en/stable/install.html) name xgboost-cpu. The [official PyPI release](https://pypi.org/project/xgboost-cpu/3.2.0/) links dmlc/xgboost and lists chohyu01 and Jiaming. The wheel upload used Twine without Trusted Publishing. Package identity and HTTPS registry metadata were checked, with no signed publisher attestation claimed. PyPI returned no release vulnerabilities at review time. The [MLflow loader advisory](https://www.zerodayinitiative.com/advisories/ZDI-26-1207/) concerns a separate integration that is absent. Never accept third-party models.

The exact wheel xgboost_cpu-3.2.0-py3-none-manylinux_2_28_x86_64.whl is pinned in [requirements-xgb.lock](../requirements-xgb.lock). CPython 3.11.18 Linux x86-64 with glibc 2.39 satisfied the tags. SHA-256 matched both official release records. Archive checks, RECORD hashes and ldd succeeded. The bundled libgomp resolved alongside system C++ libraries. Offline resolution required only the CPU distribution. NumPy 2.4.6 and SciPy 1.17.1 stayed unchanged. Offline hash-enforced installation added one distribution to 52, with 19,336,911 bytes counted across installed records. Installed hashes passed. Native build flags reported OpenMP enabled, CUDA and NCCL disabled. A three-tree fit returned different probabilities for the two endpoints. OpenMP and both OpenBLAS pools reported one thread each.

## Research design

Use [the frozen protocol](cpu-v1/protocol.md) for exact boundaries and budgets. A one-fit budget avoids choosing configurations on the holdout. The optional early stopping path uses only the earlier validation period and was tested separately. The shared transformer fits medians and category vocabularies on training rows, appends missing indicators and ignores unknown categories. Each booster sees a named transformed frame. Class weights use training negatives divided by positives. The sklearn pipeline reuses the frozen model during sigmoid calibration. Hard cutoffs are chosen before holdout scoring. No production registry or promotion call is involved.

Native UBJSON artifacts under ignored runs/xgb65/sSEED are for research verification only. Restore requires independently trusted metadata. Check length, SHA-256, CPU package version, schema digest, ordered column names and embedded model identity. Reapply the fitted transformer and compare eight original probabilities exactly. The booster alone does not serialize the transformer or calibrator. Never treat it as a deployable bundle. No pickle or joblib model loading.

## Reproduce from the Ubuntu project root
Use the existing optional installation and define the function in [offline admission](postgresql-setup.md) first. Each replay requires an unused private output directory and a fresh guard. Stop if any admission fails.

```bash
sha256sum -c docs/cpu-v1/PLAN.sha256
(cd docs/cpu-v1 && sha256sum -c SHA256SUMS)
for seed in 810 811 812 813; do
  admit_autoheal_offline && flock -n runs/autoheal.lock timeout 300 .venv/bin/python -m autoheal.ml.cpu_study "$seed" "runs/replay-cpu-$seed" || break
done
```

810 is pilot-only. Inspect study.json and the named booster files. Compare analytical fields and identities. Timing and RSS vary. [Results](capacity-aware-evaluation.md) · [Native explanations](native-feature-contributions.md) · [Cards](model-cards.md)
